"""Desktop interface: task-based home, guided signing, native controls and technical panels."""
import tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path
from scroll_ui import ScrollArea,with_scroll

COLORS={'bg':'#F1F5F9','paper':'#FFFFFF','ink':'#17263A','muted':'#465A70','navy':'#102A43','blue':'#1459B8','active':'#0B448F','line':'#CED9E5','soft':'#E6F0FC','focus':'#0069D9'}
def apply_theme(root,native=False):
    style=ttk.Style(root)
    if native:
        style.theme_use('vista' if 'vista' in style.theme_names() else 'default')
        for name in ('Page.TFrame','Card.TFrame','Hero.TFrame','Card.TLabel','Heading.TLabel','Body.TLabel','Muted.TLabel','Hero.TLabel','HeroTitle.TLabel','Primary.TButton','CardTitle.TLabel','Step.TLabel','Count.TLabel'):
            base=name.split('.',1)[1]
            style.configure(name,**{key:style.lookup(base,key) for key in ('background','foreground') if style.lookup(base,key)})
            style.map(name,foreground=style.map(base,'foreground'),background=style.map(base,'background'))
        root.configure(background=style.lookup('TFrame','background') or 'SystemButtonFace')
        return
    style.theme_use('clam')
    c=COLORS
    root.configure(background=c['bg'])
    root.option_add('*Font',('Segoe UI',11))
    style.configure('.',font=('Segoe UI',11),background=c['bg'],foreground=c['ink'])
    style.configure('TFrame',background=c['bg'])
    style.configure('Page.TFrame',background=c['bg'])
    style.configure('Card.TFrame',background=c['paper'],borderwidth=1,relief='solid')
    style.configure('Hero.TFrame',background=c['navy'])
    style.configure('TLabel',background=c['bg'],foreground=c['ink'])
    style.configure('Heading.TLabel',font=('Segoe UI',20,'bold'),foreground=c['ink'])
    style.configure('Body.TLabel',foreground=c['ink'])
    style.configure('Muted.TLabel',foreground=c['muted'],font=('Segoe UI',10))
    style.configure('Card.TLabel',background=c['paper'],foreground=c['muted'])
    style.configure('CardTitle.TLabel',background=c['paper'],foreground=c['ink'],font=('Segoe UI',17,'bold'))
    style.configure('Hero.TLabel',background=c['navy'],foreground='#D7E7FA',font=('Segoe UI',11))
    style.configure('HeroTitle.TLabel',background=c['navy'],foreground='#FFFFFF',font=('Segoe UI',22,'bold'))
    style.configure('Step.TLabel',foreground=c['active'],font=('Segoe UI',12,'bold'))
    style.configure('Count.TLabel',background=c['paper'],foreground=c['active'],font=('Segoe UI',24,'bold'))
    style.configure('TButton',padding=(13,9),background=c['paper'],foreground=c['ink'],bordercolor=c['line'],focuscolor=c['focus'],focusthickness=2)
    style.map('TButton',background=[('disabled','#E9EDF2'),('pressed',c['soft']),('active',c['soft'])],foreground=[('disabled','#65778B')],bordercolor=[('focus',c['focus'])])
    style.configure('Primary.TButton',font=('Segoe UI',11,'bold'),padding=(18,11),background=c['blue'],foreground='white',bordercolor=c['blue'],focuscolor='white')
    style.map('Primary.TButton',background=[('disabled','#D5DFEC'),('pressed',c['navy']),('active',c['active'])],foreground=[('disabled','#526478'),('!disabled','white')],bordercolor=[('focus',c['navy'])])
    style.configure('TNotebook',background=c['bg'],borderwidth=0,tabmargins=(10,4,0,0))
    style.configure('TNotebook.Tab',padding=(17,12),background=c['bg'],foreground=c['muted'],font=('Segoe UI',11,'bold'))
    style.map('TNotebook.Tab',background=[('selected',c['paper']),('active',c['soft'])],foreground=[('selected',c['active']),('active',c['ink'])])
    style.configure('Treeview',background=c['paper'],fieldbackground=c['paper'],foreground=c['ink'],rowheight=34,borderwidth=1)
    style.configure('Treeview.Heading',font=('Segoe UI',10,'bold'),background=c['soft'],foreground=c['ink'],padding=6)
    style.map('Treeview',background=[('selected',c['blue'])],foreground=[('selected','white')])
    style.configure('TCheckbutton',padding=5)
    style.configure('TRadiobutton',padding=5)
    style.configure('TEntry',padding=7)
    style.configure('TCombobox',padding=6)
    style.configure('Horizontal.TProgressbar',troughcolor=c['line'],background=c['blue'],borderwidth=0)
