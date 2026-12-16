"""Local process coordination and bounded, non-secret IPC errors."""
import contextlib, json, os, signal, subprocess, sys, threading, queue, time
from pathlib import Path
MAX_REQUEST=1024*1024
MAX_REPLY=16*1024*1024

@contextlib.contextmanager
def instance_lock(base):
    """Hold an OS-owned lock for the lifetime of the GUI; no stale PID lock."""
    base=Path(base); base.mkdir(parents=True,exist_ok=True)
    with (base/'app.lock').open('a+b') as handle:
        handle.seek(0,os.SEEK_END)
        if handle.tell()==0: handle.write(b'\0'); handle.flush()
        handle.seek(0)
        if os.name=='nt':
            import msvcrt
            try: msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            except OSError as exc: raise RuntimeError('Universal PDF Sign è già in esecuzione.') from exc
        else:
            import fcntl
            try: fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError as exc: raise RuntimeError('Universal PDF Sign è già in esecuzione.') from exc
        try: yield
        finally:
            handle.seek(0)
            if os.name=='nt': msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(handle.fileno(),fcntl.LOCK_UN)

def read_request(stream):
    data=stream.readline(MAX_REQUEST+1)
    if len(data)>MAX_REQUEST or not data.endswith(b'\n'):
        raise ValueError('Richiesta IPC incompleta o troppo grande')
    req=json.loads(data)
    if not isinstance(req,dict) or not isinstance(req.get('command'),str):
        raise ValueError('Richiesta IPC non valida')
    return req

class TimestampTrustRequired(ValueError): pass
class TimestampUntrusted(ValueError): pass
class PinLocked(ValueError): pass
class ProtectedPathUnsupported(ValueError): pass
class NativeCertificateMissing(ValueError): pass
class NativeProviderError(RuntimeError): pass
class MiddlewareChanged(ValueError): pass
class MiddlewareArchitecture(ValueError): pass
class MiddlewareDependencyChanged(OSError): pass
class MiddlewareDependency(OSError): pass
class MiddlewareInitialization(OSError): pass
class MiddlewareEntryPoint(OSError): pass
class MiddlewareWorkerMissing(RuntimeError): pass
class RemoteMiddlewareError(RuntimeError):
    def __init__(self,code):
        self.code=code if isinstance(code,str) and code.isidentifier() and len(code)<=80 else 'Unknown'
        super().__init__(friendly_error(self.code))

def error_code(exc):
    # Never serialize arbitrary exception text, paths, PINs, requests or driver output.
    return exc.code if isinstance(exc,RemoteMiddlewareError) else type(exc).__name__

def friendly_error(code):
    return {
        'TimestampTrustRequired':'Configurare ancore di fiducia TSA e autorizzare la rete prima di firmare con marca temporale.',
        'TimestampUntrusted':'Marca temporale non attendibile o revoca non verificabile. Nessun PDF pubblicato. Controllare le ancore TSA e la rete.',
        'NativeCertificateMissing':'Certificato Windows non più disponibile. Rilevare nuovamente i certificati.',
        'NativeProviderError':'Windows o il provider ha rifiutato la firma. Controllare il dispositivo. Nessun tentativo automatico.',
        'InvalidSignature':'La firma prodotta non corrisponde al certificato selezionato. Nessun PDF salvato.',
        'MiddlewareChanged':'DLL modificata o non autorizzata. Registrarla nuovamente dopo verifica della provenienza.',
        'MiddlewareArchitecture':'Architettura DLL incompatibile (32/64 bit) o dipendenza con architettura errata.',
        'MiddlewareDependencyChanged':'Dipendenze autorizzate modificate o in conflitto. Rivedere le cartelle del middleware.',
        'MiddlewareDependency':'DLL presente ma dipendenza non trovata (Windows 126). Riparare il middleware ufficiale; non copiare DLL casuali.',
        'MiddlewareInitialization':'Inizializzazione DLL non riuscita (Windows 1114 o ricerca sicura indisponibile). Verificare installazione e servizi del produttore.',
        'MiddlewareEntryPoint':'Funzione PKCS#11 o dipendenza incompatibile (Windows 127). Selezionare il modulo PKCS#11 ufficiale.',
        'MiddlewareWorkerMissing':'Worker x86 assente. Estrarre tutto lo ZIP o reinstallare il programma completo.',
        'OSError':'Errore di caricamento DLL o accesso al dispositivo. Verificare installazione e dipendenze del produttore.',
        'ProtectedPathUnsupported':'Il dispositivo non supporta il PIN su lettore. Cambiare impostazione prima di firmare.',
        'PinIncorrect':'PIN non corretto. Nessun nuovo tentativo automatico.',
        'PinLocked':'PIN bloccato. Utilizzare la procedura ufficiale del gestore.',
        'PinExpired':'PIN scaduto. Utilizzare la procedura ufficiale del gestore.',
        'TokenNotPresent':'Token assente o rimosso.',
        'DeviceRemoved':'Dispositivo rimosso durante l’operazione.',
        'PKCS11Error':'Il middleware ha rifiutato l’operazione. Nessun nuovo tentativo automatico.',
        'PyKCS11Error':'Il middleware a 32 bit ha rifiutato l’operazione. Nessun nuovo tentativo automatico.',
        'FileExistsError':'Il file di destinazione esiste già. Nessuna sovrascrittura.',
        'PermissionError':'Accesso al file o alla cartella negato.',
        'FileNotFoundError':'File, driver o dispositivo non disponibile.',
        'PdfReadError':'PDF non leggibile o non conforme.',
        'ValueError':'Dati, documento, posizione, certificato o policy non validi.',
        'SigningError':'Firma non completata: vincoli del PDF o del dispositivo non soddisfatti.',
        'RuntimeError':'Operazione non completata dal middleware. Nessun nuovo tentativo automatico.',
        'TimeoutExpired':'Tempo scaduto. Nessun nuovo tentativo automatico.'
    }.get(code,'Operazione non completata ('+str(code)[:80]+'). Nessun nuovo tentativo automatico.')

