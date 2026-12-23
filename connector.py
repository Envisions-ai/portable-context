import json,secrets,hmac,sqlite3
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from context import db
from contextlib import closing
from retrieval import retrieve
ROOT=Path(__file__).resolve().parent
def resolve(token,grants):
 for g in grants:
  if hmac.compare_digest(token,g['token']):return g
 return None
def query(token,req,grants):
 g=resolve(token,grants)
 if not g:return 401,{'error':'Unauthorized'}
 if req.get('project')!=g['project']:return 403,{'error':'Project denied'}
 objective=req.get('objective')
 if not isinstance(objective,str) or not objective.strip() or len(objective)>4000:return 400,{'error':'Invalid objective'}
 budget=req.get('budget',12000)
 if type(budget)!=int or not 512<=budget<=32000:return 400,{'error':'Invalid budget'}
 with closing(db()) as c:return 200,retrieve(c,g['project'],objective,g['audience'],budget)
class Handler(BaseHTTPRequestHandler):
 def do_POST(self):
  try:
   if self.path not in ('/v1/context','/v1/proposals'):return self.reply(404,{'error':'Not found'})
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=16384:return self.reply(400,{'error':'Invalid size'})
   auth=self.headers.get('Authorization','')
   if not auth.startswith('Bearer '):return self.reply(401,{'error':'Unauthorized'})
   req=json.loads(self.rfile.read(n))
   if not isinstance(req,dict):return self.reply(400,{'error':'Invalid request'})
   grants=json.loads((ROOT/'grants.json').read_text())
   if self.path=='/v1/proposals':
    from exchange import propose
    import hashlib
    g=resolve(auth[7:],grants)
    if not g:return self.reply(401,{'error':'Unauthorized'})
    if req.get('project')!=g['project']:return self.reply(403,{'error':'Project denied'})
    if not g.get('write',False):return self.reply(403,{'error':'Write denied'})
    with closing(db()) as c:i=propose(c,g['project'],g['audience'],hashlib.sha256(auth[7:].encode()).hexdigest()[:24],req.get('kind'),req.get('body'))
    return self.reply(202,{'id':i,'status':'pending'})
   self.reply(*query(auth[7:],req,grants))
  except (ValueError,TypeError):self.reply(400,{'error':'Invalid request'})
  except Exception:self.reply(500,{'error':'Request failed'})
 def reply(self,status,data):
  body=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def log_message(self,*args):pass
def main():
 import argparse
 p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
 a=s.add_parser('grant');a.add_argument('project');a.add_argument('audience');a.add_argument('--write',action='store_true')
 a=s.add_parser('revoke');a.add_argument('project');a.add_argument('audience')
 s.add_parser('serve');s.add_parser('test')
 x=p.parse_args();path=ROOT/'grants.json'
 if x.cmd=='test':
  g=[{'token':'test','project':'p','audience':'agent'}]
  assert query('bad',{},g)[0]==401
  assert query('test',{'project':'q'},g)[0]==403
  assert query('test',{'project':'p','objective':''},g)[0]==400
  assert query('test',{'project':'p','objective':'x','budget':999999},g)[0]==400
  print('PASS: unauthorized, cross-project, empty objective, excessive budget');return
 if x.cmd=='serve':
  if not path.exists():raise SystemExit('Create a grant first')
  ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever();return
 grants=json.loads(path.read_text()) if path.exists() else []
 grants=[g for g in grants if (g['project'],g['audience'])!=(x.project,x.audience)]
 if x.cmd=='grant':
  if x.audience=='local':raise SystemExit('Local audience cannot be granted')
  token=secrets.token_urlsafe(32);grants.append({'token':token,'project':x.project,'audience':x.audience,'write':x.write})
 tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(grants));tmp.replace(path)
 if x.cmd=='grant':print(token)
if __name__=='__main__':main()



