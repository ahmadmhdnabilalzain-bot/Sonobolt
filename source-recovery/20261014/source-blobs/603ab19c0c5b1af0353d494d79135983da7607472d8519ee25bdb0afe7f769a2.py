"""Literal original cloud and alias record verification; no project imports."""
import hashlib,json,stat
from pathlib import Path
root=Path('/workspaces/djai-engine')
f=root/'development/adjacent-tempo-set-performance-subprocess-candidate/SOURCE-ADMITTED268-FREEZE.json';b=f.read_bytes()
assert(len(b),hashlib.sha256(b).hexdigest())==(68709,'554bc9636fca13e4a7622777711d10c2892f38e4200f344a72968ca644a46b3d')
frozen=json.loads(b);name='development/adjacent-tempo-set-performance-subprocess-candidate/QUALIFIED-CLOUD-REFERENCE-ALIASES.json'
row=next(r for r in frozen['files'] if r['path']==name);raw=(root/name).read_bytes()
assert(len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
records=json.loads(raw)['records'];assert len(records)==12
checked=[]
for record in records:
 for key in ('original_cloud_reference','local_and_transfer_alias'):
  r=record[key];p=Path(r['path']);p=p if p.is_absolute() else root/p
  if not p.is_relative_to(root) or p.resolve()!=p or p.is_symlink():raise ValueError('Direct project record required')
  before=p.lstat()
  if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:raise ValueError('Single-link regular record required')
  body=p.read_bytes();after=p.lstat()
  if before!=after or(len(body),hashlib.sha256(body).hexdigest())!=(r['bytes'],r['sha256']):raise ValueError('Original record differs')
  checked.append(str(p))
assert len(checked)==24
print(json.dumps({'original_cloud_records_checked':12,'alias_occurrences_checked':12,'errors':[],'scope':'literal bytes only; no imports/numerical execution'}))
