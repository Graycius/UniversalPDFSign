"""Read-only Windows PC/SC inventory; no APDU, PIN, or card reset."""
import os, ctypes, time
from ctypes import wintypes as W
from pathlib import Path
class ReaderState(ctypes.Structure):
    _fields_=[('szReader',W.LPCWSTR),('pvUserData',ctypes.c_void_p),('dwCurrentState',W.DWORD),('dwEventState',W.DWORD),('cbAtr',W.DWORD),('rgbAtr',ctypes.c_ubyte*36)]
PCSC_ERRORS={
    0x8010001D:('service','Servizio Smart Card di Windows non disponibile. Usa Ripristina servizio Smart Card.'),
    0x8010001E:('service','Servizio Smart Card arrestato. Usa Ripristina servizio Smart Card.'),
    0x8010002E:('no_reader','Nessun lettore smart card rilevato. Collega il lettore o il token USB.'),
    0x8010000C:('no_card','Inserisci la smart card nel lettore.'),
    0x8010000B:('busy','Lettore occupato da un altro programma. Chiudilo e riprova.'),
    0x80100010:('not_ready','Lettore non pronto. Controlla il collegamento e riprova.'),
    0x80100017:('no_reader','Lettore non disponibile. Controlla il collegamento USB.'),
}
def pcsc_error(rc):
    code=rc&0xffffffff
    state,note=PCSC_ERRORS.get(code,('error','Impossibile interrogare il lettore. Apri Dispositivi per la diagnostica.'))
    return {'readers':[],'note':note,'state':state,'code':f'0x{code:08X}'}
def service_status():
    """Read the fixed local Windows service without changing its configuration."""
    if os.name!='nt': return {'state':'unsupported','disabled':False}
    import winreg
    a=ctypes.WinDLL(str(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'advapi32.dll'),use_last_error=True)
    H=ctypes.c_void_p
    class Status(ctypes.Structure):
        _fields_=[(n,W.DWORD) for n in ('type','state','accepted','exit','specific','checkpoint','wait')]
    manager=a.OpenSCManagerW; manager.argtypes=[W.LPCWSTR,W.LPCWSTR,W.DWORD]; manager.restype=H
    service=a.OpenServiceW; service.argtypes=[H,W.LPCWSTR,W.DWORD]; service.restype=H
    query=a.QueryServiceStatus; query.argtypes=[H,ctypes.POINTER(Status)]; query.restype=W.BOOL
    close=a.CloseServiceHandle; close.argtypes=[H]; close.restype=W.BOOL
    disabled=False
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SYSTEM\CurrentControlSet\Services\SCardSvr',0,winreg.KEY_READ) as k:
            disabled=winreg.QueryValueEx(k,'Start')[0]==4
    except OSError: pass
    scm=manager(None,None,1)
    if not scm: return {'state':'unknown','disabled':disabled,'error':ctypes.get_last_error()}
    try:
        svc=service(scm,'SCardSvr',4)
        if not svc:
            error=ctypes.get_last_error()
            return {'state':'missing' if error==1060 else 'unknown','disabled':disabled,'error':error}
        try:
            status=Status()
            if not query(svc,ctypes.byref(status)): return {'state':'unknown','disabled':disabled,'error':ctypes.get_last_error()}
            return {'state':{1:'stopped',2:'starting',3:'stopping',4:'running',7:'paused'}.get(status.state,'unknown'),'disabled':disabled,'error':int(status.exit)}
        finally: close(svc)
    finally: close(scm)
