"""Frozen semantic answerability candidate for owner-approved context selection."""
from semantic_retrieval import features,pack,dot
PARAMS=(3.0,0.0,0.5,4.0,0.9)
POS=['The documented decision gives a concrete value: use version 4.2.','The measurement is 12 units and the allowed tolerance is one unit.','The required procedure is to first verify the connection.','The current verified state is complete.','The chosen material is wood and the finish is smooth.','The appointment starts at 10 AM on Monday.','The item meets the required specification.']
NEG=['Agenda topic to discuss at a future meeting; there is no decision yet.','Reminder to review the current setting and confirm later.','A request asking for information rather than providing the answer.','We should discuss the requirements; no value is yet recorded.','A generic topic label without a concrete fact.','Pending investigation of the specifications; no new setting has been established.']
def rank(c,project,objective,audience,embedding):
 rows,fs=features(c,project,objective,audience,embedding)
 if not rows:return rows,[]
 docs=embedding.embed([r['body'] for r in rows]);ps=embedding.embed(POS);ns=embedding.embed(NEG)
 wc,wl,wa,we,div=PARAMS
 values=[f['cos']+wc*f['contrast']+wl*f['lex']+wa*f['anchor']+we*(sum(dot(d,p) for p in ps)/len(ps)-sum(dot(d,n) for n in ns)/len(ns)) for f,d in zip(fs,docs)]
 ordered=sorted(range(len(rows)),key=lambda i:values[i],reverse=True);pool=ordered[:256];penalty={j:0.0 for j in pool};selected=[]
 for _ in range(min(16,len(pool))):
  j=max(pool,key=lambda k:values[k]-div*penalty[k]);selected.append(j);pool.remove(j)
  for k in pool:penalty[k]=max(penalty[k],dot(docs[j],docs[k]))
 keep=set(selected);return rows, selected+[j for j in ordered if j not in keep]
def retrieve(c,project,objective,audience,budget,embedding,max_records=12):
 r,o=rank(c,project,objective,audience,embedding)
 return pack(r,o,project,objective,budget,max_records)

