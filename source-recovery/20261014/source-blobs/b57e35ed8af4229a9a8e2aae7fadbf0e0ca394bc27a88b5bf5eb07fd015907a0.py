import json,shlex,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent.parent
code=r'''
import json
from pathlib import Path
base=Path('/workspaces/djai-engine/.runtime/temp/pytest-of-vscode/pytest-286')
rows=[]
files=list(base.rglob('failed.json'))
if len(files)>32:raise ValueError('bounded failure inventory')
for p in files:
    with p.open('rb') as f:b=f.read(8193)
    if len(b)>8192:raise ValueError('failure metadata bound')
    try:v=json.loads(b);rows.append({'path':str(p),'error':v.get('error'),'status':v.get('status')})
    except json.JSONDecodeError:rows.append({'path':str(p),'bytes':len(b),'parse':'incomplete'})
print(json.dumps({'schema':'unqualified-performance-worker-errors-v1','rows':rows,'no_media_read':True}))
'''
command='/workspaces/djai-engine/.venv/bin/python -I -B -c '+shlex.quote(code)
r=subprocess.run(['gh','codespace','ssh','-c','djai-development-6v9g59vpxqjj25jg9','--',command],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45)
if r.returncode:raise RuntimeError(r.stderr.decode()[:2000])
v=json.loads(r.stdout)
with (root/'.runtime/adjacent-set-performance-disk-failure-review/WORKER-ERRORS.json').open('xb') as f:f.write(r.stdout)
print(json.dumps(v))
