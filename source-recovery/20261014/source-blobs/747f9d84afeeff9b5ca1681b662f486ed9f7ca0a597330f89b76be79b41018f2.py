from pathlib import Path
import json
root=Path('/workspaces/djai-engine')
matches=[]
for p in (root/'.runtime/verification').glob('guarded-*/result.json'):
    try:
        r=json.loads(p.read_bytes())
    except (OSError,ValueError):
        continue
    if any(str(c).endswith('/two_case_admission/run_dbn.py') for c in r.get('command',[])):
        matches.append((p.stat().st_mtime_ns,p,r))
if not matches:
    raise SystemExit('No matching original guard record')
_,p,r=max(matches,key=lambda v:v[0])
outputs=[]
for folder in (root/'.runtime/finite-b03-dbn-launch').glob('launch-*/worker/b03-fixed-decoders-*'):
    outputs.append({'directory':str(folder),'files':[f.name for f in folder.iterdir() if f.is_file()]})
print(json.dumps({'guard':str(p.parent),'status':r.get('status'),'returncode':r.get('returncode'),'outputs':outputs}))
