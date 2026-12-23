"""Experimental semantic retrieval: actual local embeddings, scope first, answer-vs-agenda contrast."""
import json,re,math,urllib.request,sqlite3
from collections import Counter
def encode(v):return json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()
def terms(s):return set(re.findall(r'\w+',s.casefold()))-set('a an the to of in on for and or is it with what how do i my are has does'.split())
def anchors(s):return {x.casefold() for x in re.findall(r'\b[A-Za-z][A-Za-z0-9_-]{1,40}\b',s) if any(c.isdigit() for c in x)}
class LocalEmbedding:
 def __init__(self,port):
  if type(port)!=int or not 1<=port<=65535:raise ValueError('local port required')
  self.url=f'http://127.0.0.1:{port}/v1/embeddings';self.cache={};self.calls=0;self.inputs=0;self.dimension=None
 def embed(self,items):
  if any(not isinstance(x,str) or not x.strip() or len(x)>8000 for x in items):raise ValueError('invalid embedding text')
  missing=list(dict.fromkeys(x for x in items if x not in self.cache))
  for k in range(0,len(missing),16):
   batch=missing[k:k+16]
   q=urllib.request.Request(self.url,data=encode({'model':'local-bge','input':batch}),headers={'Content-Type':'application/json'})
   with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q,timeout=60) as r:response=json.load(r)
   vs=sorted(response['data'],key=lambda x:x['index'])
   if len(vs)!=len(batch) or [x['index'] for x in vs]!=list(range(len(batch))):raise ValueError('embedding response mismatch')
   for text,v in zip(batch,vs):
    z=v['embedding'];norm=math.sqrt(sum(t*t for t in z))
    if not (norm>0 and math.isfinite(norm) and len(z)==384):raise ValueError('invalid vector')
    self.cache[text]=tuple(t/norm for t in z)
   self.calls+=1;self.inputs+=len(batch)
  return [self.cache[x] for x in items]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def eligible(c,project,audience):
 if not isinstance(project,str) or not isinstance(audience,str):raise ValueError('scope')
 sql='SELECT * FROM memory WHERE project=? AND audience=?'
 if c.execute("SELECT 1 FROM sqlite_master WHERE name='supersession' AND type='table'").fetchone():sql+=' AND id NOT IN (SELECT old_id FROM supersession)'
 return [dict(r) for r in c.execute(sql,(project,audience))]
def features(c,project,objective,audience,embedding):
 rows=eligible(c,project,audience)
 if not rows:return rows,[]
 # No other project or audience ever reaches the embedding adapter.
 q='Represent this sentence for searching relevant passages: '
 queries=[q+objective,q+'Actual established facts or values that answer this objective: '+objective,q+'Reminder, agenda, request to review, or planned discussion without an actual answer: '+objective]
 v=embedding.embed(queries+[r['body'] for r in rows]);base,pos,neg=v[:3];docs=v[3:]
 qt=terms(objective);at=anchors(objective);freq=Counter(t for r in rows for t in terms(r['body']))
 weights={t:math.log(1+(len(rows)-freq[t]+.5)/(freq[t]+.5)) for t in qt};den=sum(weights.values()) or 1
 out=[]
 for r,d in zip(rows,docs):
  rt=terms(r['body']);ids=anchors(r['body'])
  out.append({'cos':dot(base,d),'contrast':dot(pos,d)-dot(neg,d),'lex':sum(weights[t] for t in qt&rt)/den,'anchor':len(at&ids)/len(at) if at else 0})
 return rows,out
def ranked(rows,fs,params):
 wc,wl,wa=params
 vals=[f['cos']+wc*f['contrast']+wl*f['lex']+wa*f['anchor'] for f in fs]
 # stable deterministic ordering, no recency-only preference among near duplicates.
 return sorted(range(len(rows)),key=lambda j:(vals[j],rows[j]['id']),reverse=True)
def pack(rows,order,project,objective,budget,max_records=None):
 out={'schema':'portable-context/1','project':project,'objective':objective,'records':[]}
 if len(encode(out))>budget:raise ValueError('budget cannot hold envelope')
 for i in order:
  if max_records is not None and len(out['records'])>=max_records:break
  out['records'].append(rows[i])
  if len(encode(out))>budget:out['records'].pop()
 return out
def retrieve(c,project,objective,audience,budget,embedding,params,max_records=None):
 rows,fs=features(c,project,objective,audience,embedding)
 return pack(rows,ranked(rows,fs,params),project,objective,budget,max_records)

