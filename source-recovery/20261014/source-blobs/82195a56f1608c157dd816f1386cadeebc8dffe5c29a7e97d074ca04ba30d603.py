"""Remove only 312 byte-inventoried historical pytest WAVs; keep all other files."""
import hashlib,json,os,pathlib,stat
out=pathlib.Path('/tmp/djai-pytest-audio-cleanup-20261010')
body=(out/'inventory.json').read_bytes()
assert len(body)==129842 and hashlib.sha256(body).hexdigest()=='10e334e7333ed144b8aa5d4bb6f135b01eea09a3719cd90307dcee280d7d1207'
inventory=json.loads(body)
base=pathlib.Path('/workspaces/djai-engine/.runtime/temp/pytest-of-vscode')
targets=[base/n for n in ('pytest-281','pytest-284','pytest-285')]
assert inventory['targets']==[str(p) for p in targets] and len(inventory['files'])==312 and inventory['bytes']==4425771104
def stamp(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def prove(row):
 p=pathlib.Path(row['path'])
 assert p.suffix=='.wav' and p.is_absolute() and p.resolve(strict=True)==p
 assert any(p.is_relative_to(t) for t in targets)
 assert stamp(p.lstat())==row['physical'] and stat.S_ISREG(row['physical'][2]) and row['physical'][3]==1
 for parent in p.parents:assert not parent.is_symlink() and parent.is_dir()
 return p
for proc in pathlib.Path('/proc').glob('[0-9]*'):
 try:args=(proc/'cmdline').read_bytes().split(b'\0')
 except (OSError,PermissionError):continue
 assert not any(a==b'pytest' or a.endswith(b'/run_guarded_check.py') for a in args),'Verification process active.'
for row in inventory['files']:prove(row)
free_before=os.statvfs(base).f_bavail*os.statvfs(base).f_frsize
with (out/'deletion-journal.jsonl').open('x',encoding='utf-8') as journal:
 for row in inventory['files']:
  p=prove(row);p.unlink()
  journal.write(json.dumps({'deleted':row['path'],'original_physical':row['physical'],'inventory_sha256':row['sha256']})+'\n');journal.flush()
assert all(not os.path.lexists(row['path']) for row in inventory['files'])
value={'deleted_wav_files':312,'deleted_bytes':4425771104,'inventory_sha256':hashlib.sha256(body).hexdigest(),'free_bytes_before':free_before,'free_bytes_after':os.statvfs(base).f_bavail*os.statvfs(base).f_frsize,'preserved':'all other files including metadata, models, recordings and current failure artifacts','recursive_delete':False}
with (out/'DELETED.json').open('x',encoding='utf-8') as f:f.write(json.dumps(value,indent=2)+'\n')
print(json.dumps(value))
