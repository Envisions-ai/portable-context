import re,sqlite3
from retrieval import terms
def init(c):
 c.execute("CREATE TABLE IF NOT EXISTS supersession(old_id TEXT PRIMARY KEY,new_id TEXT NOT NULL)")
def inspect(c,project,audience,body):
 norm=lambda s:' '.join(s.casefold().split())
 q=terms(body);out=[]
 for r in c.execute("SELECT * FROM memory WHERE project=? AND audience=?",(project,audience)):
  t=terms(r['body']);similarity=len(q&t)/max(1,len(q|t))
  if norm(body)==norm(r['body']):kind='duplicate'
  elif similarity>=0.5:kind='review_overlap'
  else:continue
  out.append({'id':r['id'],'kind':kind,'similarity':similarity,'body':r['body']})
 return out
def supersede(c,old,new):
 init(c)
 with c:
  c.execute('BEGIN IMMEDIATE')
  a=c.execute('SELECT * FROM memory WHERE id=?',(old,)).fetchone()
  b=c.execute('SELECT * FROM memory WHERE id=?',(new,)).fetchone()
  if not a or not b or old==new or (a['project'],a['audience'])!=(b['project'],b['audience']):raise ValueError('Invalid replacement')
  seen={old};cur=new
  while cur:
   if cur in seen:raise ValueError('Cycle')
   seen.add(cur)
   r=c.execute('SELECT new_id FROM supersession WHERE old_id=?',(cur,)).fetchone()
   cur=r[0] if r else None
  c.execute('INSERT INTO supersession VALUES(?,?)',(old,new))
def test():
 from context import add
 from retrieval import retrieve
 c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
 c.execute("CREATE TABLE memory(id TEXT PRIMARY KEY, project TEXT, kind TEXT, body TEXT, audience TEXT, created TEXT)")
 for p,b in [('p','solver uses fixed mesh'),('p','solver uses adaptive mesh'),('q','solver uses fixed mesh')]:add(c,p,'decision',b,'local')
 a,b,d=[r[0] for r in c.execute('SELECT id FROM memory ORDER BY rowid')]
 assert inspect(c,'p','local','solver uses fixed mesh')[0]['kind']=='duplicate'
 assert len(inspect(c,'p','local','solver uses fixed mesh'))==2
 supersede(c,a,b)
 for x,y in [(b,a),(b,d)]:
  try:supersede(c,x,y)
  except ValueError:pass
  else:raise AssertionError('invalid replacement accepted')
 assert len(retrieve(c,'p','solver','local')['records'])==1
 assert c.execute('SELECT count(*) FROM memory').fetchone()[0]==3
 print('PASS: duplicate, overlap, scope, cycle rejection, active retrieval, history preservation')
if __name__=='__main__':
 import argparse,json
 from context import db
 p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
 s.add_parser('test')
 a=s.add_parser('inspect');a.add_argument('project');a.add_argument('audience');a.add_argument('body')
 a=s.add_parser('supersede');a.add_argument('old');a.add_argument('new')
 x=p.parse_args()
 if x.cmd=='test':test()
 elif x.cmd=='inspect':print(json.dumps(inspect(db(),x.project,x.audience,x.body),indent=2))
 else:supersede(db(),x.old,x.new)

