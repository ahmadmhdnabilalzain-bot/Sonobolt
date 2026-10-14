"""Inventory only disposable WAVs in three explicit historical pytest caches."""
import hashlib,json,os,pathlib,stat
base=pathlib.Path('/workspaces/djai-engine/.runtime/temp/pytest-of-vscode')
targets=[base/name for name in ('pytest-281','pytest-284','pytest-285')]
out=pathlib.Path('/tmp/djai-pytest-audio-cleanup-20261010')
out.mkdir(exist_ok=False)
def stamp(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
rows=[]
for target in targets:
 assert target.resolve(strict=True)==target and target.is_dir() and not target.is_symlink()
 for path in sorted(target.rglob('*.wav')):
  assert path.resolve(strict=True)==path and not path.is_symlink()
  for parent in path.parents:
   assert not parent.is_symlink()
  before=stamp(path.lstat());assert stat.S_ISREG(before[2]) and before[3]==1
  h=hashlib.sha256()
  with path.open('rb') as f:
   assert stamp(os.fstat(f.fileno()))==before
   for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
   assert stamp(os.fstat(f.fileno()))==before
  assert stamp(path.lstat())==before
  rows.append({'path':str(path),'physical':before,'sha256':h.hexdigest()})
value={'scope':'only disposable historical pytest WAVs; preserve all metadata, recordings, models, current failure artifacts','targets':[str(t) for t in targets],'files':rows,'bytes':sum(r['physical'][4] for r in rows),'delete':False}
body=(json.dumps(value,indent=2)+'\n').encode()
with (out/'inventory.json').open('xb') as f:f.write(body)
print(json.dumps({'inventory':str(out/'inventory.json'),'inventory_bytes':len(body),'inventory_sha256':hashlib.sha256(body).hexdigest(),'wav_files':len(rows),'disposable_bytes':value['bytes'],'delete':False}))