def title(parent,heading,detail):
    ttk.Label(parent,text=heading,style='Heading.TLabel').pack(anchor='w')
    ttk.Label(parent,text=detail,style='Muted.TLabel',wraplength=730,justify='left').pack(anchor='w',pady=(3,14))
def button(app,parent,text,command,primary=False):
    b=app.btn(parent,text,command)
    if primary: b.configure(style='Primary.TButton')
    return b
def row(parent):
    f=ttk.Frame(parent); f.pack(fill='x',pady=4); return f

def button_group(app,parent,actions,primary_first=False):
    group=row(parent); buttons=[button(app,group,label,fn,primary_first and i==0) for i,(label,fn) in enumerate(actions)]
    last=[None]
    def layout(event=None):
        if event is not None and event.widget is not app.root: return
        if not group.winfo_exists(): return
        available=max(240,app.root.winfo_width()-90)
        widths=[b.winfo_reqwidth()+8 for b in buttons]
        positions=[]; used=0; r=0; c=0
        for w in widths:
            if used and used+w>available: r+=1; c=0; used=0
            positions.append((r,c)); c+=1; used+=w
        if last[0]==positions: return
        last[0]=positions
        for b,(r,c) in zip(buttons,positions):
            b.grid(row=r,column=c,sticky='w',padx=(0,4),pady=3)
    app.root.bind('<Configure>',layout,add='+'); group.after_idle(layout)
    return group
def text(parent,content,style='Muted.TLabel',**kwargs):
    return ttk.Label(parent,text=content,style=style,wraplength=680,justify='left',**kwargs)
def fold(app,parent,label,body,key,description):
    """Native disclosure control. The text always describes the action, not only a glyph."""
    ctl=ttk.Frame(parent,style='Card.TFrame',padding=9)
    ctl.pack(fill='x',pady=(10,3))
    expanded=tk.BooleanVar(master=parent,value=False)
    # Expanding read-only content is allowed during work; action buttons stay guarded.
    b=ttk.Button(ctl,text='Mostra '+label+'  +',command=lambda:toggle())
    b.pack(fill='x',anchor='w')
    ttk.Label(ctl,text=description,style='Card.TLabel',wraplength=620,justify='left').pack(anchor='w',pady=(4,0))
    def reveal():
        if not body.winfo_exists() or not expanded.get() or not body.winfo_ismapped(): return
        for _,scroll in app.pages.values():
            if scroll.owns(body):
                scroll.refresh()
                # Show the heading and start of content; do not jump to the bottom.
                scroll.reveal(ctl)
                scroll.reveal(body.winfo_children()[0] if body.winfo_children() else b)
                break
    def toggle(force=None):
        show=not expanded.get() if force is None else bool(force)
        if not show:
            focus=parent.focus_get()
            while focus is not None:
                if focus is body:
                    b.focus_set(); break
                focus=getattr(focus,'master',None)
        expanded.set(show)
        if show:
            body.pack(fill='x',pady=(4,8),after=ctl)
            body.after_idle(reveal)
        else: body.pack_forget()
        b.configure(text=('Nascondi ' if show else 'Mostra ')+label+('  −' if show else '  +'))
        for _,scroll in app.pages.values():
            if scroll.owns(ctl): scroll.schedule(); break
    b.bind('<Right>',lambda e:(toggle(True),'break')[1])
    b.bind('<Left>',lambda e:(toggle(False),'break')[1])
    b.bind('<Return>',lambda e:(toggle(),'break')[1])
    app.disclosures[key]={'button':b,'body':body,'expanded':expanded,'toggle':toggle}
    return toggle
