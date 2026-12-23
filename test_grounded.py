import unittest,tempfile,sqlite3,json,copy,pathlib,subprocess,sys
from contextlib import closing
import stack_bridge as b,nested_agent_stack as n,grounded_evidence as g
ROOT=pathlib.Path(__file__).resolve().parent
def stage(k,agents,parents=[],aud='team',grounded=True,budget=12000):
 return {'id':k,'agents':agents,'depends_on':parents,'audience':aud,'budget':budget,'grounded':grounded}
def node(k,ids=[],deps=[],parents=[],grounded=True):
 return {'id':k,'record_ids':ids,'depends_on':deps,'parent_harnesses':parents,'budget':12000,'grounded':grounded}
def memory(path):
 c=sqlite3.connect(path);c.row_factory=sqlite3.Row
 c.execute('CREATE TABLE memory(id TEXT PRIMARY KEY,project TEXT,kind TEXT,body TEXT,audience TEXT,created TEXT)')
 c.execute('CREATE TABLE supersession(old_id TEXT PRIMARY KEY,new_id TEXT NOT NULL)')
 c.executemany('INSERT INTO memory VALUES(?,?,?,?,?,?)',[
 ('rule-v2','fixture','decision','{"decision":"low stock alert","operator":"lt","threshold":5}','team','2026-12-23'),
 ('rule-v1','fixture','decision','{"decision":"low stock alert","operator":"lte","threshold":5}','team','2026-12-22'),
 ('import','fixture','test','CSV import keeps sku, quantity and original ordering.','team','2026-12-23'),
 ('private','fixture','decision','low stock alert PRIVATE_CANARY','local','2026-12-23'),
 ('other','other','decision','low stock alert CROSS_CANARY','team','2026-12-23'),
 ('separate','fixture','decision','low stock alert WRONG_AUDIENCE','other','2026-12-23')])
 c.execute("INSERT INTO supersession VALUES('rule-v1','rule-v2')");c.commit();c.close()
def selected(p):return {r['id']:r for r in p['context']['records']}
def ids(v):return {e['source']['id'] for e in v['records']}
def approve_inner(c,ir,k,pick=None):
 p=n.checkout(c,ir,k);v=g.result(p,pick);h=n.submit(c,v);n.review(c,ir,k,h,True);return p,v
def approve_outer(c,rid,k,v):
 h=b.submit(c,v);b.review(c,rid,k,h,True)
