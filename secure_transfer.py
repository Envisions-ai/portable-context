"""Offline encrypted Portable Context file exchange. No ambient network access."""
import argparse, pathlib, json, sqlite3, getpass, tempfile
from contextlib import closing
from pq_identity import identity,load,send,receive,peer_id,public
from secure_package import encrypt,decrypt
MAX=1_000_000
def read_json(p):
    p=pathlib.Path(p)
    if p.stat().st_size>MAX:raise ValueError('file too large')
    return json.loads(p.read_text(encoding='utf-8-sig'))
def write_new(p,b):
    with pathlib.Path(p).open('xb') as f:f.write(b)
def create_identity(key,pub,password):
    if pathlib.Path(key).exists() or pathlib.Path(pub).exists():raise FileExistsError('identity destination must be new')
    p=identity(key,password);write_new(pub,json.dumps(p).encode());return peer_id(p)
def seal_file(source,output,key,password,peer_file):
    src=read_json(source);peer=read_json(peer_file)
    if not isinstance(src,dict) or src.get('schema') not in ('harness-handoff/1','harness-result/1','portable-context/1'):raise ValueError('unsupported envelope')
    keys=load(key,password);blob=send(src,peer,keys[1]);write_new(output,blob);return peer_id(peer)
def open_file(source,output,key,password,peer_file,replay_db):
    if pathlib.Path(output).exists():raise FileExistsError('output already exists')
    p=pathlib.Path(source)
    if p.stat().st_size>4*MAX:raise ValueError('encrypted file too large')
    peer=read_json(peer_file);keys=load(key,password)
    with closing(sqlite3.connect(replay_db)) as c:
        value=receive(c,p.read_bytes(),keys,peer)
    if not isinstance(value,dict) or value.get('schema') not in ('harness-handoff/1','harness-result/1','portable-context/1'):raise ValueError('unsupported authenticated envelope')
    write_new(output,json.dumps(value,ensure_ascii=False).encode());return value
def test():
    with tempfile.TemporaryDirectory() as t:
        d=pathlib.Path(t);pw='fixture strong password'
        a,b,c=[(d/(n+'.key'),d/(n+'.pub')) for n in 'abc']
        for k,p in (a,b,c):create_identity(k,p,pw)
        payload={'schema':'harness-handoff/1','fixture':'blue'}
        source=d/'input.json';source.write_text(json.dumps(payload));blob=d/'exchange.pcx'
        seal_file(source,blob,a[0],pw,b[1]);out=d/'received.json';db=d/'replay.db'
        assert open_file(blob,out,b[0],pw,a[1],db)==payload
        for raw,target,peer,replay in [(blob,d/'replayed',a[1],db),(blob,d/'wrong-sender',c[1],d/'r2.db')]:
            try:open_file(raw,target,b[0],pw,peer,replay)
            except Exception:assert not target.exists()
            else:raise AssertionError('unsafe exchange accepted')
        tamper=d/'tamper.pcx';v=bytearray(blob.read_bytes());v[len(v)//2]^=1;tamper.write_bytes(v)
        try:open_file(tamper,d/'tamper-output',b[0],pw,a[1],d/'r3.db')
        except Exception:assert not (d/'tamper-output').exists()
        else:raise AssertionError('tamper accepted')
        try:open_file(blob,d/'wrong-recipient',c[0],pw,a[1],d/'r4.db')
        except Exception:assert not (d/'wrong-recipient').exists()
        else:raise AssertionError('wrong recipient accepted')
        try:create_identity(a[0],a[1],pw)
        except FileExistsError:pass
        else:raise AssertionError('overwrite')
    print('PASS: offline authenticated encrypted handoff, replay, wrong signer, tamper, wrong recipient, identity overwrite')
def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('identity');a.add_argument('key');a.add_argument('public')
    for cmd in ('seal','open'):
        a=s.add_parser(cmd);a.add_argument('input');a.add_argument('output');a.add_argument('--key',required=True);a.add_argument('--peer',required=True)
        if cmd=='open':a.add_argument('--replay-db',required=True)
    s.add_parser('test');x=p.parse_args()
    if x.cmd=='test':test();return
    pw=getpass.getpass('Local identity password: ')
    if x.cmd=='identity':
        if pw!=getpass.getpass('Confirm: '):raise SystemExit('passwords differ')
        print('Public identity fingerprint:',create_identity(x.key,x.public,pw))
    else:
        print('Peer fingerprint:',peer_id(read_json(x.peer)))
        if input('Confirm trusted peer fingerprint and intended plaintext/output destination? type YES: ')!='YES':raise SystemExit('cancelled')
        if x.cmd=='seal':seal_file(x.input,x.output,x.key,pw,x.peer)
        else:open_file(x.input,x.output,x.key,pw,x.peer,x.replay_db)
if __name__=='__main__':main()

