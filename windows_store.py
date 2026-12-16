"""Windows MY store backend: no private key export, no PIN handled by Python.
Native provider controls authentication. A single selected certificate is bound
by SHA256 and every signature is verified against its public key before return.
"""
import ctypes as C
from ctypes import wintypes as W
from contextlib import contextmanager
import hashlib,os
from middleware import cert_info
MODULE='windows-store:MY'
NCRYPT=0xffffffff
HANDLE=C.c_size_t
class Context(C.Structure):
    _fields_=[('encoding',W.DWORD),('encoded',C.POINTER(C.c_ubyte)),('length',W.DWORD),
              ('info',C.c_void_p),('store',C.c_void_p)]
PCTX=C.POINTER(Context)
class ProviderInfo(C.Structure):
    _fields_=[('container',W.LPWSTR),('provider',W.LPWSTR),('type',W.DWORD),('flags',W.DWORD),
              ('count',W.DWORD),('params',C.c_void_p),('spec',W.DWORD)]
class Padding(C.Structure):
    _fields_=[('algorithm',W.LPCWSTR)]
def bind(lib,name,args,result):
    f=getattr(lib,name); f.argtypes=args; f.restype=result; return f
class Native:
    def __init__(self):
        if os.name!='nt': raise RuntimeError('Windows certificate store unavailable')
        from pathlib import Path
        root=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'
        crypt=C.WinDLL(str(root/'crypt32.dll'),use_last_error=True)
        adv=C.WinDLL(str(root/'advapi32.dll'),use_last_error=True)
        nc=C.WinDLL(str(root/'ncrypt.dll'),use_last_error=True)
        self.open=bind(crypt,'CertOpenSystemStoreW',[HANDLE,W.LPCWSTR],C.c_void_p)
        self.close=bind(crypt,'CertCloseStore',[C.c_void_p,W.DWORD],W.BOOL)
        self.enum=bind(crypt,'CertEnumCertificatesInStore',[C.c_void_p,PCTX],PCTX)
        self.free=bind(crypt,'CertFreeCertificateContext',[PCTX],W.BOOL)
        self.prop=bind(crypt,'CertGetCertificateContextProperty',[PCTX,W.DWORD,C.c_void_p,C.POINTER(W.DWORD)],W.BOOL)
        self.acquire=bind(crypt,'CryptAcquireCertificatePrivateKey',[PCTX,W.DWORD,C.c_void_p,C.POINTER(HANDLE),C.POINTER(W.DWORD),C.POINTER(W.BOOL)],W.BOOL)
        self.release=bind(adv,'CryptReleaseContext',[HANDLE,W.DWORD],W.BOOL)
        self.create_hash=bind(adv,'CryptCreateHash',[HANDLE,W.DWORD,HANDLE,W.DWORD,C.POINTER(HANDLE)],W.BOOL)
        self.hash_data=bind(adv,'CryptHashData',[HANDLE,C.c_void_p,W.DWORD,W.DWORD],W.BOOL)
        self.sign_hash=bind(adv,'CryptSignHashW',[HANDLE,W.DWORD,W.LPCWSTR,W.DWORD,C.c_void_p,C.POINTER(W.DWORD)],W.BOOL)
        self.destroy_hash=bind(adv,'CryptDestroyHash',[HANDLE],W.BOOL)
        self.nsign=bind(nc,'NCryptSignHash',[HANDLE,C.c_void_p,C.c_void_p,W.DWORD,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),W.DWORD],W.LONG)
        self.nfree=bind(nc,'NCryptFreeObject',[HANDLE],W.LONG)
    @contextmanager
    def contexts(self,store='MY'):
        h=self.open(0,store)
        if not h: raise OSError('Certificate store unavailable')
        current=PCTX()
        def iterate():
            nonlocal current
            for _ in range(4096):
                current=self.enum(h,current)
                if not current: return
                yield current
            raise ValueError('Certificate store limit exceeded')
        try: yield iterate()
        finally:
            if current: self.free(current)
            self.close(h,0)
    def der(self,ctx):
        n=ctx.contents.length
        if not 0<n<=128*1024: raise ValueError('Certificate size')
        return C.string_at(ctx.contents.encoded,n)
    def provider(self,ctx):
        size=W.DWORD()
        if not self.prop(ctx,2,None,C.byref(size)) or not C.sizeof(ProviderInfo)<=size.value<=65536: return None
        buf=C.create_string_buffer(size.value)
        if not self.prop(ctx,2,buf,C.byref(size)): return None
        info=C.cast(buf,C.POINTER(ProviderInfo)).contents
        return 'CNG' if info.type==0 or info.spec==NCRYPT else 'CAPI'
def scan():
    if os.name!='nt': return []
    api=Native(); rows=[]
    with api.contexts() as contexts:
        for ctx in contexts:
            try:
                backend=api.provider(ctx)
                if not backend: continue
                cert=cert_info(api.der(ctx))
                if not cert['eligible']: continue
                cert.update(id=cert['fingerprint'],label=cert['subject'])
                rows.append(dict(module=MODULE,provider='Windows '+backend,bits=64,reader='',token={'store':'MY','backend':backend,'model':'Archivio Windows','label':backend},cert=cert))
            except (ValueError,OSError): continue
    return rows
