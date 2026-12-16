"""Local PDF preview. The chosen rectangle is bound to the exact reviewed bytes."""
import hashlib,io,math,tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path
from scroll_ui import ScrollArea,fit_window
LIMIT=128*1024*1024
def position_from_pixels(conv,page,rect,width,height):
    x1,y1,x2,y2=rect
    x1,x2=sorted((max(0,min(width,x1)),max(0,min(width,x2))))
    y1,y2=sorted((max(0,min(height,y1)),max(0,min(height,y2))))
    if x2-x1<8 or y2-y1<8: raise ValueError('Disegnare un rettangolo più grande')
    corners=[conv.to_page(int(x),int(y)) for x in (x1,x2) for y in (y1,y2)]
    if not all(math.isfinite(v) for p in corners for v in p): raise ValueError('Coordinate non valide')
    box=[math.ceil(min(x for x,y in corners)),math.ceil(min(y for x,y in corners)),math.floor(max(x for x,y in corners)),math.floor(max(y for x,y in corners))]
    if box[2]-box[0]<20 or box[3]-box[1]<12: raise ValueError('Riquadro troppo piccolo')
    return [page,*box]
def page_index(value,total):
    """1-based navigation in the UI, zero-based indices for PDF APIs."""
    value=str(value).strip()
    if not value.isascii() or not value.isdecimal() or len(value)>10:
        raise ValueError('Inserire un numero di pagina valido')
    index=int(value)-1
    if not 0<=index<total:
        raise ValueError(f'Scegliere una pagina da 1 a {total}')
    return index
def zoom_scale(w,h,cw,ch,zoom):
    if not (0<w<=20000 and 0<h<=20000): raise ValueError('Dimensioni pagina non supportate')
    base=min((max(300,cw)-16)/w,(max(240,ch)-16)/h,2.0)
    requested=base*zoom/100
    return min(requested,4096/w,4096/h,math.sqrt(12_000_000/(w*h)))

