"""Authenticated EU trust lists. Never flatten qualified service metadata into roots."""
import asyncio,hashlib,os,tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from urllib.parse import urlparse
import middleware as mw
EU_TERRITORIES=frozenset('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE IS LI NO'.split())
def territory(value):
    value=str(value).strip().upper()
    if value=='ALL': return None
    if value not in EU_TERRITORIES: raise ValueError('Territorio UE/SEE non valido')
    return {value}
def require_fresh(xml):
    # This check is additional to, not a substitute for, XML signature validation.
    from defusedxml.ElementTree import fromstring
    if len(xml.encode('utf-8'))>32*1024*1024: raise ValueError('Trusted List troppo grande')
    root=fromstring(xml)
    ns={'t':'http://uri.etsi.org/02231/v2#'}
    schemes=root.findall('t:SchemeInformation',ns)
    if root.tag!='{http://uri.etsi.org/02231/v2#}TrustServiceStatusList' or len(schemes)!=1: raise ValueError('SchemeInformation non univoco')
    scheme=schemes[0]
    issued=scheme.findtext('t:ListIssueDateTime',namespaces=ns)
    expiry=scheme.findtext('t:NextUpdate/t:dateTime',namespaces=ns)
    if not issued or not expiry: raise ValueError('Date Trusted List assenti')
    i=datetime.fromisoformat(issued.replace('Z','+00:00')); e=datetime.fromisoformat(expiry.replace('Z','+00:00'))
    if i.tzinfo is None or e.tzinfo is None: raise ValueError('Date senza fuso')
    now=datetime.now(timezone.utc)
    if not i<=now+timedelta(minutes=5) or not now<e or e<=i: raise ValueError('Trusted List scaduta o non ancora valida')
    return e
