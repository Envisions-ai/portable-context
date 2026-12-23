"""Grounded handoff protocol: exact scoped source records, not generated claims.
An owner-reviewed snapshot is not a proof of truth or current authorization on another machine.
"""
import argparse,json,sqlite3
from pathlib import Path
from contextlib import closing
import stack_bridge as b
SCHEMA='grounded-evidence/1'
FIELDS={'id','project','kind','body','audience','created'}

def record(r,project):
    if not isinstance(r,dict) or set(r)!=FIELDS or any(not isinstance(r[k],str) or not r[k] for k in FIELDS):
        raise ValueError('invalid source record')
    if r['project']!=project or r['audience']=='local':raise ValueError('record outside transferable scope')
    return {'digest':b.digest(r),'source':r}

def packet(project,entries):
    by={};seen={}
    for e in entries:
        if not isinstance(e,dict) or set(e)!={'digest','source'} or e!=record(e['source'],project):
            raise ValueError('source digest or structure mismatch')
        key=e['source']['id']
        if key in seen and seen[key]!=e['digest']:raise ValueError('conflicting revisions for source '+key)
        seen[key]=e['digest'];by[e['digest']]=e
    return {'schema':SCHEMA,'project':project,'status':'source_records' if by else 'no_evidence','records':[by[d] for d in sorted(by)]}

def decode(text,project):
    if not isinstance(text,str):return None
    try:p=json.loads(text)
    except (ValueError,TypeError):return None
    if not isinstance(p,dict) or p.get('schema')!=SCHEMA:return None
    if set(p)!={'schema','project','status','records'} or p['project']!=project or not isinstance(p['records'],list):
        raise ValueError('invalid grounded evidence envelope')
    if p!=packet(project,p['records']) or b.enc(p).decode()!=text:raise ValueError('noncanonical or conflicting evidence')
    return p

def available(p):
    if not isinstance(p,dict) or p.get('schema')!='harness-handoff/1' or b.digest({k:v for k,v in p.items() if k!='input_digest'})!=p.get('input_digest'):
        raise ValueError('invalid checkout digest')
    project=p['project'];entries=[record(r,project) for r in p['context']['records']]
    for parent in p['parents']:
        for t in parent['results'].values():
            v=decode(t,project)
            if v is not None:entries.extend(v['records'])
    return packet(project,entries)['records']

def make(p,selection=None,agent=None):
    if agent is None:
        if len(p['agents'])!=1:raise ValueError('choose a single-agent checkout or use nested exports')
        agent=p['agents'][0]
    if agent not in p['agents']:raise ValueError('agent not in checkout')
    universe=available(p)
    if selection is not None:
        if len(set(selection))!=len(selection):raise ValueError('duplicate requested source')
        entries=[]
        for s in selection:
            matches=[e for e in universe if s in (e['source']['id'],e['digest'])]
            if len(matches)!=1:raise ValueError('unknown or ambiguous authorized evidence '+s)
            entries.extend(matches)
    else:entries=universe
    return b.enc(packet(p['project'],entries)).decode()

def result(p,selection=None):
    if len(p['agents'])!=1:raise ValueError('one agent required; use nested exports to assemble a harness')
    return {'schema':'harness-result/1','run':p['run'],'project':p['project'],'stage':p['stage'],'input_digest':p['input_digest'],'results':{p['agents'][0]:make(p,selection)}}

def verify(p,v,required=False):
    if not isinstance(v,dict) or v.get('input_digest')!=p['input_digest'] or v.get('project')!=p['project'] or v.get('run')!=p['run'] or v.get('stage')!=p['stage'] or set(v.get('results',{}))!=set(p['agents']):
        raise ValueError('result is not bound to checkout')
    allowed=None
    for agent,t in v['results'].items():
        evidence=decode(t,p['project'])
        if evidence is None:
            if required:raise ValueError('grounded evidence required for '+agent)
            continue
        if allowed is None:allowed={e['digest']:e for e in available(p)}
        for e in evidence['records']:
            if allowed.get(e['digest'])!=e:raise ValueError('invented, altered or unapproved source evidence')
    return True

