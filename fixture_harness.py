"""Three distinct local fixture harness roles; replace with actual harness integration."""
import sys,json
from pathlib import Path
stage,inp,out=sys.argv[1:]
p=json.loads(Path(inp).read_text())
if stage=='discover':
    assert any(r['body']=='inventory units 4 and 7' for r in p['context']['records'])
    results={'reader':'4,7','checker':'two quantities'}
elif stage=='compute':
    nums=list(map(int,p['parents'][0]['results']['reader'].split(',')))
    results={'adder':str(sum(nums)),'validator':str(nums[0]+nums[1])}
elif stage=='review':
    a=p['parents'][0]['results']['reader'];b=p['parents'][1]['results']
    n=sum(map(int,a.split(',')));assert n==int(b['adder'])==int(b['validator'])
    results={'auditor':f'{n} verified','formatter':f'Inventory total: {n}'}
else:raise ValueError('unknown fixture')
Path(out).write_text(json.dumps({'schema':'harness-result/1','run':p['run'],'project':p['project'],'stage':stage,'input_digest':p['input_digest'],'results':results}),encoding='utf-8')

