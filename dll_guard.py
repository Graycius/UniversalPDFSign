"""Lock approved Windows DLLs against writes/deletion while native code is loaded.
Loader hardening, not a sandbox for arbitrary native code.
"""
import ctypes,os
from pathlib import Path
from middleware_discovery import reparse
class LockedFiles:
    def __init__(self): self.handles=[]
    def add(self,path):
        if os.name!='nt': return
        from ctypes import wintypes as W
        p=Path(path)
        if reparse(p) or any(reparse(a) for a in p.parents if a!=a.parent): raise ValueError('Percorso DLL con collegamenti')
        k=ctypes.WinDLL('kernel32.dll',use_last_error=True)
        create=k.CreateFileW
        create.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,ctypes.c_void_p,W.DWORD,W.DWORD,W.HANDLE]; create.restype=W.HANDLE
        handle=create(str(p),0x80000000,1,None,3,0x80,None)
        if handle is None or handle==ctypes.c_void_p(-1).value: raise OSError('DLL occupata o non bloccabile')
        self.handles.append(handle)
    def close(self):
        if os.name=='nt':
            from ctypes import wintypes as W
            close=ctypes.WinDLL('kernel32.dll',use_last_error=True).CloseHandle; close.argtypes=[W.HANDLE]; close.restype=W.BOOL
            for h in reversed(self.handles): close(h)
        self.handles=[]
def lock_manifest(module,row,pe_bits,sha256):
    from dependency_paths import verified_dirs
    lock=LockedFiles()
    try:
        lock.add(module)
        for entry in row.get('dependency_dirs',[]):
            for dll in entry['dlls']: lock.add(Path(entry['path'])/dll['name'])
        if sha256(module)!=row['sha256']: raise ValueError('Modulo cambiato')
        dirs=verified_dirs(module,row.get('dependency_dirs',[]),pe_bits,sha256) if row.get('dependency_dirs') else []
        return lock,dirs
    except BaseException:
        lock.close(); raise
