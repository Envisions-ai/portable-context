import os,struct
from cryptography.hazmat.primitives.asymmetric import mlkem,mldsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
from cryptography.exceptions import InvalidSignature,InvalidTag
MAGIC=b'PCPQ1'
def key(secret,kem):
 return HKDF(algorithm=hashes.SHA384(),length=32,salt=None,info=MAGIC+kem).derive(secret)
def seal(data,recipient,signer):
 if len(data)>16*1024*1024:raise ValueError('Payload too large')
 secret,kem=recipient.encapsulate()
 nonce=os.urandom(12);header=MAGIC+kem+nonce
 body=header+AESGCM(key(secret,kem)).encrypt(nonce,data,header)
 sig=signer.sign(body)
 return struct.pack('>I',len(sig))+sig+body
def unseal(blob,recipient,trusted_sender):
 if not 4<=len(blob)<=17*1024*1024:raise ValueError('Invalid size')
 n=struct.unpack('>I',blob[:4])[0]
 if n!=3309:raise ValueError('Invalid signature size')
 sig,body=blob[4:4+n],blob[4+n:]
 if len(body)<1121 or not body.startswith(MAGIC):raise ValueError('Invalid envelope')
 trusted_sender.verify(sig,body)
 kem=body[5:1093];nonce=body[1093:1105]
 return AESGCM(key(recipient.decapsulate(kem),kem)).decrypt(nonce,body[1105:],body[:1105])
def test():
 r=mlkem.MLKEM768PrivateKey.generate();s=mldsa.MLDSA65PrivateKey.generate()
 data=b'private context fixture';b=seal(data,r.public_key(),s)
 assert unseal(b,r,s.public_key())==data
 assert data not in b and b!=seal(data,r.public_key(),s)
 for blob,recipient,sender in [(b[:-1]+bytes([b[-1]^1]),r,s.public_key()),(b,mlkem.MLKEM768PrivateKey.generate(),s.public_key()),(b,r,mldsa.MLDSA65PrivateKey.generate().public_key())]:
  try:unseal(blob,recipient,sender)
  except (InvalidSignature,InvalidTag,ValueError):pass
  else:raise AssertionError('Invalid envelope accepted')
 print('PASS: ML-KEM-768, ML-DSA-65, AES-256-GCM roundtrip, randomized envelope, tamper rejection, wrong recipient and signer rejection')
if __name__=='__main__':test()

