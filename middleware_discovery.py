"""Static, bounded middleware discovery. No candidate code is executed."""
import os,stat,struct,time
from pathlib import Path
VENDORS=('opensc','bit4id','atos','cmd api','scapi','smart card','smartcard','aruba','infocert','namirial','safenet','thales','gemalto','athena','idemia','oberthur','incard','actalis','infocamere','intesi','safesign','uanataca','yubico','watchdata','feitian','giesecke','eviden','difesa','postecert','poste italiane','digital dna','gosign','firmacerta','hid global','aet europe','cardos','siemens','stmicroelectronics','cryptovision','identiv','omnikey','dike','firma digitale')
MAX_DIRS=20000
MAX_FILES=180000
MAX_ROWS=512
# Only broad automatic scans skip unrelated protected directories. Explicit user-selected roots remain eligible.
SKIP_BROAD=frozenset(('windowsapps','guardicore platform agent','windows defender advanced threat protection','windows defender','windows defender advanced threat protection classification'))
def vendor(text): return any(s in str(text).casefold() for s in VENDORS)
def possible_name(name,known):
    n=name.casefold()
    return n.endswith('.dll') and (n in known or any(s in n for s in ('pkcs11','pkcs#11','cryptoki','pkcs_11','p11','bit4','scapi','aetpkss','asepkcs')))
def local_path(value):
    p=Path(os.path.expandvars(str(value).strip().strip('"')))
    if not p.is_absolute() or p.parent==p: return None
    if os.name=='nt' and (len(p.drive)!=2 or p.drive[1]!=':'): return None
    return p
def icon_directory(value):
    value=os.path.expandvars(str(value)).strip()
    if value.startswith('"'):
        end=value.find('"',1)
        if end<0: return None
        value=value[1:end]
    else:
        pos=value.casefold().find('.exe')
        if pos<0: return None
        value=value[:pos+4]
    p=local_path(value)
    return p.parent if p and p.suffix.casefold()=='.exe' and p.parent!=p.parent.parent else None
def registry_roots():
    import winreg
    roots=[]
    for hive in (winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY,winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive,r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',0,winreg.KEY_READ|view) as key:
                    for i in range(winreg.QueryInfoKey(key)[0]):
                        try:
                            with winreg.OpenKey(key,winreg.EnumKey(key,i)) as sub:
                                def get(k):
                                    try: return str(winreg.QueryValueEx(sub,k)[0])
                                    except OSError: return ''
                                if not vendor(get('DisplayName')+' '+get('Publisher')): continue
                                p=local_path(get('InstallLocation'))
                                if p: roots.append(p)
                                p=icon_directory(get('DisplayIcon'))
                                if p: roots.append(p)
                        except OSError: continue
            except OSError: continue
    return roots
def reparse(path):
    try:
        s=path.lstat()
        return path.is_symlink() or bool(getattr(s,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400))
    except OSError: return True
def has_pkcs11_export(path):
    import pefile
    pe=None
    try:
        if path.stat().st_size>64*1024*1024: return False
        pe=pefile.PE(str(path),fast_load=True)
        if not pe.FILE_HEADER.Characteristics & 0x2000: return False
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXPORT']])
        return any(s.name==b'C_GetFunctionList' for s in getattr(getattr(pe,'DIRECTORY_ENTRY_EXPORT',None),'symbols',()))
    except (OSError,ValueError,pefile.PEFormatError,OverflowError,struct.error): return False
    finally:
        if pe is not None: pe.close()
def discover(roots,known,pe_bits):
    found={}; visited=set(); errors=[]; count=0; dirs_count=0; limited=False; skipped_dirs=0; deadline=time.monotonic()+45
    def warn(msg):
        if len(errors)<20: errors.append(msg)
    for root,deep,specific in roots:
        if limited: break
        if not root.is_dir() or reparse(root): continue
        def walk_error(exc):
            nonlocal skipped_dirs
            if specific: warn('Cartella non leggibile: '+str(getattr(exc,'filename','') or root))
            else: skipped_dirs+=1
        for folder,dirs,files in os.walk(root,followlinks=False,onerror=walk_error):
            folder=Path(folder)
            key=(str(folder).casefold(),specific,deep)
            if key in visited:
                dirs[:]=[]; continue
            visited.add(key); dirs_count+=1
            if dirs_count>MAX_DIRS or time.monotonic()>deadline:
                limited=True; break
            if not deep or len(folder.relative_to(root).parts)>=9: dirs[:]=[]
            else:
                if not specific:
                    skipped_dirs+=sum(d.casefold() in SKIP_BROAD for d in dirs)
                    dirs[:]=[d for d in dirs if d.casefold() not in SKIP_BROAD]
                dirs[:]=sorted((d for d in dirs if not reparse(folder/d)),key=lambda d:(not vendor(d),d.casefold()))
            for name in files:
                count+=1
                if count>MAX_FILES or time.monotonic()>deadline:
                    limited=True; break
                if not name.casefold().endswith('.dll') or not (specific or vendor(folder) or possible_name(name,known)): continue
                try:
                    p=folder/name
                    if reparse(p): continue
                    p=p.resolve(strict=True)
                    if str(p).casefold() in found: continue
                    bits=pe_bits(p)
                    if not has_pkcs11_export(p): continue
                    found[str(p).casefold()]={'path':str(p),'name':known.get(name.casefold(),name),'bits':bits}
                    if len(found)>=MAX_ROWS:
                        limited=True; break
                except (OSError,ValueError,OverflowError,struct.error): continue
            if limited: break
    if skipped_dirs: errors.append(f'{skipped_dirs} cartelle protette o non pertinenti ignorate durante la ricerca generale. Nessun permesso modificato.')
    if limited: errors.append('Limite di ricerca raggiunto; selezionare la cartella specifica del middleware o registrare la DLL.')
    return sorted(found.values(),key=lambda x:(x['name'].casefold(),x['path'].casefold())),errors
def windows_roots(extra=None):
    win=Path(os.environ.get('SystemRoot',r'C:\Windows'))
    roots=[(win/'System32',False,False),(win/'SysWOW64',False,False)]
    if extra:
        p=local_path(extra)
        if p is None: raise ValueError('Selezionare una cartella locale specifica')
        return [(p,True,True)]
    for p in registry_roots(): roots.append((p,True,True))
    broad=[]
    for k in ('ProgramW6432','ProgramFiles','ProgramFiles(x86)','ProgramData','LOCALAPPDATA','APPDATA'):
        value=os.environ.get(k)
        if not value: continue
        p=local_path(value)
        if not p or not p.is_dir(): continue
        if k=='LOCALAPPDATA':
            broad.append((p/'Programs',True,False))
        try:
            for child in p.iterdir():
                if child.is_dir() and vendor(child.name): roots.append((child,True,True))
        except OSError: pass
        if k in ('ProgramW6432','ProgramFiles','ProgramFiles(x86)'): broad.append((p,True,False))
    return list(dict.fromkeys(roots+broad))
