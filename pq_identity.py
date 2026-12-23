import base64,json,time,uuid,hashlib,sqlite3
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric import mlkem,mldsa
from cryptography.hazmat.primitives import serialization as s
from secure_package import encrypt,decrypt
from pq_exchange import seal,unseal
def enc(b):return base64.b64encode(b).decode('ascii')
def dec(b):return base64.b64decode(b,validate=True)
def public(k):return enc(k.public_key().public_bytes(s.Encoding.DER,s.PublicFormat.SubjectPublicKeyInfo))
def identity(path,password):
 k=mlkem.MLKEM768PrivateKey.generate();d=mldsa.MLDSA65PrivateKey.generate()
 data={n:enc(x.private_bytes(s.Encoding.DER,s.PrivateFormat.PKCS8,s.NoEncryption())) for n,x in [('kem',k),('sig',d)]}
 with open(path,'xb') as f:f.write(encrypt(json.dumps(data).encode(),password))
 return {'kem':public(k),'sig':public(d)}
def load(path,password):
 data=json.loads(decrypt(Path(path).read_bytes(),password))
 return tuple(s.load_der_private_key(dec(data[n]),None) for n in ('kem','sig'))
def peer_id(peer):
 return hashlib.sha384(dec(peer['kem'])+dec(peer['sig'])).hexdigest()
def send(payload,recipient,signer):
 k=s.load_der_public_key(dec(recipient['kem']))
 envelope={'id':str(uuid.uuid4()),'issued':int(time.time()),'recipient':peer_id(recipient),'payload':payload}
 return seal(json.dumps(envelope,separators=(',',':')).encode(),k,signer)
def receive(c,blob,keys,peer,now=None):
 k,d=keys
 signer=s.load_der_public_key(dec(peer['sig']))
 e=json.loads(unseal(blob,k,signer))
 now=int(time.time()) if now is None else now
 if type(e['issued'])!=int or not now-300<=e['issued']<=now+30:raise ValueError('Expired or future envelope')
 if e['recipient']!=peer_id({'kem':public(k),'sig':public(d)}):raise ValueError('Wrong identity')
 uuid.UUID(e['id'])
 c.execute('CREATE TABLE IF NOT EXISTS received(peer TEXT,id TEXT,issued INTEGER,PRIMARY KEY(peer,id))')
 with c:
  try:c.execute('INSERT INTO received VALUES(?,?,?)',(peer_id(peer),e['id'],e['issued']))
  except sqlite3.IntegrityError:raise ValueError('Replay rejected')
 return e['payload']
def test():
 import tempfile
 from contextlib import closing
 with tempfile.TemporaryDirectory() as tmp:
  a=Path(tmp)/'a';b=Path(tmp)/'b';pw='fixture password'
  pa=identity(a,pw);pb=identity(b,pw);ka=load(a,pw);kb=load(b,pw)
  blob=send({'context':'fixture'},pb,ka[1])
  with closing(sqlite3.connect(':memory:')) as c:
   assert receive(c,blob,kb,pa)=={'context':'fixture'}
   for now in (None,int(time.time())+301):
    try:receive(c,blob,kb,pa,now)
    except ValueError:pass
    else:raise AssertionError('Replay or expiration accepted')
  try:identity(a,pw)
  except FileExistsError:pass
  else:raise AssertionError('Identity overwrite')
 print('PASS: encrypted persistent identities, trusted peer exchange, replay rejection, expiry rejection, identity overwrite refusal')
if __name__=='__main__':test()

