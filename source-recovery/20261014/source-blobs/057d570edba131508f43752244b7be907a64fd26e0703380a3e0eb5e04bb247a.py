"""Exact frozen bridge selection scratch admission, without creating a path."""
import hashlib,json,os,shutil,sys
from pathlib import Path
root=Path('/workspaces/djai-engine')
f=root/'development/adjacent-tempo-set-performance-subprocess-candidate/SOURCE-ADMITTED268-FREEZE.json'
b=f.read_bytes()
assert(len(b),hashlib.sha256(b).hexdigest())==(68709,'554bc9636fca13e4a7622777711d10c2892f38e4200f344a72968ca644a46b3d')
freeze=json.loads(b);name='development/adjacent-tempo-set-performance-subprocess-candidate/SUBPROCESS-SIX-SELECTION.json'
rows=[r for r in freeze['files'] if r['path']==name];assert len(rows)==1
r=rows[0];raw=(root/name).read_bytes()
assert(len(raw),hashlib.sha256(raw).hexdigest())==(r['bytes'],r['sha256'])
s=json.loads(raw);paths=[a.split('=',1)[1] for a in s['argv'] if a.startswith('--basetemp=')]
assert len(paths)==1 and sys.argv[1]==paths[0]
p=Path(sys.argv[1])
if not p.is_absolute() or p.parent!=Path('/tmp') or not p.name.startswith('djai-adjacent-set-bridge268-'):
 raise ValueError('Exact bridge scratch namespace required')
if os.path.lexists(p) or p.resolve()!=p or any(q.resolve()!=q or q.is_symlink() for q in p.parents):
 raise ValueError('Fresh nonexistent direct scratch required')
free=shutil.disk_usage(p.parent).free
if free<8*1024**3:raise ValueError('Eight GiB scratch admission required')
print(json.dumps({'status':'fresh_direct','scratch':str(p),'available_bytes':free,'minimum_available_bytes':8*1024**3,'created':False,'source_identity_count':328,'scratch_filesystem_change_disclosed':True}))