class SafeCache:
    """Atomic URL-hash cache; all XML signatures are verified again on read."""
    def __init__(self,root,refresh=False): self.root=Path(root); self.refresh=refresh; self.current={}
    def path(self,key): return self.root/hashlib.sha256(key.encode()).hexdigest()
    def __getitem__(self,key):
        if key in self.current: return self.current[key]
        p=self.path(key)
        try:
            import time
            st=p.stat()
            age=(time.time_ns()-st.st_mtime_ns)/1_000_000_000
            # Windows filesystem timestamps and wall clock can differ slightly.
            # This tolerance does not alter authenticated XML expiry checks.
            if self.refresh or not -2<=age<3600 or st.st_size>32*1024*1024: raise KeyError(key)
            return p.read_text(encoding='utf-8')
        except (OSError,UnicodeError): raise KeyError(key) from None
    def invalidate(self,key):
        self.current.pop(key,None)
        self.path(key).unlink(missing_ok=True)
    def __setitem__(self,key,value):
        raw=value.encode('utf-8')
        if len(raw)>32*1024*1024: raise ValueError('Trusted List troppo grande')
        self.root.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(dir=self.root,prefix='tl-')
        try:
            with os.fdopen(fd,'wb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,self.path(key))
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        self.current[key]=value
class BoundedClient:
    """Only public HTTP(S) transport, bounded decompressed response; signature is the trust boundary."""
    def __init__(self,client): self.client=client
    async def get(self,url,**kwargs):
        from urllib.parse import urljoin
        import ipaddress
        for _ in range(5):
            u=urlparse(str(url))
            if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.fragment: raise ValueError('URL TL non valido')
            try: ip=ipaddress.ip_address(u.hostname)
            except ValueError: ip=None
            if (ip is not None and not ip.is_global) or '.' not in u.hostname or u.hostname.lower().endswith(('.local','.localhost','.internal')): raise ValueError('URL TL non pubblico')
            kwargs.pop('raise_for_status',None)
            async with self.client.get(url,allow_redirects=False,**kwargs) as response:
                if response.status in (301,302,303,307,308):
                    target=urljoin(str(url),response.headers.get('Location',''))
                    if urlparse(str(url)).scheme=='https' and urlparse(target).scheme!='https': raise ValueError('Redirect HTTPS non sicuro')
                    url=target; continue
                response.raise_for_status()
                buf=bytearray()
                async for block in response.content.iter_chunked(65536):
                    buf.extend(block)
                    if len(buf)>32*1024*1024: raise ValueError('Trusted List troppo grande')
                payload=bytes(buf).decode('utf-8-sig')
                class Result:
                    async def text(self): return payload
                return Result()
        raise ValueError('Troppi redirect TL')
def authenticated_payload(parser,xml,certs):
    # Pinned pyHanko 0.38.2 API: inspect the *signed* payload, not the enclosing XML.
    if not certs: raise ValueError('Certificati TLSO assenti')
    return parser._validate_and_extract_tl_data_multiple_certs(xml,certs,validation_time=None)
async def registry_for(client,scope='IT',refresh=False,cache_root=None):
    from pyhanko.sign.validation.qualified import eutl_fetch as f,eutl_parse as p
    from pyhanko.sign.validation.qualified.tsp import TSPRegistry
    cache=SafeCache(cache_root or mw.BASE/'eu-tl-cache',refresh)
    selected=territory(scope)
    client=BoundedClient(client)
    async def get_current(url):
        xml=await f.fetch_lotl(client,cache,url=url)
        try: require_fresh(xml)
        except ValueError:
            cache.invalidate(url)
            xml=await f.fetch_lotl(client,cache,url=url)
            require_fresh(xml)
        return xml
    xml=await get_current(f.EU_LOTL_LOCATION)
    try: signed=authenticated_payload(p,xml,p.latest_known_lotl_tlso_certs())
    except Exception:
        # Pivot locations are parsed before signature verification by the library:
        # constrain them to the official Commission HTTPS publication directory.
        pivots=p.parse_lotl_unsafe(xml).pivot_urls
        for url in pivots:
            u=urlparse(url)
            if u.scheme!='https' or u.netloc.lower()!='ec.europa.eu' or not u.path.startswith('/tools/lotl/') or u.query or u.fragment:
                raise ValueError('Pivot LOTL non ufficiale')
        signers=await f.bootstrap_lotl_signers(xml,client,cache=cache)
        signed=authenticated_payload(p,xml,signers)
    lotl_expiry=require_fresh(signed)
    # This parser is used only on the exact payload already authenticated above.
    lotl=p.parse_lotl_unsafe(signed)
    registry=TSPRegistry(); failures=len(lotl.errors); loaded=[]; expiries=[]
    for ref in lotl.references:
        code=ref.territory.upper()
        if p.LOTL_RULE in ref.scheme_rules or code not in EU_TERRITORIES or (selected is not None and code not in selected): continue
        try:
            url=urlparse(ref.location_uri)
            if url.scheme not in ('http','https') or not url.hostname or url.username or url.password: raise ValueError('URL TL')
            national=await get_current(ref.location_uri)
            signed_national=authenticated_payload(p,national,ref.tlso_certs)
            expiry=require_fresh(signed_national)
            _,errors=p.trust_list_to_registry_unsafe(signed_national,registry)
            failures+=len(errors); loaded.append(code); expiries.append(expiry.isoformat())
        except Exception: failures+=1
    expected=selected or EU_TERRITORIES
    missing=sorted(expected-set(loaded))
    if not loaded: raise ValueError('Nessuna Trusted List nazionale autenticata e corrente')
    return registry,dict(loaded=sorted(set(loaded)),missing=missing,errors=failures,expires=min([lotl_expiry.isoformat(),*expiries]),scope=scope)
async def sync(scope='IT',refresh=False):
    import aiohttp
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=35),trust_env=False) as client:
        _,info=await asyncio.wait_for(registry_for(client,scope,refresh),timeout=480)
        return info
