"""Explicit per-provider dependency directories; no PATH mutation or recursive loading."""
import os,struct
from pathlib import Path
from middleware_discovery import local_path,reparse
MAX_DLLS=256
MAX_BYTES=512*1024*1024
MAX_DIRS=8
def inventory(folder,bits,pe_bits,sha256):
    p=local_path(folder)
    if p is None or not p.is_dir() or reparse(p): raise ValueError('Cartella locale non valida')
    # Reject junction/symlink anywhere in the ancestor chain.
    if any(reparse(a) for a in p.parents if a!=a.parent): raise ValueError('Percorso con collegamenti non ammesso')
    p=p.resolve(strict=True)
    rows=[]; total=0
    for f in sorted(p.iterdir()):
        if f.suffix.casefold()!='.dll': continue
        if not f.is_file() or reparse(f): raise ValueError('DLL non regolare nella cartella')
        try: arch=pe_bits(f)
        except (OSError,ValueError,struct.error): raise ValueError('DLL PE non valida') from None
        if arch!=bits: raise ValueError('DLL di architettura diversa: scegliere una cartella bin omogenea')
        total+=f.stat().st_size
        if len(rows)>=MAX_DLLS or total>MAX_BYTES: raise ValueError('Cartella troppo grande: scegliere la sottocartella bin corretta')
        rows.append(dict(name=f.name,sha256=sha256(f)))
    if not rows: raise ValueError('Nessuna DLL compatibile nella cartella')
    return dict(path=str(p),dlls=rows)
def validate_entries(entries):
    if not isinstance(entries,list) or len(entries)>MAX_DIRS: raise ValueError('Cartelle dipendenze non valide')
    seen=set()
    for entry in entries:
        if not isinstance(entry,dict) or not isinstance(entry.get('path'),str) or not isinstance(entry.get('dlls'),list) or not 0<len(entry['dlls'])<=MAX_DLLS: raise ValueError('Manifest dipendenze non valido')
        if local_path(entry['path']) is None: raise ValueError('Percorso dipendenze non locale')
        key=entry['path'].casefold()
        if key in seen: raise ValueError('Cartella dipendenze duplicata')
        seen.add(key); names=set()
        for row in entry['dlls']:
            if not isinstance(row,dict): raise ValueError('Manifest DLL non valido')
            n=row.get('name'); h=row.get('sha256')
            if not isinstance(n,str) or not n or '/' in n or '\\' in n or ':' in n or not n.lower().endswith('.dll') or n.casefold() in names or not isinstance(h,str) or len(h)!=64 or any(c not in '0123456789abcdef' for c in h): raise ValueError('Manifest DLL non valido')
            names.add(n.casefold())
def verified_dirs(module,entries,pe_bits,sha256):
    validate_entries(entries)
    names={f.name.casefold() for f in Path(module).parent.iterdir() if f.suffix.casefold()=='.dll'}
    result=[]
    for entry in entries:
        current=inventory(entry['path'],pe_bits(module),pe_bits,sha256)
        if current!=entry: raise ValueError('Dipendenze modificate: nuova autorizzazione necessaria')
        current_names={x['name'].casefold() for x in current['dlls']}
        if names & current_names: raise ValueError('DLL omonime in cartelle diverse')
        names.update(current_names); result.append(current['path'])
    return result