@contextmanager
def selected(api,req):
    wanted=req['cert']['fingerprint']
    if req['module']!=MODULE or req['cert']['id']!=wanted or len(wanted)!=64: raise ValueError('Certificate identity')
    with api.contexts() as contexts:
        for ctx in contexts:
            try: der=api.der(ctx)
            except ValueError: continue
            if hashlib.sha256(der).hexdigest()!=wanted: continue
            backend=api.provider(ctx)
            if backend!=req['token']['backend'] or not cert_info(der)['eligible']: raise ValueError('Certificate changed')
            yield ctx,der,backend
            return
    from runtime_guard import NativeCertificateMissing
    raise NativeCertificateMissing()
def chain(api,leaf):
    from asn1crypto import x509
    pool={}
    for store in ('CA','MY'):
        with api.contexts(store) as contexts:
            for ctx in contexts:
                try:
                    c=x509.Certificate.load(api.der(ctx))
                    if c.ca and c.subject!=c.issuer: pool[c.dump()]=c
                except (ValueError,OSError): continue
    result=[]; current=leaf
    for _ in range(12):
        matches=[c for c in pool.values() if c.subject==current.issuer and c not in result]
        if len(matches)!=1: break
        current=matches[0]; result.append(current)
    return result
def sign_raw(req,data,public):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import rsa,ec,padding,utils
    from runtime_guard import NativeProviderError
    api=Native(); size=(public.key_size+7)//8; is_rsa=isinstance(public,rsa.RSAPublicKey)
    with selected(api,req) as (ctx,der,backend):
        key=HANDLE(); spec=W.DWORD(); free=W.BOOL()
        # Explicit backend, compare public key, no repair and no alternative provider retry.
        flags=0x4|0x8|(0x40000 if backend=='CNG' else 0)
        if not api.acquire(ctx,flags,None,C.byref(key),C.byref(spec),C.byref(free)): raise NativeProviderError()
        try:
            if (spec.value==NCRYPT)!=(backend=='CNG'): raise NativeProviderError()
            if spec.value==NCRYPT:
                digest=hashlib.sha256(data).digest()
                out=C.create_string_buffer(size if is_rsa else 2*size); n=W.DWORD()
                pad=Padding('SHA256')
                rc=api.nsign(key,C.byref(pad) if is_rsa else None,digest,len(digest),out,len(out),C.byref(n),2 if is_rsa else 0)
                if rc or n.value!=len(out): raise NativeProviderError()
                raw=out.raw
                if not is_rsa: raw=utils.encode_dss_signature(int.from_bytes(raw[:size],'big'),int.from_bytes(raw[size:],'big'))
            else:
                if not is_rsa or spec.value not in (1,2): raise NativeProviderError()
                h=HANDLE()
                if not api.create_hash(key,0x800c,0,0,C.byref(h)): raise NativeProviderError()
                try:
                    if not api.hash_data(h,data,len(data),0): raise NativeProviderError()
                    out=C.create_string_buffer(size); n=W.DWORD(size)
                    if not api.sign_hash(h,spec,None,0,out,C.byref(n)) or n.value!=size: raise NativeProviderError()
                    raw=out.raw[::-1] # legacy CAPI RSA is little endian
                finally: api.destroy_hash(h)
        finally:
            if free.value:
                if spec.value==NCRYPT: api.nfree(key)
                else: api.release(key,0)
    if is_rsa: public.verify(raw,data,padding.PKCS1v15(),hashes.SHA256())
    else: public.verify(raw,data,ec.ECDSA(hashes.SHA256()))
    return raw
def signer(req):
    import asyncio
    from asn1crypto import x509,algos
    from cryptography import x509 as cx509
    from cryptography.hazmat.primitives.asymmetric import rsa,ec
    from pyhanko.sign.signers import Signer
    from pyhanko_certvalidator.registry import SimpleCertificateStore
    api=Native()
    with selected(api,req) as (_,der,backend): leaf=x509.Certificate.load(der)
    public=cx509.load_der_x509_certificate(der).public_key()
    if not isinstance(public,(rsa.RSAPublicKey,ec.EllipticCurvePublicKey)) or (backend=='CAPI' and not isinstance(public,rsa.RSAPublicKey)):
        raise ValueError('Native algorithm unsupported')
    is_rsa=isinstance(public,rsa.RSAPublicKey); size=(public.key_size+7)//8
    registry=SimpleCertificateStore()
    for c in chain(api,leaf): registry.register(c)
    class WindowsSigner(Signer):
        def __init__(self):
            super().__init__(signing_cert=leaf,cert_registry=registry,signature_mechanism=algos.SignedDigestAlgorithm({'algorithm':'sha256_rsa' if is_rsa else 'sha256_ecdsa'}),embed_roots=False)
            self.used=False
        async def async_sign_raw(self,data,digest_algorithm,dry_run=False):
            if digest_algorithm.lower()!='sha256': raise ValueError('SHA256 required')
            if dry_run: return bytes(size if is_rsa else 2*size+10)
            if self.used: raise ValueError('Signing already requested')
            self.used=True
            return await asyncio.to_thread(sign_raw,req,data,public)
    return WindowsSigner()
