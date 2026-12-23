"""Owner-side, offline handoff bridge. No agent code execution or network access."""
import argparse, hashlib, json, re, sqlite3, uuid
from pathlib import Path
from contextlib import closing

def enc(v):
    return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
def digest(v): return hashlib.sha256(enc(v)).hexdigest()
def ident(x):
    if not isinstance(x,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}',x):
        raise ValueError('invalid identifier')
    return x
def load(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,v):
    with Path(p).open('x',encoding='utf-8') as f: f.write(enc(v).decode())
def graph(m):
    if set(m)!={'project','objective','stages'}: raise ValueError('invalid manifest')
    ident(m['project'])
    if not isinstance(m['objective'],str) or not 1<=len(m['objective'])<=4000: raise ValueError('invalid objective')
    if not isinstance(m['stages'],list) or not 1<=len(m['stages'])<=32: raise ValueError('invalid stage count')
    stages={}
    for s in m['stages']:
        if set(s)-{'grounded'}!={'id','agents','depends_on','audience','budget'} or type(s.get('grounded',False)) is not bool: raise ValueError('invalid stage contract')
        k=ident(s['id']); ident(s['audience'])
        if k in stages or s['audience']=='local': raise ValueError('duplicate stage or private audience')
        if not isinstance(s['agents'],list) or not 1<=len(s['agents'])<=16 or len(set(map(ident,s['agents'])))!=len(s['agents']): raise ValueError('invalid agents')
        if not isinstance(s['depends_on'],list) or len(set(map(ident,s['depends_on'])))!=len(s['depends_on']): raise ValueError('invalid dependency list')
        if type(s['budget'])!=int or not 512<=s['budget']<=1000000: raise ValueError('invalid budget')
        stages[k]=s
    done=set()
    while len(done)<len(stages):
        ready={k for k,s in stages.items() if k not in done and set(s['depends_on'])<=done}
        if not ready: raise ValueError('cycle or missing dependency')
        done|=ready
    return stages

def db(path):
    c=sqlite3.connect(path,timeout=10);c.row_factory=sqlite3.Row
    c.executescript('''
    CREATE TABLE IF NOT EXISTS stack_runs(id TEXT PRIMARY KEY, manifest TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS stack_steps(run TEXT NOT NULL,stage TEXT NOT NULL,state TEXT NOT NULL,input TEXT NOT NULL,output TEXT,PRIMARY KEY(run,stage));
    ''')
    return c

def create(c,m):
    graph(m); k=uuid.uuid4().hex
    with c: c.execute('INSERT OR IGNORE INTO stack_runs VALUES(?,?)',(k,enc(m).decode()))
    return k
def get(c,run,stage):
    r=c.execute('SELECT manifest FROM stack_runs WHERE id=?',(run,)).fetchone()
    if not r: raise ValueError('unknown run')
    m=json.loads(r['manifest']);s=graph(m).get(stage)
    if not s: raise ValueError('unknown stage')
    return m,s
def row(c,run,stage):
    return c.execute('SELECT * FROM stack_steps WHERE run=? AND stage=?',(run,stage)).fetchone()

def checkout(c,run,stage,context_db=None,retriever=None):
    m,s=get(c,run,stage)
    with c:
        c.execute('BEGIN IMMEDIATE')
        previous=row(c,run,stage)
        if previous:
            if previous['state']!='checked_out':raise ValueError('stage already submitted or reviewed')
            package=json.loads(previous['input'])
            if s.get('grounded') and context_db:
                from grounded_evidence import audit_current
                audit_current(package,context_db)
            return package
        parents=[]
        for dep in s['depends_on']:
            p=row(c,run,dep)
            if not p or p['state']!='approved':raise ValueError('dependency not approved: '+dep)
            v=json.loads(p['output'])
            from grounded_evidence import verify
            verify(json.loads(p['input']),v,graph(m)[dep].get('grounded',False))
            parents.append({'stage':dep,'digest':digest(v),'results':v['results']})
        ctx={'schema':'portable-context/1','project':m['project'],'objective':m['objective'],'records':[]}
        if context_db:
            # Owner-only read from existing Portable Context DB; exact project/audience, no local records.
            from retrieval import retrieve
            with closing(sqlite3.connect(Path(context_db).resolve().as_uri()+'?mode=ro',uri=True)) as src:
                src.row_factory=sqlite3.Row
                # retrieval creates supersession table if absent; use read-only snapshot in memory.
                with closing(sqlite3.connect(':memory:')) as tmp:
                    tmp.row_factory=sqlite3.Row
                    tmp.execute('CREATE TABLE memory(id TEXT PRIMARY KEY, project TEXT, kind TEXT, body TEXT, audience TEXT, created TEXT)')
                    tmp.execute('CREATE TABLE supersession(old_id TEXT PRIMARY KEY,new_id TEXT NOT NULL)')
                    sql='SELECT id,project,kind,body,audience,created FROM memory WHERE project=? AND audience=?'
                    if src.execute("SELECT 1 FROM sqlite_master WHERE name='supersession' AND type='table'").fetchone():
                        sql+=' AND id NOT IN (SELECT old_id FROM supersession)'
                    tmp.executemany('INSERT INTO memory VALUES(?,?,?,?,?,?)',src.execute(sql,(m['project'],s['audience'])))
                    if retriever is None:ctx=retrieve(tmp,m['project'],m['objective'],s['audience'],s['budget'])
                    else:
                        shell={'schema':'harness-handoff/1','run':run,'project':m['project'],'stage':stage,'objective':m['objective'],'agents':s['agents'],'context':ctx,'parents':parents,'input_digest':'0'*64}
                        available=s['budget']-(len(enc(shell))-len(enc(ctx)))
                        ctx=retriever(tmp,m['project'],m['objective'],s['audience'],available)
        body={'schema':'harness-handoff/1','run':run,'project':m['project'],'stage':stage,'objective':m['objective'],'agents':s['agents'],'context':ctx,'parents':parents}
        if s.get('grounded'):body['grounded']=True
        package={**body,'input_digest':digest(body)}
        if s.get('grounded') and context_db:
            from grounded_evidence import audit_current
            audit_current(package,context_db)
        if len(enc(package))>s['budget']: raise ValueError('handoff exceeds byte budget; owner must adjust manifest')
        c.execute('INSERT INTO stack_steps VALUES(?,?,?,?,NULL)',(run,stage,'checked_out',enc(package).decode()))
        return package

