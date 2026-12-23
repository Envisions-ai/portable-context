"""Owner-side agent DAG inside a harness; outer stack stays a separate layer."""
import argparse,json,sqlite3
from contextlib import closing
import stack_bridge as b

def db(path):
 c=sqlite3.connect(path,timeout=10);c.row_factory=sqlite3.Row
 c.executescript("""
 CREATE TABLE IF NOT EXISTS inner_runs(id TEXT PRIMARY KEY,outer_input TEXT NOT NULL,spec TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS inner_steps(run TEXT NOT NULL,agent TEXT NOT NULL,state TEXT NOT NULL,input TEXT NOT NULL,output TEXT,PRIMARY KEY(run,agent));
 """);return c
def validate(p,spec):
 if not isinstance(p,dict) or p.get('schema')!='harness-handoff/1' or b.digest({k:v for k,v in p.items() if k!='input_digest'})!=p.get('input_digest'):raise ValueError('invalid outer input')
 if set(spec)!={'agents','exports'} or not isinstance(spec['agents'],list) or not 1<=len(spec['agents'])<=16 or not isinstance(spec['exports'],dict) or set(spec['exports'])!=set(p['agents']):raise ValueError('outer export contract')
 rows={r['id'] for r in p['context']['records']};parents={x['stage'] for x in p['parents']};nodes={}
 for n in spec['agents']:
  if set(n)-{'grounded','parent_results'}!={'id','depends_on','record_ids','parent_harnesses','budget'} or type(n.get('grounded',False)) is not bool:raise ValueError('invalid inner agent contract')
  k=b.ident(n['id'])
  if k in nodes or type(n['budget'])!=int or not 512<=n['budget']<=1000000:raise ValueError('agent duplicate or invalid budget')
  for field in ('depends_on','record_ids','parent_harnesses'):
   if not isinstance(n[field],list) or any(not isinstance(x,str) for x in n[field]) or len(set(n[field]))!=len(n[field]):raise ValueError('invalid scope or duplicate')
  if not set(n['record_ids'])<=rows or not set(n['parent_harnesses'])<=parents:raise ValueError('cannot expand outer scope')
  if 'parent_results' in n:
   pr=n['parent_results'];actual={x['stage']:set(x['results']) for x in p['parents']}
   if not isinstance(pr,dict) or set(pr)!=set(n['parent_harnesses']):raise ValueError('parent result scope must name every declared parent')
   for stage,keys in pr.items():
    if not isinstance(keys,list) or not keys or any(not isinstance(x,str) for x in keys) or len(keys)!=len(set(keys)) or not set(keys)<=actual[stage]:raise ValueError('unknown, empty or excessive parent result scope')
  nodes[k]=n
 if not set(spec['exports'].values())<=set(nodes):raise ValueError('unknown exported agent')
 if p.get('grounded') and any(not nodes[a].get('grounded') for a in spec['exports'].values()):raise ValueError('grounded outer stage requires grounded export agents')
 done=set()
 while len(done)<len(nodes):
  ready={k for k,n in nodes.items() if k not in done and set(n['depends_on'])<=done}
  if not ready:raise ValueError('inner cycle or missing dependency')
  done|=ready
 return nodes
def create(c,p,spec):
 validate(p,spec);run=b.digest({'outer_input':p['input_digest'],'inner_spec':spec})
 with c:c.execute('INSERT OR IGNORE INTO inner_runs VALUES(?,?,?)',(run,b.enc(p).decode(),b.enc(spec).decode()))
 return run
def info(c,run):
 r=c.execute('SELECT outer_input,spec FROM inner_runs WHERE id=?',(run,)).fetchone()
 if not r:raise ValueError('unknown inner run')
 p,s=json.loads(r[0]),json.loads(r[1]);return p,s,validate(p,s)
def step(c,run,agent):return c.execute('SELECT * FROM inner_steps WHERE run=? AND agent=?',(run,agent)).fetchone()
def checkout(c,run,agent):
 p,s,nodes=info(c,run);n=nodes.get(agent)
 if not n:raise ValueError('unknown agent')
 with c:
  c.execute('BEGIN IMMEDIATE')
  old=step(c,run,agent)
  if old:
   if old['state']!='checked_out':raise ValueError('already submitted or reviewed')
   return json.loads(old['input'])
  parents=[]
  for x in p['parents']:
   if x['stage'] not in n['parent_harnesses']:continue
   results=x['results']
   if 'parent_results' in n:results={k:results[k] for k in n['parent_results'][x['stage']]}
   parents.append({**x,'stage':'outer:'+x['stage'],'results':results})
  for dep in n['depends_on']:
   q=step(c,run,dep)
   if not q or q['state']!='approved':raise ValueError('agent dependency not approved: '+dep)
   v=json.loads(q['output'])
   from grounded_evidence import verify
   verify(json.loads(q['input']),v,nodes[dep].get('grounded',False))
   parents.append({'stage':'inner:'+dep,'digest':b.digest(v),'results':v['results']})
  context={**p['context'],'records':[r for r in p['context']['records'] if r['id'] in n['record_ids']]}
  body={'schema':'harness-handoff/1','run':run,'project':p['project'],'stage':agent,'objective':p['objective'],'agents':[agent],'context':context,'parents':parents}
  if n.get('grounded'):body['grounded']=True
  out={**body,'input_digest':b.digest(body)}
  if len(b.enc(out))>n['budget']:raise ValueError('inner agent context exceeds budget')
  c.execute('INSERT INTO inner_steps VALUES(?,?,?,?,NULL)',(run,agent,'checked_out',b.enc(out).decode()))
  return out
