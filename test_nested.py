"""Nested harness-and-agent stacks: isolated structural and actual local-model trials."""
import tempfile,pathlib,sqlite3,json,sys,subprocess,re,hashlib
from contextlib import closing
import stack_bridge as outer
import nested_agent_stack as inner
ROOT=pathlib.Path(__file__).resolve().parent
MODELS=ROOT.parent/'local-model-test'
def reject(fn):
 try:fn()
 except (ValueError,KeyError,TypeError):return
 raise AssertionError('invalid operation succeeded')
def agent(k,deps=[],records=[],parents=[]):return {'id':k,'depends_on':deps,'record_ids':records,'parent_harnesses':parents,'budget':12000}
def h(k,agents,parents,audience):return {'id':k,'agents':agents,'depends_on':parents,'audience':audience,'budget':12000}
def answer(p,text):return {'schema':'harness-result/1','run':p['run'],'project':p['project'],'stage':p['stage'],'input_digest':p['input_digest'],'results':{p['agents'][0]:text}}
def trial(root,live):
 checks=[];outputs=[];root.mkdir()
 def chk(label,ok=True):
  if not ok:raise AssertionError(label)
  checks.append(label)
 with closing(sqlite3.connect(root/'context.db')) as c,c:
  c.execute('CREATE TABLE memory(id TEXT PRIMARY KEY,project TEXT,kind TEXT,body TEXT,audience TEXT,created TEXT)')
  c.executemany('INSERT INTO memory VALUES(?,?,?,?,?,?)',[('color','fixture','fact','inventory bin color is blue','public','2026'),('count','fixture','fact','inventory item count is 11','public','2026'),('private','fixture','fact','inventory SECRET PRIVATE','local','2026')])
 with closing(outer.db(root/'outer.db')) as o,closing(inner.db(root/'inner.db')) as c:
  rid=outer.create(o,{'project':'fixture','objective':'inventory bin color and item count','stages':[h('research',['facts'],[],'public'),h('analysis',['verified'],['research'],'analysis'),h('delivery',['report'],['analysis'],'delivery')]})
  p=outer.checkout(o,rid,'research',root/'context.db');chk('outer scope excludes private',{r['id'] for r in p['context']['records']}=={'color','count'})
  spec={'agents':[agent('color',records=['color']),agent('count',records=['count']),agent('combine',['color','count'])],'exports':{'facts':'combine'}}
  run=inner.create(c,p,spec)
  bad=json.loads(json.dumps(spec));bad['agents'][0]['depends_on']=['combine'];reject(lambda:inner.create(c,p,bad));chk('inner cycle blocked')
  bad=json.loads(json.dumps(spec));bad['agents'][0]['record_ids']=['private'];reject(lambda:inner.create(c,p,bad));chk('inner scope expansion rejected')
  reject(lambda:inner.checkout(c,run,'combine'));chk('unapproved inner dependency blocked')
  reject(lambda:inner.assemble(c,run));chk('outer assembly blocked before inner completion')
  def perform(run,name,txt,model=None,task=None):
   p=inner.checkout(c,run,name)
   if live and model:
    inp=root/(run[:7]+'-'+name+'.in');out=root/(run[:7]+'-'+name+'.out');roles=root/(run[:7]+'-'+name+'.roles')
    outer.save(inp,p);outer.save(roles,{name:task})
    q=subprocess.run([sys.executable,str(ROOT/'local_llm_adapter.py'),str(inp),str(out),'--runner',str(MODELS/'runner'/'llama-completion.exe'),'--model',str(MODELS/model),'--roles',str(roles)],capture_output=True,text=True,timeout=120)
    if q.returncode:raise RuntimeError(q.stderr)
    v=outer.load(out);outputs.append({'model':model,'agent':name,'text':v['results'][name]})
   else:v=answer(p,txt)
   wrong=dict(v);wrong['input_digest']='0'*64;reject(lambda:inner.submit(c,wrong));chk('wrong input digest blocked '+name)
   k=inner.submit(c,v);reject(lambda:inner.review(c,run,name,'0'*64,True));inner.review(c,run,name,k,True)
   return v,p
  vc,pc=perform(run,'color','blue','smollm.gguf','What color is the inventory bin? Return the color.')
  vn,pn=perform(run,'count','11','smollm.gguf','What is the item count? Return the number.')
  chk('agent scopes independently isolated',{r['id'] for r in pc['context']['records']}=={'color'} and {r['id'] for r in pn['context']['records']}=={'count'})
  v,p=perform(run,'combine','Inventory: blue, 11','qwen.gguf','Combine the color and count from approved inner parent results into one line.')
  chk('inner fan-in lineage',len(p['parents'])==2 and not p['context']['records'])
  first=inner.assemble(c,run);chk('only named export crosses outer boundary',set(first['results'])=={'facts'} and 'color' not in first['results'] and 'count' not in first['results'])
  k=outer.submit(o,first);reject(lambda:outer.checkout(o,rid,'analysis'));chk('outer approval gate separate');outer.review(o,rid,'research',k,True)
  p=outer.checkout(o,rid,'analysis',root/'context.db');chk('second harness receives only approved export',p['parents'][0]['results']==first['results'] and not p['context']['records'])
  r2=inner.create(c,p,{'agents':[agent('validate',parents=['research']),agent('final',['validate'])],'exports':{'verified':'final'}})
  v,p=perform(r2,'validate','blue and 11','qwen.gguf','From the parent harness result, state the bin color and count.')
  v,p=perform(r2,'final',v['results']['validate'],'qwen.gguf','Repeat the approved inner agent result preserving color and count.')
  second=inner.assemble(c,r2);k=outer.submit(o,second);outer.review(o,rid,'analysis',k,True)
  p=outer.checkout(o,rid,'delivery',root/'context.db')
  r3=inner.create(c,p,{'agents':[agent('audit',parents=['analysis']),agent('deliver',['audit'])],'exports':{'report':'deliver'}})
  observed=p['parents'][0]['results']['verified']
  good=bool(re.search(r'\bblue\b',observed,re.I) and re.search(r'\b11\b',observed))
  perform(r3,'audit',f'Fixture fact check: {good}; observed: {observed}')
  v,p=perform(r3,'deliver',f'Fixture fact check: {good}; observed: {observed}')
  final=inner.assemble(c,r3);k=outer.submit(o,final);outer.review(o,rid,'delivery',k,True)
  chk('all three harnesses completed',all(r['state']=='approved' for r in outer.status(o,rid)))
  return {'passed_checks':len(checks),'checks':checks,'outer_harnesses':3,'inner_agents':7,'actual_llm_calls':len(outputs),'actual_outputs':outputs,'expected_facts_found':good,'final':final['results'],'scope':'synthetic local fixture, approvals chosen by test harness; no private context or untrusted code execution'}
if __name__=='__main__':
 with tempfile.TemporaryDirectory() as d:
  root=pathlib.Path(d);r={'structural':trial(root/'structural',False)}
  if '--structural-only' not in sys.argv:r['real_models']=trial(root/'live',True)
 (ROOT/('nested-structural-receipt.json' if '--structural-only' in sys.argv else 'nested-test-receipt.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))

