import os,json,pathlib,hashlib,stat
root=pathlib.Path('/workspaces/djai-engine/.venv/lib/python3.11/site-packages/beat_this')
files=sorted(p for p in root.rglob('*.py') if ('loss' in p.name or p.name in ('beat_tracker.py','inference.py','train.py')))
assert 0<len(files)<=12
rows=[]
f=lambda x:[x.st_dev,x.st_ino,x.st_mode,x.st_nlink,x.st_size,x.st_mtime_ns,x.st_ctime_ns]
for p in files:
 s=p.lstat(); assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and p.resolve(strict=True)==p and s.st_size<=128*1024
 with p.open('rb') as h:
  assert f(os.fstat(h.fileno()))==f(s); raw=h.read(s.st_size+1); assert f(os.fstat(h.fileno()))==f(s)
 assert f(p.lstat())==f(s) and len(raw)==s.st_size
 rows.append({'path':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'current_stable_fields':f(s),'text':raw.decode('utf8')})
assert sum(r['bytes'] for r in rows)<=512*1024
print(json.dumps({'schema':'installed-beat-this-primary-source-text-v1','rows':rows,'target_imports_model_loads':0}))