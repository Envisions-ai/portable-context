import tempfile,pathlib,sqlite3,json
from contextlib import closing
import protected_retrieval as pr,protected_tool as pt,stack_bridge as b
pr.test()
with tempfile.TemporaryDirectory() as td:
 d=pathlib.Path(td);src=d/'context.db'
 with closing(sqlite3.connect(src)) as c,c:
  c.execute('CREATE TABLE memory(id TEXT PRIMARY KEY,project TEXT,kind TEXT,body TEXT,audience TEXT,created TEXT)')
  c.executemany('INSERT INTO memory VALUES(?,?,?,?,?,?)',[('a','p','approved-decision','decision','public','2026'),('b','p','verified-completion','done','public','2026'),('secret','p','approved-decision','private','local','2026')])
 with closing(b.db(d/'stack.db')) as o:
  run=b.create(o,{'project':'p','objective':'completed task','stages':[{'id':'a','agents':['worker'],'depends_on':[],'audience':'public','budget':12000,'grounded':True}]})
 p=pt.checkout(d/'stack.db',src,run,'a',['approved-decision','verified-completion'])
 assert [x['id'] for x in p['context']['records']]==['a','b']
 with closing(sqlite3.connect(src)) as c,c:c.execute("UPDATE memory SET body='changed' WHERE id='a'")
 try:pt.checkout(d/'stack.db',src,run,'a',['approved-decision','verified-completion'])
 except (ValueError,KeyError):pass
 else:raise AssertionError('stale pinned checkout accepted')
 print('2 entrypoint checks: exact owner roles, stale pinned checkout rejected')
