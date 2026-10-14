"""Commit only the reviewed current-source CI successor allowlist on cloud."""
from pathlib import Path, PurePosixPath
import json, hashlib, subprocess

root=Path('/tmp/djai-ci-current134-successor-20261014')
allow=root/'.runtime/ci-current134-source-return-final/ALLOWLIST.json'
assert hashlib.sha256(allow.read_bytes()).hexdigest()=='24e4edcaef8f30f6ff4fa2c007e037600ecfb3ce3d6b2df5fd9faf1f58143888'
data=json.loads(allow.read_text())
files=data['files'];assert len(files)==71
base='25895a79fe0328fe981e8564ac95d897c324376d'
def git(*args):return subprocess.check_output(['git','-C',str(root),*args],text=True).strip()
assert git('rev-parse','HEAD')==base
assert not git('diff','--cached','--name-only')
names=[]
for row in files:
    name=row['path'];path=root/name
    assert PurePosixPath(name).as_posix()==name and not name.startswith('/') and '..' not in PurePosixPath(name).parts
    assert path.resolve(strict=True).is_relative_to(root)
    assert not name.startswith(('src/','tests/','scripts/','third_party/','.runtime/'))
    raw=path.read_bytes()
    assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],name
    names.append(name)
assert len(names)==len(set(names))
assert set(git('diff','--name-only').splitlines())<=set(names)
subprocess.run(['git','-C',str(root),'diff','--check'],check=True)
subprocess.run(['git','-C',str(root),'add','--',*names],check=True)
assert set(git('diff','--cached','--name-only').splitlines())==set(names)
subprocess.run(['git','-C',str(root),'diff','--cached','--check'],check=True)
subprocess.run(['git','-C',str(root),'commit','-m','bind_current_intro_source_ci_epoch'],check=True)
assert not git('diff','--name-only')
commit=git('rev-parse','HEAD')
subprocess.run(['git','-C',str(root),'bundle','create','/tmp/djai-ci-current134-final.bundle','HEAD'],check=True)
print(json.dumps({'status':'cloud_ci_successor_committed_not_published','commit':commit,'base':base,
                  'paths_committed':len(names),'source_tests_guard_unchanged':True,'merge_clearance':False}))
