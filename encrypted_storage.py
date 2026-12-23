import sqlite3, tempfile, pathlib, getpass, os
from contextlib import closing
from secure_package import encrypt,decrypt
def snapshot(source):
 with closing(sqlite3.connect(source)) as c:
  return c.serialize()
def verify(data):
 c=sqlite3.connect(':memory:')
 try:
  c.deserialize(data)
  if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Database integrity failed')
  return c.execute("SELECT count(*) FROM memory").fetchone()[0]
 finally:c.close()
def migrate(source,dest,password):
 data=snapshot(source);count=verify(data)
 blob=encrypt(data,password)
 if decrypt(blob,password)!=data:raise ValueError('Roundtrip mismatch')
 with open(dest,'xb') as f:f.write(blob);f.flush();os.fsync(f.fileno())
 if verify(decrypt(pathlib.Path(dest).read_bytes(),password))!=count:raise ValueError('Record count mismatch')
 return count
def test():
 with tempfile.TemporaryDirectory() as d:
  p=pathlib.Path(d)/'source.db';q=pathlib.Path(d)/'encrypted.pcx'
  with closing(sqlite3.connect(p)) as c:
   c.execute('CREATE TABLE memory(body TEXT)');c.execute("INSERT INTO memory VALUES('private fixture')");c.commit()
  assert migrate(p,q,'fixture password')==1
  assert b'private fixture' not in q.read_bytes()
  assert p.exists()
  try:migrate(p,q,'fixture password')
  except FileExistsError:pass
  else:raise AssertionError('overwrite')
  print('PASS: encrypted snapshot, integrity, record count, source preservation, overwrite refusal')
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--test',action='store_true');p.add_argument('--source');p.add_argument('--dest');a=p.parse_args()
 if a.test:test()
 else:
  if not a.source or not a.dest:p.error('source and dest required')
  pw=getpass.getpass('Password: ')
  if pw!=getpass.getpass('Confirm: '):raise SystemExit('Passwords differ')
  print('Verified records:',migrate(a.source,a.dest,pw))