def build(app,root):
    apply_theme(root)
    app.native_theme=tk.BooleanVar(value=False)
    # Honour Windows high contrast at startup; normal themed controls otherwise.
    import os
    if os.name=='nt':
        try:
            import ctypes as C
            from ctypes import wintypes as W
            class HighContrast(C.Structure): _fields_=[('size',W.UINT),('flags',W.DWORD),('scheme',W.LPWSTR)]
            hc=HighContrast(); hc.size=C.sizeof(hc)
            if C.windll.user32.SystemParametersInfoW(0x0042,hc.size,C.byref(hc),0) and hc.flags&1:
                app.native_theme.set(True); apply_theme(root,True)
        except (OSError,ValueError,AttributeError): pass
    app.file_count=tk.StringVar(value='0')
    app.cert_count=tk.StringVar(value='0')
    app.cert_summary=tk.StringVar(value='Nessun certificato selezionato')
    app.step_var=tk.StringVar()
    app.review_summary=tk.StringVar()
    app.verify_summary=tk.StringVar(value='Nessuna verifica eseguita.')
    app.verify_mode=tk.StringVar(value='eu')
    app.pages={}; app.repair_buttons=[]; app.disclosures={}; app.cancel_buttons=[]
    head=ttk.Frame(root,style='Hero.TFrame',padding=(18,12)); head.pack(fill='x')
    ttk.Label(head,text='Universal PDF Sign',style='HeroTitle.TLabel').pack(side='left')
    ttk.Label(head,text='PDF  /  '+app.version,style='Hero.TLabel').pack(side='right',padx=4)
    foot=ttk.Frame(root,padding=(12,7)); foot.pack(side='bottom',fill='x')
    status_label=ttk.Label(foot,textvariable=app.status,style='Muted.TLabel',wraplength=690); status_label.pack(side='left',fill='x',expand=True)
    def status_wrap(event):
        if event.widget is root and status_label.winfo_exists(): status_label.configure(wraplength=max(180,event.width-150))
    root.bind('<Configure>',status_wrap,add='+')
    app.progress=ttk.Progressbar(foot,mode='indeterminate',length=100); app.progress.pack(side='right',padx=5)
    cancel=ttk.Button(foot,text='Ferma ricerca',command=app.cancel_scan,state='disabled'); cancel.pack(side='right'); app.cancel_buttons.append(cancel)
    tabs=ttk.Notebook(root); tabs.pack(fill='both',expand=True,padx=10,pady=(4,0)); app.tabs=tabs
    for key,label in (('home','Home'),('sign','Firma'),('verify','Verifica'),('devices','Dispositivi'),('help','Guida')):
        page=ttk.Frame(tabs); tabs.add(page,text=label)
        page.columnconfigure(0,weight=1); page.rowconfigure(0,weight=1)
        scroll=ScrollArea(page,padding=16); scroll.grid(row=0,column=0,sticky='nsew')
        app.pages[key]=(page,scroll)
    app.scroll=app.pages['sign'][1]
    build_home(app,app.pages['home'][1].content)
    build_sign(app,app.scroll.content)
    build_verify(app,app.pages['verify'][1].content)
    build_devices(app,app.pages['devices'][1].content)
    build_help(app,app.pages['help'][1].content)
    root.bind('<Control-Key-1>',lambda e:app.navigate('sign'))
    root.bind('<Control-Key-2>',lambda e:app.navigate('verify'))
    root.bind('<Control-Key-3>',lambda e:app.navigate('devices'))
    root.bind('<Control-Key-0>',lambda e:app.navigate('home'))
    root.bind('<Control-o>',lambda e:app.open_sign() if not app.busy and not app.batch_active else None)
    root.bind('<F5>',lambda e:app.scan())
    root.bind('<Control-Shift-V>',lambda e:app.open_verify() if not app.busy and not app.batch_active else None)
    root.bind('<F1>',lambda e:app.navigate('help'))
    app.update_ui()
    app.show_step(0)
    app.navigate('home')
