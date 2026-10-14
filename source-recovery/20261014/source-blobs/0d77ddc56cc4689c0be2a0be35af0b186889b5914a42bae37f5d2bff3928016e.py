"""Admission only: fresh direct test scratch on existing host temp storage."""
import json,os,shutil,sys
from pathlib import Path
p=Path(sys.argv[1])
if not p.is_absolute() or p.parent!=Path('/tmp') or not p.name.startswith('djai-performance-'):
    raise ValueError('fixed host scratch namespace required')
if os.path.lexists(p) or p.resolve()!=p or any(q.resolve()!=q or q.is_symlink() for q in p.parents):
    raise ValueError('scratch must be fresh nonexistent and direct')
usage=shutil.disk_usage(p.parent)
if usage.free<8*1024**3:raise ValueError('eight GiB scratch admission required')
print(json.dumps({'scratch':str(p),'status':'fresh_direct','available_bytes':usage.free,'minimum_available_bytes':8*1024**3,
 'scratch_filesystem_change_disclosed':True,'created':False}))
