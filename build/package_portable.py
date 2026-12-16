"""Package and verify portable archive from the same directory as Setup."""
import hashlib,pathlib,zipfile
root=pathlib.Path('package')
name='UniversalPDFSign-1.0.5-Portable'
out=pathlib.Path('dist')/(name+'.zip')
required=('UniversalPDFSign/UniversalPDFSign.exe','UniversalMiddleware/UniversalMiddleware.exe','UniversalMiddleware32/UniversalMiddleware32.exe','drivers/manifest.json')
for n in required:
    if not (root/n).is_file(): raise RuntimeError('Missing '+n)
with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in sorted(root.rglob('*')):
        if not p.is_file(): continue
        if p.name.lower().endswith('-setup.exe'): raise RuntimeError('Unexpected installer')
        z.write(p,name+'/'+p.relative_to(root).as_posix())
    z.writestr(name+'/Avvia.cmd','@echo off\r\nstart "" "%~dp0UniversalPDFSign\\UniversalPDFSign.exe" %*\r\n')
    z.writestr(name+'/LEGGIMI.txt','Estrarre tutto lo ZIP. Avviare Avvia.cmd. Non separare i worker. Installare i middleware ufficiali. Hardware reale non collaudato.\r\n')
with zipfile.ZipFile(out) as z:
    if z.testzip() is not None: raise RuntimeError('Corrupt ZIP')
    for n in required:
        with z.open(name+'/'+n) as f,(root/n).open('rb') as orig:
            if hashlib.file_digest(f,'sha256').digest()!=hashlib.file_digest(orig,'sha256').digest(): raise RuntimeError('Payload mismatch '+n)
with out.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
out.with_suffix('.zip.sha256').write_text(f'{digest}  {out.name}\n',encoding='ascii')
