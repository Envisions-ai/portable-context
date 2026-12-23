import re,json
STOP=set('a an the to of in on for and or is it with what how do i my'.split())
def terms(s):return set(re.findall(r'\w+',s.lower()))-STOP
def retrieve(c,project,objective,audience,budget=12000):
 c.execute('CREATE TABLE IF NOT EXISTS supersession(old_id TEXT PRIMARY KEY,new_id TEXT NOT NULL)')
 rows=[dict(r) for r in c.execute("SELECT * FROM memory WHERE project=? AND audience=? AND id NOT IN (SELECT old_id FROM supersession)",(project,audience))]
 q=terms(objective)
 tokens=[terms(r['body']) for r in rows]
 scores=[len(q&t) for t in tokens]
 seeds=[i for i,s in enumerate(scores) if s]
 for i,t in enumerate(tokens):
  if not scores[i]:
   scores[i]=max((0.4*len(t&tokens[j])/max(1,len(t|tokens[j])) for j in seeds if len(t&tokens[j])>=2),default=0)
 out={'schema':'portable-context/1','project':project,'objective':objective,'records':[]}
 for i in sorted(range(len(rows)),key=lambda i:(scores[i],rows[i]['created']),reverse=True):
  if scores[i]<=0:continue
  out['records'].append(rows[i])
  if len(json.dumps(out,ensure_ascii=False).encode())>budget:out['records'].pop()
 if len(json.dumps(out,ensure_ascii=False).encode())>budget:raise ValueError('Budget too small')
 return out
def test():
 import sqlite3
 from context import add
 c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
 c.execute("CREATE TABLE memory(id TEXT PRIMARY KEY, project TEXT, kind TEXT, body TEXT, audience TEXT, created TEXT)")
 for p,b,a in [('p','solver mesh boundary','agent'),('p','mesh boundary calibration','agent'),('p','mesh boundary secret','local'),('q','mesh boundary other','agent'),('p','guitar strings','agent')]:add(c,p,'decision',b,a)
 r=retrieve(c,'p','solver','agent')
 assert len(r['records'])==2
 assert not retrieve(c,'p','unrelated','agent')['records']
 assert not retrieve(c,'p','solver','agent',150)['records']
 print('PASS: linked context, project/audience isolation, unrelated exclusion, budget')
if __name__=='__main__':test()