def repair_service(allow_enable=False):
    """Explicit user action only; fixed OS commands, no shell interpolation or arbitrary input."""
    if os.name!='nt': raise ValueError('Ripristino disponibile solo su Windows')
    info=service_status()
    if info['state']=='missing': raise RuntimeError('Servizio Smart Card assente. Contatta l’amministratore Windows.')
    if info['disabled'] and not allow_enable: raise RuntimeError('Il servizio è disabilitato. È necessario autorizzarne il ripristino.')
    if info['state']=='running' and not info['disabled']:
        inv=readers()
        if inv.get('state')=='service': raise RuntimeError('Il servizio risulta avviato ma PC/SC non risponde. Ricollega il lettore o contatta l’amministratore.')
        return inv
    root=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'
    shell=ctypes.WinDLL(str(root/'shell32.dll'),use_last_error=True)
    run=shell.ShellExecuteW; run.argtypes=[W.HWND,W.LPCWSTR,W.LPCWSTR,W.LPCWSTR,W.LPCWSTR,ctypes.c_int]; run.restype=ctypes.c_void_p
    if info['disabled']:
        # Only after separate confirmation, restore demand start, not automatic startup.
        command='-NoLogo -NoProfile -NonInteractive -Command "Set-Service -Name SCardSvr -StartupType Manual -ErrorAction Stop; Start-Service -Name SCardSvr -ErrorAction Stop"'
        exe=root/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    else:
        exe=root/'sc.exe'; command='start SCardSvr'
    result=run(None,'runas',str(exe),command,str(root),0)
    if not result or result<=32: raise RuntimeError('Avvio non autorizzato o non riuscito. Contatta l’amministratore se il PC è gestito.')
    for _ in range(30):
        time.sleep(0.5)
        if service_status()['state']=='running':
            inv=readers()
            if inv.get('state')!='service': return inv
    raise RuntimeError('Il servizio non risponde ancora. Verifica i criteri Windows o contatta l’amministratore.')
def readers():
    if os.name!='nt': return {'readers':[],'note':'Rilevamento smart card disponibile su Windows.','state':'unsupported'}
    dll=ctypes.WinDLL(str(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'winscard.dll'))
    ctx=ctypes.c_size_t()
    establish=dll.SCardEstablishContext; establish.argtypes=[W.DWORD,ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t)]; establish.restype=W.LONG
    release=dll.SCardReleaseContext; release.argtypes=[ctypes.c_size_t]; release.restype=W.LONG
    listing=dll.SCardListReadersW; listing.argtypes=[ctypes.c_size_t,W.LPCWSTR,W.LPWSTR,ctypes.POINTER(W.DWORD)]; listing.restype=W.LONG
    state=dll.SCardGetStatusChangeW; state.argtypes=[ctypes.c_size_t,W.DWORD,ctypes.POINTER(ReaderState),W.DWORD]; state.restype=W.LONG
    rc=establish(0,None,None,ctypes.byref(ctx))
    if rc: return pcsc_error(rc)
    try:
        n=W.DWORD()
        rc=listing(ctx,None,None,ctypes.byref(n))
        if rc: return pcsc_error(rc)
        if n.value<2: return pcsc_error(0x8010002E)
        if n.value>65536: return {'readers':[],'note':'Elenco lettori troppo grande.','state':'error'}
        buf=ctypes.create_unicode_buffer(n.value)
        rc=listing(ctx,None,buf,ctypes.byref(n))
        if rc: return pcsc_error(rc)
        names=[x for x in buf[:n.value].split('\0') if x]
        if not names: return pcsc_error(0x8010002E)
        states=(ReaderState*len(names))()
        for i,name in enumerate(names): states[i].szReader=name; states[i].dwCurrentState=0
        rc=state(ctx,0,states,len(names))
        if rc: return pcsc_error(rc)
        return {'readers':[{'reader':name,'present':bool(s.dwEventState&0x20),'atr':bytes(s.rgbAtr[:min(s.cbAtr,36)]).hex().upper(),'flags':int(s.dwEventState)} for name,s in zip(names,states)],'note':'','state':'ready'}
    finally: release(ctx)
def recommend(rows,inventory):
    """Select only from actual enumerated eligible certificates, not guessed ATR names."""
    groups={}
    for row in rows:
        key=row['cert']['fingerprint']
        groups.setdefault(key,[]).append(row)
    result=[]
    present=[r for r in inventory.get('readers',[]) if r.get('present')]
    for group in groups.values():
        for row in group:
            slot=str(row.get('reader','')).strip().casefold()
            matches=[r for r in present if slot and r['reader'].strip().casefold()==slot]
            row['matched_reader']=matches[0]['reader'] if len(matches)==1 else ''
            row['atr']=matches[0]['atr'] if len(matches)==1 else ''
            row['alternatives']=len(group)
        group.sort(key=lambda r:(not bool(r['matched_reader']),Path(r['module']).name.lower()=='opensc-pkcs11.dll',r['module'].casefold()))
        result.extend(group)
    # Multiple drivers for the same certificate remain visible; no silent choice.
    return result