def select_position(parent,source,digest):
    import pypdfium2 as pdfium
    from PIL import ImageTk
    with open(source,'rb') as f: data=f.read(LIMIT+1)
    if len(data)>LIMIT or hashlib.sha256(data).hexdigest()!=digest: raise ValueError('PDF modificato o troppo grande')
    doc=pdfium.PdfDocument(data)
    if not len(doc): doc.close(); raise ValueError('PDF senza pagine')
    d=tk.Toplevel(parent); d.title('Posizione della firma — '+Path(source).name)
    dw,dh=fit_window(d,960,800); d.transient(parent); d.grab_set()
    area=ScrollArea(d); area.pack(fill='both',expand=True); body=area.content
    top=ttk.Frame(body,padding=10); top.pack(fill='x')
    ttk.Label(top,text='Trascina un rettangolo nel punto in cui vuoi mostrare la firma.',font=('Segoe UI',11,'bold')).pack(anchor='w')
    nav=ttk.Frame(top); nav.pack(fill='x',pady=6)
    page_number=tk.StringVar(value='1'); count=tk.StringVar(value=f'di {len(doc)} pagine')
    status=tk.StringVar(value='Seleziona la pagina e disegna il riquadro.')
    viewport=ttk.Frame(body); viewport.pack(fill='both',expand=True,padx=10,pady=4); viewport.columnconfigure(0,weight=1); viewport.rowconfigure(0,weight=1)
    cv=tk.Canvas(viewport,width=max(320,min(880,dw-60)),height=max(240,min(620,dh-180)),background='#e2e8f0',highlightthickness=0); cv.grid(row=0,column=0,sticky='nsew')
    vs=ttk.Scrollbar(viewport,orient='vertical',command=cv.yview); hs=ttk.Scrollbar(viewport,orient='horizontal',command=cv.xview)
    vs.grid(row=0,column=1,sticky='ns'); hs.grid(row=1,column=0,sticky='ew'); cv.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
    zoom=tk.IntVar(master=d,value=100); zoom_label=tk.StringVar(master=d,value='Adatta pagina')
    bar=ttk.Frame(body,padding=10); bar.pack(fill='x')
    ttk.Label(bar,textvariable=status,wraplength=550).pack(side='left')
    result={'value':None}; state={'page':None,'bitmap':None,'image':None,'offset':(0,0),'rect':None,'start':None,'selection':None,'index':0}
    def clear_render():
        if state['bitmap'] is not None: state['bitmap'].close(); state['bitmap']=None
        if state['page'] is not None: state['page'].close(); state['page']=None
        state['image']=None
    def render(index=None):
        if index is None: index=state['index']
        if not 0<=index<len(doc): raise ValueError('Pagina non valida')
        clear_render(); cv.delete('all')
        state.update(rect=None,start=None,selection=None)
        ok.configure(state='disabled')
        i=index; page_number.set(str(i+1)); state['index']=i
        page=doc[i]; state['page']=page
        w,h=page.get_size()
        if not (0<w<=20000 and 0<h<=20000): raise ValueError('Dimensioni pagina non supportate')
        cw=max(300,cv.winfo_width()); ch=max(240,cv.winfo_height())
        scale=zoom_scale(w,h,cw,ch,zoom.get())
        bitmap=page.render(scale=scale); state['bitmap']=bitmap
        image=ImageTk.PhotoImage(bitmap.to_pil().copy(),master=d); state['image']=image
        x=max(0,(cw-image.width())//2); y=max(0,(ch-image.height())//2)
        state['offset']=(x,y); cv.create_image(x,y,image=image,anchor='nw')
        cv.configure(scrollregion=(0,0,max(cw,image.width()+x),max(ch,image.height()+y))); cv.xview_moveto(0); cv.yview_moveto(0)
        zoom_label.set(('Adatta pagina' if zoom.get()==100 else str(zoom.get())+'%')+' | riquadro da selezionare')
        count.set(f'di {len(doc)} pagine')
        d.title(f'Posizione della firma — {Path(source).name} — Pagina {i+1}/{len(doc)}')
        status.set(f'Pagina {i+1}/{len(doc)}: trascina il riquadro della firma.')
    def safe_render(index=None):
        try: render(index)
        except Exception as e:
            state.update(selection=None,start=None); status.set(str(e)); ok.configure(state='disabled')
    def go_to(index):
        if index!=state['index'] or state['image'] is None: safe_render(index)
        else: page_number.set(str(index+1))
    def jump(event=None):
        try: go_to(page_index(page_number.get(),len(doc)))
        except ValueError as exc: status.set(str(exc))
        return 'break'
    def navigate(delta): go_to(max(0,min(len(doc)-1,state['index']+delta)))
    def page_changed(*args):
        # If the user types a different page, never accept a rectangle from the old page.
        try: same=page_index(page_number.get(),len(doc))==state['index']
        except ValueError: same=False
        ok.configure(state='normal' if same and state['selection'] is not None else 'disabled')
    def can_select():
        try:
            if page_index(page_number.get(),len(doc))==state['index']: return True
        except ValueError: pass
        status.set('Premi Vai per visualizzare la pagina indicata.')
        return False
    def point(e):
        x,y=state['offset']; im=state['image']
        return max(0,min(im.width(),cv.canvasx(e.x)-x)),max(0,min(im.height(),cv.canvasy(e.y)-y))
    def press(e):
        if not state['image'] or not can_select(): return
        x,y=state['offset']; im=state['image']
        if not(x<=cv.canvasx(e.x)<=x+im.width() and y<=cv.canvasy(e.y)<=y+im.height()): return
        state['start']=point(e); state['selection']=None; ok.configure(state='disabled')
        if state['rect'] is not None: cv.delete(state['rect'])
        a,b=state['start']; state['rect']=cv.create_rectangle(a+x,b+y,a+x,b+y,outline='#005eb8',width=3,fill='',dash=(6,3))
    def drag(e):
        if state['start'] is None: return
        a,b=state['start']; c,f=point(e); x,y=state['offset']
        cv.coords(state['rect'],a+x,b+y,c+x,f+y)
    def release(e):
        if state['start'] is None or not can_select():
            state['start']=None; return
        drag(e); a,b=state['start']; c,f=point(e); state['start']=None
        try:
            bm=state['bitmap']; pg=state['page']
            state['selection']=position_from_pixels(bm.get_posconv(pg),state['index'],(a,b,c,f),bm.width,bm.height)
            page_changed(); status.set(f'Firma sulla pagina {state["index"]+1}/{len(doc)}. Conferma per continuare.')
        except ValueError as exc: state['selection']=None; ok.configure(state='disabled'); status.set(str(exc))
    def preset(corner='br'):
        if not state['image'] or not can_select(): return
        im=state['image']; x,y=state['offset']; w,h=im.width(),im.height()
        left,right=(.05,.40) if corner.endswith('l') else (.60,.95)
        top,bottom=(.05,.16) if corner.startswith('t') else (.84,.95)
        a,b,c,f=int(w*left),int(h*top),int(w*right),int(h*bottom)
        state['selection']=None; state['start']=None; ok.configure(state='disabled')
        if state['rect'] is not None: cv.delete(state['rect'])
        state['rect']=cv.create_rectangle(a+x,b+y,c+x,f+y,outline='#005eb8',width=3,dash=(6,3))
        try:
            bm=state['bitmap']; state['selection']=position_from_pixels(bm.get_posconv(state['page']),state['index'],(a,b,c,f),w,h)
            page_changed(); status.set(f'Firma sulla pagina {state["index"]+1}/{len(doc)}. Conferma per continuare.')
        except ValueError as exc: status.set(str(exc)); ok.configure(state='disabled')
    def accept():
        if state['selection'] is not None and can_select():
            result['value']=list(state['selection']); d.destroy()
    ttk.Button(nav,text='Prima',command=lambda:go_to(0)).pack(side='left')
    ttk.Button(nav,text='Precedente',command=lambda:navigate(-1)).pack(side='left',padx=3)
    ttk.Label(nav,text='Pagina').pack(side='left',padx=(8,4))
    entry=ttk.Entry(nav,textvariable=page_number,width=6); entry.pack(side='left')
    entry.bind('<Return>',jump)
    ttk.Label(nav,textvariable=count).pack(side='left',padx=4)
    ttk.Button(nav,text='Vai',command=jump).pack(side='left',padx=3)
    ttk.Button(nav,text='Successiva',command=lambda:navigate(1)).pack(side='left',padx=3)
    ttk.Button(nav,text='Ultima',command=lambda:go_to(len(doc)-1)).pack(side='left')
    tools=ttk.Frame(top); tools.pack(fill='x')
    ttk.Button(tools,text='In basso a destra',command=preset).pack(side='left')
    ttk.Button(tools,text='In basso a sinistra',command=lambda:preset('bl')).pack(side='left',padx=3)
    ttk.Button(tools,text='In alto a destra',command=lambda:preset('tr')).pack(side='left',padx=3)
    ttk.Button(tools,text='In alto a sinistra',command=lambda:preset('tl')).pack(side='left',padx=3)
    zoom_bar=ttk.Frame(top); zoom_bar.pack(fill='x',pady=4)
    def set_zoom(value):
        value=max(50,min(400,value)); zoom.set(value); safe_render(state['index'])
    ttk.Button(zoom_bar,text='Zoom −',command=lambda:set_zoom(zoom.get()-25)).pack(side='left')
    ttk.Button(zoom_bar,text='Zoom +',command=lambda:set_zoom(zoom.get()+25)).pack(side='left',padx=4)
    ttk.Button(zoom_bar,text='200%',command=lambda:set_zoom(200)).pack(side='left')
    ttk.Button(zoom_bar,text='400%',command=lambda:set_zoom(400)).pack(side='left',padx=4)
    ttk.Label(zoom_bar,textvariable=zoom_label).pack(side='left',padx=4)
    def wheel(e):
        if e.delta: cv.yview_scroll(-max(1,abs(e.delta)//120)*3 if e.delta>0 else max(1,abs(e.delta)//120)*3,'units')
        return 'break'
    cv.bind('<MouseWheel>',wheel); cv.bind('<Button-4>',lambda e:(cv.yview_scroll(-3,'units'),'break')[1]); cv.bind('<Button-5>',lambda e:(cv.yview_scroll(3,'units'),'break')[1])
    def fit():
        set_zoom(100)
    ttk.Button(tools,text='Adatta pagina / azzera riquadro',command=fit).pack(side='left',padx=8)
    ttk.Button(bar,text='Annulla',command=d.destroy).pack(side='right',padx=5)
    ok=ttk.Button(bar,text='Conferma posizione',command=accept,state='disabled'); ok.pack(side='right')
    cv.bind('<ButtonPress-1>',press); cv.bind('<B1-Motion>',drag); cv.bind('<ButtonRelease-1>',release)
    d.bind('<Alt-Left>',lambda e:navigate(-1)); d.bind('<Alt-Right>',lambda e:navigate(1))
    d.bind('<Control-plus>',lambda e:set_zoom(zoom.get()+25)); d.bind('<Control-minus>',lambda e:set_zoom(zoom.get()-25))
    d.bind('<Control-Key-0>',lambda e:set_zoom(100))
    d.bind('<Escape>',lambda e:d.destroy())
    page_number.trace_add('write',page_changed)
    d.update_idletasks(); area.refresh(); d.update_idletasks(); safe_render()
    try: parent.wait_window(d)
    finally:
        clear_render(); doc.close()
    return result['value']
