"""Opt-in semantic context tool for local RC2-style stack ledgers.
Uses a pinned English embedding model. No external service, no automatic approval."""
import argparse,hashlib,json,pathlib,socket,sqlite3,subprocess,time,urllib.request
from contextlib import closing,contextmanager
import stack_bridge as b, nested_agent_stack as inner, semantic_retrieval as sr, semantic_answerability as sa
MODEL_SHA='f046db1dc724cf4f6f0a0c5917e922823b73eb1d27b8f9a9c2797f7866974804'
@contextmanager
def local_embedding(runner,model):
 r=pathlib.Path(runner).resolve();m=pathlib.Path(model).resolve()
 if not r.is_file() or not m.is_file():raise ValueError('explicit trusted local runner and model required')
 with m.open('rb') as f:
  if hashlib.file_digest(f,'sha256').hexdigest()!=MODEL_SHA:raise ValueError('only tested embedding model permitted')
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 p=subprocess.Popen([str(r),'-m',str(m),'--embedding','--pooling','cls','--host','127.0.0.1','--port',str(port),'-c','4096','-t','2','--no-webui'],cwd=r.parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  for _ in range(100):
   if p.poll() is not None:raise RuntimeError('local model stopped')
   try:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f'http://127.0.0.1:{port}/health',timeout=1):break
   except Exception:time.sleep(.2)
  else:raise RuntimeError('local embedding service unavailable')
  yield sr.LocalEmbedding(port)
 finally:p.terminate();p.wait(timeout=10)
def select_inner(p,spec,tasks,em,k):
 inner.validate(p,spec)
 if set(tasks)!={a['id'] for a in spec['agents']}:raise ValueError('one explicit objective per inner agent')
 # Select a subset only of the agent's already-authorized records. Never broaden an access grant.
 out=json.loads(json.dumps(spec))
 for n in out['agents']:
  with closing(sqlite3.connect(':memory:')) as c:
   c.row_factory=sqlite3.Row;c.execute('CREATE TABLE memory(id TEXT PRIMARY KEY,project TEXT,kind TEXT,body TEXT,audience TEXT,created TEXT)')
   allowed=[r for r in p['context']['records'] if r['id'] in n['record_ids']]
   if not allowed:continue
   aud=allowed[0]['audience'];assert all(r['audience']==aud and r['project']==p['project'] for r in allowed)
   c.executemany('insert into memory values(?,?,?,?,?,?)',[(r['id'],r['project'],r['kind'],r['body'],r['audience'],r['created']) for r in allowed])
   chosen=sa.retrieve(c,p['project'],tasks[n['id']],aud,n['budget'],em,k)
   n['record_ids']=[r['id'] for r in chosen['records']]
 inner.validate(p,out);return out
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runner',required=True);p.add_argument('--model',required=True)
 s=p.add_subparsers(dest='command',required=True)
 a=s.add_parser('checkout');a.add_argument('--stack-db',required=True);a.add_argument('--context-db',required=True);a.add_argument('--run',required=True);a.add_argument('--stage',required=True);a.add_argument('--output',required=True);a.add_argument('--max-records',type=int,default=12)
 a=s.add_parser('scope-inner');a.add_argument('--outer-input',required=True);a.add_argument('--spec',required=True);a.add_argument('--tasks',required=True);a.add_argument('--output',required=True);a.add_argument('--max-records',type=int,default=3)
 x=p.parse_args()
 if not 1<=x.max_records<=64:raise ValueError('max records must be in range 1..64')
 with local_embedding(x.runner,x.model) as em:
  if x.command=='checkout':
   def retrieve(c,project,objective,audience,budget):return sa.retrieve(c,project,objective,audience,budget,em,x.max_records)
   with closing(b.db(x.stack_db)) as c:b.save(x.output,b.checkout(c,x.run,x.stage,x.context_db,retriever=retrieve))
   print('Semantic context export saved; review before sharing. Existing pinned checkouts are not overwritten.')
  else:b.save(x.output,select_inner(b.load(x.outer_input),b.load(x.spec),b.load(x.tasks),em,x.max_records));print('Agent scope suggestion created. Review and use it as the inner manifest; no access broadened.')
if __name__=='__main__':main()

