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
assert m['scope'] in ('software91','library_sixteen','library_twenty','process_six','process_twenty')
assert m['activation'] is False and m['merge_clearance'] is False
def stamp(st):return tuple(getattr(st,k) for k in ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))
def parents(p):
    result=[]
    while p!=root.parent:
        st=p.lstat();assert stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
        result.append((str(p),st.st_dev,st.st_ino,st.st_mode));p=p.parent
    return tuple(result)
owners={}
def read(row,expected_owner=None):
    p=root/row['path']; before=stamp(p.lstat());ancestor=parents(p.parent)
    assert stat.S_ISREG(before[2]) and before[3]==1
    with p.open('rb') as f:
        assert stamp(os.fstat(f.fileno()))==before
        raw=f.read()
        assert stamp(os.fstat(f.fileno()))==before
    assert stamp(p.lstat())==before and parents(p.parent)==ancestor
    owner=(before,ancestor)
    if expected_owner is not None:assert owner==expected_owner
    owners.setdefault(row['path'],owner)
    assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256']),row['path']
    if p.suffix=='.py':ast.parse(raw,filename=str(p))
    return raw
def epoch(rows):
    paths={r['path'] for r in rows if r['path'] in m['canonical_paths']}
    actual={p.relative_to(root).as_posix() for base,pattern in [('src/djai','*.py'),('tests','**/*.py'),('scripts','*.py')] for p in (root/base).glob(pattern)}|{'pyproject.toml'}
    assert paths==actual
    for r in rows:read(r,owners.get(r['path']))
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
    old=read(before[p],owners[p]); target=backup/p;target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as f:f.write(old);f.flush();os.fsync(f.fileno())
for p,b in bodies.items():
    target=root/p; read(before[p],owners[p])
    stage=folder/(Path(p).name+'.stage')
    with stage.open('x+b') as f:
        initial=stamp(os.fstat(f.fileno()));assert stat.S_ISREG(initial[2]) and initial[3]==1
        f.write(b);f.flush();os.fsync(f.fileno());written=stamp(os.fstat(f.fileno()))
        assert written[:4]==initial[:4] and stamp(stage.lstat())==written
        f.seek(0);assert f.read()==b and stamp(os.fstat(f.fileno()))==written
        stage_parent=parents(stage.parent)
        read(before[p],owners[p])
        assert stamp(stage.lstat())==written and parents(stage.parent)==stage_parent
        assert stage.read_bytes()==b and stamp(stage.lstat())==written
        assert stamp(target.lstat())==owners[p][0] and parents(target.parent)==owners[p][1]
        os.replace(stage,target)
        published=stamp(target.lstat())
        # Rename can change ctime; the original open FD remains the publication owner.
        assert published==stamp(os.fstat(f.fileno())) and published[:5]==written[:5] and published[5]==written[5]
        assert parents(target.parent)==owners[p][1]
        read(after[p],(published,owners[p][1]))
epoch(m['after'])
with (folder/'installed.json').open('x') as f:json.dump({'source_epoch_after':m['after'],'changes':changes,'activation':False,'merge_clearance':False},f)
workspace=root/'.runtime/verification-workspaces'/m['attempt'];workspace.mkdir()
junit=root/'.runtime/cloud-reports'/(m['attempt']+'.xml');assert not junit.exists()
argv=[str(root/'.venv/bin/python'),'-B',str(root/'scripts/run_guarded_check.py'),'--minimum-launch-mib','1536','--',str(root/'.venv/bin/python'),'-B','-m','pytest',*m['selection'],'--basetemp='+str(workspace/'pytest'),'--junitxml='+str(junit)]
environment=dict(os.environ)
for k in list(environment):
    if k.startswith(('PYTHON','PYTEST','DJAI_','NUMBA_')):environment.pop(k)
for k in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT'):environment.pop(k,None)
environment.update(PYTHONPATH=str(root/'development/adjacent-tempo-set-performance-candidate')+os.pathsep+str(root/'src'),PYTHONDONTWRITEBYTECODE='1')
print(json.dumps({'status':'dispatching','attempt':m['attempt'],'scope':m['scope'],'selection':m['selection'],'junit':str(junit),'manifest_sha256':sys.argv[1]}),flush=True)
os.chdir(root)
os.execvpe(argv[0],argv,environment)