def build_home(app,p):
    title(p,'Cosa vuoi fare?','Firma e verifica PDF sul tuo computer. I documenti originali rimangono intatti.')
    cards=ttk.Frame(p); cards.pack(fill='x')
    cards.columnconfigure(0,weight=1); cards.columnconfigure(1,weight=1)
    panels=[]
    for i,(tag,h,detail,label,fn) in enumerate((
        ('01  FIRMA','Firma documenti','Seleziona i PDF, scegli il certificato e conferma la firma.','Inizia a firmare',app.open_sign),
        ('02  VERIFICA','Controlla una firma','Verifica integrità e attendibilità di un PDF già firmato.','Verifica un PDF',app.open_verify))):
        card=ttk.Frame(cards,style='Card.TFrame',padding=17)
        panels.append(card)
        text(card,tag,'Card.TLabel').pack(anchor='w')
        text(card,h,'CardTitle.TLabel').pack(anchor='w',pady=(9,4))
        ttk.Label(card,text=detail,style='Card.TLabel',wraplength=260,justify='left').pack(anchor='w',pady=(0,14))
        button(app,card,label,fn,True).pack(anchor='w',side='bottom')
    last=[None]
    def responsive(event=None):
        if event is not None and event.widget is not app.root: return
        if not cards.winfo_exists(): return
        narrow=app.root.winfo_width()<720
        if narrow==last[0]: return
        last[0]=narrow
        cards.columnconfigure(1,weight=0 if narrow else 1)
        for i,panel in enumerate(panels):
            panel.grid(row=i if narrow else 0,column=0 if narrow else i,sticky='nsew',padx=0 if narrow else ((0,8) if i==0 else (8,0)),pady=(0,8) if narrow else 0)
    app.root.bind('<Configure>',responsive,add='+'); cards.after_idle(responsive)
    status=ttk.Frame(p,style='Card.TFrame',padding=16); status.pack(fill='x',pady=15)
    ttk.Label(status,text='Dispositivi e certificati',style='CardTitle.TLabel').pack(anchor='w')
    ttk.Label(status,textvariable=app.cert_count,style='Count.TLabel').pack(anchor='w',pady=(6,0))
    text(status,'Opzioni di firma rilevate. Un certificato Windows può essere presente anche se la carta è scollegata.','Card.TLabel').pack(anchor='w')
    ttk.Label(status,textvariable=app.card_status,style='Card.TLabel',wraplength=650).pack(anchor='w',pady=6)
    button_group(app,status,[('Configura o risolvi problemi',lambda:app.navigate('devices')),('Rileva di nuovo',app.scan)])
    repair=button(app,status,'Ripristina servizio Smart Card',app.repair_smartcard,True); repair.pack(anchor='w',pady=(4,0)); app.repair_buttons.append(repair)
    ttk.Label(p,textvariable=app.recommendation,style='Step.TLabel',wraplength=620).pack(anchor='w',pady=5)
    button(app,p,'Ultimo lotto / recupero esiti',app.show_last_batch).pack(anchor='w',pady=5)
    text(p,'Non serve conoscere PKCS#11 o i profili PAdES per una firma standard. Per problemi, apri Dispositivi o Guida.').pack(anchor='w')
