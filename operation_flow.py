"""Bounded provider scan and durable signing ledger. No PIN persisted."""
import json,os,tempfile,time
from pathlib import Path
from datetime import datetime,timezone

def atomic_json(path,value):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='state-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(value,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def load_json(path,limit=2*1024*1024):
    p=Path(path)
    if not p.exists(): return None
    if p.stat().st_size>limit: raise ValueError('File di stato troppo grande')
    return json.loads(p.read_text(encoding='utf-8'))

def read_preferences(path):
    try: data=load_json(path,65536) or {}
    except (OSError,ValueError): data={}
    if not isinstance(data,dict): data={}
    from eu_trust import EU_TERRITORIES
    scope=data.get('scope','IT')
    return {'visible':data.get('visible') is not False,'scope':scope if isinstance(scope,str) and (scope=='ALL' or scope in EU_TERRITORIES) else 'IT','native':data.get('native') is True}

def scan_providers(registered,invoke,windows,progress,cancel,total_timeout=100,clock=time.monotonic):
    deadline=clock()+total_timeout
    rows=[]; notes=[]; records=[]
    tasks=([{'name':'Windows CAPI/CNG','path':None}] if windows else [])+list(registered)
    for i,p in enumerate(tasks):
        name=p['name']; path=p['path']; remaining=deadline-clock()
        if cancel.is_set() or remaining<=0:
            notes.append('Ricerca interrotta o limite raggiunto; provider ancora da controllare: '+str(len(tasks)-i))
            records.extend({'name':x['name'],'path':x['path'],'state':'not_checked','detail':'Non esaminato'} for x in tasks[i:]); break
        progress(f'Controllo {i+1}/{len(tasks)} — {name}')
        record={'name':name,'path':path,'state':'error','detail':''}
        try:
            if path is None:
                found=invoke({'command':'scan_windows'},min(18,remaining))
                rows.extend(found); record.update(state='ready' if found else 'no_certificate',detail=f'{len(found)} certificati idonei')
            else:
                tokens=invoke({'command':'scan','module':path},min(18,remaining))
                eligible=0; rejected=0; problems=[]
                record['auth_tokens']=[dict(token=t['token'],reader=t.get('reader',''),pin_locked=bool(t.get('pin_locked')),pin_final_try=bool(t.get('pin_final_try')),protected_path=bool(t.get('protected_path'))) for t in tokens if not any(c.get('eligible') for c in t['certs'])]
                for t in tokens:
                    if t.get('note'): problems.append(t['note'])
                    for c in t['certs']:
                        if c['eligible']:
                            import middleware as mw
                            rows.append({'module':path,'provider':name,'bits':mw.pe_bits(path),'reader':t.get('reader',''),'token':t['token'],'cert':c})
                            eligible+=1
                        else:
                            rejected+=1; problems.extend(c.get('reasons',[]))
                record.update(state='ready' if eligible else ('no_token' if not tokens else 'no_certificate'),detail=f'DLL caricata; token: {len(tokens)}; certificati idonei: {eligible}; esclusi: {rejected}'+(' | '+ '; '.join(dict.fromkeys(problems)) if problems else ''))
        except Exception as e: record['detail']=str(e)
        records.append(record)
        notes.append(name+' | '+(path or 'Archivio Windows')+': '+record['detail'])
    return rows,notes,records

class Ledger:
    """A pending native signing call is uncertain until the worker confirms publication."""
    def __init__(self,path): self.path=Path(path); self.data=None
    def begin(self,plan):
        prior=load_json(self.path)
        if prior is not None and (not isinstance(prior,dict) or not isinstance(prior.get('items'),list) or any(not isinstance(x,dict) or x.get('state') not in ('pending','signing','uncertain','not_signed','saved','reviewed') for x in prior['items'])): raise ValueError('Registro ultimo lotto non valido: non sovrascrivere.')
        if isinstance(prior,dict) and any(x.get('state') in ('signing','uncertain') for x in prior.get('items',[])):
            raise ValueError('Firma precedente con esito incerto: controlla Ultimo lotto prima di continuare.')
        self.data={'version':1,'created':datetime.now(timezone.utc).isoformat(),'items':[{'source':s,'dest':d,'state':'pending'} for s,d in plan]}
        try: self.save()
        except OSError:
            self.data=None
            raise
    def save(self): atomic_json(self.path,self.data)
    def mark(self,i,state,digest=None):
        row=self.data['items'][i]; old=dict(row); row['state']=state
        if digest is not None: row['sha256']=digest
        try: self.save()
        except OSError:
            row.clear(); row.update(old); raise
    def stop(self):
        if self.data is None: return
        for row in self.data['items']:
            if row['state']=='signing': row['state']='uncertain'
            elif row['state']=='pending': row['state']='not_signed'
        self.save()
    def report(self):
        d=load_json(self.path)
        if not isinstance(d,dict): return 'Nessun lotto registrato.'
        labels={'pending':'Non avviato','signing':'Esito incerto','uncertain':'Esito incerto','not_signed':'Non firmato','saved':'Salvato e verificato dal worker','reviewed':'Controllato manualmente'}
        lines=['Ultimo lotto — '+d.get('created','')]
        for r in d['items']:
            lines.append(labels.get(r['state'],'Stato sconosciuto')+' | '+r['dest']+' | file '+('presente' if Path(r['dest']).is_file() else 'assente'))
        lines.append('In caso di esito incerto, verifica il PDF eventualmente presente. Non ripetere automaticamente la firma.')
        return '\n'.join(lines)
    def acknowledge(self):
        d=load_json(self.path)
        if not isinstance(d,dict): return
        for r in d['items']:
            if r['state'] in ('signing','uncertain'): r['state']='reviewed'
        atomic_json(self.path,d)
