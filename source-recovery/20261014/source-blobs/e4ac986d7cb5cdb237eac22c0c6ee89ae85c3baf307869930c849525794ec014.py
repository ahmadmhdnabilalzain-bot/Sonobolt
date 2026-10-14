"""Exact frozen twenty-process scratch admission; creates nothing."""
import hashlib,json,os,shutil,sys
from pathlib import Path
root=Path('/workspaces/djai-engine')
f=root/'development/adjacent-tempo-set-twenty-subprocess-candidate/SOURCE-PROPOSAL.json';b=f.read_bytes()
assert(len(b),hashlib.sha256(b).hexdigest())==(70556,'f99ad20535f045a024148210165fd27fab292702bf8df83dd099fa9afbdc4212')
freeze=json.loads(b);name='development/adjacent-tempo-set-twenty-subprocess-candidate/SELECTION.json'
rows=[r for r in freeze['files'] if r['path']==name];assert len(rows)==1
r=rows[0];raw=(root/name).read_bytes()
assert(len(raw),hashlib.sha256(raw).hexdigest())==(r['bytes'],r['sha256'])
s=json.loads(raw);paths=[a.split('=',1)[1] for a in s['argv'] if a.startswith('--basetemp=')]
assert len(paths)==1 and sys.argv[1]==paths[0]
p=Path(sys.argv[1])
if not p.is_absolute() or p.parent!=Path('/tmp') or not p.name.startswith('djai-adjacent-twenty-process-'):
 raise ValueError('Exact twenty-process scratch namespace required')
if os.path.lexists(p) or p.resolve()!=p or any(q.resolve()!=q or q.is_symlink() for q in p.parents):
 raise ValueError('Fresh nonexistent direct scratch required')
free=shutil.disk_usage(p.parent).free
if free<8*1024**3:raise ValueError('Eight GiB scratch admission required')
print(json.dumps({'status':'fresh_direct','scratch':str(p),'available_bytes':free,'minimum_available_bytes':8*1024**3,'created':False,'source_identity_count':340,'scratch_filesystem_change_disclosed':True}))
