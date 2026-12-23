import os,json,base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
MAGIC=b'PCX1'
def key(password,salt):
 return Scrypt(salt=salt,length=32,n=2**17,r=8,p=1).derive(password.encode())
def encrypt(data,password):
 if len(password)<12:raise ValueError('Use at least 12 characters')
 salt=os.urandom(16);nonce=os.urandom(12)
 return MAGIC+salt+nonce+AESGCM(key(password,salt)).encrypt(nonce,data,MAGIC)
def decrypt(blob,password):
 if len(blob)<48 or blob[:4]!=MAGIC:raise ValueError('Invalid package')
 return AESGCM(key(password,blob[4:20])).decrypt(blob[20:32],blob[32:],MAGIC)
if __name__=='__main__':
 from cryptography.exceptions import InvalidTag
 data=b'private project context';pw='test password only'
 b=encrypt(data,pw)
 assert decrypt(b,pw)==data and data not in b and encrypt(data,pw)!=b
 for bad,p in [(b,'wrong password'),(b[:-1]+bytes([b[-1]^1]),pw)]:
  try:decrypt(bad,p)
  except InvalidTag:continue
  raise AssertionError('Authentication failed')
 print('PASS: round trip, ciphertext, randomization, wrong password, tamper rejection')