def request(command,req,timeout=240,nested=False):
    data=json.dumps(req,ensure_ascii=True).encode()+b'\n'
    if len(data)>MAX_REQUEST: raise ValueError('Richiesta troppo grande')
    kwargs={}
    if os.name=='nt': kwargs['creationflags']=getattr(subprocess,'CREATE_NO_WINDOW',0)
    elif not nested: kwargs['start_new_session']=True
    p=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0,**kwargs)
    deadline=time.monotonic()+timeout
    replies=queue.Queue(maxsize=1)
    def write():
        try:
            view=memoryview(data)
            while view:
                n=p.stdin.write(view)
                if not n: break
                view=view[n:]
        except (OSError,ValueError): pass
        finally:
            try: p.stdin.close()
            except OSError: pass
    def read():
        body=bytearray()
        try:
            while True:
                block=p.stdout.read(min(65536,MAX_REPLY+1-len(body)))
                if not block: break
                body.extend(block)
                if len(body)>MAX_REPLY:
                    replies.put(('limit',None)); return
            replies.put(('ok',body))
        except (OSError,ValueError): replies.put(('error',None))
        finally:
            try: p.stdout.close()
            except OSError: pass
    def terminate():
        if p.poll() is not None: return
        if os.name=='nt':
            try:
                exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'taskkill.exe'
                subprocess.run([str(exe),'/PID',str(p.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            except (OSError,subprocess.TimeoutExpired): pass
        elif not nested:
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
        if p.poll() is None: p.kill()
        try: p.wait(timeout=5)
        except subprocess.TimeoutExpired: pass
    threading.Thread(target=write,daemon=True).start()
    threading.Thread(target=read,daemon=True).start()
    try:
        kind,stdout=replies.get(timeout=max(0,deadline-time.monotonic()))
        if kind!='ok':
            terminate()
            raise RuntimeError('Risposta middleware troppo grande' if kind=='limit' else 'Risposta middleware non leggibile')
        if p.wait(timeout=max(0,deadline-time.monotonic())): raise RuntimeError('Processo middleware arrestato. Nessun nuovo tentativo automatico.')
    except (queue.Empty,subprocess.TimeoutExpired):
        terminate()
        raise RuntimeError('Tempo scaduto. Controllare il dispositivo prima di riprovare.') from None
    finally:
        if p.poll() is None: terminate()
    try: result=json.loads(stdout)
    except (ValueError,UnicodeError): raise RuntimeError('Risposta middleware non valida') from None
    if not isinstance(result,dict) or type(result.get('ok')) is not bool: raise RuntimeError('Risposta middleware non valida')
    if not result['ok']: raise RemoteMiddlewareError(result.get('error','Unknown'))
    if 'result' not in result: raise RuntimeError('Risposta middleware incompleta')
    return result['result']

def output_plan(files,folder,rename_collisions=False):
    """Reject duplicate source/output names and pre-existing destinations up front."""
    root=Path(folder).resolve(strict=True)
    if not root.is_dir(): raise ValueError('Cartella destinazione non valida')
    if not files: raise ValueError('Nessun PDF selezionato')
    seen=set(); sources=set(); plan=[]
    reserved={str(Path(x).resolve(strict=True)).casefold() for x in files}
    for source in files:
        p=Path(source).resolve(strict=True)
        if not p.is_file() or p.suffix.lower()!='.pdf': raise ValueError('Selezionare solo file PDF')
        key=str(p).casefold()
        if key in sources: raise ValueError('Documento selezionato più volte')
        sources.add(key)
        dest=root/(p.stem+'_firmato.pdf')
        key=str(dest).casefold()
        if rename_collisions:
            for n in range(2,10002):
                if key not in seen and key not in reserved and not dest.exists() and not dest.is_symlink(): break
                dest=root/(p.stem+'_firmato_'+str(n)+'.pdf'); key=str(dest).casefold()
            else: raise ValueError('Troppe collisioni nei nomi di destinazione')
        if key in seen: raise ValueError('Due documenti generano lo stesso nome di destinazione')
        seen.add(key)
        if dest.exists() or dest.is_symlink(): raise FileExistsError('Destinazione già esistente: '+str(dest))
        plan.append((str(p),str(dest)))
    if seen & sources: raise ValueError('Una destinazione coincide con un documento sorgente')
    return plan
