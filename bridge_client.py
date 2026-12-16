"""Use current 64-bit PDF/crypto libraries with a minimal 32-bit card process."""
import asyncio,base64,json,os,struct,subprocess,sys
from pathlib import Path
from middleware import cert_info,pe_bits
def uses_bridge(path):
    return os.name=='nt' and pe_bits(path)==32
def bridge_cmd():
    if getattr(sys,'frozen',False):
        exe=Path(sys.executable).parent.parent/'UniversalMiddleware32'/'UniversalMiddleware32.exe'
        if not exe.is_file():
            from runtime_guard import MiddlewareWorkerMissing
            raise MiddlewareWorkerMissing()
        return [str(exe)]
    python=sys.executable
    if os.name=='nt' and struct.calcsize('P')!=4:
        exe=Path(__file__).parent/'.venv32'/'Scripts'/'python.exe'
        if not exe.is_file():
            from runtime_guard import MiddlewareWorkerMissing
            raise MiddlewareWorkerMissing()
        python=str(exe)
    return [python,str(Path(__file__).with_name('raw_bridge.py'))]
def request(req):
    from runtime_guard import request as call
    return call(bridge_cmd(),req,timeout=180,nested=True)
def decode(s): return base64.b64decode(s,validate=True)
def scan(path):
    return parse_rows(request({'command':'scan','module':path}))
def scan_authenticated(req):
    try: return parse_rows(request(req),private=True)
    finally: req.pop('pin',None)
def parse_rows(rows,private=False):
    for row in rows:
        parsed=[]
        for c in row['certs']:
            try:
                info=cert_info(decode(c['der']))
                if info['fingerprint']!=c['fingerprint']: continue
                parsed.append(dict(info,id=c['id'],label=c['label'],**({'der':c['der']} if private else {})))
            except (ValueError,TypeError): continue
        row['certs']=parsed
    return rows
def signer(req):
    from asn1crypto import x509,algos
    from cryptography import x509 as cx509
    from cryptography.hazmat.primitives.asymmetric import rsa,ec,utils
    from pyhanko.sign.signers import Signer
    from pyhanko_certvalidator.registry import SimpleCertificateStore
    rows=request({'command':'scan','module':req['module']})
    tokens=[r for r in rows if r['token']==req['token']]
    if len(tokens)!=1: raise ValueError('Dispositivo rimosso o ambiguo')
    row=tokens[0]
    from runtime_guard import PinLocked,ProtectedPathUnsupported
    if row.get('pin_locked'): raise PinLocked()
    if req.get('protected') and not row.get('protected_path'): raise ProtectedPathUnsupported()
    pool=row['certs']
    selected=[c for c in pool if c['id']==req['cert']['id'] and c['fingerprint']==req['cert']['fingerprint']]
    if req.get('private_discovery'):
        der=decode(req['cert']['der'])
        if len(der)>128*1024: raise ValueError('Certificato troppo grande')
    else:
        if len(selected)!=1: raise ValueError('Certificato ambiguo')
        der=decode(selected[0]['der'])
    info=cert_info(der)
    if not info['eligible'] or info['fingerprint']!=req['cert']['fingerprint']: raise ValueError('Certificato non idoneo')
    leaf=x509.Certificate.load(der)
    public=cx509.load_der_x509_certificate(der).public_key()
    if isinstance(public,rsa.RSAPublicKey): alg='rsa'; size=(public.key_size+7)//8; mech='sha256_rsa'
    elif isinstance(public,ec.EllipticCurvePublicKey): alg='ecdsa'; size=(public.key_size+7)//8; mech='sha256_ecdsa'
    else: raise ValueError('Algoritmo non supportato')
    registry=SimpleCertificateStore()
    for c in pool:
        try:
            obj=x509.Certificate.load(decode(c['der']))
            if obj.ca: registry.register(obj)
        except Exception: continue
    class BridgeSigner(Signer):
        def __init__(self):
            super().__init__(signing_cert=leaf,cert_registry=registry,signature_mechanism=algos.SignedDigestAlgorithm({'algorithm':mech}),embed_roots=False)
            self.used=False
        async def async_sign_raw(self,data,digest_algorithm,dry_run=False):
            if digest_algorithm.lower()!='sha256': raise ValueError('Solo SHA256')
            if dry_run: return bytes(size if alg=='rsa' else 2*size+10)
            if self.used: raise ValueError('Operazione di firma già inviata')
            self.used=True
            payload={k:req[k] for k in ('module','token','cert')}
            payload.update(command='sign',protected=req.get('protected',False),private_discovery=bool(req.get('private_discovery')),final_try_confirmed=bool(req.get('final_try_confirmed')),pin=req.pop('pin',None),algorithm=alg,data=base64.b64encode(data).decode())
            try: result=await asyncio.to_thread(request,payload)
            finally: payload.pop('pin',None)
            raw=decode(result['signature'])
            if alg=='rsa':
                if len(raw)!=size: raise ValueError('Dimensione firma RSA inattesa')
                return raw
            if len(raw)!=2*size: raise ValueError('Dimensione firma ECDSA inattesa')
            return utils.encode_dss_signature(int.from_bytes(raw[:size],'big'),int.from_bytes(raw[size:],'big'))
    result=BridgeSigner()
    result.pin_warning='ATTENZIONE: ultimo tentativo PIN segnalato dal token.' if row.get('pin_final_try') else ''
    return result
