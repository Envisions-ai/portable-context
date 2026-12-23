import sqlite3,json,argparse,re,uuid,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def db():
 c=sqlite3.connect(ROOT/'context.db')
 c.row_factory=sqlite3.Row
 c.execute("CREATE TABLE IF NOT EXISTS memory(id TEXT PRIMARY KEY, project TEXT, kind TEXT, body TEXT, audience TEXT, created TEXT)")
 return c
def add(c,project,kind,body,audience):
 c.execute("INSERT INTO memory VALUES(?,?,?,?,?,?)",(str(uuid.uuid4()),project,kind,body,audience,datetime.datetime.now(datetime.timezone.utc).isoformat()))
 c.commit()
def select(c,project,objective,audience,budget):
 words=set(re.findall(r'\w+',objective.lower()))
 rows=[dict(r) for r in c.execute("SELECT * FROM memory WHERE project=? AND audience=?",(project,audience))]
 rows.sort(key=lambda r:(len(words & set(re.findall(r'\w+',r['body'].lower()))),r['created']),reverse=True)
 out={'schema':'portable-context/1','project':project,'objective':objective,'records':[]}
 for r in rows:
  if not words.intersection(re.findall(r'\w+',r['body'].lower())): continue
  out['records'].append(r)
  if len(json.dumps(out,ensure_ascii=False).encode())>budget: out['records'].pop()
 return out
def main():
 p=argparse.ArgumentParser()
 s=p.add_subparsers(dest='cmd',required=True)
 a=s.add_parser('add')
 for k in ('project','kind','body'): a.add_argument(k)
 a.add_argument('--audience',default='local')
 a=s.add_parser('export')
 a.add_argument('project');a.add_argument('objective');a.add_argument('--audience',required=True);a.add_argument('--budget',type=int,default=12000);a.add_argument('--output',required=True)
 a=s.add_parser('import')
 a.add_argument('file')
 a=s.add_parser('test')
 x=p.parse_args()
 if x.cmd=='test':
  c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
  c.execute("CREATE TABLE memory(id TEXT PRIMARY KEY, project TEXT, kind TEXT, body TEXT, audience TEXT, created TEXT)")
  add(c,'a','decision','solver baseline','agent');add(c,'a','secret','solver private','local');add(c,'b','decision','solver other','agent')
  assert len(select(c,'a','solver','agent',12000)['records'])==1
  assert not select(c,'a','solver','agent',10)['records']
  assert not select(c,'a','unrelated','agent',12000)['records']
  print('PASS: project isolation, audience isolation, budget, relevance');return
 c=db()
 if x.cmd=='add': add(c,x.project,x.kind,x.body,x.audience)
 elif x.cmd=='export':
  out=select(c,x.project,x.objective,x.audience,x.budget)
  data=json.dumps(out,ensure_ascii=False)
  if len(data.encode())>x.budget: raise ValueError('Budget too small for envelope')
  with open(x.output,'x',encoding='utf-8') as f:f.write(data)
 elif x.cmd=='import':
  data=json.loads(Path(x.file).read_text(encoding='utf-8'))
  if data['schema']!='portable-context/1': raise ValueError('Unsupported schema')
  with c:
   for r in data['records']:
    if r['project']!=data['project']: raise ValueError('Project mismatch')
    c.execute("INSERT OR IGNORE INTO memory VALUES(?,?,?,?,?,?)",(r['id'],r['project'],r['kind'],r['body'],'local',r['created']))
if __name__=='__main__':main()

