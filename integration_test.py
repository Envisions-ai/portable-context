import tempfile, pathlib, threading, json, urllib.request, urllib.error
import context,connector
from exchange import init,review
from compression import compact
from secure_package import encrypt,decrypt
from contextlib import closing
from http.server import ThreadingHTTPServer
def test():
 with tempfile.TemporaryDirectory() as d:
  root=pathlib.Path(d);context.ROOT=connector.ROOT=root
  (root/'grants.json').write_text(json.dumps([{'token':'fixture','project':'p','audience':'agent','write':True}]))
  with closing(context.db()) as c:
   context.add(c,'p','decision','solver baseline','agent')
   context.add(c,'p','decision','solver secret','local')
   context.add(c,'p','decision','solver baseline','agent')
   data=compact(c,'p','solver','agent')
   assert len(data['records'])==1
   raw=json.dumps(data).encode();assert decrypt(encrypt(raw,'fixture password'),'fixture password')==raw
  server=ThreadingHTTPServer(('127.0.0.1',0),connector.Handler)
  t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
  def post(path,data,token='fixture'):
   req=urllib.request.Request('http://127.0.0.1:'+str(server.server_port)+path,json.dumps(data).encode(),{'Authorization':'Bearer '+token,'Content-Type':'application/json'})
   try:
    with urllib.request.urlopen(req,timeout=5) as r:return r.status,json.load(r)
   except urllib.error.HTTPError as e:return e.code,json.load(e)
  try:
   status,r=post('/v1/context',{'project':'p','objective':'solver'})
   assert status==200 and len(r['records'])==2 and 'secret' not in json.dumps(r)
   assert post('/v1/context',{'project':'q','objective':'solver'})[0]==403
   status,r=post('/v1/proposals',{'project':'p','kind':'discovery','body':'solver calibration'})
   assert status==202
   with closing(context.db()) as c:
    review(c,r['id'],True)
    assert c.execute("SELECT audience FROM memory WHERE id=?",(r['id'],)).fetchone()[0]=='local'
   assert post('/v1/context',{'project':'p','objective':'calibration'})[1]['records']==[]
   (root/'grants.json').write_text('[]')
   assert post('/v1/context',{'project':'p','objective':'solver'})[0]==401
  finally:server.shutdown();server.server_close();t.join()
 print('PASS: isolated HTTP workflow, compression, encrypted transfer, proposal approval, privacy, revocation')
if __name__=='__main__':test()

