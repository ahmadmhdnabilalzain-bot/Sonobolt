"""Root-only explicit failed-worker scratch cleanup; original media are excluded."""
import hashlib,json,shlex,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent.parent
folder=root/'.runtime/failed-set-scratch-cleanup'
body=(folder/'ALLOWLIST.json').read_bytes()
if len(body)!=417844:raise ValueError('exact reviewed allowlist byte count required')
import sys
if len(sys.argv)!=2 or hashlib.sha256(body).hexdigest()!=sys.argv[1]:raise ValueError('exact reviewed allowlist digest required')
value=json.loads(body);archive=Path(value['metadata_archive']['path']);b=archive.read_bytes()
if len(b)!=value['metadata_archive']['bytes'] or hashlib.sha256(b).hexdigest()!=value['metadata_archive']['sha256']:raise ValueError('retained metadata archive changed')
if (folder/'EXECUTOR-STARTED.json').exists():raise ValueError('cleanup already attempted; audit outcome instead of replaying')
code=r'''
import hashlib,json,os,shutil,stat,sys
from pathlib import Path
raw=sys.stdin.buffer.read(2*1024**2+1)
if len(raw)>2*1024**2:raise ValueError('manifest bound')
v=json.loads(raw);root=Path('/workspaces/djai-engine')
allowed=[root/'.runtime/temp/pytest-of-vscode/pytest-284/test_genuine_all_set_lifecycle1/worker/adjacent-set-262d72028a6b4b3496bcb7f707fb526b',
 root/'.runtime/temp/pytest-of-vscode/pytest-285/test_genuine_all_set_lifecycle0/worker/adjacent-set-bba3f421fca9477481b2f07bec9cbc9c']
if v['roots']!=[str(p) for p in allowed] or v['status']!='inventory_only_no_deletion':raise ValueError('explicit roots/status')
for p in Path('/proc').glob('[0-9]*'):
    try:args=(p/'cmdline').read_bytes().split(b'\0')
    except OSError:continue
    if b'pytest' in args or any(a.endswith(b'/worker.py') or a.endswith(b'/run_guarded_check.py') for a in args):raise ValueError('active numerical/worker process')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def identity(p):
    s=p.lstat();return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def direct(p):
    if p.resolve()!=p or p.is_symlink() or any(q.resolve()!=q or q.is_symlink() for q in p.parents):raise ValueError('indirect path')
def verify(row):
    p=Path(row['path']);direct(p)
    if not any(p.is_relative_to(q) for q in allowed):raise ValueError('outside fixed roots')
    if identity(p)!=row['physical'] or sha(p)!=row['sha256'] or identity(p)!=row['physical']:raise ValueError('original leaf changed')
guard_refs=[{'id':'fb05b4c6746e402a8719aaafa94bc031','bytes':15019,'sha256':'7709768969b5e22859f468e3526544e6c749f573cd6571f82a7df77af1055bab'},
 {'id':'81f349ee510e4b9baf0bdb5a30f00ef0','bytes':15118,'sha256':'6f67672c50387123f77ef489a30b1c0c9d512c299132f19fbb613c5f71866ad2'}]
def failed_guards():
    for r in guard_refs:
        p=root/'.runtime/verification'/('guarded-'+r['id'])/'result.json';b=p.read_bytes()
        if len(b)!=r['bytes'] or hashlib.sha256(b).hexdigest()!=r['sha256']:raise ValueError('original failed guard bytes changed')
        state=json.loads(b)
        if state['status']!='failed' or '600-second deadline' not in state['error']:raise ValueError('original failed guard state required')
freeze_path=root/'development/adjacent-tempo-set-performance-candidate/SOURCE-WIRE-SUCCESSOR-FREEZE.json'
def verify212():
    b=freeze_path.read_bytes()
    if len(b)!=41057 or hashlib.sha256(b).hexdigest()!='97c3f45d832a0916c01c5ec35ffd8ffa22b2967a2ff603513fb2a800aad747c9':raise ValueError('original212 freeze changed')
    doc=json.loads(b);rows=doc['files']+doc['external_files']
    if len(rows)!=212 or len({r['path'] for r in rows})!=212:raise ValueError('original212 membership')
    for r in rows:
        p=root/r['path'];direct(p)
        if not p.is_relative_to(root) or p.stat().st_size!=r['bytes'] or sha(p)!=r['sha256']:raise ValueError('original212 dependency changed')
failed_guards();verify212()
pins=list((root/'development').rglob('SOURCE*.json'))+list((root/'.runtime/cloud-reports').glob('*runtime*admission*.json'))+[root/'.runtime/EARNED-ADMISSION-INTEGRATED-PINS.json']
protected=set();pin_refs=[]
def paths(x):
    if isinstance(x,dict):
        if isinstance(x.get('path'),str):yield x['path']
        for y in x.values():yield from paths(y)
    elif isinstance(x,list):
        for y in x:yield from paths(y)
for p in pins:
    if not p.is_file():continue
    b=p.read_bytes();pin_refs.append({'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
    for name in paths(json.loads(b)):
        q=Path(name) if name.startswith('/') else root/name;protected.add(str(q.resolve()))
media=v['media_to_delete'];metadata=v['retained_metadata']
if len(media)!=264 or len(metadata)!=583 or len({r['path'] for r in media})!=264:raise ValueError('exact membership')
for row in media:
    if Path(row['path']).suffix!='.wav' or row['path'] in protected or not stat.S_ISREG(row['physical'][2]) or row['physical'][3]!=1:raise ValueError('not exclusive unadmitted WAV scratch')
for row in media+metadata:verify(row)
source={str(p):sha(p) for p in sorted((root/'src/djai').glob('*.py'))}
if len(source)!=114:raise ValueError('canonical source membership')
available=shutil.disk_usage(root).free
deleted=[]
for row in media:
    p=Path(row['path']);direct(p)
    if identity(p)!=row['physical']:raise ValueError('original delete owner changed')
    p.unlink();deleted.append(row['path'])
for row in metadata:verify(row)
if any(Path(p).exists() or Path(p).is_symlink() for p in deleted):raise ValueError('selected leaf survived')
after={str(p):sha(p) for p in sorted((root/'src/djai').glob('*.py'))}
if after!=source:raise ValueError('source changed during cleanup')
failed_guards();verify212()
for r in pin_refs:
    p=Path(r['path'])
    if p.stat().st_size!=r['bytes'] or sha(p)!=r['sha256']:raise ValueError('source/runtime pin changed')
print(json.dumps({'schema':'failed-set-scratch-cleanup-execution-v1','status':'complete',
 'allowlist_sha256':hashlib.sha256(raw).hexdigest(),'deleted':deleted,'deleted_files':len(deleted),
 'logical_bytes':sum(r['bytes'] for r in media),'retained_metadata_files':len(metadata),
 'source_inventory_unchanged':True,'original212_dependencies_checked_before_after':True,
 'original_failed_guard_references':guard_refs,'protected_pin_documents':pin_refs,
 'available_bytes_before':available,'available_bytes_after':shutil.disk_usage(root).free,
 'original_media_models_environments_source_not_selected':True,'directories_deleted':0},sort_keys=True))
'''
command='/workspaces/djai-engine/.venv/bin/python -I -B -c '+shlex.quote(code)
with (folder/'EXECUTOR-STARTED.json').open('xb') as f:f.write(json.dumps({'allowlist_sha256':sys.argv[1],'status':'attempt_started_unknown_until_postflight'},sort_keys=True).encode())
r=subprocess.run(['gh','codespace','ssh','-c','djai-development-6v9g59vpxqjj25jg9','--',command],input=body,
 stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
with (folder/'EXECUTOR-STDOUT.txt').open('xb') as f:f.write(r.stdout)
with (folder/'EXECUTOR-STDERR.txt').open('xb') as f:f.write(r.stderr)
if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[:3000])
result=json.loads(r.stdout)
with (folder/'EXECUTION.json').open('xb') as f:f.write(json.dumps(result,sort_keys=True,indent=2).encode())
print(json.dumps({k:result[k] for k in ('status','deleted_files','logical_bytes','retained_metadata_files','available_bytes_before','available_bytes_after','source_inventory_unchanged','directories_deleted')}))
