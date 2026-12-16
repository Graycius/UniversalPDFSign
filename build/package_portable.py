"""Lossless portable ZIP, verify every archived byte before publishing."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zipfile

REQUIRED=('UniversalPDFSign/UniversalPDFSign.exe','UniversalMiddleware/UniversalMiddleware.exe',
          'UniversalMiddleware32/UniversalMiddleware32.exe','drivers/manifest.json',
          'AUTHORS.md','README.md')
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def payload(root):
    root=Path(root)
    rows={}
    for p in sorted(root.rglob('*')):
        if p.is_symlink(): raise RuntimeError('Unexpected symlink: '+str(p))
        if not p.is_file(): continue
        name=p.relative_to(root).as_posix()
        if p.name.lower().endswith('-setup.exe'): raise RuntimeError('Unexpected nested installer')
        if name.casefold() in (k.casefold() for k in rows): raise RuntimeError('Duplicate Windows path')
        rows[name]={'sha256':digest(p),'size':p.stat().st_size}
    if not set(REQUIRED)<=rows.keys(): raise RuntimeError('Missing required package file')
    return rows
def make_zip(root,out,name):
    root=Path(root); out=Path(out)
    rows=payload(root)
    extra={'Avvia.cmd':b'@echo off\r\nstart "" "%~dp0UniversalPDFSign\\UniversalPDFSign.exe" %*\r\n',
           'LEGGIMI.txt':b'Autore: Vito Strano\r\nEstrarre tutto lo ZIP. Avviare Avvia.cmd. Non separare i worker. Hardware reale non collaudato.\r\n'}
    if set(extra)&rows.keys(): raise RuntimeError('Launcher conflict')
    out.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='portable-',suffix='.zip',dir=out.parent); os.close(fd)
    temp=Path(tmp)
    try:
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=True) as z:
            for n in rows: z.write(root/n,name+'/'+n)
            for n,content in extra.items(): z.writestr(name+'/'+n,content)
        with zipfile.ZipFile(temp) as z:
            expected={name+'/'+n for n in (*rows,*extra)}
            if len(z.namelist())!=len(expected) or set(z.namelist())!=expected or z.testzip() is not None:
                raise RuntimeError('Invalid ZIP inventory or CRC')
            for n,meta in rows.items():
                with z.open(name+'/'+n) as f:
                    if hashlib.file_digest(f,'sha256').hexdigest()!=meta['sha256']:
                        raise RuntimeError('Payload mismatch '+n)
                if z.getinfo(name+'/'+n).file_size!=meta['size']: raise RuntimeError('Size mismatch '+n)
            for n,content in extra.items():
                if z.read(name+'/'+n)!=content: raise RuntimeError('Launcher mismatch '+n)
        os.replace(temp,out)
    finally: temp.unlink(missing_ok=True)
    out.with_suffix('.zip.sha256').write_text(f'{digest(out)}  {out.name}\n',encoding='ascii')
    return rows
FULL_MSIS=frozenset(('OpenSC-0.27.1-Light_x64.msi','OpenSC-0.27.1_x64.msi',
                     'OpenSC-0.27.1_x86.msi','OpenSC-0.27.1-Light_x86.msi',
                     'yubico-piv-tool-2.7.3-win64.msi','yubico-piv-tool-2.7.3-win32.msi'))
def validate_drivers(root,require_full=False):
    drivers=Path(root)/'drivers'
    manifest=json.loads((drivers/'manifest.json').read_text(encoding='utf-8-sig'))
    if not isinstance(manifest,list): raise RuntimeError('Invalid driver manifest')
    profile=json.loads((drivers/'distribution.json').read_text(encoding='utf-8-sig'))
    names=[r['file'] for r in manifest]
    if len(set(names))!=len(names) or not set(names)<=FULL_MSIS: raise RuntimeError('Unexpected driver inventory')
    if set(names)!=set(profile['installers']): raise RuntimeError('Driver manifest and profile mismatch')
    if require_full or profile['profile']=='full':
        if profile['profile']!='full' or set(names)!=FULL_MSIS: raise RuntimeError('Full distribution missing a middleware')
        for n in ('opensc-0.27.1.tar.gz','yubico-piv-tool-2.7.3.tar.gz','DRIVER-LICENSES.txt'):
            if not (drivers/n).is_file() or not (drivers/n).stat().st_size: raise RuntimeError('Missing source or notice: '+n)
    for r in manifest:
        if not r.get('signer') or digest(drivers/r['file'])!=r['sha256']: raise RuntimeError('Driver integrity mismatch: '+r['file'])
    for row in profile['files']:
        name=row['file']
        if not isinstance(name,str) or Path(name).name!=name: raise RuntimeError('Invalid inventory path')
        p=drivers/name
        if p.stat().st_size!=row['bytes'] or digest(p)!=row['sha256']: raise RuntimeError('Inventory integrity mismatch: '+name)
    return profile['profile'],names
def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--require-full',action='store_true')
    args=parser.parse_args()
    profile,installers=validate_drivers(Path('package'),args.require_full)
    name='UniversalPDFSign-1.1.4-Portable'
    out=Path('dist')/(name+'.zip')
    rows=make_zip(Path('package'),out,name)
    setup=Path('dist/UniversalPDFSign-1.1.4-Setup.exe')
    baseline={'setup':120929724,'portable':145595251}
    current={'setup':setup.stat().st_size,'portable':out.stat().st_size}
    report={'distribution':profile,'middleware_installers':installers,'baseline_1.1.1_bytes':baseline,'compact_1.1.2_bytes':{'setup':56778838,'portable':81914464},'current_bytes':current,
            'change_percent':{k:round((current[k]/baseline[k]-1)*100,2) for k in baseline},
            'payload_bytes':sum(r['size'] for r in rows.values()),'payload_files':len(rows),
            'files':rows}
    Path('dist/package-size-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2))
if __name__=='__main__': main()
