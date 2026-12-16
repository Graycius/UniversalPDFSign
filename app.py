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
def worker(req):
    cmd=[str(Path(sys.executable).parent.parent/'UniversalMiddleware'/'UniversalMiddleware.exe')] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).with_name('worker.py'))]
    return rg.request(cmd,req,timeout=720 if req.get('command') in ('eu_sync','eu_verify') else 240)
class App:
    def __init__(self,root):
        self.root=root; root.title('Universal PDF Sign '+mw.VERSION); fit_window(root,1100,800)
        self.files=[]; self.rows=[]; self.roots=[]; self.buttons=[]; self.busy=False; self.batch_active=False; self.q=queue.Queue(); self.card_state=None; self.card_inventory={'readers':[]}; self.card_status=tk.StringVar(value='Ricerca lettori PC/SC…'); self.card_job=False; self.card_q=queue.Queue()
        self.status=tk.StringVar(value='Ricerca automatica dei middleware installati.')
        self.last_report=''; self.last_inventory=''; self.scan_notes=''
        self.eu_mode=tk.BooleanVar(value=True); self.eu_scope=tk.StringVar(value='IT'); self.eu_status=tk.StringVar(value='Liste UE non ancora sincronizzate')
        style=ttk.Style(root)
        if 'vista' in style.theme_names(): style.theme_use('vista')
        style.configure('TButton',padding=(10,6)); style.configure('Treeview',rowheight=27); style.configure('TNotebook.Tab',padding=(15,9))
        style.configure('Primary.TButton',font=('Segoe UI',11,'bold'),padding=(16,9))
        self.profile=tk.StringVar(value='B-B'); self.tsa=tk.StringVar(); self.online=tk.BooleanVar(); self.protected=tk.BooleanVar(); self.visible=tk.BooleanVar(value=True)
        self.scroll=ScrollArea(root,padding=16); self.scroll.pack(fill='both',expand=True)
        outer=self.scroll.content
        ttk.Label(outer,text='Universal PDF Sign',font=('Segoe UI',22,'bold')).pack(anchor='w')
        ttk.Label(outer,text='Firma e verifica documenti PDF • Windows / PKCS#11 • Anteprima tecnica').pack(anchor='w')
        nav=ttk.Frame(outer); nav.pack(fill='x',pady=(12,3))
        tabs=ttk.Notebook(outer); tabs.pack(fill='both',expand=True,pady=6); self.tabs=tabs
        sign=ttk.Frame(tabs,padding=14); dev=ttk.Frame(tabs,padding=14); val=ttk.Frame(tabs,padding=14)
        for i,(f,n) in enumerate([(sign,'Firma PDF'),(val,'Verifica e fiducia'),(dev,'Dispositivi e driver')]):
            tabs.add(f,text=n)
            self.btn(nav,n,lambda index=i:tabs.select(index)).pack(side='left',padx=(0,5))
        root.bind('<Control-Key-1>',lambda e:tabs.select(0)); root.bind('<Control-Key-2>',lambda e:tabs.select(1)); root.bind('<Control-Key-3>',lambda e:tabs.select(2))
        root.bind('<Control-o>',lambda e:self.pick() if not self.busy and not self.batch_active else None)
        root.bind('<F5>',lambda e:self.scan())
        root.bind('<Control-Shift-V>',lambda e:self.start_verify() if not self.busy and not self.batch_active else None)
        root.bind('<F1>',lambda e:messagebox.showinfo('Guida tastiera','Ctrl+1 Firma, Ctrl+2 Verifica, Ctrl+3 Dispositivi, Ctrl+O Aggiungi PDF, Ctrl+Shift+V Verifica, F5 Rileva certificati. Tab e Shift+Tab per spostare il focus.',parent=self.root))
        ttk.Label(sign,text='Ctrl+O: aggiungi PDF  •  F5: rileva certificati  •  F1: guida tastiera',wraplength=700).pack(anchor='w')
        ttk.Label(sign,text='1. Scegli i documenti',font=('Segoe UI',12,'bold')).pack(anchor='w')
        docbar=ttk.Frame(sign); docbar.pack(fill='x',pady=3)
        self.btn(docbar,'Aggiungi PDF…',self.pick).pack(side='left')
        self.btn(docbar,'Rimuovi selezionati',self.remove_files).pack(side='left',padx=4)
        self.btn(docbar,'Svuota elenco',lambda:self.set_files([])).pack(side='left')
        doc_frame,self.docs=with_scroll(sign,tk.Listbox,height=4,selectmode='extended'); doc_frame.pack(fill='x',pady=5)
        docbar2=ttk.Frame(sign); docbar2.pack(fill='x')
        self.btn(docbar2,'Apri PDF selezionato',self.preview).pack(side='left')
        self.btn(docbar2,'Sposta su',lambda:self.move_file(-1)).pack(side='left',padx=3)
        self.btn(docbar2,'Sposta giù',lambda:self.move_file(1)).pack(side='left')
        ttk.Label(sign,text='2. Scegli il certificato di firma',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(10,0))
        tree_frame,self.tree=with_scroll(sign,ttk.Treeview,columns=('token','provider','owner','issuer','expiry'),show='headings',selectmode='browse',height=6)
        for c,n,w in [('token','Dispositivo',160),('provider','Middleware',150),('owner','Titolare',230),('issuer','Emittente',230),('expiry','Scadenza',100)]: self.tree.heading(c,text=n); self.tree.column(c,width=w)
        tree_frame.pack(fill='both',expand=True,pady=6); self.btn(sign,'Rileva certificati',self.scan).pack(anchor='w')
        ttk.Label(sign,text='3. Imposta la firma',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(8,0))
        opts=ttk.Frame(sign); opts.pack(fill='x',pady=5); opts.columnconfigure(1,weight=1)
        ttk.Label(opts,text='Profilo').grid(row=0,column=0,sticky='w'); ttk.Combobox(opts,textvariable=self.profile,values=('B-B','B-T','B-LT','B-LTA'),state='readonly',width=12).grid(row=0,column=1,sticky='w')
        self.profile_hint=tk.StringVar(value='Firma PDF standard, senza marca temporale.')
        ttk.Label(opts,textvariable=self.profile_hint,wraplength=550).grid(row=3,column=0,columnspan=2,sticky='w')
        self.profile.trace_add('write',lambda *_:self.profile_changed())
        ttk.Label(opts,text='TSA HTTP/HTTPS').grid(row=1,column=0,sticky='w'); self.tsa_entry=ttk.Entry(opts,textvariable=self.tsa,state='disabled'); self.tsa_entry.grid(row=1,column=1,sticky='ew')
        ttk.Checkbutton(opts,text='Firma visibile',variable=self.visible).grid(row=2,column=0,sticky='w')
        ttk.Label(opts,text='Scegli una pagina qualsiasi e posiziona la firma sull’anteprima PDF.').grid(row=2,column=1,sticky='w')
        ttk.Checkbutton(sign,text='PIN su lettore (se supportato)',variable=self.protected).pack(anchor='w')
        ttk.Label(sign,text='Un PIN e una conferma per documento. Originali mai sovrascritti.').pack(anchor='w')
        self.btn(sign,'4. Continua e firma…',self.start_sign).pack(anchor='e',pady=8)
        self.buttons[-1].configure(style='Primary.TButton')
        ttk.Label(dev,text='Autorizzare solo DLL ufficiali e verificate.').pack(anchor='w')
        ttk.Label(dev,textvariable=self.card_status,wraplength=950).pack(anchor='w',pady=4)
        ttk.Label(dev,text='1. Rileva e autorizza i middleware',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(10,4))
        bar=ttk.Frame(dev); bar.pack(fill='x')
        for n,f in [('Importa tutti i driver',self.auto_import),('Cerca in cartella',self.search_folder),('Registra DLL',self.add),('Rimuovi driver',self.remove),('Rileva certificati',self.scan)]: self.btn(bar,n,f).pack(side='left',padx=3)
        ttk.Label(dev,text='2. Installa o ripara i driver',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(10,4))
        bar2=ttk.Frame(dev); bar2.pack(fill='x',pady=4)
        self.btn(bar2,'Middleware inclusi offline',self.install_bundled).pack(side='left',padx=3)
        self.btn(bar2,'Driver mancanti / siti ufficiali',self.portals).pack(side='left',padx=3)
        self.btn(bar2,'Installa pacchetto ufficiale locale',self.install_local).pack(side='left',padx=3)
        ttk.Label(dev,text='3. Diagnostica e percorsi avanzati',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(10,4))
        bar3=ttk.Frame(dev); bar3.pack(fill='x',pady=4)
        self.btn(bar3,'Scarica OpenSC ufficiale',self.install_opensc).pack(side='left')
        self.btn(bar3,'Esporta diagnostica',self.export_diagnostics).pack(side='left',padx=3)
        self.btn(bar3,'Ripristina registro',self.restore_registry).pack(side='left',padx=3)
        self.btn(bar3,'Versioni / ripristino',lambda:webbrowser.open('https://github.com/Graycius/IPTM/releases')).pack(side='left',padx=3)
        depbar=ttk.Frame(dev); depbar.pack(fill='x',pady=4)
        self.btn(depbar,'Aggiungi cartella dipendenze DLL',self.add_dependency).pack(side='left')
        self.btn(depbar,'Rimuovi cartelle dipendenze',self.remove_dependency).pack(side='left',padx=4)
        log_frame,self.log=with_scroll(dev,tk.Text,state='disabled',wrap='word',height=12,width=70); log_frame.pack(fill='both',expand=True,pady=8)
        ttk.Label(val,text='1. Fonte di fiducia',font=('Segoe UI',12,'bold')).pack(anchor='w')
        ttk.Checkbutton(val,text='Usa Trusted List ufficiali UE/SEE (verifica online)',variable=self.eu_mode).pack(anchor='w',pady=4)
        eurow=ttk.Frame(val); eurow.pack(fill='x')
        ttk.Label(eurow,text='Territorio (IT = Italia, ALL = UE/SEE)').pack(side='left')
        from eu_trust import EU_TERRITORIES
        ttk.Combobox(eurow,textvariable=self.eu_scope,values=('IT','ALL',*sorted(EU_TERRITORIES-{'IT'})),state='readonly',width=7).pack(side='left',padx=5)
        self.btn(eurow,'Aggiorna liste UE',self.sync_eu).pack(side='left')
        ttk.Label(val,textvariable=self.eu_status,wraplength=750).pack(anchor='w',pady=5)
        ttk.Label(val,text='La verifica europea non equivale a una certificazione della firma; le liste incomplete o scadute sono segnalate.',wraplength=720).pack(anchor='w')
        ttk.Label(val,text='Fiducia manuale / firma LT-LTA',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(8,2))
        self.btn(val,'Seleziona ancore PEM/DER (fiducia manuale)',self.pick_roots).pack(anchor='w')
        self.rootlabel=ttk.Label(val,text='Nessuna ancora selezionata'); self.rootlabel.pack(anchor='w')
        ttk.Checkbutton(val,text='Autorizzo rete per revoca e validazione (LT/LTA)',variable=self.online).pack(anchor='w')
        ttk.Label(val,text='2. Verifica e salva il rapporto',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(10,2))
        verifybar=ttk.Frame(val); verifybar.pack(fill='x')
        self.btn(verifybar,'Verifica PDF…',self.start_verify).pack(side='left')
        self.btn(verifybar,'Rimuovi ancore',self.clear_roots).pack(side='left',padx=3)
        self.btn(verifybar,'Esporta rapporto',self.export_report).pack(side='left')
        report_frame,self.report=with_scroll(val,tk.Text,state='disabled',wrap='word',height=12,width=70); report_frame.pack(fill='both',expand=True,pady=8)
        ttk.Label(outer,textvariable=self.status,wraplength=950).pack(anchor='w')
        self.progress=ttk.Progressbar(outer,mode='indeterminate',length=260); self.progress.pack(fill='x',pady=4)
        root.after(100,self.poll); root.protocol('WM_DELETE_WINDOW',self.close); self.refresh()
        if len(sys.argv)>1 and Path(sys.argv[1]).is_file() and Path(sys.argv[1]).suffix.lower()=='.pdf': self.set_files([sys.argv[1]])
        root.after(350,self.auto_import)
        root.after(1000,self.watch_cards)
    def btn(self,p,n,f):
        b=ttk.Button(p,text=n,command=f); self.buttons.append(b); return b
    def write(self,w,t):
        w.configure(state='normal'); w.delete('1.0','end'); w.insert('1.0',t); w.configure(state='disabled')
    def refresh(self,extra=''):
        try: s='\n\n'.join(x['name']+'\n'+x['path']+'\nSHA256: '+x['sha256'] for x in mw.approved())
        except Exception as e: s=str(e)
        self.write(self.log,s+'\n\n'+self.last_inventory+'\n\n'+extra)
    def close(self):
        if self.busy or self.batch_active: messagebox.showwarning('Operazione in corso','Attendere il termine dell’operazione.'); return
        self.root.destroy()
    def set_buttons(self):
        for b in self.buttons: b.configure(state='disabled' if self.busy or self.batch_active else 'normal')
    def finish_batch(self,summary):
        self.batch_active=False; self.set_buttons(); self.status.set(summary)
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
        try: done,r,e=self.q.get_nowait()
        except queue.Empty: pass
        else:
            self.busy=False
            self.progress.stop(); self.progress.configure(value=0)
            self.set_buttons()
            self.status.set('Pronto' if not e else 'Operazione non riuscita')
            if e:
                if self.batch_active: self.finish_batch('Firma interrotta; i PDF già completati sono conservati.')
                messagebox.showerror('Universal PDF Sign',e,parent=self.root)
            else:
                try: done(r)
                except Exception as ex:
                    if self.batch_active: self.finish_batch('Firma interrotta.')
                    messagebox.showerror('Universal PDF Sign',str(ex),parent=self.root)
        self.root.after(100,self.poll)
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
    def auto_import(self,extra=None):
        def done(result):
            rows,notes=result
            lines=list(notes)
            for r in rows:
                state='Già registrato' if r['registered'] else ('Importabile' if r['eligible'] else 'Firma non verificata')
                lines.append(r['name']+' | '+str(r['bits'])+' bit | '+state+'\n'+r['path']+'\n'+r['signer'])
            self.last_inventory='\n\n'.join(lines) or 'Nessuna DLL PKCS#11 rilevata. Il certificato potrebbe essere disponibile tramite Windows.'
            self.refresh()
            new=[r for r in rows if r['eligible'] and not r['registered']]
            if not new:
                self.status.set('Nessun nuovo driver verificato; ricerca certificati Windows e PKCS#11')
                self.scan()
                return
            d=tk.Toplevel(self.root); d.title('Importazione automatica middleware'); fit_window(d,960,490); d.transient(self.root); d.grab_set()
            area=ScrollArea(d,padding=12); area.pack(fill='both',expand=True); body=area.content
            ttk.Label(body,text='Selezionare solo i middleware ufficiali da autorizzare.').pack(anchor='w',padx=12,pady=8)
            frame,log=with_scroll(body,tk.Listbox,height=10,width=75,selectmode='extended'); frame.pack(fill='both',expand=True,padx=12)
            for x in new: log.insert('end',x['name']+' | '+x['path']+' | '+x['signer'])
            ttk.Button(body,text='Seleziona tutti',command=lambda:log.selection_set(0,'end')).pack(anchor='w')
            bar=ttk.Frame(body); bar.pack(fill='x',padx=12,pady=10)
            def accept():
                selected=[new[i] for i in log.curselection()]
                if not selected: messagebox.showinfo('Middleware','Selezionare almeno un driver.',parent=d); return
                d.destroy()
                def imported(result):
                    added,skipped=result
                    self.refresh('Importati: '+str(len(added))+'\n'+'\n'.join(skipped))
                    self.scan()
                self.run(lambda:dm.import_batch(selected),imported)
            ttk.Button(bar,text='Importa selezionati',command=accept).pack(side='right')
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
        self.root.after(2000,self.watch_cards)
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
        signature=tuple((r['reader'],r['present'],r['atr']) for r in inv['readers'])
        changed=signature!=self.card_state
        self.card_state=signature; self.card_inventory=inv
        self.card_status.set('\n'.join(r['reader']+(' — Carta presente | ATR '+r['atr'] if r['present'] else ' — vuoto') for r in inv['readers']) or inv['note'])
        if changed and not self.busy and not self.batch_active and self.root.grab_current() is None:
            self.clear()
            self.scan()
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
            prompt='DLL: '+row['path']+'\nArchitettura: '+str(row['bits'])+' bit\nFirma: '+row['status']+'\nFirmatario: '+row['signer']+'\nSHA256: '+row['sha256']
            if row['status']!='Valid': prompt+='\nATTENZIONE: firma non verificata. Autorizzare solo se provenienza verificata indipendentemente.'
            if not messagebox.askyesno('Autorizza middleware',prompt+'\nEseguire codice nativo con i propri privilegi?',parent=self.root): return
            self.run(lambda:mw.approve(row['path'],expected=row['sha256']),lambda _:self.scan())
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
    def clear(self): self.rows=[]; self.tree.delete(*self.tree.get_children())
    def scan(self):
        if self.busy or self.batch_active: return
        self.clear()
        def task():
            rows=[]; notes=[]
            if os.name=='nt':
                try: rows.extend(worker({'command':'scan_windows'}))
                except Exception as e: notes.append('Windows CAPI/CNG: '+str(e))
            try: registered=mw.approved()
            except (OSError,ValueError) as e:
                registered=[]; notes.append('Registro PKCS#11 non valido. Usare Ripristina registro. '+type(e).__name__)
            for p in registered:
                try:
                    tokens=worker({'command':'scan','module':p['path']})
                    if not tokens: notes.append(p['name']+' | '+p['path']+': DLL caricata, nessun token presente.')
                    for t in tokens:
                        if t['note']: notes.append(p['name']+': '+t['note'])
                        for c in t['certs']:
                            if c['eligible']: rows.append({'module':p['path'],'provider':p['name'],'bits':mw.pe_bits(p['path']),'reader':t.get('reader',''),'token':t['token'],'cert':c})
                            else: notes.append(p['name']+': '+', '.join(c['reasons']))
                except Exception as e: notes.append(p['name']+' | '+p['path']+': '+str(e))
            return cd.recommend(rows,cd.readers()),notes
        def done(r):
            self.rows,notes=r
            for i,x in enumerate(self.rows):
                c=x['cert']; t=x['token']; self.tree.insert('', 'end',iid=str(i),values=(x['matched_reader'] or t['model'] or t['label'],x['provider']+' ('+str(x['bits'])+' bit)',c['subject'],c['issuer'],c['expires'][:10]))
            if len(self.rows)==1: self.tree.selection_set('0'); self.tree.focus('0')
            self.scan_notes='\n'.join(notes)
            self.refresh(self.scan_notes or ('Nessun certificato di firma leggibile. Collegare il dispositivo o aprire Dispositivi e driver.' if not self.rows else 'Certificati individuati tramite Windows o PKCS#11.'))
            self.status.set(str(len(self.rows))+' opzioni di firma; scegliere il driver se più di uno. Qualifica non attestata')
        self.run(task,done)
    def set_files(self,files):
        self.files=list(files); self.docs.delete(0,'end')
        for f in self.files: self.docs.insert('end',f)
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
        self.profile_hint.set({'B-B':'Firma PDF standard, senza marca temporale.','B-T':'Firma con marca temporale. Richiede un servizio TSA.','B-LT':'Firma con informazioni di validazione. Richiede rete e ancore.','B-LTA':'Conservazione a lungo termine sperimentale; richiede TSA, rete e ancore.'}.get(p,''))
    def clear_roots(self):
        self.roots=[]; self.rootlabel.configure(text='Nessuna ancora selezionata')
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
        self.export_text('Universal PDF Sign '+mw.VERSION+'\n'+self.scan_notes+'\n'+self.last_inventory,'Esporta diagnostica (percorsi e produttori)')
    def preview(self):
        s=self.docs.curselection()
        if s and os.name=='nt': os.startfile(self.files[s[0]])
    def pick_roots(self):
        p=filedialog.askopenfilenames(filetypes=[('Certificati','*.pem *.cer *.crt *.der'),('Tutti','*.*')])
        if p and messagebox.askyesno('Fiducia manuale','Autorizzare questi certificati come ancore di fiducia? Non equivale alla lista eIDAS.'):
            self.roots=list(p); self.rootlabel.configure(text=str(len(p))+' file di fiducia selezionati')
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
            if profile in ('B-LT','B-LTA') and (not roots or not online):
                raise ValueError('LT/LTA richiede ancore di fiducia e autorizzazione alla rete')
            folder=filedialog.askdirectory(title='Cartella PDF firmati',parent=self.root)
            if not folder: self.finish_batch('Firma annullata'); return
            plan=rg.output_plan(list(self.files),folder)
        except Exception as e:
            self.finish_batch('Firma non avviata'); messagebox.showerror('Firma',str(e),parent=self.root); return
        completed=[]
        def stop(reason):
            self.finish_batch(f'{reason} — {len(completed)}/{len(plan)} PDF salvati')
        def next_file(i=0):
            if i>=len(plan):
                stop('Firma completata'); messagebox.showinfo('Firma',f'{len(completed)} PDF firmati e verificati. Originali conservati.',parent=self.root); return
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
                if not messagebox.askyesno('Conferma firma',f'{i+1}/{len(plan)}\n{src}\nSHA256: {digest}\nCertificato: {r["cert"]["subject"]}\nProfilo: {profile}\nPosizione: {"pagina "+str(pos[0]+1) if pos else "invisibile"}\n{warning}\nQualifica non attestata. Firmare?',parent=self.root):
                    stop('Firma annullata'); return
                pin=None if (protected or native) else simpledialog.askstring('PIN firma','PIN (un solo tentativo):',show='*',parent=self.root)
                if not protected and not native and not pin: stop('Firma annullata'); return
                req.update(command='sign',pin=pin)
                def task():
                    try: return worker(req)
                    finally: req.pop('pin',None)
                def done(result):
                    completed.append(result['path'])
                    self.status.set('Salvato: '+result['path'])
                    next_file(i+1)
                self.run(task,done)
            self.run(lambda:mw.sha256(src),ready_for_preview)
        next_file()
    def start_verify(self):
        p=filedialog.askopenfilename(filetypes=[('PDF','*.pdf')])
        if not p: return
        roots=list(self.roots); online=self.online.get(); eu=self.eu_mode.get(); scope=self.eu_scope.get()
        if eu and not messagebox.askyesno('Verifica UE','Autorizzare collegamenti alle liste ufficiali e ai servizi di revoca? Il documento resta locale.',parent=self.root): return
        self.last_report=''; self.write(self.report,'Verifica in corso…')
        def done(rows):
            from datetime import datetime,timezone
            parts=[p,'Verifica tecnica, non rapporto qualificato.',datetime.now(timezone.utc).isoformat()]
            if not rows: parts.append('Nessuna firma incorporata.')
            for r in rows: parts.append(r['field']+'\n'+(r['error'] if 'error' in r else f"Integrità: {r['intact']} | Firma: {r['valid']} | Fiducia: {('non conclusiva' if r['trusted'] is None else 'attendibile' if r['trusted'] else 'non attendibile')} | DocMDP: {r['docmdp_ok']}")+'\nMarca temporale: '+r.get('timestamp','non conclusiva')+' | Revoca: '+r.get('revocation','non conclusiva')+'\n'+r['details'])
            for row in rows:
                if 'eu_result' in row:
                    parts.append(row['field']+' — AdES UE: '+row['eu_result']+'\nCertificato: '+row.get('eu_certificate','non conclusivo')+' | Tipo: '+row.get('eu_type','')+'\nCopertura: '+str(row.get('eu_scope',{})))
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