async def verify(path,scope='IT'):
    import aiohttp
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation.ades import ades_basic_validation,ades_timestamp_validation
    from pyhanko.sign.validation.status import TimestampSignatureStatus
    from historical_validation import evaluate
    from pyhanko.sign.validation.policy_decl import SignatureValidationSpec
    from pyhanko.sign.validation.qualified.tsp import TSPTrustManager
    from pyhanko_certvalidator.context import CertValidationPolicySpec
    from pyhanko_certvalidator.policy_decl import CertRevTrustPolicy,REQUIRE_REVINFO
    from pdf_engine import verify as basic_verify,MAX_PDF
    from pathlib import Path
    from hashlib import sha256
    source=Path(path)
    if source.stat().st_size>MAX_PDF: raise ValueError('PDF troppo grande')
    digest=await asyncio.to_thread(mw.sha256,source)
    base=await asyncio.to_thread(basic_verify,path,[],False)
    if not base: return base
    if await asyncio.to_thread(mw.sha256,source)!=digest: raise ValueError('Documento modificato')
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=35),trust_env=False) as client:
        try: registry,info=await asyncio.wait_for(registry_for(client,scope),timeout=480)
        except Exception as e:
            for row in base: row['eu_result']='Liste UE non disponibili o non autenticate: '+type(e).__name__
            return base
        spec=SignatureValidationSpec(cert_validation_policy=CertValidationPolicySpec(trust_manager=TSPTrustManager(registry),revinfo_policy=CertRevTrustPolicy(REQUIRE_REVINFO)))
        with open(path,'rb') as doc:
            if os.fstat(doc.fileno()).st_size>MAX_PDF: raise ValueError('PDF troppo grande')
            import io
            payload=doc.read(MAX_PDF+1)
            if len(payload)>MAX_PDF or sha256(payload).hexdigest()!=digest: raise ValueError('Documento modificato')
            signatures=PdfFileReader(io.BytesIO(payload),strict=True).embedded_signatures
            if len(signatures)!=len(base): raise ValueError('Documento modificato')
            import time
            deadline=time.monotonic()+210
            for sig,row in zip(signatures,base):
                row['eu_scope']=info
                if time.monotonic()>=deadline:
                    row['eu_result']='Non conclusiva: budget complessivo raggiunto'; row['historical_result']='Non eseguita: limite complessivo'; continue
                if row.get('error') or not row.get('valid') or not row.get('intact') or row.get('docmdp_ok') is False:
                    row['eu_result']='Integrità o modifiche non valide: qualifica non attestata'; row['historical_result']='Non eseguita: integrità non attestata'; continue
                if sig.sig_object.get('/Type')=='/DocTimeStamp':
                    try:
                        def imprint(alg):
                            if alg.lower()!=sig.md_algorithm.lower(): raise ValueError('Algoritmo marca non coerente')
                            return sig.compute_digest()
                        result=await asyncio.wait_for(ades_timestamp_validation(sig.signed_data,spec,imprint,status_cls=TimestampSignatureStatus),timeout=max(0.1,min(45,deadline-time.monotonic())))
                        row['eu_result']='Marca documentale: '+str(result.ades_subindic)
                    except Exception as e: row['eu_result']='Marca documentale non conclusiva: '+type(e).__name__
                    row['historical_result']='Marca documentale: evidenza valutata nella catena storica delle firme precedenti; qualificazione non attestata'; continue
                try:
                    result=await asyncio.wait_for(ades_basic_validation(sig.signed_data,validation_spec=spec,raw_digest=sig.compute_digest()),timeout=max(0.1,min(65,deadline-time.monotonic())))
                    status=result.ades_subindic
                    row['eu_result']=str(status)
                    q=getattr(getattr(result,'api_status',None),'qualification_result',None)
                    qs=getattr(q,'status',None)
                    if qs is not None:
                        row['eu_certificate']='certificato qualificato secondo il motore AdES (non attesta una firma qualificata)' if qs.qualified else 'qualificazione non attestata'
                        row['eu_type']=str(getattr(qs,'qc_type',''))
                    if info['missing'] or info['errors']: row['eu_result']+=' | copertura incompleta'
                except Exception as e: row['eu_result']='Non conclusiva: '+type(e).__name__
                remaining=deadline-time.monotonic()
                if remaining>0:
                    row.update(await evaluate(sig,spec,min(55,remaining)))
                    if info['missing'] or info['errors']: row['historical_result']+=' | copertura UE incompleta'
                else: row['historical_result']='Non eseguita: limite complessivo'
        return base
