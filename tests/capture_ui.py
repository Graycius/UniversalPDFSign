"""Capture actual Tk windows in CI, using only clearly labelled fictitious test data."""
import tkinter as tk
from unittest.mock import patch
from pathlib import Path
from PIL import ImageGrab
from app import App
def capture():
    root=tk.Tk()
    try:
        with patch.object(App,'scan'),patch.object(App,'watch_cards'):
            app=App(root); root.geometry('1000x720+0+0')
            app.status.set('Dimostrazione UI — nessun dispositivo reale')
            app.card_status.set('Dati dimostrativi — nessuna smart card collegata')
            out=Path('ui-screenshots'); out.mkdir(exist_ok=True)
            def snap(name):
                root.update_idletasks(); root.update(); root.update_idletasks()
                x,y=root.winfo_rootx(),root.winfo_rooty()
                ImageGrab.grab(bbox=(x,y,x+root.winfo_width(),y+root.winfo_height())).save(out/(name+'.png'))
            snap('01-home')
            app.navigate('sign'); app.set_files(['C:/Esempio/Documento dimostrativo.pdf']); snap('02-documenti')
            app.show_step(1)
            app.rows=[{'cert':{'subject':'CERTIFICATO DIMOSTRATIVO','expires':'2027-01-01'},'provider':'Windows CNG'}]
            app.tree.insert('','end',iid='0',values=('DEMO','CNG','CERTIFICATO DIMOSTRATIVO','DEMO','2027-01-01')); app.tree.selection_set('0'); app.update_ui()
            snap('03-certificato'); app.show_step(2); snap('04-conferma')
            app.navigate('verify'); snap('05-verifica'); app.navigate('devices'); snap('06-dispositivi'); app.navigate('help'); snap('07-guida')
            root.geometry('640x420+0+0'); app.navigate('home'); snap('08-home-compatta')
    finally: root.destroy()
if __name__=='__main__': capture()