def build_sign(app,p):
    title(p,'Firma documenti','Tre passaggi semplici. La firma viene eseguita soltanto dopo la conferma esplicita.')
    ttk.Label(p,textvariable=app.step_var,style='Step.TLabel').pack(anchor='w',pady=(0,8))
    # One page at a time; no giant stacked form.
    stage=ttk.Frame(p); stage.pack(fill='both',expand=True)
    app.steps=[ttk.Frame(stage) for _ in range(3)]
    d,c,r=app.steps
    ttk.Label(d,text='Scegli i documenti',style='Heading.TLabel').pack(anchor='w')
    text(d,'Puoi aggiungere più PDF, rimuoverli o riordinarli prima della firma.').pack(anchor='w',pady=5)
    button(app,d,'Aggiungi documenti PDF…',app.pick,True).pack(anchor='w',pady=8)
    frame,app.docs=with_scroll(d,tk.Listbox,height=6,selectmode='extended',exportselection=False)
    frame.pack(fill='x',pady=7)
    button_group(app,d,[('Apri selezionato',app.preview),('Rimuovi selezionati',app.remove_files),('Svuota elenco',lambda:app.set_files([])),('Sposta su',lambda:app.move_file(-1)),('Sposta giù',lambda:app.move_file(1))])
    ttk.Label(c,text='Chi deve firmare?',style='Heading.TLabel').pack(anchor='w')
    text(c,'Collega la smart card o il token USB. Se compare un solo certificato, viene selezionato automaticamente.').pack(anchor='w',pady=5)
    button_group(app,c,[('Rileva certificati',app.scan),('Cerca middleware',app.auto_import),('Accedi ai certificati protetti',app.authenticate_certificates),('Non trovi il dispositivo?',lambda:app.navigate('devices'))],True)
    frame,app.tree=with_scroll(c,ttk.Treeview,columns=('token','provider','owner','issuer','expiry'),show='headings',selectmode='browse',height=6)
    for key,name,width in [('token','Dispositivo',155),('provider','Metodo',145),('owner','Titolare',240),('issuer','Emittente',200),('expiry','Scadenza',105)]:
        app.tree.heading(key,text=name); app.tree.column(key,width=width)
    frame.pack(fill='x',pady=8)
    app.tree.bind('<<TreeviewSelect>>',lambda _:app.update_ui())
    ttk.Label(c,textvariable=app.cert_summary,wraplength=710,style='Body.TLabel').pack(anchor='w',pady=5)
    ttk.Label(r,text='Controlla e firma',style='Heading.TLabel').pack(anchor='w')
    ttk.Label(r,textvariable=app.review_summary,style='Body.TLabel',wraplength=690,justify='left').pack(anchor='w',pady=8)
    ttk.Checkbutton(r,text='Mostra la firma sul PDF',variable=app.visible).pack(anchor='w',pady=3)
    text(r,'Se attivo, potrai scegliere una pagina e il punto in cui visualizzare la firma.').pack(anchor='w')
    advanced=ttk.Frame(r)
    app.toggle_sign_advanced=fold(app,r,'opzioni di firma avanzate',advanced,'sign','Marca temporale, conservazione a lungo termine e PIN sul lettore.')
    text(advanced,'Per una firma normale lascia B-B. Modifica queste impostazioni solo se ti è stato richiesto un profilo specifico.','Body.TLabel').pack(anchor='w',pady=4)
    opts=ttk.Frame(advanced); opts.pack(fill='x'); opts.columnconfigure(1,weight=1)
    ttk.Label(opts,text='Profilo PAdES').grid(row=0,column=0,sticky='w',pady=4)
    ttk.Combobox(opts,textvariable=app.profile,values=('B-B','B-T','B-LT','B-LTA'),state='readonly',width=14).grid(row=0,column=1,sticky='w')
    app.profile_hint=tk.StringVar(value='Firma PDF standard, senza marca temporale.')
    ttk.Label(opts,textvariable=app.profile_hint,wraplength=530).grid(row=1,column=0,columnspan=2,sticky='w')
    ttk.Label(opts,text='Servizio marca temporale (TSA)').grid(row=2,column=0,sticky='w',pady=4)
    app.tsa_entry=ttk.Entry(opts,textvariable=app.tsa,state='disabled'); app.tsa_entry.grid(row=2,column=1,sticky='ew')
    ttk.Checkbutton(advanced,text='Inserisci il PIN sul lettore (se supportato)',variable=app.protected).pack(anchor='w')
    ttk.Label(advanced,textvariable=app.sign_trust_summary,wraplength=650).pack(anchor='w',pady=4)
    button_group(app,advanced,[('Configura fiducia LT/LTA',app.open_sign_trust),('Ripristina firma standard',app.reset_sign_options)])
    app.profile.trace_add('write',lambda *_:(app.profile_changed(),app.update_ui()))
    app.visible.trace_add('write',lambda *_:app.update_ui())
    text(r,'Il programma chiederà la cartella di destinazione e una conferma per ogni documento.').pack(anchor='w',pady=6)
    nav=ttk.Frame(app.pages['sign'][0],padding=(12,8)); nav.grid(row=1,column=0,sticky='ew')
    app.back_button=button(app,nav,'Indietro',lambda:app.show_step(app.step-1))
    app.back_button.pack(side='left')
    app.next_button=button(app,nav,'Avanti',app.next_step,True); app.next_button.pack(side='right')
