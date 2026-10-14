import ast,hashlib,json,os,sys,uuid,zipfile
from pathlib import Path
root=Path(__file__).absolute().parent.parent
scope=sys.argv[1];assert scope in ('red','green','full')
prep=root/'.runtime/turbo-offline-restore-preparation'
test_paths=['tests/test_turbo_int8_model.py','tests/test_turbo_lyric_model.py']
src_paths=['src/djai/turbo_int8_model.py','src/djai/turbo_lyric_model.py']
change_paths=test_paths if scope=='red' else src_paths if scope=='green' else []
sub='test-only' if scope=='red' else 'source-fix'
selection=[p+'::'+n for p in test_paths for n in ('test_complete_assets_low_disk_restore_offline','test_missing_assets_low_disk_refuses_before_network')] if scope=='red' else test_paths if scope=='green' else ['tests']
def row(path,b=None):
    b=(root/path).read_bytes() if b is None else b
    return {'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
paths=sorted([p.relative_to(root).as_posix() for base,pattern in [('src/djai','*.py'),('tests','**/*.py'),('scripts','*.py')] for p in (root/base).glob(pattern)]+['pyproject.toml'])
assert len(paths)==295
before=[row(p) for p in paths]
bodies={p:(prep/sub/p).read_bytes() for p in change_paths}
for p in change_paths:
    assert (root/p).read_bytes()==(prep/'originals'/p).read_bytes(),p
    ast.parse(bodies[p],filename=p)
after=[row(p,bodies.get(p)) for p in paths]
attempt='turbo-'+scope+'-'+uuid.uuid4().hex
folder=root/'.runtime'/attempt;folder.mkdir()
manifest={'scope':'turbo-'+scope,'attempt':attempt,'operator_sha256':hashlib.sha256((root/'.runtime/turbo_phase_cloud.py').read_bytes()).hexdigest(),'limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},'before':before,'after':after,'changes':change_paths,'selection':selection,'activation':False,'merge_clearance':False}
b=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
(folder/'manifest.json').write_bytes(b)
(folder/'run.py').write_bytes((root/'.runtime/turbo_phase_cloud.py').read_bytes())
with zipfile.ZipFile(folder/'bodies.zip','x',compression=zipfile.ZIP_DEFLATED) as z:
    for p,data in bodies.items():z.writestr(p,data)
local_backup=folder/'local-originals';local_backup.mkdir()
for p in change_paths:
    original=(root/p).read_bytes();backup=local_backup/p;backup.parent.mkdir(parents=True,exist_ok=True)
    with backup.open('xb') as f:f.write(original)
for p,data in bodies.items():
    assert row(p)==next(r for r in before if r['path']==p)
    stage=folder/(Path(p).name+'.local-stage')
    with stage.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    os.replace(stage,root/p)
assert [row(p) for p in paths]==after
print(json.dumps({'folder':str(folder),'attempt':attempt,'manifest_sha256':hashlib.sha256(b).hexdigest(),'selection':selection,'changes':change_paths,'files':len(paths)}))
