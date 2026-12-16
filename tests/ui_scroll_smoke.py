"""Real Tk smoke tests, run under a virtual X display in CI."""
import hashlib,io,tempfile,unittest,tkinter as tk
from pathlib import Path
from unittest.mock import patch
from tkinter import ttk
from reportlab.pdfgen import canvas
from scroll_ui import ScrollArea
from app import App
import preview

def walk(w):
    yield w
    for ch in w.winfo_children(): yield from walk(ch)

class ScrollUI(unittest.TestCase):
    def setUp(self):
        self.root=tk.Tk(); self.root.geometry('640x420'); self.callback_errors=[]
        self.root.report_callback_exception=lambda exc,value,tb:self.callback_errors.append(str(value))
    def tearDown(self):
        try:
            for timer in self.root.tk.splitlist(self.root.tk.call('after','info')):
                self.root.after_cancel(timer)
            self.root.destroy()
        except tk.TclError: pass # a test can exercise ordinary App.close()
        self.assertEqual(self.callback_errors,[],self.callback_errors)
    def layout(self):
        self.root.update_idletasks(); self.root.update(); self.root.update_idletasks()
    def test_scroll_and_focus(self):
        area=ScrollArea(self.root); area.pack(fill='both',expand=True)
        for i in range(35): ttk.Label(area.content,text='Row '+str(i),width=110).pack()
        end=ttk.Button(area.content,text='Final'); end.pack()
        self.layout()
        self.assertLess(area.canvas.yview()[1],1.0); self.assertLess(area.canvas.xview()[1],1.0)
        area.canvas.yview_moveto(1); self.layout()
        self.assertAlmostEqual(area.canvas.yview()[1],1)
        self.assertLessEqual(end.winfo_rooty()+end.winfo_height(),area.canvas.winfo_rooty()+area.canvas.winfo_height()+1)
        area.canvas.yview_moveto(0); self.layout()
        area.reveal(end); self.layout()
        self.assertGreater(area.canvas.yview()[0],0)
    def test_main_small_window(self):
        with patch.object(App,'scan'),patch.object(App,'watch_cards'):
            app=App(self.root)
            self.root.geometry('640x420'); self.layout()
            app.navigate('sign'); app.show_step(2); self.layout()
            btn=app.next_button
            app.scroll.canvas.yview_moveto(1); app.scroll.canvas.xview_moveto(1); self.layout()
            top=self.root.winfo_rooty(); bottom=top+self.root.winfo_height()
            self.assertTrue(btn.winfo_ismapped())
            self.assertGreaterEqual(btn.winfo_rooty(),top-1)
            self.assertLessEqual(btn.winfo_rooty()+btn.winfo_height(),bottom+1)
    def test_keyboard_navigation(self):
        with patch.object(App,'scan'),patch.object(App,'watch_cards'):
            app=App(self.root); self.layout()
            self.root.focus_force(); self.layout()
            self.root.event_generate('<Control-Key-2>'); self.layout()
            self.assertEqual(app.tabs.select(),str(app.pages['verify'][0]))
            self.root.event_generate('<Control-Key-3>'); self.layout()
            self.assertEqual(app.tabs.select(),str(app.pages['devices'][0]))
    def test_guided_signing_and_advanced(self):
        with patch.object(App,'scan'),patch.object(App,'watch_cards'):
            app=App(self.root); self.layout()
            self.assertEqual(app.tabs.select(),str(app.pages['home'][0]))
            app.navigate('sign'); self.layout()
            self.assertEqual(app.step,0)
            self.assertEqual(str(app.next_button.cget('state')),'disabled')
            app.set_files(['example.pdf']); app.next_step(); self.layout()
            self.assertEqual(app.step,1)
            self.assertEqual(str(app.next_button.cget('state')),'disabled')
            app.rows=[{'cert':{'subject':'Test','expires':'2027-01-01'},'provider':'Windows CNG'}]
            app.tree.insert('','end',iid='0',values=('Windows','CNG','Test','Test','2027-01-01'))
            app.tree.selection_set('0'); app.update_ui(); app.next_step(); self.layout()
            self.assertEqual(app.step,2)
            self.assertEqual(str(app.next_button.cget('state')),'normal')
            self.assertEqual(app.tsa_entry.winfo_ismapped(),0)
            app.toggle_sign_advanced(True); self.layout()
            self.assertTrue(app.tsa_entry.winfo_ismapped())
            app.profile.set('B-T')
            self.assertEqual(str(app.tsa_entry.cget('state')),'normal')
            app.busy=True; app.set_buttons()
            self.assertEqual(str(app.next_button.cget('state')),'disabled')
            app.busy=False; app.set_buttons()
            self.assertEqual(str(app.next_button.cget('state')),'normal')
            app.show_step(0); self.layout()
            self.assertEqual(str(app.back_button.cget('state')),'disabled')
    def test_offline_verify_does_not_authorise_network(self):
        with patch.object(App,'scan'),patch.object(App,'watch_cards'):
            app=App(self.root); app.verify_mode.set('offline'); app.sync_verify_mode()
            app.online.set(True); app.roots=['some.pem']; requests=[]
            with patch('app.filedialog.askopenfilename',return_value='example.pdf'),patch('app.worker',side_effect=lambda r:requests.append(r) or []),patch.object(app,'run',side_effect=lambda fn,done:done(fn())):
                app.start_verify()
            self.assertEqual(requests,[{'command':'verify','source':'example.pdf','roots':[],'online':False}])
    def test_pcsc_error_enables_repair(self):
        from card_detection import pcsc_error
        with patch.object(App,'scan'),patch.object(App,'watch_cards'):
            app=App(self.root); self.layout()
            app.card_update(pcsc_error(0x8010001d)); self.layout()
            self.assertIn('Smart Card',app.card_status.get())
            self.assertNotIn('0x',app.card_status.get())
            self.assertEqual(app.card_detail.get(),'PC/SC 0x8010001D')
            self.assertTrue(all(str(b.cget('state'))=='normal' for b in app.repair_buttons))
            app.card_update(pcsc_error(0x8010002e))
            self.assertTrue(all(str(b.cget('state'))=='disabled' for b in app.repair_buttons))
    def test_all_disclosures_actual_button(self):
        with patch.object(App,'scan'),patch.object(App,'watch_cards'):
            app=App(self.root); self.root.geometry('640x420')
            for key,page,expected in (
                ('sign','sign',('Profilo PAdES','Ripristina firma standard')),
                ('verify','verify',('Aggiorna liste UE','Importa ancore PEM/DER')),
                ('devices','devices',('Registra DLL','Esporta diagnostica'))):
                app.navigate(page)
                if key=='sign': app.show_step(2)
                self.layout()
                panel=app.disclosures[key]; btn=panel['button']; body=panel['body']
                self.assertFalse(body.winfo_ismapped())
                self.assertIn('Mostra',btn.cget('text'))
                btn.invoke(); self.layout()
                self.assertTrue(body.winfo_ismapped()); self.assertTrue(panel['expanded'].get())
                self.assertIn('Nascondi',btn.cget('text'))
                names=[w.cget('text') for w in walk(body) if isinstance(w,(ttk.Label,ttk.Button))]
                for name in expected: self.assertIn(name,names)
                btn.invoke(); self.layout()
                self.assertFalse(body.winfo_ismapped()); self.assertFalse(panel['expanded'].get())
                self.assertIn('Mostra',btn.cget('text'))
            app.navigate('sign'); app.show_step(2); app.toggle_sign_advanced(True); self.layout()
            app.profile.set('B-T'); app.tsa.set('https://example.test'); app.protected.set(True)
            app.reset_sign_options()
            self.assertEqual(app.profile.get(),'B-B'); self.assertEqual(app.tsa.get(),'')
            self.assertFalse(app.protected.get())
            app.open_sign_trust(); self.layout()
            self.assertTrue(app.disclosures['verify']['body'].winfo_ismapped())
            self.assertEqual(app.tabs.select(),str(app.pages['verify'][0]))
            app.close()
    def test_preview_small_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'three.pdf'
            c=canvas.Canvas(str(src),pagesize=(300,400))
            for i in range(3): c.drawString(20,250,str(i)); c.showPage()
            c.save()
            errors=[]
            def operate():
                dialogs=[w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel)]
                if not dialogs:
                    self.root.after(40,operate); return
                d=dialogs[0]
                try:
                    d.geometry('600x360'); self.layout()
                    area=next(w for w in walk(d) if isinstance(w,ScrollArea))
                    self.assertLess(area.canvas.yview()[1],1)
                    buttons={w.cget('text'):w for w in walk(d) if isinstance(w,ttk.Button)}
                    buttons['Ultima'].invoke(); self.layout()
                    buttons['200%'].invoke(); self.layout()
                    self.assertEqual(str(buttons['Conferma posizione'].cget('state')),'disabled')
                    buttons['Adatta pagina / azzera riquadro'].invoke(); self.layout()
                    buttons['In basso a destra'].invoke(); self.layout()
                    area.canvas.yview_moveto(1); self.layout()
                    b=buttons['Conferma posizione']
                    self.assertEqual(str(b.cget('state')),'normal')
                    self.assertLessEqual(b.winfo_rooty()+b.winfo_height(),area.canvas.winfo_rooty()+area.canvas.winfo_height()+1)
                    b.invoke()
                except Exception as e:
                    errors.append(e); d.destroy()
            self.root.after(120,operate)
            pos=preview.select_position(self.root,src,hashlib.sha256(src.read_bytes()).hexdigest())
            if errors: raise errors[0]
            self.assertIsNotNone(pos); self.assertEqual(pos[0],2)

if __name__=='__main__': unittest.main(verbosity=2)