def audit_current(p,context_db):
    """Check only already-authorized record IDs, if the original store is accessible."""
    entries=available(p)
    with closing(sqlite3.connect(Path(context_db).resolve().as_uri()+'?mode=ro',uri=True)) as c:
        c.row_factory=sqlite3.Row
        has=c.execute("SELECT 1 FROM sqlite_master WHERE name='supersession' AND type='table'").fetchone()
        for e in entries:
            sid=e['source']['id']
            sql='SELECT id,project,kind,body,audience,created FROM memory WHERE id=? AND project=? AND audience=?'
            if has:sql+=' AND id NOT IN (SELECT old_id FROM supersession)'
            r=c.execute(sql,(sid,e['source']['project'],e['source']['audience'])).fetchone()
            if r is None or record(dict(r),p['project'])!=e:raise ValueError('source changed, revoked, absent or superseded: '+sid)
    return len(entries)

def project_values(p,v,contract):
    """Project already-stored structured values; paths are owner-specified, never inferred.
    Free-text evidence remains unchanged. Missing or wrong types are reported, not guessed.
    """
    verify(p,v,True)
    if not isinstance(contract,dict) or not 1<=len(contract)<=128:raise ValueError('invalid projection contract')
    entries=packet(p['project'],[e for text in v['results'].values() for e in decode(text,p['project'])['records']])['records']
    by_id={e['source']['id']:e for e in entries}
    def unique_pairs(pairs):
        d={}
        for k,x in pairs:
            if k in d:raise ValueError('duplicate JSON key')
            d[k]=x
        return d
    values={};missing={}
    for label,spec in contract.items():
        b.ident(label)
        if not isinstance(spec,dict) or set(spec)!={'record_id','path','type'} or not isinstance(spec['record_id'],str) or not isinstance(spec['path'],list) or not 1<=len(spec['path'])<=16 or any(not isinstance(k,str) or not k for k in spec['path']) or spec['type'] not in ('string','integer','number','boolean'):
            raise ValueError('invalid field contract')
        e=by_id.get(spec['record_id'])
        if e is None:missing[label]='source_missing';continue
        try:
            value=json.loads(e['source']['body'],object_pairs_hook=unique_pairs,parse_constant=lambda s: (_ for _ in ()).throw(ValueError('nonfinite constant')))
            for k in spec['path']:
                if not isinstance(value,dict):raise ValueError('non-object path')
                value=value[k]
            check={'string':lambda x:type(x) is str,'integer':lambda x:type(x) is int,'number':lambda x:type(x) in (int,float) and (type(x) is int or __import__('math').isfinite(x)),'boolean':lambda x:type(x) is bool}
            if not check[spec['type']](value):raise ValueError('wrong type')
            values[label]={'value':value,'source_id':e['source']['id'],'source_digest':e['digest'],'path':spec['path']}
        except (ValueError,KeyError,TypeError,OverflowError):missing[label]='unavailable_or_wrong_type'
    return {'schema':'grounded-projection/1','project':p['project'],'input_digest':p['input_digest'],'result_digest':b.digest(v),'status':'complete' if not missing else 'incomplete','values':values,'missing':missing}

def main():
    a=argparse.ArgumentParser(description=__doc__);sub=a.add_subparsers(dest='cmd',required=True)
    x=sub.add_parser('capture');x.add_argument('input');x.add_argument('output');x.add_argument('--select',action='append',help='exact authorized source ID or digest; omit for all scoped evidence')
    x=sub.add_parser('verify');x.add_argument('input');x.add_argument('result')
    x=sub.add_parser('audit-current');x.add_argument('input');x.add_argument('context_db')
    x=sub.add_parser('project');x.add_argument('input');x.add_argument('result');x.add_argument('contract');x.add_argument('output')
    args=a.parse_args();p=b.load(args.input)
    if args.cmd=='capture':b.save(args.output,result(p,args.select));print('Pending owner review: exact source records captured; no generated claims')
    elif args.cmd=='verify':verify(p,b.load(args.result),True);print('PASS: source integrity and checkout scope; not truth verification')
    elif args.cmd=='project':
        out=project_values(p,b.load(args.result),b.load(args.contract));b.save(args.output,out);print(out['status'],len(out['values']),len(out['missing']))
    else:print('PASS: current source revisions checked',audit_current(p,args.context_db))
if __name__=='__main__':main()