def build_verify(app,p):
    title(p,'Verifica un PDF firmato','Controlla se il documento è integro e se le firme sono verificabili.')
    ttk.Label(p,text='Tipo di controllo',style='Step.TLabel').pack(anchor='w')
    ttk.Radiobutton(p,text='Verifica europea e storica (consigliata, richiede Internet)',variable=app.verify_mode,value='eu',command=app.sync_verify_mode).pack(anchor='w')
    ttk.Radiobutton(p,text='Controllo tecnico offline',variable=app.verify_mode,value='offline',command=app.sync_verify_mode).pack(anchor='w')
    ttk.Radiobutton(p,text='Fiducia manuale (ancore configurate)',variable=app.verify_mode,value='manual',command=app.sync_verify_mode).pack(anchor='w')
    button_group(app,p,[('Scegli PDF da verificare…',app.start_verify),('Esporta rapporto',app.export_report)],True)
    ttk.Label(p,textvariable=app.verify_summary,style='Step.TLabel',wraplength=700).pack(anchor='w',pady=7)
    advanced=ttk.Frame(p)
    app.toggle_verify_advanced=fold(app,p,'impostazioni di fiducia e liste europee',advanced,'verify','Territorio, aggiornamento liste ufficiali e certificati di fiducia manuali.')
    ttk.Label(advanced,text='Liste europee',style='Step.TLabel').pack(anchor='w',pady=4)
    from eu_trust import EU_TERRITORIES
    bar=row(advanced)
    ttk.Label(bar,text='Territorio').pack(side='left')
    ttk.Combobox(bar,textvariable=app.eu_scope,values=('IT','ALL',*sorted(EU_TERRITORIES-{'IT'})),state='readonly',width=7).pack(side='left',padx=5)
    button(app,bar,'Aggiorna liste UE',app.sync_eu).pack(side='left')
    text(advanced,'IT = Italia; ALL = UE/SEE. La qualificazione eIDAS non è attestata automaticamente.').pack(anchor='w')
    ttk.Label(advanced,textvariable=app.eu_status,wraplength=680).pack(anchor='w',pady=5)
    ttk.Label(advanced,text='Fiducia manuale e firma LT/LTA',style='Step.TLabel').pack(anchor='w',pady=(10,3))
    text(advanced,'Le ancore manuali sono utilizzate solo nella verifica manuale e nella firma LT/LTA, non nel controllo offline o europeo.').pack(anchor='w')
    button_group(app,advanced,[('Importa ancore PEM/DER',app.pick_roots),('Rimuovi ancore',app.clear_roots)])
    app.rootlabel=ttk.Label(advanced,text='Nessuna ancora selezionata'); app.rootlabel.pack(anchor='w')
    ttk.Checkbutton(advanced,text='Autorizzo rete per revoca e validazione manuale (LT/LTA)',variable=app.online).pack(anchor='w')
    button(app,advanced,'Torna alla firma',lambda:app.navigate('sign')).pack(anchor='w',pady=4)
    ttk.Label(p,text='Rapporto di verifica',style='Step.TLabel').pack(anchor='w',pady=(10,3))
    frame,app.report=with_scroll(p,tk.Text,state='disabled',wrap='word',height=12,width=62)
    frame.pack(fill='both',expand=True,pady=5)
