"""Collect terminal case metadata only; no audio, imports or DSP."""
import hashlib,json,os,stat,zipfile
from pathlib import Path
root=Path('/workspaces/djai-engine');assert Path.cwd()==root
case=root/'.runtime/verification-workspaces/retained-positive-1992063c2305492faa56514e09c013cf/test_retained_two_originals_sh0'
controller=case/'outputs/ui-job-86290358c2de4a339a1ba8ba49934343/controller-result.json'
v=json.loads(controller.read_bytes());assert v['status'] not in ('running','pending') and v['cleanup_complete'] is True
files=sorted(p for p in case.rglob('*') if p.is_file() and p.suffix in ('.json','.txt','.log'))
assert 1<=len(files)<=1000 and sum(p.stat().st_size for p in files)<=64*1024**2
archive=root/'.runtime/constrained-retained-upload-actual-case-metadata.zip';rows=[]
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
 for p in files:
  assert p.resolve()==p and not p.is_symlink();before=p.stat();assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=16*1024**2
  for parent in p.parents:assert parent.resolve()==parent and not parent.is_symlink() and parent.is_dir()
  b=p.read_bytes();after=p.stat();keys=('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns');assert tuple(getattr(before,k) for k in keys)==tuple(getattr(after,k) for k in keys) and len(b)==before.st_size
  name=p.relative_to(case).as_posix();row={'path':str(p),'archive_member':name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()};rows.append(row);z.writestr(name,b)
receipt={'schema':'terminal-case-literal-metadata-collection-v1','scope':'metadata only, no WAV or sample reads','case':str(case),'controller_status':v['status'],'records':rows,'archive':{'path':str(archive),'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest()}}
p=root/'.runtime/constrained-retained-upload-actual-case-metadata.json';p.open('x').write(json.dumps(receipt,indent=2)+'\n');print(json.dumps({'members':len(rows),'archive':receipt['archive'],'receipt_bytes':p.stat().st_size,'receipt_sha256':hashlib.sha256(p.read_bytes()).hexdigest()}))
