"""Commit the reviewed nine-leaf CI reseal and preserved source/check evidence."""
from pathlib import Path, PurePosixPath
import hashlib, json, subprocess

BASE='4be4c2f3f1dde6381b10dd7e5b79ee1b38e35787'
ROOT=Path('/tmp/djai-intro-current-reseal-git-20261014')
PACKET=Path('/tmp/djai-intro-current-reseal-publish-20261014')
BRANCH='codex/intro-review-and-cue-candidates-20261014'

def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args],text=True).strip()

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

assert not ROOT.exists()
subprocess.run(['git','clone','--no-hardlinks','/tmp/djai-intro-review-evidence-git-20261014',str(ROOT)],check=True)
assert git('rev-parse','HEAD')==BASE and not git('status','--porcelain')
manifest=json.loads((PACKET/'PUBLISH-ALLOWLIST.json').read_text(encoding='utf-8-sig'))
assert manifest['base_commit']==BASE and len(manifest['files'])==58
delta=json.loads((PACKET/'development/ci-first-voice-completeness-current-successor/DELTA.json').read_text())
existing={row['path']:row for row in delta['files']}; assert len(existing)==9
canonical={name:sha(ROOT/name) for name in ('src/djai/intro_selection.py','tests/test_intro_selection.py')}
names=[]
for row in manifest['files']:
    name=row['path']; relative=PurePosixPath(name)
    assert relative.as_posix()==name and not relative.is_absolute() and '..' not in relative.parts
    assert relative.parts[0] in ('development','evidence') and relative.suffix in ('.py','.md','.json','.txt','.xml')
    source=PACKET/relative; assert source.resolve(strict=True).is_relative_to(PACKET)
    raw=source.read_bytes(); assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
    target=ROOT/relative
    if name in existing:
        old=existing[name]['before']; new=existing[name]['after']
        assert target.stat().st_size==old['bytes'] and sha(target)==old['sha256']
        assert len(raw)==new['bytes'] and row['sha256']==new['sha256']
    else:
        assert not target.exists()
    target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(raw); names.append(name)
assert len(names)==len(set(names))
assert {name:sha(ROOT/name) for name in canonical}==canonical
subprocess.run(['git','-C',str(ROOT),'add','--',*names],check=True)
assert set(git('diff','--cached','--name-only').splitlines())==set(names)
subprocess.run(['git','-C',str(ROOT),'diff','--cached','--check'],check=True)
subprocess.run(['git','-C',str(ROOT),'commit','-m','bind_current_first_voice_source_to_fresh_ci_checks'],check=True)
assert not git('status','--porcelain')
commit=git('rev-parse','HEAD')
subprocess.run(['git','-C',str(ROOT),'bundle','create','/tmp/djai-intro-current-reseal-20261014.bundle',BRANCH],check=True)
print(json.dumps({'status':'current_source_reseal_committed_not_published','commit':commit,
                  'base':BASE,'paths_committed':len(names),'live_metadata_changed':9,
                  'canonical_source_tests_unchanged':True,'full_ci_qualified':False,
                  'professional_qualified':False,'merge_clearance':False}))
