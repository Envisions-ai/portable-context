import json,sys,tempfile,subprocess,sqlite3,hashlib
from pathlib import Path
import stack_bridge as b
from contextlib import closing
ROOT=Path(__file__).resolve().parent
def call(*args,ok=True):
    p=subprocess.run([sys.executable,str(ROOT/'stack_bridge.py'),*map(str,args)],capture_output=True,text=True,timeout=15)
    if (p.returncode==0)!=ok:raise AssertionError((args,p.stdout,p.stderr))
    return p.stdout.strip()
def test():
    checks=[]
    def check(label,condition=True):
        if not condition:raise AssertionError(label)
        checks.append(label)
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); ledger=d/'stack.db';ctx=d/'context.db'; opts=('--db',ledger)
        with closing(sqlite3.connect(ctx)) as c, c:
            c.execute('CREATE TABLE memory(id TEXT PRIMARY KEY,project TEXT,kind TEXT,body TEXT,audience TEXT,created TEXT)')
            c.execute('CREATE TABLE supersession(old_id TEXT PRIMARY KEY,new_id TEXT NOT NULL)')
            c.executemany('INSERT INTO memory VALUES(?,?,?,?,?,?)',[
              ('a','fixture','fact','inventory units 4 and 7','research','2026'),
              ('b','fixture','fact','inventory units PRIVATE','local','2026'),
              ('c','other','fact','inventory units OTHER','research','2026'),
              ('d','fixture','fact','inventory obsolete','research','2025'),
              ('e','fixture','fact','inventory current','research','2026')])
            c.execute("INSERT INTO supersession VALUES('d','e')")
        m={'project':'fixture','objective':'inventory units','stages':[
          {'id':'discover','agents':['reader','checker'],'depends_on':[],'audience':'research','budget':10000},
          {'id':'compute','agents':['adder','validator'],'depends_on':['discover'],'audience':'compute','budget':10000},
          {'id':'review','agents':['auditor','formatter'],'depends_on':['discover','compute'],'audience':'review','budget':10000}]}
        mp=d/'manifest.json';mp.write_text(json.dumps(m));run=call(*opts,'create',mp)
        check('independent run identities',call(*opts,'create',mp)!=run)
        bad=json.loads(json.dumps(m));bad['stages'][0]['depends_on']=['review']; bp=d/'cycle.json';bp.write_text(json.dumps(bad));call(*opts,'create',bp,ok=False);check('cycle blocked')
        call(*opts,'checkout',run,'compute',d/'early.json',ok=False);check('unapproved dependency blocked')
        def step(stage):
            inp=d/(stage+'.input.json');out=d/(stage+'.output.json')
            call(*opts,'checkout',run,stage,inp,'--context-db',ctx)
            package=b.load(inp); assert package['input_digest']==b.digest({k:v for k,v in package.items() if k!='input_digest'})
            p=subprocess.run([sys.executable,str(ROOT/'fixture_harness.py'),stage,str(inp),str(out)],capture_output=True,text=True,timeout=15)
            if p.returncode:raise AssertionError(p.stderr)
            return package,out
        p,o=step('discover')
        check('project audience and supersession isolation',{r['id'] for r in p['context']['records']}=={'a','e'})
        forged=b.load(o);forged['project']='other';f=d/'forged.json';f.write_text(json.dumps(forged));call(*opts,'submit',f,ok=False);check('cross project result rejected')
        forged=b.load(o);forged['input_digest']='0'*64;f.write_text(json.dumps(forged));call(*opts,'submit',f,ok=False);check('wrong snapshot rejected')
        forged=b.load(o);forged['results'].pop('checker');f.write_text(json.dumps(forged));call(*opts,'submit',f,ok=False);check('missing agent output rejected')
        h=call(*opts,'submit',o);check('result digest independently matches',h==hashlib.sha256(b.enc(b.load(o))).hexdigest())
        call(*opts,'checkout',run,'compute',d/'early2.json',ok=False);check('pending dependency blocked')
        call(*opts,'approve',run,'discover','0'*64,ok=False);check('wrong review digest rejected')
        call(*opts,'approve',run,'discover',h);call(*opts,'submit',o,ok=False);check('replay rejected')
        p,o=step('compute');check('approved handoff only',len(p['parents'])==1 and not p['context']['records'])
        h2=call(*opts,'submit',o);call(*opts,'approve',run,'compute',h2)
        p,o=step('review');check('fan-in with lineage',len(p['parents'])==2 and [x['digest'] for x in p['parents']]==[h,h2])
        v=b.load(o);check('six fixture agent results coherent',v['results']=={'auditor':'11 verified','formatter':'Inventory total: 11'})
        h3=call(*opts,'submit',o);call(*opts,'approve',run,'review',h3)
        check('complete stack verified',all(x['state']=='approved' for x in json.loads(call(*opts,'status',run))))
        bad=json.loads(json.dumps(m));bad['stages'][0]['budget']=512;bp=d/'budget.json';bp.write_text(json.dumps(bad));r=call(*opts,'create',bp);call(*opts,'checkout',r,'discover',d/'small.json','--context-db',ctx,ok=False);check('budget fails closed')
        check('no private data in exported fixture',all('PRIVATE' not in x.read_text() and 'OTHER' not in x.read_text() for x in d.glob('*.input.json')))
    print(json.dumps({'passed':len(checks),'checks':checks,'harness_processes':3,'fixture_agent_results':6,'scope':'local deterministic fixture; not LLM inference; explicit owner approvals'},indent=2))
if __name__=='__main__':test()

