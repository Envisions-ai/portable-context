import subprocess,sys,pathlib,json,time,hashlib,zipfile
ROOT=pathlib.Path(__file__).resolve().parent
TESTS=[('pq_identity.py',),('pq_exchange.py',),('context.py','test'),('retrieval.py',),('exchange.py','test'),('reconcile.py','test'),('compression.py',),('connector.py','test'),('encrypted_storage.py','--test'),('integration_test.py',)]
FILES=['pq_identity.py','pq_exchange.py','context.py','retrieval.py','exchange.py','reconcile.py','compression.py','connector.py','encrypted_storage.py','integration_test.py','interface.py','secure_package.py','build.py']
def main():
 results=[]
 for args in [(' -m'.strip(),'py_compile',*FILES),*TESTS]:
  t=time.monotonic()
  p=subprocess.run([sys.executable,*args],cwd=ROOT,capture_output=True,text=True,timeout=120)
  results.append({'command':list(args),'exit':p.returncode,'seconds':round(time.monotonic()-t,3),'output':p.stdout+p.stderr})
  print(args[0], 'PASS' if p.returncode==0 else 'FAIL',flush=True)
  if p.returncode:break
 ok=len(results)==len(TESTS)+1 and all(r['exit']==0 for r in results)
 receipt={'passed':ok,'results':results,'sha256':{f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in FILES}}
 (ROOT/'build_receipt.json').write_text(json.dumps(receipt,indent=2))
 if not ok:raise SystemExit(1)
 with zipfile.ZipFile(ROOT/'portable-context-source.zip','w',zipfile.ZIP_DEFLATED) as z:
  for f in FILES+['build_receipt.json','requirements.txt']:z.write(ROOT/f,f)
 print('Verified source package created; no database or credentials included')
if __name__=='__main__':main()



