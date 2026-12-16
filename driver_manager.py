"""Discover installed PKCS#11 modules without executing their code."""
import os, json, struct, subprocess, hashlib, tempfile, urllib.request, time
from pathlib import Path
import middleware as mw
from middleware_discovery import has_pkcs11_export
OPENSC_URL='https://github.com/OpenSC/OpenSC/releases/download/0.27.1/OpenSC-0.27.1-Light_x64.msi'
OPENSC_SHA='2df6fb9078c5a6fc97d221f111158cb3f887e1e3c2dbb6892f58455a7015b5b8'
PORTALS={
'Difesa ATe / CMD':'https://pki.difesa.it/IT/default.aspx',
'Bit4id / Uanataca':'https://servicedesk.bit4id.com/hc/it/articles/44670854201873-Driver-software',
'InfoCert':'https://www.infocert.it/firma-digitale/driver-installazione',
'Aruba':'https://guide.aruba.it/trust-services/firma/firma-digitale/as-windows-mac/installazione-certificati-windows/installare-driver-smart-card',
'Namirial':'https://www.firmacerta.it/download.php',
'OpenSC':'https://github.com/OpenSC/OpenSC/releases',
'PosteCert':'https://postecert.poste.it/firma/cosa_installalibrerie.shtml',
'Yubico PIV':'https://developers.yubico.com/yubico-piv-tool/Releases/',
'InfoCamere / Digital DNA':'https://id.infocamere.it/',
'Actalis':'https://www.actalis.it/',
'Intesi Group':'https://www.intesigroup.com/',
'Altri gestori - elenco ufficiale AgID':'https://www.agid.gov.it/it/piattaforme/firma-elettronica-qualificata/prestatori-di-servizi-fiduciari-attivi-in-italia'
}
def signature_inventory(paths,deadline=None):
    if not paths or os.name!='nt': return {}
    if deadline is None: deadline=time.monotonic()+90
    if deadline<=time.monotonic(): return {}
    if len(paths)>32:
        result={}
        for start in range(0,len(paths),32):
            if deadline<=time.monotonic(): break
            result.update(signature_inventory(paths[start:start+32],deadline))
        return result
    # Absolute native Windows PowerShell, literal paths passed via JSON stdin.
    exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    script=r"""$ErrorActionPreference='Stop'
[Console]::InputEncoding=[System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$paths=ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd())
$rows=@(foreach($p in $paths) {
  try {
    $s=Get-AuthenticodeSignature -LiteralPath $p
    [pscustomobject]@{path=$p; status=[string]$s.Status; signer=[string]$s.SignerCertificate.Subject; detail=[string]$s.StatusMessage}
  } catch {
    [pscustomobject]@{path=$p;status='Unknown';signer=''}
  }
})
ConvertTo-Json -InputObject $rows -Compress -Depth 3
"""
    try:
        p=subprocess.run([str(exe),'-NoLogo','-NoProfile','-NonInteractive','-Command',script],input=json.dumps(paths).encode('utf-8'),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=max(0.1,deadline-time.monotonic()),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if p.returncode!=0: return {}
        rows=json.loads(p.stdout.decode('utf-8-sig'))
        if isinstance(rows,dict): rows=[rows]
        if not isinstance(rows,list): return {}
        return {r['path']:r for r in rows if isinstance(r,dict) and isinstance(r.get('path'),str)}
    except (OSError,ValueError,TypeError,KeyError,subprocess.TimeoutExpired): return {}
def signature_kind(status,signer=''):
    """Compatibility is independent from Authenticode. Explicit distrust is not an exception."""
    if status=='Valid' and signer: return 'verified'
    if status=='NotSigned': return 'unsigned'
    if status in ('Unknown','UnknownError') or (status=='Valid' and not signer): return 'unverified'
    return 'blocked'
def signature_label(status,signer=''):
    kind=signature_kind(status,signer)
    return {'verified':'Firma verificata','unsigned':'Senza firma digitale','unverified':'Firma non verificabile','blocked':'Firma non valida o non attendibile — bloccata'}[kind]
def classify_candidate(row):
    row['signature_kind']=signature_kind(row.get('status','Unknown'),row.get('signer',''))
    row['signature_label']=signature_label(row.get('status','Unknown'),row.get('signer',''))
    technical=bool(row.get('bits') in (32,64) and row.get('sha256') and row.get('pkcs11_export'))
    row['eligible']=technical and row['signature_kind']=='verified'
    row['manual_eligible']=technical and row['signature_kind'] in ('unsigned','unverified')
    return row
def inspect_candidates(extra=None):
    rows,notes=mw.candidates(extra,with_notes=True)
    for r in rows:
        try: r['sha256']=mw.sha256(r['path'])
        except OSError: r['sha256']=''
    signatures=signature_inventory([r['path'] for r in rows if r['bits'] in (32,64)])
    try: old={x['path'].casefold():x for x in mw.approved()}
    except (OSError,ValueError):
        old={}; notes.append('Registro non valido: usare Ripristina registro prima di importare.')
    if any(r['path'] not in signatures for r in rows): notes.append('Alcune verifiche Authenticode non sono concluse. Riprovare sulla singola cartella.')
    for r in rows:
        r.update({k:v for k,v in signatures.get(r['path'],{}).items() if k in ('status','signer')})
        r.setdefault('status','Unknown'); r.setdefault('signer','')
        r['registered']=bool(r['sha256'] and old.get(r['path'].casefold(),{}).get('sha256')==r['sha256'])
        r['pkcs11_export']=True # candidates() already statically checks the export
        classify_candidate(r)
    return rows,notes
def inspect_dependency(module,folder):
    from dependency_paths import inventory
    row=inventory(folder,mw.pe_bits(module),mw.pe_bits,mw.sha256)
    paths=[str(Path(row['path'])/x['name']) for x in row['dlls']]
    signatures=signature_inventory(paths)
    return row,[dict(name=x['name'],status=signatures.get(p,{}).get('status','Unknown'),signer=signatures.get(p,{}).get('signer','')) for x,p in zip(row['dlls'],paths)]
def inspect_manual(path):
    p=Path(path).resolve(strict=True)
    if p.suffix.lower()!='.dll' or not has_pkcs11_export(p): raise ValueError('La DLL non espone C_GetFunctionList (PKCS#11)')
    digest=mw.sha256(p); bits=mw.pe_bits(p)
    sig=signature_inventory([str(p)]).get(str(p),{})
    if mw.sha256(p)!=digest: raise ValueError('DLL modificata durante la verifica')
    return classify_candidate(dict(path=str(p),name=mw.KNOWN.get(p.name.lower(),p.name),bits=bits,sha256=digest,status=sig.get('status','Unknown'),signer=sig.get('signer',''),pkcs11_export=True,registered=False))
def import_batch(rows,allow_unverified=False):
    """Pin exact bytes and recheck export, architecture and signature status.
    allow_unverified is only supplied after separate per-file user consent.
    A known DLL filename never waives the export check.
    """
    selected=[r for r in rows if not r.get('registered') and (r.get('eligible') or (allow_unverified and r.get('manual_eligible')))]
    current=signature_inventory([r['path'] for r in selected])
    approved={r['path'].casefold():r for r in mw.approved()}
    added=[]; skipped=[]
    for r in selected:
        try:
            p=Path(r['path']).resolve(strict=True)
            s=current.get(r['path'],{})
            status=s.get('status','Unknown'); signer=s.get('signer','')
            kind=signature_kind(status,signer)
            expected=signature_kind(r.get('status','Unknown'),r.get('signer',''))
            if (str(p).casefold()!=r['path'].casefold() or not has_pkcs11_export(p) or
                mw.pe_bits(p)!=r.get('bits') or r.get('bits') not in (32,64) or
                mw.sha256(p)!=r['sha256']):
                raise ValueError('File, architettura o interfaccia PKCS#11 modificati')
            if kind!=expected or status!=r.get('status','Unknown') or signer!=r.get('signer',''):
                raise ValueError('Stato firma modificato: eseguire una nuova ricerca')
            if kind!='verified' and not (allow_unverified and kind in ('unsigned','unverified') and r.get('manual_eligible')):
                raise ValueError('Firma non valida o autorizzazione esplicita assente')
            key=str(p).casefold()
            prior=approved.get(key)
            if prior and prior['sha256']==r['sha256']: continue
            row={'path':str(p),'sha256':r['sha256'],'name':mw.KNOWN.get(p.name.lower(),p.name),'signer':signer,'authenticode':status,'authorization':'verified' if kind=='verified' else 'explicit-unverified'}
            if key not in approved and len(approved)>=256: raise ValueError('Registro pieno: rimuovere i driver non utilizzati')
            approved[key]=row; added.append(row)
        except (OSError,ValueError,KeyError,struct.error) as e:
            skipped.append(r['path']+': '+str(e))
    if added: mw.save(list(approved.values()))
    return added,skipped
def download_opensc():
    """Download only pinned official release, never execute a mismatched file."""
    root=mw.BASE/'downloads'; root.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(suffix='.msi',prefix='opensc-',dir=root)
    path=Path(tmp)
    try:
        with os.fdopen(fd,'wb') as out, urllib.request.urlopen(OPENSC_URL,timeout=30) as src:
            total=0; h=hashlib.sha256()
            while True:
                block=src.read(128*1024)
                if not block: break
                total+=len(block)
                if total>16*1024*1024: raise ValueError('Pacchetto OpenSC troppo grande')
                h.update(block); out.write(block)
            if h.hexdigest()!=OPENSC_SHA: raise ValueError('Checksum OpenSC non corrispondente')
        sig=signature_inventory([str(path)]).get(str(path),{})
        if sig.get('status')!='Valid': raise ValueError('Firma Authenticode OpenSC non verificabile: usare il sito ufficiale')
        return str(path),sig.get('signer','')
    except BaseException:
        path.unlink(missing_ok=True); raise
def launch_msi(path):
    if mw.sha256(path)!=OPENSC_SHA or signature_inventory([path]).get(path,{}).get('status')!='Valid':
        raise ValueError('Pacchetto modificato o non verificabile')
    exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'msiexec.exe'
    # Native MSI UI handles consent/UAC; never force silent installation.
    p=subprocess.run([str(exe),'/i',path],timeout=1800)
    if p.returncode not in (0,1641,3010): raise RuntimeError('Installazione OpenSC: codice '+str(p.returncode))
    return p.returncode

def bundled_dir():
    import sys
    return (Path(sys.executable).parent.parent if getattr(sys,'frozen',False) else Path(__file__).parent/'package')/'drivers'
def bundled_packages():
    root=bundled_dir()
    manifest=root/'manifest.json'
    if not manifest.is_file(): return []
    entries=json.loads(manifest.read_text(encoding='utf-8-sig'))
    if not isinstance(entries,list): entries=[entries]
    return [dict(e,path=str(root/e['file'])) for e in entries if e.get('file') in ('OpenSC-0.27.1-Light_x64.msi','OpenSC-0.27.1_x64.msi','OpenSC-0.27.1_x86.msi','OpenSC-0.27.1-Light_x86.msi','yubico-piv-tool-2.7.3-win64.msi','yubico-piv-tool-2.7.3-win32.msi')]
def verify_installer(path,expected=None):
    p=Path(path).resolve(strict=True)
    if p.suffix.lower() not in ('.msi','.exe'): raise ValueError('Selezionare un installer ufficiale MSI o EXE')
    digest=mw.sha256(p)
    if expected and expected.lower()!=digest: raise ValueError('Checksum installer non corrispondente')
    sig=signature_inventory([str(p)]).get(str(p),{})
    if sig.get('status')!='Valid' or not sig.get('signer'): raise ValueError('Firma Authenticode non verificabile')
    if mw.sha256(p)!=digest: raise ValueError('Installer modificato')
    return {'path':str(p),'sha256':digest,'signer':sig['signer']}
def install_verified(row):
    check=verify_installer(row['path'],row['sha256'])
    if check!=row: raise ValueError('Installer modificato')
    p=Path(row['path'])
    # Execute only explicitly approved signed package; official UI and UAC remain active.
    if p.suffix.lower()=='.msi':
        cmd=[str(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'msiexec.exe'),'/i',str(p)]
        result=subprocess.run(cmd,timeout=1800).returncode
        if result not in (0,1641,3010): raise RuntimeError('Installer: '+str(result))
        return result
    os.startfile(str(p))
    return None
