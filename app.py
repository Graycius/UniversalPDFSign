import json,os,queue,subprocess,sys,threading,tkinter as tk
from pathlib import Path
from tkinter import ttk,filedialog,messagebox,simpledialog
import middleware as mw
import driver_manager as dm
import card_detection as cd
import preview as pv
from scroll_ui import ScrollArea,fit_window,with_scroll
import webbrowser
import runtime_guard as rg
import operation_flow as flow
def worker(req,timeout=None):
    cmd=[str(Path(sys.executable).parent.parent/'UniversalMiddleware'/'UniversalMiddleware.exe')] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).with_name('worker.py'))]
    return rg.request(cmd,req,timeout=timeout if timeout is not None else (720 if req.get('command') in ('eu_sync','eu_verify') else 240))
class App:
    def __init__(self,root):
        self.root=root; root.title('Universal PDF Sign '+mw.VERSION); fit_window(root,1100,800)
        self.files=[]; self.rows=[]; self.roots=[]; self.buttons=[]; self.busy=False; self.batch_active=False; self.q=queue.Queue(); self.card_state=None; self.card_inventory={'readers':[]}; self.card_status=tk.StringVar(value='Ricerca lettori smart card…'); self.card_detail=tk.StringVar(value=''); self.service_action=False; self.card_job=False; self.card_q=queue.Queue()
        self.status=tk.StringVar(value='Ricerca dei certificati disponibili…')
        self.last_report=''; self.last_inventory=''; self.scan_notes=''
        self.eu_mode=tk.BooleanVar(value=True); self.eu_scope=tk.StringVar(value='IT'); self.eu_status=tk.StringVar(value='Liste UE non ancora sincronizzate')
        self.version=mw.VERSION
        self.profile=tk.StringVar(value='B-B'); self.tsa=tk.StringVar(); self.online=tk.BooleanVar(); self.protected=tk.BooleanVar(); self.visible=tk.BooleanVar(value=True)
        self.step=0
        self.closing=False; self.scan_active=False; self.scan_cancel=threading.Event(); self.scan_progress=queue.Queue(); self.scan_records=[]
        self.ledger=flow.Ledger(mw.BASE/'last-batch.json'); self.pref_path=mw.BASE/'preferences.json'
        pref=flow.read_preferences(self.pref_path); self.visible.set(pref['visible']); self.eu_scope.set(pref['scope'])
        self.recommendation=tk.StringVar(value='Collega il dispositivo e rileva i certificati.')
        self.sign_trust_summary=tk.StringVar(value='Nessuna ancora manuale; rete non autorizzata.')
        self.driver_summary=tk.StringVar(value='Registro middleware non ancora letto.')
        self.online.trace_add('write',lambda *_:self.update_trust_summary())
        import ui_shell
        ui_shell.build(self,root)
        if pref['native']: self.native_theme.set(True); self.switch_theme()
        for var in (self.visible,self.eu_scope,self.native_theme): var.trace_add('write',lambda *_:self.save_preferences())
        self.poll_timer=root.after(100,self.poll); root.protocol('WM_DELETE_WINDOW',self.close); self.refresh()
        if len(sys.argv)>1 and Path(sys.argv[1]).is_file() and Path(sys.argv[1]).suffix.lower()=='.pdf':
            self.set_files([sys.argv[1]]); self.navigate('sign')
        self.scan_timer=root.after(350,self.scan)
        self.card_timer=root.after(1000,self.watch_cards)
    def save_preferences(self):
        try: flow.atomic_json(self.pref_path,{'visible':self.visible.get(),'scope':self.eu_scope.get(),'native':self.native_theme.get()})
        except OSError: self.status.set('Preferenze non salvate.')
    def show_last_batch(self):
        try: report=self.ledger.report()
        except (OSError,ValueError,KeyError,TypeError) as e:
            messagebox.showerror('Ultimo lotto','Registro non leggibile: '+str(e),parent=self.root); return
        d=tk.Toplevel(self.root); d.title('Risultato ultimo lotto'); fit_window(d,820,490); d.transient(self.root); d.grab_set()
        area=ScrollArea(d,padding=12); area.pack(fill='both',expand=True)
        frame,log=with_scroll(area.content,tk.Text,wrap='word',height=14,width=60); frame.pack(fill='both',expand=True); self.write(log,report)
        ttk.Button(area.content,text='Esporta riepilogo',command=lambda:self.export_text(report,'Esporta lotto')).pack(anchor='w',pady=4)
        def acknowledge():
            if messagebox.askyesno('Esito incerto','Confermi di aver controllato manualmente i file e di non ripetere automaticamente le firme?',parent=d,default='no'):
                try: self.ledger.acknowledge()
                except OSError as e: messagebox.showerror('Ultimo lotto',str(e),parent=d); return
                d.destroy()
        ttk.Button(area.content,text='Ho controllato gli esiti incerti',command=acknowledge).pack(anchor='w',pady=4)
        ttk.Button(area.content,text='Chiudi',command=d.destroy).pack(anchor='w',pady=4)
    def cancel_scan(self):
        if self.scan_active:
            self.scan_cancel.set(); self.status.set('Interruzione richiesta; attendo la fine del controllo corrente…'); self.update_ui()
    def navigate(self,page):
        self.tabs.select(self.pages[page][0])
        scroll=self.pages[page][1]
        scroll.canvas.yview_moveto(0); scroll.canvas.xview_moveto(0)
    def open_sign(self):
        self.navigate('sign'); self.show_step(0); self.pick()
    def open_verify(self):
        self.navigate('verify'); self.start_verify()
    def release_page(self): webbrowser.open('https://github.com/Graycius/UniversalPDFSign/releases')
    def switch_theme(self):
        from ui_shell import apply_theme
        apply_theme(self.root,self.native_theme.get())
        for _,scroll in self.pages.values():
            scroll.canvas.configure(background=ttk.Style(self.root).lookup('TFrame','background') or '#f0f0f0')
    def sync_verify_mode(self):
        self.eu_mode.set(self.verify_mode.get()=='eu')
        if self.verify_mode.get()=='manual': self.toggle_verify_advanced(True)
    def open_sign_trust(self):
        if self.busy or self.batch_active: return
        self.navigate('verify'); self.toggle_verify_advanced(True)
    def update_trust_summary(self):
        self.sign_trust_summary.set(f'Ancore manuali: {len(self.roots)} | Rete: '+('autorizzata' if self.online.get() else 'non autorizzata'))
    def reset_sign_options(self):
        if self.busy or self.batch_active: return
        self.profile.set('B-B'); self.tsa.set(''); self.protected.set(False); self.visible.set(True)
    def update_ui(self):
        self.file_count.set(str(len(self.files)))
        self.cert_count.set(str(len(self.rows)))
        selected=self.tree.selection() if hasattr(self,'tree') else ()
        chosen=None
        if selected:
            try: chosen=self.rows[int(selected[0])]
            except (ValueError,IndexError): pass
        if chosen:
            c=chosen['cert']; name=c['subject']
            self.cert_summary.set('Selezionato: '+name+' | '+chosen['provider']+' | scadenza '+c['expires'][:10])
        else: self.cert_summary.set('Nessun certificato selezionato. Collega il dispositivo e premi Rileva certificati.')
        self.review_summary.set(f'Documenti: {len(self.files)}\n'+self.cert_summary.get()+'\nProfilo: '+self.profile.get()+' | Firma '+('visibile' if self.visible.get() else 'invisibile'))
        self.recommendation.set('Ripristina il servizio Smart Card.' if self.service_action else ('Certificati disponibili: puoi firmare.' if self.rows else 'Nessun certificato: collega il dispositivo, poi cerca i middleware.'))
        for cancel in getattr(self,'cancel_buttons',[]): cancel.configure(state='normal' if self.scan_active and not self.scan_cancel.is_set() else 'disabled')
        for repair in getattr(self,'repair_buttons',[]):
            repair.configure(state='normal' if self.service_action and not self.busy and not self.batch_active else 'disabled')
        if hasattr(self,'next_button'):
            blocked=self.busy or self.batch_active
            self.back_button.configure(state='disabled' if blocked or self.step==0 else 'normal')
            self.next_button.configure(state='disabled' if blocked or (self.step==0 and not self.files) or (self.step==1 and not chosen) or (self.step==2 and (not self.files or not chosen)) else 'normal')
    def show_step(self,index):
        if self.busy or self.batch_active: return
        self.step=max(0,min(2,index))
        for panel in self.steps: panel.pack_forget()
        self.steps[self.step].pack(fill='both',expand=True)
        self.step_var.set(('Passaggio 1 di 3  —  Documenti','Passaggio 2 di 3  —  Certificato','Passaggio 3 di 3  —  Conferma')[self.step])
        self.next_button.configure(text=('Avanti: certificato','Avanti: conferma','Continua e firma…')[self.step])
        self.scroll.canvas.yview_moveto(0); self.scroll.canvas.xview_moveto(0)
        self.update_ui()
        if self.next_button.cget('state')!='disabled': self.next_button.focus_set()
    def next_step(self):
        if self.busy or self.batch_active: return
        if self.step==0:
            if self.files: self.show_step(1)
        elif self.step==1:
            if self.tree.selection(): self.show_step(2)
        else: self.start_sign()
    def btn(self,p,n,f):
        b=ttk.Button(p,text=n,command=f); self.buttons.append(b); return b
    def write(self,w,t):
        w.configure(state='normal'); w.delete('1.0','end'); w.insert('1.0',t); w.configure(state='disabled')
    def refresh(self,extra=''):
        try:
            registered=mw.approved()
            self.driver_summary.set(f'{len(registered)} middleware PKCS#11 autorizzati. I certificati Windows non richiedono registrazione DLL.')
            lines=[]
            for x in registered:
                lines.append(x['name']+'\n'+x['path']+'\nSHA256: '+x['sha256']+'\nAutorizzazione: '+('esplicita — firma non verificata' if x.get('authorization')=='explicit-unverified' else 'registrata')+'\nCartelle dipendenze: '+(', '.join(d['path'] for d in x.get('dependency_dirs',[])) or 'nessuna'))
            s='\n\n'.join(lines) or 'Nessun middleware PKCS#11 autorizzato. Usa Cerca middleware se necessario.'
        except Exception as e:
            self.driver_summary.set('Registro non leggibile. Usa Ripristina registro.')
            s=str(e)
        self.write(self.log,s+'\n\n'+self.last_inventory+'\n\n'+extra)
    def close(self):
        if self.busy or self.batch_active: messagebox.showwarning('Operazione in corso','Attendere il termine dell’operazione.'); return
        self.closing=True
        for name in ('poll_timer','scan_timer','card_timer'):
            timer=getattr(self,name,None)
            if timer:
                try: self.root.after_cancel(timer)
                except tk.TclError: pass
        self.root.destroy()
    def set_buttons(self):
        for b in self.buttons: b.configure(state='disabled' if self.busy or self.batch_active else 'normal')
        self.update_ui()
    def finish_batch(self,summary):
        self.batch_active=False
        try: self.ledger.stop()
        except OSError: summary+=' | Registro esiti non salvato: controlla la destinazione.'
        self.ledger.data=None
        self.set_buttons(); self.status.set(summary)
    def run(self,fn,done):
        if self.busy: return
        self.busy=True
        self.set_buttons()
        self.status.set('Operazione in corso'); self.progress.start(12)
        def task():
            try: self.q.put((done,fn(),None))
            except Exception as e: self.q.put((done,None,str(e)))
        threading.Thread(target=task,daemon=True).start()
    def poll(self):
        if self.closing: return
        try:
            while True:
                msg=self.scan_progress.get_nowait()
                if not self.scan_cancel.is_set(): self.status.set(msg)
        except queue.Empty: pass
        try: done,r,e=self.q.get_nowait()
        except queue.Empty: pass
        else:
            self.busy=False
            self.progress.stop(); self.progress.configure(value=0)
            self.set_buttons()
            self.status.set('Pronto' if not e else 'Operazione non riuscita')
            if e:
                self.scan_active=False; self.update_ui()
                if self.verify_summary.get()=='Verifica in corso…': self.verify_summary.set('Verifica non conclusa. Riprova o usa il controllo offline.')
                if self.batch_active: self.finish_batch('Firma interrotta. Controlla Ultimo lotto: eventuali esiti incerti non vengono ripetuti.')
                messagebox.showerror('Universal PDF Sign',e,parent=self.root)
            else:
                try: done(r)
                except Exception as ex:
                    if self.batch_active: self.finish_batch('Firma interrotta.')
                    messagebox.showerror('Universal PDF Sign',str(ex),parent=self.root)
        self.poll_timer=self.root.after(100,self.poll)
    def dialog_select(self,rows,title,callback):
        if not rows: messagebox.showinfo(title,'Nessun elemento'); return
        d=tk.Toplevel(self.root); d.title(title); fit_window(d,850,400); d.transient(self.root); d.grab_set()
        area=ScrollArea(d,padding=10); area.pack(fill='both',expand=True)
        frame,lb=with_scroll(area.content,tk.Listbox,height=9,width=55); frame.pack(fill='both',expand=True,pady=5)
        for x in rows: lb.insert('end',x.get('name','')+'  '+x['path'])
        def ok():
            if lb.curselection():
                row=rows[lb.curselection()[0]]; d.destroy(); callback(row['path'])
        ttk.Button(area.content,text='Seleziona',command=ok).pack(pady=5)
    def search_folder(self):
        p=filedialog.askdirectory(title='Cartella del middleware ufficiale')
        if p: self.auto_import(p)
    def confirm_unverified_driver(self,row,parent=None):
        status=row['signature_label']
        return messagebox.askyesno('Autorizzazione individuale middleware',
            row['name']+' — '+str(row['bits'])+' bit\n'+row['path']+'\n'+status+
            '\nStato Authenticode: '+row['status']+'\nSHA256: '+row['sha256']+
            '\n\nLa DLL espone PKCS#11, ma la sua provenienza non è attestata dalla firma digitale. Il codice sarà eseguito con i tuoi privilegi. Autorizzare soltanto se proviene dal pacchetto ufficiale del produttore o da software verificato dall’amministratore.\n\nConfermi di aver verificato la provenienza di questa DLL?',parent=parent or self.root,default='no')
    def auto_import(self,extra=None):
        def done(result):
            rows,notes=result
            lines=list(notes)
            for r in rows:
                state='Già autorizzato (hash invariato)' if r['registered'] else r['signature_label']+(' — autorizzazione individuale disponibile' if r['manual_eligible'] else '')
                lines.append(r['name']+' | '+str(r['bits'])+' bit | '+state+'\n'+r['path']+'\n'+r['signer'])
            self.last_inventory='\n\n'.join(lines) or 'Nessuna DLL PKCS#11 rilevata. Il certificato potrebbe essere disponibile tramite Windows.'
            self.refresh()
            new=[r for r in rows if (r['eligible'] or r['manual_eligible']) and not r['registered']]
            if not new:
                self.status.set('Nessun nuovo middleware autorizzabile; ricerca certificati Windows e PKCS#11')
                self.scan()
                return
            d=tk.Toplevel(self.root); d.title('Middleware rilevati — scegli i driver'); fit_window(d,960,590); d.transient(self.root); d.grab_set()
            area=ScrollArea(d,padding=12); area.pack(fill='both',expand=True); body=area.content
            ttk.Label(body,text='Seleziona i middleware del tuo dispositivo',style='Heading.TLabel').pack(anchor='w',pady=(0,8))
            ttk.Label(body,text='Le DLL senza firma o con firma non verificabile possono essere autorizzate singolarmente. Le DLL con firma alterata o non attendibile sono escluse. Nessun file viene caricato prima del consenso.',wraplength=770,justify='left').pack(anchor='w',pady=4)
            frame,log=with_scroll(body,tk.Listbox,height=9,width=75,selectmode='extended',exportselection=False); frame.pack(fill='both',expand=True,pady=8)
            for x in new: log.insert('end',x['name']+' | '+str(x['bits'])+' bit | '+x['signature_label']+' | '+x['path'])
            def select_verified():
                log.selection_clear(0,'end')
                for i,row in enumerate(new):
                    if row['eligible']: log.selection_set(i)
            ttk.Button(body,text='Seleziona solo firmati verificati',command=select_verified).pack(anchor='w')
            detail=tk.StringVar(value='Seleziona una DLL per vedere i dettagli.')
            def show_detail(_=None):
                sel=log.curselection()
                if not sel: detail.set('Nessuna DLL selezionata.'); return
                r=new[sel[0]]
                detail.set(r['path']+'\n'+r['signature_label']+' ('+r['status']+')\nSHA256: '+r['sha256']+'\nPKCS#11: C_GetFunctionList presente')
            log.bind('<<ListboxSelect>>',show_detail)
            ttk.Label(body,textvariable=detail,wraplength=770,justify='left').pack(anchor='w',pady=6)
            bar=ttk.Frame(d,padding=10); bar.pack(side='bottom',fill='x')
            def accept():
                selected=[new[i] for i in log.curselection()]
                if not selected: messagebox.showinfo('Middleware','Selezionare almeno un driver.',parent=d); return
                accepted=[]
                for r in selected:
                    if r['eligible'] or (r['manual_eligible'] and self.confirm_unverified_driver(r,d)): accepted.append(r)
                if not accepted: return
                d.destroy()
                def imported(result):
                    added,skipped=result
                    self.last_inventory+='\n\nAutorizzati: '+str(len(added))+'\n'+'\n'.join(skipped)
                    self.refresh()
                    self.scan()
                self.run(lambda:dm.import_batch(accepted,allow_unverified=any(r['manual_eligible'] for r in accepted)),imported)
            ttk.Button(bar,text='Autorizza selezionati',command=accept).pack(side='right')
            def skip():
                d.destroy()
                self.scan()
            d.protocol('WM_DELETE_WINDOW',skip)
            ttk.Button(bar,text='Non importare',command=skip).pack(side='right',padx=8)
        self.run(lambda:dm.inspect_candidates(extra),done)
    def portals(self):
        d=tk.Toplevel(self.root); d.title('Middleware ufficiali'); fit_window(d,650,420); d.transient(self.root)
        area=ScrollArea(d,padding=10); area.pack(fill='both',expand=True); body=area.content
        ttk.Label(body,text='Installare il pacchetto ufficiale del modello; poi Importa tutti i driver.',wraplength=610).pack(anchor='w',padx=10,pady=10)
        for name,url in dm.PORTALS.items():
            ttk.Button(body,text=name,command=lambda u=url:webbrowser.open(u)).pack(fill='x',padx=12,pady=3)
    def install_bundled(self):
        try: rows=dm.bundled_packages()
        except Exception as e: messagebox.showerror('Pacchetti inclusi',str(e)); return
        if not rows: messagebox.showinfo('Pacchetti inclusi','Nessun pacchetto offline disponibile.'); return
        def select(p):
            row=next(x for x in rows if x['path']==p)
            self.confirm_installer(p,row['sha256'])
        self.dialog_select(rows,'Middleware inclusi (installare solo quello necessario)',select)
    def install_local(self):
        p=filedialog.askopenfilename(filetypes=[('Installer ufficiale','*.msi *.exe')])
        if p: self.confirm_installer(p)
    def confirm_installer(self,p,expected=None):
        def ready(row):
            if not messagebox.askyesno('Installer ufficiale','Firmatario: '+row['signer']+'\nSHA256: '+row['sha256']+'\n'+row['path']+'\nInstallare questo pacchetto?'): return
            def done(code):
                if code is None: messagebox.showinfo('Installer','Completare il setup del produttore, poi Importa tutti i driver.')
                elif code in (1641,3010): messagebox.showinfo('Installer','Riavvio richiesto dal produttore.')
                else: self.auto_import()
            self.run(lambda:dm.install_verified(row),done)
        self.run(lambda:dm.verify_installer(p,expected),ready)
    def watch_cards(self):
        # Poll off UI thread, never authenticate. Pause while signing or dialogs are active.
        self.card_timer=self.root.after(2000,self.watch_cards)
        if self.busy or self.batch_active or self.root.grab_current() is not None: return
        try: inventory=self.card_q.get_nowait()
        except queue.Empty: pass
        else: self.card_update(inventory)
        if self.busy or self.card_job: return
        self.card_job=True
        def task():
            try: self.card_q.put(cd.readers())
            except Exception: self.card_q.put({'readers':[],'note':'PC/SC non disponibile'})
        threading.Thread(target=task,daemon=True).start()
    def card_update(self,inv):
        self.card_job=False
        signature=(inv.get('state',''),inv.get('code',''),tuple((r['reader'],r['present'],r['atr']) for r in inv['readers']))
        changed=signature!=self.card_state
        self.card_state=signature; self.card_inventory=inv
        self.card_status.set('\n'.join(r['reader']+(' — Carta presente' if r['present'] else ' — Inserisci la carta') for r in inv['readers']) or inv.get('note','Nessun lettore rilevato.'))
        self.card_detail.set(('PC/SC '+inv['code']) if inv.get('code') else '')
        self.service_action=inv.get('state')=='service'
        self.update_ui()
        if changed and not self.busy and not self.batch_active and self.root.grab_current() is None:
            self.scan()
    def repair_smartcard(self):
        if self.busy or self.batch_active: return
        if os.name!='nt':
            messagebox.showinfo('Smart Card','Funzione disponibile solo su Windows.',parent=self.root); return
        def ready(info):
            if info['state']=='missing':
                messagebox.showerror('Smart Card','Il servizio Windows è assente. Rivolgiti all’amministratore del PC.',parent=self.root); return
            disabled=info.get('disabled',False)
            prompt=('Il servizio Smart Card risulta disabilitato. Vuoi ripristinare l’avvio manuale (su richiesta) e avviarlo? Non verranno modificati altri servizi. Se il PC è gestito, rispetta le indicazioni dell’amministratore.' if disabled else 'Vuoi avviare il servizio Smart Card di Windows? Windows potrebbe chiedere autorizzazione amministrativa.')
            if not messagebox.askyesno('Ripristina servizio Smart Card',prompt,parent=self.root): return
            def done(inv):
                # Discard any old PC/SC polling result obtained before the repair.
                while True:
                    try: self.card_q.get_nowait()
                    except queue.Empty: break
                self.card_update(inv)
                if not self.busy: self.scan()
                messagebox.showinfo('Smart Card','Servizio disponibile. '+self.card_status.get(),parent=self.root)
            self.run(lambda:cd.repair_service(allow_enable=disabled),done)
        self.run(cd.service_status,ready)
    def install_opensc(self):
        if not messagebox.askyesno('OpenSC','Scaricare il pacchetto ufficiale OpenSC x64 0.27.1? Verranno verificati checksum e firma Authenticode. L’installazione richiede consenso e può richiedere privilegi amministrativi.'): return
        def ready(result):
            path,signer=result
            if not messagebox.askyesno('OpenSC','Pacchetto verificato.\nFirmatario: '+signer+'\nAvviare il programma di installazione ufficiale?'):
                Path(path).unlink(missing_ok=True); return
            def install():
                try: return dm.launch_msi(path)
                finally: Path(path).unlink(missing_ok=True)
            def installed(code):
                if code in (1641,3010): messagebox.showinfo('OpenSC','Riavvio richiesto dal produttore.')
                self.auto_import()
            self.run(install,installed)
        self.run(dm.download_opensc,ready)
    def add(self):
        p=filedialog.askopenfilename(filetypes=[('Modulo PKCS#11','*.dll')])
        if p: self.approve(p)
    def approve(self,p):
        def ready(row):
            if not row['eligible'] and not row['manual_eligible']:
                messagebox.showerror('Middleware non autorizzabile',row['signature_label']+'\nStato: '+row['status'],parent=self.root); return
            if row['manual_eligible']:
                if not self.confirm_unverified_driver(row): return
            elif not messagebox.askyesno('Autorizza middleware',row['path']+'\nFirmatario: '+row['signer']+'\nSHA256: '+row['sha256']+'\nAutorizzare questa DLL ufficiale?',parent=self.root): return
            def done(result):
                added,skipped=result
                if skipped: messagebox.showwarning('Middleware','\n'.join(skipped),parent=self.root)
                self.scan()
            self.run(lambda:dm.import_batch([row],allow_unverified=row['manual_eligible']),done)
        self.run(lambda:dm.inspect_manual(p),ready)
    def add_dependency(self):
        def pick(module):
            folder=filedialog.askdirectory(title='Cartella bin ufficiale del middleware',parent=self.root)
            if not folder: return
            def ready(result):
                entry,signatures=result
                lines=[entry['path'],'Queste DLL potranno essere caricate con i privilegi dell’utente. Verificare il produttore.']
                lines.extend(x['name']+' | '+x['status']+' | '+x['signer'] for x in signatures)
                d=tk.Toplevel(self.root); d.title('Autorizza dipendenze DLL'); fit_window(d,850,500); d.transient(self.root); d.grab_set()
                area=ScrollArea(d,padding=12); area.pack(fill='both',expand=True)
                frame,log=with_scroll(area.content,tk.Text,wrap='word',height=14,width=70); frame.pack(fill='both',expand=True)
                log.insert('1.0','\n'.join(lines)); log.configure(state='disabled')
                def accept():
                    d.destroy(); self.run(lambda:mw.configure_dependency(module,entry),lambda _:self.scan())
                ttk.Button(area.content,text='Autorizza cartella e hash',command=accept).pack(side='left',pady=6)
                ttk.Button(area.content,text='Annulla',command=d.destroy).pack(side='right',pady=6)
            self.run(lambda:dm.inspect_dependency(module,folder),ready)
        self.dialog_select(mw.approved(),'Seleziona il middleware',pick)
    def remove_dependency(self):
        def remove(module):
            if messagebox.askyesno('Dipendenze','Rimuovere tutte le cartelle aggiuntive per questo middleware?',parent=self.root): self.run(lambda:mw.configure_dependency(module,remove=True),lambda _:self.scan())
        self.dialog_select(mw.approved(),'Seleziona il middleware',remove)
    def sync_eu(self):
        if not messagebox.askyesno('Liste UE','Scaricare e autenticare le liste ufficiali e i pivot? È necessario accesso a Internet.',parent=self.root): return
        scope=self.eu_scope.get()
        def done(info): self.eu_status.set('Liste autenticate: '+', '.join(info['loaded'])+' | Scadenza minima: '+info['expires']+' | Mancanti: '+', '.join(info['missing'])+' | Errori: '+str(info['errors']))
        self.run(lambda:worker({'command':'eu_sync','scope':scope,'refresh':True}),done)
    def restore_registry(self):
        if not messagebox.askyesno('Ripristino registro','Ripristinare le autorizzazioni della copia precedente? Le DLL mancanti o modificate saranno escluse.',parent=self.root): return
        def done(result):
            good,skipped=result
            messagebox.showinfo('Registro',f'Ripristinati {good}; esclusi {skipped}.',parent=self.root)
            self.scan()
        self.run(mw.restore_registry,done)
    def remove(self):
        def do(p):
            if messagebox.askyesno('Rimuovi','Rimuovere il driver dal registro?'): mw.remove(p); self.refresh(); self.scan()
        self.dialog_select(mw.approved(),'Driver registrati',do)
    def clear(self):
        self.rows=[]; self.tree.delete(*self.tree.get_children()); self.update_ui()
    def scan(self):
        if self.busy or self.batch_active: return
        selected=self.tree.selection(); previous=None
        if selected:
            try:
                old=self.rows[int(selected[0])]; previous=(old['module'],old['cert'].get('fingerprint'),old['token'])
            except (ValueError,IndexError,KeyError): pass
        self.clear()
        self.scan_cancel.clear(); self.scan_active=True
        def task():
            notes=[]
            try: registered=mw.approved()
            except (OSError,ValueError) as e:
                registered=[]; notes.append('Registro PKCS#11 non valido. Usare Ripristina registro. '+type(e).__name__)
            rows,details,records=flow.scan_providers(registered,lambda req,timeout:worker(req,timeout=timeout),os.name=='nt',self.scan_progress.put,self.scan_cancel)
            return cd.recommend(rows,self.card_inventory),notes+details,records
        def done(r):
            self.scan_active=False; self.rows,notes,self.scan_records=r
            chosen=None
            for i,x in enumerate(self.rows):
                c=x['cert']; t=x['token']
                label=x['provider']+' ('+str(x['bits'])+' bit)'
                if x.get('alternatives',1)>1: label+=' — metodo alternativo'
                self.tree.insert('', 'end',iid=str(i),values=(x['matched_reader'] or t['model'] or t['label'],label,c['subject'],c['issuer'],c['expires'][:10]))
                if previous==(x['module'],c.get('fingerprint'),t): chosen=str(i)
            if chosen is None and len(self.rows)==1: chosen='0'
            if chosen is not None: self.tree.selection_set(chosen); self.tree.focus(chosen)
            self.update_ui()
            self.scan_notes='\n'.join(notes)
            self.refresh(self.scan_notes or ('Nessun certificato di firma leggibile. Cerca middleware o controlla il dispositivo.' if not self.rows else 'Certificati individuati tramite Windows o PKCS#11.'))
            self.status.set(('Scansione interrotta; risultati parziali — ' if self.scan_cancel.is_set() or any(x['state']=='not_checked' for x in self.scan_records) else '')+str(len(self.rows))+' opzioni di firma.')
        self.run(task,done)
        if self.busy: self.status.set('Ricerca certificati e dispositivi…')
    def authenticate_certificates(self):
        if self.busy or self.batch_active: return
        choices=[(r,t) for r in self.scan_records for t in r.get('auth_tokens',[]) if r.get('path')]
        if not choices:
            messagebox.showinfo('Certificati protetti','Nessun token con certificati nascosti rilevato. Premi Rileva certificati e controlla che il dispositivo sia collegato.',parent=self.root); return
        d=tk.Toplevel(self.root); d.title('Accedi ai certificati protetti'); fit_window(d,820,460); d.transient(self.root); d.grab_set()
        area=ScrollArea(d,padding=12); area.pack(fill='both',expand=True)
        ttk.Label(area.content,text='Scegli un solo dispositivo. Il PIN non viene conservato e non viene eseguita alcuna firma.',wraplength=680).pack(anchor='w')
        frame,lb=with_scroll(area.content,tk.Listbox,height=8,width=65,exportselection=False); frame.pack(fill='both',expand=True,pady=8)
        for record,t in choices: lb.insert('end',record['name']+' | '+(t['reader'] or t['token'].get('label',''))+(' | PIN bloccato' if t['pin_locked'] else ''))
        protected=tk.BooleanVar(master=d,value=False)
        ttk.Checkbutton(area.content,text='Inserisci PIN sul lettore, se supportato',variable=protected).pack(anchor='w')
        if len(choices)==1: lb.selection_set(0)
        def accept():
            if not lb.curselection(): return
            record,t=choices[lb.curselection()[0]]
            if t['pin_locked']: messagebox.showerror('PIN','PIN bloccato: usa il gestore ufficiale.',parent=d); return
            use_reader=protected.get()
            if use_reader and not t['protected_path']: messagebox.showerror('PIN','Il dispositivo non segnala un lettore PIN protetto.',parent=d); return
            final=t['pin_final_try']
            if final and not messagebox.askyesno('Ultimo tentativo PIN','Il token segnala l’ultimo tentativo. Continuare?',parent=d,default='no'): return
            if not messagebox.askyesno('Autenticazione','Accedere soltanto ai certificati di questo dispositivo? Per la firma sarà richiesta una nuova autenticazione.',parent=d,default='no'): return
            pin=None if use_reader else simpledialog.askstring('PIN dispositivo','PIN (un solo tentativo):',show='*',parent=d)
            if not use_reader and not pin: return
            d.destroy()
            req={'command':'scan_auth','module':record['path'],'token':t['token'],'protected':use_reader,'final_try_confirmed':final,'pin':pin}
            def task():
                try: return worker(req,timeout=120)
                finally: req.pop('pin',None)
            def done(tokens):
                added=[]
                for token in tokens:
                    if token['token']!=t['token']: continue
                    for c in token['certs']:
                        if c['eligible']:
                            added.append({'module':record['path'],'provider':record['name'],'bits':mw.pe_bits(record['path']),'reader':token.get('reader',''),'token':token['token'],'cert':c,'private_discovery':True})
                if not added:
                    messagebox.showinfo('Certificati protetti','Autenticazione completata, ma nessun certificato di firma idoneo. Controlla il dispositivo.',parent=self.root); return
                keys={(r['module'],r['cert']['fingerprint'],json.dumps(r['token'],sort_keys=True)) for r in added}
                rows=[r for r in self.rows if (r['module'],r['cert']['fingerprint'],json.dumps(r['token'],sort_keys=True)) not in keys]+added
                self.rows=cd.recommend(rows,self.card_inventory); self.tree.delete(*self.tree.get_children())
                for i,x in enumerate(self.rows):
                    c=x['cert']; t2=x['token']
                    self.tree.insert('','end',iid=str(i),values=(x['matched_reader'] or t2['model'] or t2['label'],x['provider']+' ('+str(x['bits'])+' bit)',c['subject'],c['issuer'],c['expires'][:10]))
                if len(added)==1:
                    for i,x in enumerate(self.rows):
                        if x is added[0]: self.tree.selection_set(str(i)); self.tree.focus(str(i)); break
                self.update_ui(); self.status.set('Certificati protetti disponibili. Il PIN non è stato conservato.')
            self.run(task,done)
        ttk.Button(area.content,text='Accedi ai certificati',command=accept).pack(anchor='w',pady=5)
        ttk.Button(area.content,text='Annulla',command=d.destroy).pack(anchor='w',pady=5)
    def set_files(self,files):
        self.files=list(files); self.docs.delete(0,'end')
        for f in self.files: self.docs.insert('end',f)
        self.update_ui()
    def pick(self):
        p=filedialog.askopenfilenames(filetypes=[('PDF','*.pdf')])
        if p: self.set_files(list(dict.fromkeys(self.files+list(p))))
    def remove_files(self):
        selected=set(self.docs.curselection())
        self.set_files([p for i,p in enumerate(self.files) if i not in selected])
    def move_file(self,delta):
        selected=self.docs.curselection()
        if len(selected)!=1: return
        i=selected[0]; j=i+delta
        if not 0<=j<len(self.files): return
        files=list(self.files); files[i],files[j]=files[j],files[i]
        self.set_files(files); self.docs.selection_set(j); self.docs.see(j)
    def profile_changed(self):
        p=self.profile.get()
        self.tsa_entry.configure(state='disabled' if p=='B-B' else 'normal')
        self.profile_hint.set({'B-B':'Firma PDF standard, senza marca temporale.','B-T':'Firma con marca temporale. Richiede TSA, ancore attendibili e rete.','B-LT':'Firma con informazioni di validazione. Richiede rete e ancore.','B-LTA':'Conservazione a lungo termine sperimentale; richiede TSA, rete e ancore.'}.get(p,''))
    def clear_roots(self):
        self.roots=[]; self.rootlabel.configure(text='Nessuna ancora selezionata'); self.update_trust_summary()
    def export_text(self,text,title):
        if not text: messagebox.showinfo(title,'Nessun risultato da esportare.'); return
        p=filedialog.asksaveasfilename(title=title,defaultextension='.txt',filetypes=[('Testo UTF-8','*.txt')],parent=self.root)
        if not p: return
        try:
            with open(p,'x',encoding='utf-8') as f: f.write(text)
        except FileExistsError: messagebox.showwarning(title,'File già esistente. Scegliere un nome diverso.')
        except OSError as e: messagebox.showerror(title,str(e))
    def export_report(self): self.export_text(self.last_report,'Esporta rapporto tecnico')
    def export_diagnostics(self):
        # Never include PIN, certificate subject, ATR or raw IPC in exported diagnostic.
        self.export_text('Universal PDF Sign '+mw.VERSION+'\n'+self.card_status.get()+'\n'+self.card_detail.get()+'\n'+self.scan_notes+'\n'+self.last_inventory,'Esporta diagnostica (percorsi e produttori)')
    def preview(self):
        s=self.docs.curselection()
        if s and os.name=='nt':
            try: os.startfile(self.files[s[0]])
            except OSError as e: messagebox.showerror('Apri PDF',str(e),parent=self.root)
    def pick_roots(self):
        p=filedialog.askopenfilenames(filetypes=[('Certificati','*.pem *.cer *.crt *.der'),('Tutti','*.*')])
        if p and messagebox.askyesno('Fiducia manuale','Autorizzare questi certificati come ancore di fiducia? Non equivale alla lista eIDAS.'):
            self.roots=list(p); self.rootlabel.configure(text=str(len(p))+' file di fiducia selezionati'); self.update_trust_summary()
    def start_sign(self):
        if self.busy or self.batch_active: return
        if not self.files or not self.tree.selection():
            messagebox.showwarning('Firma','Selezionare PDF e certificato.',parent=self.root); return
        r=self.rows[int(self.tree.selection()[0])]
        profile=self.profile.get(); tsa=self.tsa.get().strip(); roots=list(self.roots); online=self.online.get()
        visible=self.visible.get(); protected=self.protected.get()
        native=r['module']=='windows-store:MY'
        if native: protected=False
        self.batch_active=True; self.set_buttons()
        try:
            from pdf_engine import tsa_url
            if profile!='B-B':
                tsa_url(tsa)
                if not messagebox.askyesno('Marca temporale','Il servizio TSA riceverà l’impronta della firma, non il documento. '+('HTTP non cifra il traffico; la risposta sarà verificata crittograficamente. ' if tsa.lower().startswith('http://') else '')+'Autorizzare la richiesta di rete?',parent=self.root):
                    self.finish_batch('Firma annullata'); return
            if profile!='B-B' and (not roots or not online):
                raise ValueError('La firma con marca temporale richiede ancore attendibili e autorizzazione alla rete. Apri le impostazioni di fiducia.')
            folder=filedialog.askdirectory(title='Cartella PDF firmati',parent=self.root)
            if not folder: self.finish_batch('Firma annullata'); return
            plan=rg.output_plan(list(self.files),folder,rename_collisions=True)
            if not messagebox.askyesno('Destinazione','Saranno creati '+str(len(plan))+' PDF nella cartella:\n'+folder+'\nI nomi già presenti saranno evitati. Nessun originale verrà sovrascritto. Continuare?',parent=self.root): self.finish_batch('Firma annullata'); return
            self.ledger.begin(plan)
        except Exception as e:
            self.finish_batch('Firma non avviata'); messagebox.showerror('Firma',str(e),parent=self.root); return
        completed=[]
        def stop(reason):
            self.finish_batch(f'{reason} — {len(completed)}/{len(plan)} PDF salvati')
        def next_file(i=0):
            if i>=len(plan):
                stop('Firma completata')
                if messagebox.askyesno('Firma completata',f'{len(completed)} PDF firmati e verificati. Originali conservati.\nAprire la cartella dei PDF firmati?',parent=self.root) and os.name=='nt':
                    try: os.startfile(folder)
                    except OSError as e: messagebox.showerror('Cartella',str(e),parent=self.root)
                return
            src,dest=plan[i]
            try:
                from pdf_engine import MAX_PDF
                if Path(dest).exists() or Path(dest).is_symlink(): raise FileExistsError('Destinazione esistente: '+dest)
                if Path(src).stat().st_size>MAX_PDF: raise ValueError('PDF troppo grande')
            except Exception as e:
                stop('Firma interrotta'); messagebox.showerror('Firma',str(e),parent=self.root); return
            def ready_for_preview(digest):
                try:
                    pos=pv.select_position(self.root,src,digest) if visible else None
                    if visible and pos is None: stop('Firma annullata'); return
                    req=dict(r,command='preflight',source=src,dest=dest,sha256=digest,profile=profile,tsa=tsa,protected=protected,position=pos,roots=roots,online=online)
                except Exception as e:
                    stop('Firma interrotta'); messagebox.showerror('Firma',str(e),parent=self.root); return
                def ready(result):
                    confirm(req,pos,digest,result)
                self.run(lambda:worker(req),ready)
            def confirm(req,pos,digest,result):
                warning=result.get('pin_warning','')
                if not messagebox.askyesno('Conferma firma',f'{i+1}/{len(plan)}\n{src}\nDestinazione: {dest}\nCertificato: {r["cert"]["subject"]}\nProfilo: {profile}\nPosizione: {"pagina "+str(pos[0]+1) if pos else "invisibile"}\n{warning}\nQualifica non attestata. Firmare?',parent=self.root):
                    stop('Firma annullata'); return
                pin=None if (protected or native) else simpledialog.askstring('PIN firma','PIN (un solo tentativo):',show='*',parent=self.root)
                if not protected and not native and not pin: stop('Firma annullata'); return
                try: self.ledger.mark(i,'signing',digest)
                except OSError as e: stop('Registro non scrivibile: firma non inviata'); messagebox.showerror('Firma',str(e),parent=self.root); return
                req.update(command='sign',pin=pin,final_try_confirmed='ultimo tentativo' in warning.lower())
                def task():
                    try: return worker(req)
                    finally: req.pop('pin',None)
                def done(result):
                    self.ledger.mark(i,'saved',result['sha256'])
                    completed.append(result['path'])
                    self.status.set('Salvato: '+result['path'])
                    next_file(i+1)
                self.run(task,done)
            self.run(lambda:mw.sha256(src),ready_for_preview)
        next_file()
    def start_verify(self):
        if self.busy or self.batch_active: return
        p=filedialog.askopenfilename(filetypes=[('PDF','*.pdf')])
        if not p: return
        roots=list(self.roots) if self.verify_mode.get()=='manual' else []; online=self.online.get() if self.verify_mode.get()=='manual' else False; eu=self.verify_mode.get()=='eu'; scope=self.eu_scope.get()
        if eu and not messagebox.askyesno('Verifica UE','Autorizzare collegamenti alle liste ufficiali e ai servizi di revoca? Il documento resta locale.',parent=self.root): return
        self.last_report=''; self.verify_summary.set('Verifica in corso…'); self.write(self.report,'Verifica in corso…')
        def done(rows):
            from datetime import datetime,timezone
            parts=[p,'Verifica tecnica, non rapporto qualificato.',datetime.now(timezone.utc).isoformat()]
            if not rows: parts.append('Nessuna firma incorporata.')
            for r in rows: parts.append(r['field']+'\n'+(r['error'] if 'error' in r else f"Integrità: {r['intact']} | Firma: {r['valid']} | Fiducia: {('non conclusiva' if r['trusted'] is None else 'attendibile' if r['trusted'] else 'non attendibile')} | DocMDP: {r['docmdp_ok']}")+'\nMarca temporale: '+r.get('timestamp','non conclusiva')+' | Revoca: '+r.get('revocation','non conclusiva')+'\n'+r['details'])
            for row in rows:
                if 'eu_result' in row:
                    parts.append(row['field']+' — AdES UE: '+row['eu_result']+'\nCertificato: '+row.get('eu_certificate','non conclusivo')+' | Tipo: '+row.get('eu_type','')+'\nCopertura: '+str(row.get('eu_scope',{})))
            for row in rows:
                if 'historical_result' in row:
                    parts.append(row['field']+' — Validazione storica: '+row['historical_result']+'\nProva di esistenza: '+row.get('historical_poe','non attestata')+'\nEvidenza archivistica: '+row.get('historical_archive','non attestata')+'\nMarca della firma: '+row.get('historical_timestamp','non attestata'))
            if not rows: self.verify_summary.set('Nessuna firma incorporata nel PDF.')
            elif any(r.get('error') or not r.get('intact') or not r.get('valid') or r.get('docmdp_ok') is False for r in rows): self.verify_summary.set('Attenzione: almeno una firma non valida o non conclusiva. Leggi il rapporto.')
            else: self.verify_summary.set(f'{len(rows)} firme con integrità crittografica verificata. Fiducia e qualifica: vedere il rapporto.')
            self.last_report='\n\n'.join(parts)
            self.write(self.report,self.last_report)
        self.run(lambda:worker({'command':'eu_verify','source':p,'scope':scope} if eu else {'command':'verify','source':p,'roots':roots,'online':online}),done)
if __name__=='__main__':
    root=tk.Tk(); root.withdraw()
    try:
        with rg.instance_lock(mw.BASE):
            App(root); root.deiconify(); root.mainloop()
    except RuntimeError as exc:
        messagebox.showerror('Universal PDF Sign',str(exc),parent=root)
        try: root.destroy()
        except tk.TclError: pass
