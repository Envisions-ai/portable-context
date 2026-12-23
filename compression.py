import json,hashlib
from retrieval import retrieve
def compact(c,project,objective,audience,budget=12000):
 raw=retrieve(c,project,objective,audience,2**31)
 out={'schema':'portable-context/compact-1','project':project,'objective':objective,'records':[],'omitted':0}
 seen={}
 for r in raw['records']:
  key=(r['kind'],r['body'])
  if key in seen:
   out['omitted']+=1
   continue
  seen[key]=r['id']
  item={k:r[k] for k in ('id','kind','body','created')}
  out['records'].append(item)
  if len(json.dumps(out,ensure_ascii=False,separators=(',',':')).encode())>budget:
   out['records'].pop();out['omitted']+=1
 while len(json.dumps(out,ensure_ascii=False,separators=(',',':')).encode())>budget and out['records']:
  out['records'].pop();out['omitted']+=1
 if len(json.dumps(out,ensure_ascii=False,separators=(',',':')).encode())>budget:raise ValueError('Budget too small')
 return out
def test():
 import sqlite3
 from context import add
 c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
 c.execute("CREATE TABLE memory(id TEXT PRIMARY KEY, project TEXT, kind TEXT, body TEXT, audience TEXT, created TEXT)")
 for k,b,a in [('decision','solver must never use live data','agent'),('decision','solver must never use live data','agent'),('dependency','solver requires mesh','agent'),('decision','solver private','local')]:add(c,'p',k,b,a)
 r=compact(c,'p','solver','agent')
 assert len(r['records'])==2 and r['omitted']==1
 assert any(x['body']=='solver must never use live data' for x in r['records'])
 assert 'private' not in json.dumps(r)
 assert len(json.dumps(compact(c,'p','solver','agent',200),ensure_ascii=False,separators=(',',':')).encode())<=200
 print('PASS: exact deduplication, verbatim constraints, privacy, byte budget')
 print('Fixture bytes: original',len(json.dumps(retrieve(c,'p','solver','agent',12000),ensure_ascii=False,separators=(',',':')).encode()),'compact',len(json.dumps(r,ensure_ascii=False,separators=(',',':')).encode()))
if __name__=='__main__':test()

