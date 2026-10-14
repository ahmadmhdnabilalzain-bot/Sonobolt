"""Read only the original experiment's latest small stage journals."""
import json
from pathlib import Path

base=Path('/tmp/djai-three-song-demo-20261013')
rows=[]
for p in sorted((base/'analysis').glob('*/*/jobs/job-*/worker-progress.json')):
    value=json.loads(p.read_bytes())
    rows.append({'path':str(p),**value})
for p in sorted((base/'analysis').glob('*/*/result.json')):
    v=json.loads(p.read_bytes())
    rows.append({'path':str(p),'status':v['status'],'elapsed_seconds':v.get('elapsed_seconds')})
for p in sorted((base/'analysis').glob('*/*/failed.json')):
    v=json.loads(p.read_bytes())
    rows.append({'path':str(p),'status':v['status'],'error':v.get('error')})
print(json.dumps(rows,indent=2))
