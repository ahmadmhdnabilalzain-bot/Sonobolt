"""Root-only pinned phase publication and guarded execution; stdlib before guard."""
import ast,hashlib,json,os,stat,sys,zipfile
from pathlib import Path
root=Path('/workspaces/djai-engine')
folder=Path(__file__).absolute().parent
manifest_raw=(folder/'manifest.json').read_bytes()
assert hashlib.sha256(manifest_raw).hexdigest()==sys.argv[1]
m=json.loads(manifest_raw)
assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest()==m['operator_sha256']
assert m['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert m['scope'] in ('turbo-red','turbo-green','turbo-full')
assert m['activation'] is False and m['merge_clearance'] is False
def read(row):
    p=root/row['path']; assert p.is_file() and not p.is_symlink()
    raw=p.read_bytes(); assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256']),row['path']
    if p.suffix=='.py':ast.parse(raw,filename=str(p))
    return raw
def epoch(rows):
    paths={r['path'] for r in rows}
    actual={p.relative_to(root).as_posix() for base,pattern in [('src/djai','*.py'),('tests','**/*.py'),('scripts','*.py')] for p in (root/base).glob(pattern)}|{'pyproject.toml'}
    assert paths==actual
    for r in rows:read(r)
epoch(m['before'])
assert (len(list((root/'src/djai').glob('*.py'))),len(list((root/'tests').rglob('*.py'))))==(116,125)
assert not (folder/'reservation.json').exists()
with (folder/'reservation.json').open('x') as f:json.dump({'status':'one_use_reserved','manifest_sha256':sys.argv[1]},f)
allowed={'src/djai/turbo_int8_model.py','src/djai/turbo_lyric_model.py','tests/test_turbo_int8_model.py','tests/test_turbo_lyric_model.py'}
changes=m['changes']; assert set(changes)<=allowed
with zipfile.ZipFile(folder/'bodies.zip') as z:
    assert set(z.namelist())==set(changes)
    bodies={p:z.read(p) for p in changes}
before={r['path']:r for r in m['before']}; after={r['path']:r for r in m['after']}
for p,b in bodies.items():
    assert (len(b),hashlib.sha256(b).hexdigest())==(after[p]['bytes'],after[p]['sha256'])
    ast.parse(b,filename=p)
backup=folder/'originals';backup.mkdir()
for p in changes:
    old=read(before[p]); target=backup/p;target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as f:f.write(old);f.flush();os.fsync(f.fileno())
for p,b in bodies.items():
    target=root/p; read(before[p]); original=target.stat()
    stage=folder/(Path(p).name+'.stage')
    with stage.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    read(before[p]); current=target.stat()
    assert tuple(getattr(current,k) for k in ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))==tuple(getattr(original,k) for k in ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))
    os.replace(stage,target);read(after[p])
epoch(m['after'])
with (folder/'installed.json').open('x') as f:json.dump({'source_epoch_after':m['after'],'changes':changes,'activation':False,'merge_clearance':False},f)
workspace=root/'.runtime/verification-workspaces'/m['attempt'];workspace.mkdir()
junit=root/'.runtime/cloud-reports'/(m['attempt']+'.xml');assert not junit.exists()
argv=[str(root/'.venv/bin/python'),'-B',str(root/'scripts/run_guarded_check.py'),'--minimum-launch-mib','1536','--',str(root/'.venv/bin/python'),'-B','-m','pytest',*m['selection'],'--basetemp='+str(workspace/'pytest'),'--junitxml='+str(junit)]
environment=dict(os.environ)
for k in list(environment):
    if k.startswith(('PYTHON','PYTEST','DJAI_','NUMBA_')):environment.pop(k)
for k in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT'):environment.pop(k,None)
environment.update(PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1')
print(json.dumps({'status':'dispatching','attempt':m['attempt'],'scope':m['scope'],'selection':m['selection'],'junit':str(junit),'manifest_sha256':sys.argv[1]}),flush=True)
os.chdir(root)
os.execvpe(argv[0],argv,environment)
