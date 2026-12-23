import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import json
from context import db,add
from retrieval import retrieve as select
root=tk.Tk()
root.title('Portable Context')
root.geometry('850x680')
c=db()
frame=ttk.Frame(root,padding=20);frame.pack(fill='both',expand=True)
fields={}
for name,default in [('Project','General'),('Kind','decision'),('Audience','local'),('Objective','')]:
 ttk.Label(frame,text=name).pack(anchor='w')
 v=tk.StringVar(value=default);fields[name]=v
 ttk.Entry(frame,textvariable=v).pack(fill='x',pady=4)
ttk.Label(frame,text='Context to store').pack(anchor='w')
body=tk.Text(frame,height=5);body.pack(fill='x')
ttk.Label(frame,text='Context preview (review before sharing)').pack(anchor='w')
preview=tk.Text(frame,height=14);preview.pack(fill='both',expand=True)
def save():
 if not body.get('1.0','end').strip(): return
 add(c,fields['Project'].get(),fields['Kind'].get(),body.get('1.0','end').strip(),fields['Audience'].get())
 body.delete('1.0','end');messagebox.showinfo('Saved','Stored locally')
def retrieve():
 out=select(c,fields['Project'].get(),fields['Objective'].get(),fields['Audience'].get(),12000)
 preview.delete('1.0','end');preview.insert('1.0',json.dumps(out,indent=2,ensure_ascii=False))
def export():
 data=preview.get('1.0','end').strip()
 if not data:return
 try:json.loads(data)
 except ValueError:messagebox.showerror('Invalid','Preview is not valid JSON');return
 if not messagebox.askyesno('Export','Save the displayed context to a plaintext file?'):return
 path=filedialog.asksaveasfilename(defaultextension='.json')
 if path:
  with open(path,'w',encoding='utf-8') as f:f.write(data)
bar=ttk.Frame(frame);bar.pack(fill='x',pady=8)
for title,fn in [('Save locally',save),('Retrieve context',retrieve),('Export preview',export)]:
 ttk.Button(bar,text=title,command=fn).pack(side='left',padx=4)
def secure_export():
 from tkinter import simpledialog
 from secure_package import encrypt
 data=preview.get('1.0','end').strip()
 if not data:return
 pw=simpledialog.askstring('Encryption','Password (12+ characters)',show='*')
 if not pw:return
 confirm=simpledialog.askstring('Encryption','Confirm password',show='*')
 if pw!=confirm:messagebox.showerror('Error','Passwords differ');return
 try:blob=encrypt(data.encode(),pw)
 except Exception as e:messagebox.showerror('Error',str(e));return
 path=filedialog.asksaveasfilename(defaultextension='.pcx')
 if path:
  with open(path,'wb') as f:f.write(blob)
def secure_open():
 from tkinter import simpledialog
 from secure_package import decrypt
 path=filedialog.askopenfilename(filetypes=[('Encrypted context','*.pcx')])
 if not path:return
 pw=simpledialog.askstring('Decryption','Password',show='*')
 if not pw:return
 try:
  with open(path,'rb') as f:data=decrypt(f.read(),pw).decode()
  json.loads(data)
 except Exception:messagebox.showerror('Error','Cannot authenticate or read package');return
 preview.delete('1.0','end');preview.insert('1.0',data)
ttk.Button(bar,text='Encrypted export',command=secure_export).pack(side='left',padx=4)
ttk.Button(bar,text='Open encrypted',command=secure_open).pack(side='left',padx=4)
def compact_preview():
 from compression import compact
 try:
  out=compact(c,fields['Project'].get(),fields['Objective'].get(),fields['Audience'].get())
  preview.delete('1.0','end');preview.insert('1.0',json.dumps(out,ensure_ascii=False,separators=(',',':')))
 except Exception as e:messagebox.showerror('Error',str(e))
def review_queue():
 from exchange import init,review
 init(c)
 win=tk.Toplevel(root);win.title('Pending agent contributions');win.geometry('700x400')
 items=list(c.execute("SELECT * FROM proposals WHERE status='pending' ORDER BY created"))
 lb=tk.Listbox(win);lb.pack(fill='both',expand=True)
 for r in items:lb.insert('end',r['project']+' | '+r['kind']+' | '+r['body'][:150])
 def action(approve):
  sel=lb.curselection()
  if not sel:return
  r=items[sel[0]]
  if not messagebox.askyesno('Review',r['body']+'\n\n'+('Approve privately?' if approve else 'Reject?')):return
  review(c,r['id'],approve);win.destroy()
 ttk.Button(win,text='Approve',command=lambda:action(True)).pack(side='left')
 ttk.Button(win,text='Reject',command=lambda:action(False)).pack(side='left')
bar2=ttk.Frame(frame);bar2.pack(fill='x')
ttk.Button(bar2,text='Compact preview',command=compact_preview).pack(side='left',padx=4)
ttk.Button(bar2,text='Review contributions',command=review_queue).pack(side='left',padx=4)
root.mainloop()




