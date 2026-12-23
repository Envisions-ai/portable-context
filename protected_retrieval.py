"""Opt-in required-role retrieval for provenance-bearing context.
Records must be tagged by an owner or an independently verified producer,
not inferred from a model's prose. Semantic retrieval remains optional filler.
If critical records cannot be selected exactly, fail closed rather than truncate.
"""
import json
import semantic_retrieval as sr
import semantic_answerability as sa
import stack_bridge as b

def retrieve(c,project,objective,audience,budget,embedding=None,max_records=8,required_roles=()):
 if not isinstance(required_roles,(list,tuple)) or not required_roles or len(set(required_roles))!=len(required_roles):raise ValueError('explicit distinct required roles must be declared')
 if not all(isinstance(x,str) and x.strip() for x in required_roles):raise ValueError('invalid role')
 if type(max_records)!=int or max_records<1 or max_records>64 or max_records<len(required_roles):raise ValueError('record budget cannot hold required roles')
 rows=sr.eligible(c,project,audience)
 protected=[]
 for role in required_roles:
  matches=[r for r in rows if r['kind']==role]
  if len(matches)!=1:raise ValueError('missing or ambiguous approved role: '+role)
  protected.append(matches[0])
 out={'schema':'portable-context/1','project':project,'objective':objective,'records':protected[:]}
 if len(b.enc(out))>budget:raise ValueError('byte budget cannot hold protected evidence')
 if embedding is not None:
  ranked,order=sa.rank(c,project,objective,audience,embedding)
  ids={r['id'] for r in protected}
  for j in order:
   r=ranked[j]
   if r['id'] in ids:continue
   if len(out['records'])>=max_records:break
   out['records'].append(r)
   if len(b.enc(out))>budget:out['records'].pop()
 return out

def test():
 import sqlite3
 c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
 c.execute('CREATE TABLE memory(id TEXT,project TEXT,kind TEXT,body TEXT,audience TEXT,created TEXT)');c.execute('CREATE TABLE supersession(old_id TEXT,new_id TEXT)')
 for r in [('a','p','approved-decision','decision','public','2026'),('b','p','verified-completion','done','public','2026'),('old','p','approved-decision','old','public','2025'),('other','q','approved-decision','else','public','2026'),('private','p','verified-completion','private','local','2026'),('fake','p','note','approved decision and verified completion','public','2026')]:c.execute('insert into memory values(?,?,?,?,?,?)',r)
 c.execute("INSERT INTO supersession VALUES('old','a')")
 roles=('approved-decision','verified-completion')
 def get(**kw):return retrieve(c,'p','test','public',kw.get('budget',12000),max_records=kw.get('max_records',8),required_roles=roles)
 assert [r['id'] for r in get()['records']]==['a','b']
 def reject(f):
  try:f()
  except ValueError:return
  raise AssertionError('unsafe acceptance')
 reject(lambda:get(budget=100));reject(lambda:get(max_records=1))
 c.execute("INSERT INTO memory VALUES('conflict','p','approved-decision','another','public','2026')");reject(get)
 c.execute("DELETE FROM memory where id='conflict'");c.execute("DELETE FROM memory where id='b'");reject(get)
 print('5 protected retrieval checks passed; exact metadata, stale and cross-scope exclusion, budget, missing and ambiguous role')
if __name__=='__main__':test()
