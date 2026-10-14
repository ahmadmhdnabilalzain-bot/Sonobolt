"""Commit only the verified six current identity bindings and their preserved evidence."""
from pathlib import Path, PurePosixPath
import hashlib,json,re,subprocess,zipfile

BASE='c932479fa7c2059b4bf627b127cf022c830f1420'
ROOT=Path('/tmp/djai-intro-downstream-closure-git-20261014')
SOURCE=Path('/tmp/djai-intro-current-reseal-git-20261014')
ZIP=Path('/tmp/djai-c932-downstream-closure-repair-20261014.zip')
MANIFEST=Path('/tmp/djai-c932-downstream-closure-repair-20261014.manifest.json')
BRANCH='codex/intro-review-and-cue-candidates-20261014'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(ROOT),*args],text=True).strip()
assert sha(ZIP)=='f622bb066ad94e6ce3ee31cc976c6651ee9338bf772d4af854bbb00e66be20ab'
assert sha(MANIFEST)=='3bb3fdc568b3dbe503b5ae1fa29d9deacb2845ff1b5c446b8f719613066d14ba'
manifest=json.loads(MANIFEST.read_bytes());assert manifest['base']==BASE and len(manifest['files'])==24
assert not ROOT.exists();subprocess.run(['git','clone','--no-hardlinks',str(SOURCE),str(ROOT)],check=True)
assert git('rev-parse','HEAD')==BASE and not git('status','--porcelain')
before={name:sha(ROOT/name) for name in git('ls-tree','-r','--name-only',BASE,'--','src','tests','scripts').splitlines()}
with zipfile.ZipFile(ZIP) as archive:
    assert set(archive.namelist())=={row['path'] for row in manifest['files']} and archive.testzip() is None
    names=[]
    for row in manifest['files']:
        name=row['path'];relative=PurePosixPath(name)
        assert not relative.is_absolute() and '..' not in relative.parts and relative.as_posix()==name
        assert relative.parts[0] in ('.github','development','evidence')
        raw=archive.read(name);assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
        target=ROOT/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);names.append(name)
delta=json.loads((ROOT/'development/ci-first-voice-downstream-closure-successor/DELTA.json').read_bytes())
live={row['path'] for row in delta['changed_files']};assert len(live)==6
for name in live:
    predecessor=ROOT/'development/ci-first-voice-downstream-closure-successor/predecessor'/ (name+'.txt')
    assert predecessor.read_bytes()==subprocess.check_output(['git','-C',str(ROOT),'show',BASE+':'+name])
for name in ('development/discovery-current-ci-candidate/prepare_epoch.py','.github/workflows/verify.yml'):
    old=subprocess.check_output(['git','-C',str(ROOT),'show',BASE+':'+name]);new=(ROOT/name).read_bytes()
    oldhashes=re.findall(rb'[0-9a-f]{64}',old);newhashes=re.findall(rb'[0-9a-f]{64}',new)
    assert len(oldhashes)==len(newhashes)
    differences=[(a,b) for a,b in zip(oldhashes,newhashes) if a!=b];assert len(differences)==1
    assert old.replace(differences[0][0],differences[0][1])==new
assert before=={name:sha(ROOT/name) for name in before}
subprocess.run(['git','-C',str(ROOT),'add','--',*names],check=True)
assert set(git('diff','--cached','--name-only').splitlines())==set(names)
subprocess.run(['git','-C',str(ROOT),'diff','--cached','--check'],check=True)
subprocess.run(['git','-C',str(ROOT),'commit','-m','rebind_current_ci_inventories_after_first_voice_correction'],check=True)
assert not git('status','--porcelain')
subprocess.run(['git','-C',str(ROOT),'bundle','create','/tmp/djai-intro-downstream-closure-20261014.bundle',BRANCH],check=True)
print(json.dumps({'status':'cloud_commit_ready_for_scoped_push','base':BASE,'commit':git('rev-parse','HEAD'),
                  'files':len(names),'live_identity_files':6,'production_tests_and_guards_unchanged':True,
                  'full_ci_green':False,'merge_clearance':False}))