def submit(c,v):
 if set(v)!={'schema','run','project','stage','input_digest','results'} or v['schema']!='harness-result/1':raise ValueError('invalid agent result')
 p,s,nodes=info(c,v['run']);a=v['stage']
 if a not in nodes or v['project']!=p['project'] or not isinstance(v['results'],dict) or set(v['results'])!={a}:raise ValueError('agent identity mismatch')
 text=v['results'][a]
 if not isinstance(text,str) or not text.strip() or len(text)>16000 or len(b.enc(v))>nodes[a]['budget']:raise ValueError('agent result budget')
 with c:
  c.execute('BEGIN IMMEDIATE')
  r=step(c,v['run'],a)
  if not r or r['state']!='checked_out' or json.loads(r['input'])['input_digest']!=v['input_digest']:raise ValueError('agent input stale or submitted')
  from grounded_evidence import verify
  verify(json.loads(r['input']),v,nodes[a].get('grounded',False))
  c.execute("UPDATE inner_steps SET state='pending',output=? WHERE run=? AND agent=?",(b.enc(v).decode(),v['run'],a))
 return b.digest(v)
def review(c,run,agent,k,approve):
 with c:
  c.execute('BEGIN IMMEDIATE')
  p=step(c,run,agent)
  if not p or p['state']!='pending' or b.digest(json.loads(p['output']))!=k:raise ValueError('no matching pending agent output')
  if approve:
   from grounded_evidence import verify
   _,_,nodes=info(c,run)
   verify(json.loads(p['input']),json.loads(p['output']),nodes[agent].get('grounded',False))
  c.execute('UPDATE inner_steps SET state=? WHERE run=? AND agent=?',('approved' if approve else 'rejected',run,agent))
def assemble(c,run):
 p,s,nodes=info(c,run);out={}
 for a in nodes:
  q=step(c,run,a)
  if not q or q['state']!='approved':raise ValueError('inner stack not complete')
  from grounded_evidence import verify
  v=json.loads(q['output']);verify(json.loads(q['input']),v,nodes[a].get('grounded',False))
  out[a]=v['results'][a]
 # Only designated outputs, not raw agent logs or internal context, cross the outer boundary.
 return {'schema':'harness-result/1','run':p['run'],'project':p['project'],'stage':p['stage'],'input_digest':p['input_digest'],'results':{k:out[a] for k,a in s['exports'].items()}}
def status(c,run):
 p,s,nodes=info(c,run);out=[]
 for k,n in nodes.items():
  q=step(c,run,k);out.append({'agent':k,'depends_on':n['depends_on'],'state':q['state'] if q else 'waiting','digest':b.digest(json.loads(q['output'])) if q and q['output'] else None})
 return out
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',required=True);s=p.add_subparsers(dest='cmd',required=True)
 a=s.add_parser('create');a.add_argument('outer_input');a.add_argument('spec')
 a=s.add_parser('checkout');a.add_argument('run');a.add_argument('agent');a.add_argument('output')
 a=s.add_parser('submit');a.add_argument('result')
 for cmd in ('approve','reject','inspect'):
  a=s.add_parser(cmd);a.add_argument('run');a.add_argument('agent')
  if cmd!='inspect':a.add_argument('digest')
 a=s.add_parser('assemble');a.add_argument('run');a.add_argument('output')
 a=s.add_parser('status');a.add_argument('run')
 x=p.parse_args()
 with closing(db(x.db)) as c:
  if x.cmd=='create':print(create(c,b.load(x.outer_input),b.load(x.spec)))
  elif x.cmd=='checkout':b.save(x.output,checkout(c,x.run,x.agent));print('checked out')
  elif x.cmd=='submit':print(submit(c,b.load(x.result)))
  elif x.cmd in ('approve','reject'):review(c,x.run,x.agent,x.digest,x.cmd=='approve');print(x.cmd)
  elif x.cmd=='inspect':
   r=step(c,x.run,x.agent)
   if not r or not r['output']:raise ValueError('no result')
   print(json.dumps(json.loads(r['output']),indent=2))
  elif x.cmd=='assemble':b.save(x.output,assemble(c,x.run));print('assembled; next submit to outer bridge')
  else:print(json.dumps(status(c,x.run),indent=2))
if __name__=='__main__':main()

