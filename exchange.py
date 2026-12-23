import sqlite3,uuid,datetime
from context import db
def init(c):
 c.execute("CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY, project TEXT NOT NULL, audience TEXT NOT NULL, source TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL, status TEXT NOT NULL)")
def propose(c,project,audience,source,kind,body):
 if kind not in ('discovery','decision','progress','dependency','question','correction'):raise ValueError('Invalid kind')
 if not isinstance(body,str) or not 1<=len(body.strip())<=8000:raise ValueError('Invalid body')
 init(c);i=str(uuid.uuid4())
 with c:c.execute("INSERT INTO proposals VALUES(?,?,?,?,?,?,?,?)",(i,project,audience,source,kind,body,datetime.datetime.now(datetime.timezone.utc).isoformat(),'pending'))
 return i
def review(c,i,approve):
 init(c)
 with c:
  r=c.execute("SELECT * FROM proposals WHERE id=? AND status='pending'",(i,)).fetchone()
  if not r:raise ValueError('No pending proposal')
  c.execute("UPDATE proposals SET status=? WHERE id=? AND status='pending'",('approved' if approve else 'rejected',i))
  if approve:c.execute("INSERT INTO memory VALUES(?,?,?,?,?,?)",(i,r['project'],r['kind'],r['body'],'local',r['created']))
def main():
 import argparse,json
 p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
 s.add_parser('list');s.add_parser('test')
 for k in ('approve','reject'):s.add_parser(k).add_argument('id')
 x=p.parse_args()
 if x.cmd=='test':
  c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
  c.execute("CREATE TABLE memory(id TEXT PRIMARY KEY, project TEXT, kind TEXT, body TEXT, audience TEXT, created TEXT)")
  i=propose(c,'p','agent','grant-1','discovery','new fact')
  assert c.execute('SELECT count(*) FROM memory').fetchone()[0]==0
  review(c,i,True)
  assert c.execute('SELECT audience FROM memory').fetchone()[0]=='local'
  try:review(c,i,True)
  except ValueError:pass
  else:raise AssertionError('duplicate approval')
  j=propose(c,'p','agent','grant-1','question','other fact');review(c,j,False)
  assert c.execute('SELECT count(*) FROM memory').fetchone()[0]==1
  print('PASS: pending isolation, private approval, duplicate rejection, rejected proposal exclusion');return
 c=db();init(c)
 if x.cmd=='list':print(json.dumps([dict(r) for r in c.execute("SELECT * FROM proposals WHERE status='pending'")],indent=2))
 else:review(c,x.id,x.cmd=='approve')
if __name__=='__main__':main()

