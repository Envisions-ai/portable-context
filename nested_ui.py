"""Nested owner workspace. Agents are independent nodes inside one harness."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from contextlib import closing
import json,sys
import nested_agent_stack as n, stack_bridge as b
ROOT=Path(__file__).resolve().parent
def main(test=False):
 root=tk.Tk();root.title('Agent stack inside harness');root.geometry('850x620')
 if test:root.withdraw()
 base=ROOT/'workspace';base.mkdir(exist_ok=True);ledger=base/'inner-stacks.db'
 f=ttk.Frame(root,padding=20);f.pack(fill='both',expand=True)
 ttk.Label(f,text='Agent stack inside a harness',font=('Segoe UI',20,'bold')).pack(anchor='w')
 ttk.Label(f,text='Each agent receives its own selected context and approved dependencies.').pack(anchor='w')
 run=tk.StringVar();state=tk.StringVar(value='Start with an exported outer harness input and inner agent manifest.')
 def guard(fn):
  try:fn()
  except Exception as e:messagebox.showerror('Action blocked',str(e))
 def render():
  with closing(n.db(ledger)) as c:rows=n.status(c,run.get())
  tree.delete(*tree.get_children())
  for r in rows:tree.insert('','end',iid=r['agent'],values=(r['agent'],', '.join(r['depends_on']) or '—',r['state']))
  state.set(f"{sum(r['state']=='approved' for r in rows)}/{len(rows)} approved")
 def create():
  p=filedialog.askopenfilename(title='Select outer harness input',filetypes=[('JSON','*.json')])
  if not p:return
  s=filedialog.askopenfilename(title='Select inner agent manifest',initialdir=ROOT,filetypes=[('JSON','*.json')])
  if not s:return
  with closing(n.db(ledger)) as c:run.set(n.create(c,b.load(p),b.load(s)))
  render()
 def selected():
  if not tree.selection():raise ValueError('Select an agent')
  return tree.selection()[0]
 def checkout():
  a=selected();p=filedialog.asksaveasfilename(defaultextension='.json',initialfile=a+'.input.json')
  if not p or not messagebox.askyesno('Export plaintext','Export selected context as plaintext?'):return
  with closing(n.db(ledger)) as c:b.save(p,n.checkout(c,run.get(),a))
  render()
 def capture():
  import grounded_evidence as g
  a=selected()
  if not messagebox.askyesno('Capture exact evidence','Capture only scoped source records and approved evidence from dependencies, without model rewriting? Result will be pending review.'):return
  with closing(n.db(ledger)) as c:
   p=n.checkout(c,run.get(),a);n.submit(c,g.result(p))
  render()
 def submit():
  p=filedialog.askopenfilename(filetypes=[('JSON','*.json')])
  if not p:return
  v=b.load(p)
  if v['run']!=run.get():raise ValueError('Wrong inner stack')
  with closing(n.db(ledger)) as c:n.submit(c,v)
  render()
 def review():
  a=selected()
  with closing(n.db(ledger)) as c:
   r=n.step(c,run.get(),a)
   if not r or r['state']!='pending':raise ValueError('No pending result')
   v=json.loads(r['output']);d=b.digest(v)
  w=tk.Toplevel(root);w.title('Review inner result');w.geometry('720x520')
  box=tk.Text(w,wrap='word');box.pack(fill='both',expand=True);box.insert('1.0',json.dumps(v,indent=2,ensure_ascii=False));box.configure(state='disabled')
  def decision(ok):
   with closing(n.db(ledger)) as c:n.review(c,v['run'],v['stage'],d,ok)
   w.destroy();render()
  ttk.Button(w,text='Approve',command=lambda:guard(lambda:decision(True))).pack(side='left')
  ttk.Button(w,text='Reject',command=lambda:guard(lambda:decision(False))).pack(side='left')
 def assemble():
  p=filedialog.asksaveasfilename(defaultextension='.json',initialfile='harness-result.json')
  if not p:return
  with closing(n.db(ledger)) as c:b.save(p,n.assemble(c,run.get()))
  messagebox.showinfo('Harness result','Designated exports only. Import into outer harness stack for separate review.')
 bar=ttk.Frame(f);bar.pack(fill='x',pady=12)
 ttk.Button(bar,text='New inner stack',command=lambda:guard(create)).pack(side='left');ttk.Entry(bar,textvariable=run,width=45).pack(side='left',padx=5);ttk.Button(bar,text='Open',command=lambda:guard(render)).pack(side='left')
 tree=ttk.Treeview(f,columns=('agent','dependencies','state'),show='headings')
 for x in ('agent','dependencies','state'):tree.heading(x,text=x.title())
 tree.pack(fill='both',expand=True)
 bar=ttk.Frame(f);bar.pack(fill='x',pady=10)
 for t,fn in [('Export agent input',checkout),('Import result',submit),('Capture evidence',capture),('Review',review),('Assemble harness export',assemble)]:ttk.Button(bar,text=t,command=lambda fn=fn:guard(fn)).pack(side='left',padx=3)
 ttk.Label(f,textvariable=state).pack(anchor='w')
 if test:root.update_idletasks();assert tree.winfo_exists();root.destroy();print('PASS: nested UI starts')
 else:root.mainloop()
if __name__=='__main__':main('--test' in sys.argv)