def build_devices(app,p):
    title(p,'Dispositivi e assistenza','Se la firma non trova la smart card, prova nell’ordine le azioni qui sotto.')
    ttk.Label(p,textvariable=app.card_status,wraplength=710,style='Body.TLabel').pack(anchor='w',pady=5)
    repair=button(app,p,'Ripristina servizio Smart Card',app.repair_smartcard,True); repair.pack(anchor='w',pady=4); app.repair_buttons.append(repair)
    text(p,'Se il servizio non è disponibile, usa il pulsante di ripristino. Non serve reinstallare i driver per questo errore.').pack(anchor='w')
    for heading,detail,actions in (
        ('1. Collega il dispositivo','Inserisci la carta o il token USB, poi avvia un nuovo rilevamento.',[('Rileva certificati',app.scan),('Accedi ai certificati protetti',app.authenticate_certificates)]),
        ('2. Cerca il software installato','Il programma cerca le librerie PKCS#11, anche senza firma digitale. Autorizza solo quelle provenienti dal produttore ufficiale.',[('Cerca middleware',app.auto_import),('Cerca in una cartella',app.search_folder)]),
        ('3. Installa il software mancante','Scegli il produttore oppure un pacchetto ufficiale già in tuo possesso.',[('Siti ufficiali dei produttori',app.portals),('Pacchetti inclusi offline',app.install_bundled),('Installer locale',app.install_local)])):
        ttk.Label(p,text=heading,style='Step.TLabel').pack(anchor='w',pady=(11,3))
        text(p,detail).pack(anchor='w')
        button_group(app,p,actions,True)
    advanced=ttk.Frame(p)
    app.toggle_device_advanced=fold(app,p,'configurazione tecnica e diagnostica',advanced,'devices','Registrazione DLL, dipendenze, recupero registro ed esportazione diagnostica.')
    ttk.Label(advanced,textvariable=app.driver_summary,wraplength=650,style='Step.TLabel').pack(anchor='w',pady=4)
    text(advanced,'Le librerie già autorizzate e gli eventuali errori sono riportati qui sotto. Non modificare i driver se non necessario.').pack(anchor='w')
    for actions in [
        [('Registra DLL',app.add),('Rimuovi driver',app.remove),('Scarica OpenSC',app.install_opensc)],
        [('Aggiungi cartella dipendenze',app.add_dependency),('Rimuovi cartelle dipendenze',app.remove_dependency)],
        [('Ripristina registro',app.restore_registry),('Esporta diagnostica',app.export_diagnostics),('Versioni precedenti',app.release_page)]]:
        button_group(app,advanced,actions)
    ttk.Label(advanced,text='Registro middleware e dettagli tecnici',style='Step.TLabel').pack(anchor='w',pady=(10,3))
    ttk.Label(advanced,textvariable=app.card_detail).pack(anchor='w')
    frame,app.log=with_scroll(advanced,tk.Text,state='disabled',wrap='word',height=12,width=62)
    frame.pack(fill='both',expand=True,pady=5)
def build_help(app,p):
    title(p,'Guida rapida','Tutto quello che serve per iniziare, anche senza competenze tecniche.')
    from middleware import AUTHOR,VERSION
    ttk.Label(p,text='Universal PDF Sign '+VERSION+' — Autore: '+AUTHOR,style='Step.TLabel').pack(anchor='w',pady=(4,8))
    for heading,detail in (
        ('Firmare un PDF','Apri Firma, aggiungi il documento, scegli il certificato e conferma. Se richiesto, inserisci il PIN.'),
        ('Il certificato non compare','Collega la carta, apri Dispositivi e prova Rileva certificati. Poi cerca il software installato.'),
        ('Verificare un documento','Apri Verifica. Puoi usare le liste UE online oppure un controllo tecnico offline.'),
        ('Sicurezza','Autorizza esclusivamente software ufficiale. Nessun PIN viene salvato. La verifica tecnica non certifica la qualifica eIDAS.'),
        ('Tastiera','Ctrl+0 Home • Ctrl+1 Firma • Ctrl+2 Verifica • Ctrl+3 Dispositivi • Ctrl+O Aggiungi PDF • Ctrl+Maiusc+V Verifica • F5 Rileva • F1 Guida. Tab e Maiusc+Tab spostano il focus.')):
        ttk.Label(p,text=heading,style='Step.TLabel').pack(anchor='w',pady=(10,3))
        text(p,detail,'Body.TLabel').pack(anchor='w')
    ttk.Checkbutton(p,text='Usa tema nativo del sistema (accessibilità)',variable=app.native_theme,command=app.switch_theme).pack(anchor='w',pady=12)
    button(app,p,'Manuale e versioni su GitHub',app.release_page).pack(anchor='w')