class Grounded(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.d=pathlib.Path(self.tmp.name);self.ctx=self.d/'ctx.db';memory(self.ctx)
  self.o=b.db(self.d/'outer.db');self.i=n.db(self.d/'inner.db')
  self.r=b.create(self.o,{'project':'fixture','objective':'low stock alert CSV import','stages':[stage('A',['facts']),stage('B',['facts'],['A'],'delivery')]})
  self.p=b.checkout(self.o,self.r,'A',self.ctx)
  self.assertEqual(set(selected(self.p)),{'rule-v2','import'})
 def tearDown(self):self.i.close();self.o.close();self.tmp.cleanup()
 def test_lossless_nested(self):
  ir=n.create(self.i,self.p,{'agents':[node('rule',['rule-v2']),node('test',['import']),node('merge',[],['rule','test'])],'exports':{'facts':'merge'}})
  with self.assertRaises(ValueError):n.checkout(self.i,ir,'merge')
  approve_inner(self.i,ir,'rule');approve_inner(self.i,ir,'test');p,v=approve_inner(self.i,ir,'merge')
  self.assertEqual(ids(g.decode(v['results']['merge'],'fixture')),{'rule-v2','import'})
  approve_outer(self.o,self.r,'A',n.assemble(self.i,ir))
  p2=b.checkout(self.o,self.r,'B',self.ctx)
  ir2=n.create(self.i,p2,{'agents':[node('carry',[],[],['A'])],'exports':{'facts':'carry'}})
  p3,v3=approve_inner(self.i,ir2,'carry')
  v4=n.assemble(self.i,ir2);approve_outer(self.o,self.r,'B',v4)
  result=g.decode(v4['results']['facts'],'fixture')
  self.assertEqual(result,g.decode(v['results']['merge'],'fixture'))
  self.assertEqual({e['digest'] for e in result['records']},{b.digest(r) for r in selected(self.p).values()})
  out=g.project_values(p2,v4,{'Operator':{'record_id':'rule-v2','path':['operator'],'type':'string'},'Threshold':{'record_id':'rule-v2','path':['threshold'],'type':'integer'}})
  self.assertEqual(out['status'],'complete');t=out['values']['Threshold']['value'];op=out['values']['Operator']['value']
  self.assertEqual(op,'lt');self.assertEqual([x<t for x in (4,5,6)],[True,False,False])
  self.assertTrue(all(x['state']=='approved' for x in b.status(self.o,self.r)))
 def test_bypass_text(self):
  v=g.result(self.p);v['results']['facts']='invented summary'
  with self.assertRaises(ValueError):b.submit(self.o,v)
 def test_rehash_tamper(self):
  v=g.result(self.p);p=g.decode(v['results']['facts'],'fixture')
  p['records'][0]['source']['body']='changed value'
  p['records'][0]['digest']=b.digest(p['records'][0]['source'])
  v['results']['facts']=b.enc(g.packet('fixture',p['records'])).decode()
  with self.assertRaises(ValueError):b.submit(self.o,v)
 def test_noncanonical_duplicate_keys(self):
  v=g.result(self.p);v['results']['facts']=v['results']['facts'].replace('"project":"fixture"','"project":"other","project":"fixture"')
  with self.assertRaises(ValueError):b.submit(self.o,v)
 def test_approval_rechecks_current(self):
  v=g.result(self.p);h=b.submit(self.o,v)
  with closing(sqlite3.connect(self.ctx)) as c,c:c.execute("UPDATE memory SET audience='local' WHERE id='rule-v2'")
  with self.assertRaises(ValueError):b.review(self.o,self.r,'A',h,True,self.ctx)
 def test_digest_tamper(self):
  v=g.result(self.p);p=g.decode(v['results']['facts'],'fixture');p['records'][0]['source']['body']='changed value'
  v['results']['facts']=b.enc(p).decode()
  with self.assertRaises(ValueError):b.submit(self.o,v)
 def test_private_cross_stale_selection(self):
  for s in ('private','other','rule-v1','separate','fake'):
   with self.assertRaises(ValueError):g.result(self.p,[s])
 def test_unapproved_inner_scope(self):
  ir=n.create(self.i,self.p,{'agents':[node('only',['rule-v2'])],'exports':{'facts':'only'}})
  p=n.checkout(self.i,ir,'only')
  with self.assertRaises(ValueError):g.result(p,['import'])
 def test_named_parent_export_scope(self):
  rid=b.create(self.o,{'project':'fixture','objective':'low stock alert CSV import','stages':[stage('first',['left','right']),stage('second',['facts'],['first'],'delivery')]})
  p=b.checkout(self.o,rid,'first',self.ctx)
  v={'schema':'harness-result/1','run':rid,'project':'fixture','stage':'first','input_digest':p['input_digest'],'results':{'left':g.make(p,['rule-v2'],'left'),'right':g.make(p,['import'],'right')}}
  approve_outer(self.o,rid,'first',v)
  q=b.checkout(self.o,rid,'second',self.ctx)
  scoped=node('carry',[],[],['first']);scoped['parent_results']={'first':['left']}
  ir=n.create(self.i,q,{'agents':[scoped],'exports':{'facts':'carry'}})
  x=n.checkout(self.i,ir,'carry')
  self.assertEqual({e['source']['id'] for e in g.available(x)},{'rule-v2'})
  with self.assertRaises(ValueError):g.result(x,['import'])
  approve_inner(self.i,ir,'carry')
  vv=n.assemble(self.i,ir);approve_outer(self.o,rid,'second',vv)
  self.assertEqual(ids(g.decode(vv['results']['facts'],'fixture')),{'rule-v2'})
  scoped['parent_results']={'first':['nonexistent']}
  with self.assertRaises(ValueError):n.create(self.i,q,{'agents':[scoped],'exports':{'facts':'carry'}})
 def test_unapproved_parent(self):
  with self.assertRaises(ValueError):b.checkout(self.o,self.r,'B',self.ctx)
 def test_required_export(self):
  with self.assertRaises(ValueError):n.create(self.i,self.p,{'agents':[node('plain',['rule-v2'],grounded=False)],'exports':{'facts':'plain'}})
 def test_stale_after_checkout(self):
  approve_outer(self.o,self.r,'A',g.result(self.p))
  with closing(sqlite3.connect(self.ctx)) as c,c:
   c.execute("INSERT INTO memory VALUES('rule-v3','fixture','decision','new rule','team','2026-12-24')")
   c.execute("INSERT INTO supersession VALUES('rule-v2','rule-v3')")
  with self.assertRaises(ValueError):b.checkout(self.o,self.r,'B',self.ctx)
 def test_revoked_audience(self):
  approve_outer(self.o,self.r,'A',g.result(self.p))
  with closing(sqlite3.connect(self.ctx)) as c,c:c.execute("UPDATE memory SET audience='local' WHERE id='rule-v2'")
  with self.assertRaises(ValueError):b.checkout(self.o,self.r,'B',self.ctx)
 def test_modified_source(self):
  with closing(sqlite3.connect(self.ctx)) as c,c:c.execute("UPDATE memory SET body='incorrect' WHERE id='rule-v2'")
  with self.assertRaises(ValueError):b.checkout(self.o,self.r,'A',self.ctx)
 def test_empty_missing(self):
  v=g.result(self.p,[]);p=g.decode(v['results']['facts'],'fixture');self.assertEqual(p['status'],'no_evidence')
  out=g.project_values(self.p,v,{'T':{'record_id':'rule-v2','path':['threshold'],'type':'integer'}})
  self.assertEqual(out['status'],'incomplete');self.assertEqual(out['missing'],{'T':'source_missing'})
 def test_wrong_type(self):
  out=g.project_values(self.p,g.result(self.p),{'T':{'record_id':'rule-v2','path':['threshold'],'type':'string'}})
  self.assertEqual(out['status'],'incomplete')
 def test_input_digest(self):
  p=copy.deepcopy(self.p);p['objective']='other'
  with self.assertRaises(ValueError):g.result(p)
 def test_conflicting_revision(self):
  e=g.available(self.p)[0];r=copy.deepcopy(e['source']);r['body']='different'
  with self.assertRaises(ValueError):g.packet('fixture',[e,g.record(r,'fixture')])
 def test_cli_clean_process(self):
  inp=self.d/'input.json';out=self.d/'output.json';b.save(inp,self.p)
  r=subprocess.run([sys.executable,'-B',str(ROOT/'grounded_evidence.py'),'capture',str(inp),str(out),'--select','rule-v2'],capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stderr)
  v=b.load(out);self.assertEqual(ids(g.decode(v['results']['facts'],'fixture')),{'rule-v2'})
  self.assertTrue(g.verify(self.p,v,True))
 def test_normal_mode_still_valid_no_bundle(self):
  rid=b.create(self.o,{'project':'fixture','objective':'low stock alert','stages':[stage('legacy',['r'],grounded=False)]})
  p=b.checkout(self.o,rid,'legacy',self.ctx);v={'schema':'harness-result/1','run':rid,'project':'fixture','stage':'legacy','input_digest':p['input_digest'],'results':{'r':'ordinary text'}}
  approve_outer(self.o,rid,'legacy',v)
 def test_oversize_rejected(self):
  v=g.result(self.p)
  v['results']['facts']='x'*16001
  with self.assertRaises(ValueError):b.submit(self.o,v)
if __name__=='__main__':unittest.main(verbosity=2)