def submit(c,v):
    if not isinstance(v,dict) or set(v)!={'schema','run','project','stage','input_digest','results'} or v['schema']!='harness-result/1': raise ValueError('invalid result')
    m,s=get(c,v['run'],v['stage'])
    if m['project']!=v['project']: raise ValueError('project mismatch')
    if not isinstance(v['results'],dict) or set(v['results'])!=set(s['agents']): raise ValueError('agent result contract mismatch')
    if any(not isinstance(x,str) or not x.strip() or len(x)>16000 for x in v['results'].values()) or len(enc(v))>s['budget']: raise ValueError('invalid or oversized result')
    with c:
        c.execute('BEGIN IMMEDIATE')
        p=row(c,v['run'],v['stage'])
        if not p or p['state']!='checked_out': raise ValueError('no open checkout')
        if json.loads(p['input'])['input_digest']!=v['input_digest']: raise ValueError('wrong input digest')
        from grounded_evidence import verify
        verify(json.loads(p['input']),v,s.get('grounded',False))
        c.execute("UPDATE stack_steps SET state='pending',output=? WHERE run=? AND stage=?",(enc(v).decode(),v['run'],v['stage']))
    return digest(v)
def review(c,run,stage,expected,approve,context_db=None):
    with c:
        c.execute('BEGIN IMMEDIATE')
        p=row(c,run,stage)
        if not p or p['state']!='pending' or digest(json.loads(p['output']))!=expected:raise ValueError('no matching pending result')
        if approve:
            from grounded_evidence import verify
            _,s=get(c,run,stage)
            verify(json.loads(p['input']),json.loads(p['output']),s.get('grounded',False))
            if s.get('grounded') and context_db:
                from grounded_evidence import audit_current
                audit_current(json.loads(p['input']),context_db)
        c.execute('UPDATE stack_steps SET state=? WHERE run=? AND stage=?',('approved' if approve else 'rejected',run,stage))
def status(c,run):
    r=c.execute('SELECT manifest FROM stack_runs WHERE id=?',(run,)).fetchone()
    if not r:raise ValueError('unknown run')
    m=json.loads(r[0]);out=[]
    for k,s in graph(m).items():
        p=row(c,run,k)
        out.append({'stage':k,'agents':s['agents'],'depends_on':s['depends_on'],'state':p['state'] if p else 'waiting','output_digest':digest(json.loads(p['output'])) if p and p['output'] else None})
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',required=True);sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('create');a.add_argument('manifest')
    a=sub.add_parser('checkout');a.add_argument('run');a.add_argument('stage');a.add_argument('output');a.add_argument('--context-db')
    a=sub.add_parser('submit');a.add_argument('result')
    for cmd in ('approve','reject','inspect'):
        a=sub.add_parser(cmd);a.add_argument('run');a.add_argument('stage')
        if cmd!='inspect':
            a.add_argument('digest');a.add_argument('--context-db')
    a=sub.add_parser('status');a.add_argument('run')
    x=p.parse_args()
    with closing(db(x.db)) as c:
        if x.cmd=='create':print(create(c,load(x.manifest)))
        elif x.cmd=='checkout':save(x.output,checkout(c,x.run,x.stage,x.context_db));print('checked out')
        elif x.cmd=='submit':print(submit(c,load(x.result)))
        elif x.cmd in ('approve','reject'):review(c,x.run,x.stage,x.digest,x.cmd=='approve',x.context_db);print(x.cmd)
        elif x.cmd=='inspect':
            r=row(c,x.run,x.stage)
            if not r or not r['output']:raise ValueError('no result')
            print(json.dumps(json.loads(r['output']),ensure_ascii=True,indent=2))
        else:print(json.dumps(status(c,x.run),indent=2))
if __name__=='__main__':main()

