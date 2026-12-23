"""Checkout with owner/verified-producer declared required role metadata."""
import argparse,contextlib
import stack_bridge as b,grounded_evidence as g,protected_retrieval as pr
def checkout(stack_db,context_db,run,stage,roles,max_records=8):
 if not isinstance(roles,(list,tuple)) or not roles or len(set(roles))!=len(roles) or not all(isinstance(x,str) and x.strip() for x in roles):raise ValueError('declare distinct required roles')
 if type(max_records)!=int or not len(roles)<=max_records<=64:raise ValueError('invalid record budget')
 with contextlib.closing(b.db(stack_db)) as c:
  _,contract=b.get(c,run,stage)
  if not contract.get('grounded'):raise ValueError('protected checkout requires a grounded stage')
  p=b.checkout(c,run,stage,context_db,retriever=lambda db,project,objective,audience,budget:pr.retrieve(db,project,objective,audience,budget,required_roles=roles,max_records=max_records))
  g.audit_current(p,context_db)
  actual=[r['kind'] for r in p['context']['records']]
  if set(actual)!=set(roles) or len(actual)!=len(roles):raise ValueError('pinned checkout does not match exact protected roles; create a new run')
  for role in roles:
   if actual.count(role)!=1:raise ValueError('pinned checkout lacks an unambiguous required role; create a new run')
  return p
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('stack-db','context-db','run','stage','output'):p.add_argument('--'+k,required=True)
 p.add_argument('--require-role',action='append',required=True)
 p.add_argument('--max-records',type=int,default=8)
 a=p.parse_args()
 b.save(a.output,checkout(a.stack_db,a.context_db,a.run,a.stage,a.require_role,a.max_records))
 print('Protected grounded checkout saved. All required roles present; review before transferring.')
if __name__=='__main__':main()
