"""Local owner workspace for Portable Context and stackable harnesses."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import subprocess,sys,json
from contextlib import closing
import stack_bridge as bridge
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'workspace'
def main(test=False):
 root=tk.Tk();root.title('Portable Context');root.geometry('900x680')
 if test:root.withdraw()
 f=ttk.Frame(root,padding=20);f.pack(fill='both',expand=True)
 ttk.Label(f,text='Portable Context',font=('Segoe UI',22,'bold')).pack(anchor='w')
 ttk.Label(f,text='Your context, your tools. Local preview — no built-in live model or database encryption.').pack(anchor='w')
 DATA.mkdir(exist_ok=True)
 ledger=DATA/'stacks.db';context_db=ROOT/'context.db'
 run=tk.StringVar();stage=tk.StringVar();state=tk.StringVar(value='Choose a manifest to start a stack.')
 def guard(fn):
  try:fn()
  except Exception as e:messagebox.showerror('Action blocked',str(e))
 def render():
  with closing(bridge.db(ledger)) as c: rows=bridge.status(c,run.get())
  listing.delete(*listing.get_children())
  for s in rows:listing.insert('','end',iid=s['stage'],values=(s['stage'],', '.join(s['agents']),', '.join(s['depends_on']) or '—',s['state']))
  state.set('Stack '+run.get()[:12]+' · '+str(sum(s['state']=='approved' for s in rows))+'/'+str(len(rows))+' approved')
 def create():
  p=filedialog.askopenfilename(initialdir=ROOT,filetypes=[('Stack manifest','*.json')])
  if not p:return
  with closing(bridge.db(ledger)) as c:run.set(bridge.create(c,bridge.load(p)))
  render()
 def select(_=None):
  if listing.selection():stage.set(listing.selection()[0])
 def checkout():
  if not stage.get():raise ValueError('Select a harness stage.')
  p=filedialog.asksaveasfilename(defaultextension='.json',initialfile=stage.get()+'.input.json')
  if not p:return
  if not messagebox.askyesno('Review destination','Save the selected context and approved parent results as a plaintext file? Share it only with the intended harness.'):return
  with closing(bridge.db(ledger)) as c: bridge.save(p,bridge.checkout(c,run.get(),stage.get(),context_db if context_db.exists() else None))
  render()
 def submit():
  p=filedialog.askopenfilename(filetypes=[('Harness result','*.json')])
  if not p:return
  v=bridge.load(p)
  if v.get('run')!=run.get():raise ValueError('Result belongs to another stack.')
  with closing(bridge.db(ledger)) as c:bridge.submit(c,v)
  render()
 def review():
  if not stage.get():raise ValueError('Select a stage.')
  with closing(bridge.db(ledger)) as c:
   r=bridge.row(c,run.get(),stage.get())
   if not r or r['state']!='pending':raise ValueError('No pending result.')
   v=json.loads(r['output']);k=bridge.digest(v)
  w=tk.Toplevel(root);w.title('Review exact result: '+stage.get());w.geometry('750x530')
  text=tk.Text(w,wrap='word');text.pack(fill='both',expand=True);text.insert('1.0',json.dumps(v,indent=2,ensure_ascii=False));text.configure(state='disabled')
  ttk.Label(w,text='Approval allows the explicitly declared downstream harnesses to receive these results.').pack()
  def act(allow):
   with closing(bridge.db(ledger)) as c:bridge.review(c,v['run'],v['stage'],k,allow,context_db if context_db.exists() else None)
   w.destroy();render()
  ttk.Button(w,text='Approve handoff',command=lambda:guard(lambda:act(True))).pack(side='left',padx=8)
  ttk.Button(w,text='Reject',command=lambda:guard(lambda:act(False))).pack(side='left',padx=8)
 def context_window():subprocess.Popen([sys.executable,str(ROOT/'interface.py')],cwd=ROOT)
 row=ttk.Frame(f);row.pack(fill='x',pady=14)
 ttk.Button(row,text='Open context workspace',command=context_window).pack(side='left',padx=3)
 ttk.Button(f,text='Agent stack inside harness',command=lambda:subprocess.Popen([sys.executable,str(ROOT/'nested_ui.py')],cwd=ROOT)).pack(anchor='w')
 ttk.Button(row,text='New harness stack',command=lambda:guard(create)).pack(side='left',padx=3)
 ttk.Entry(row,textvariable=run,width=35).pack(side='left',padx=3)
 ttk.Button(row,text='Open stack',command=lambda:guard(render)).pack(side='left',padx=3)
 listing=ttk.Treeview(f,columns=('stage','agents','dependencies','state'),show='headings')
 for n,w in [('stage',150),('agents',200),('dependencies',180),('state',120)]:listing.heading(n,text=n.title());listing.column(n,width=w)
 listing.pack(fill='both',expand=True);listing.bind('<<TreeviewSelect>>',select)
 bar=ttk.Frame(f);bar.pack(fill='x',pady=12)
 for title,fn in [('Export stage input',checkout),('Import result',submit),('Review result',review)]:ttk.Button(bar,text=title,command=lambda fn=fn:guard(fn)).pack(side='left',padx=4)
 ttk.Label(f,textvariable=state).pack(anchor='w')
 ttk.Label(f,text='Envisions · Product concept and architecture · AI-assisted implementation').pack(anchor='w',pady=8)
 if test:
  root.update_idletasks();assert listing.winfo_exists() and root.title()=='Portable Context';root.destroy();print('PASS: Tk application starts and renders controls')
 else:root.mainloop()
if __name__=='__main__':main('--test' in sys.argv)

