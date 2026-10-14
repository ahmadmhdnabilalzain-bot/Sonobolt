"""Publish the single current-policy pin with its preserved predecessor and controls."""
from pathlib import Path,PurePosixPath
import hashlib,json,subprocess,zipfile
BASE='0b4869770d3e81bcbf53ed9865bae5515317be35'
ROOT=Path('/tmp/djai-intro-qualification-pin-git-20261014')
ZIP=Path('/tmp/djai-0b-qualification-policy-pin-repair-20261014.zip')
MANIFEST=Path('/tmp/djai-0b-qualification-policy-pin-repair-20261014.manifest.json')
NAME='development/pyin-production-ci-candidate/discover_and_qualify.py'
BRANCH='codex/intro-review-and-cue-candidates-20261014'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(ROOT),*args],text=True).strip()
assert sha(ZIP)=='a9652f05665211eb9f7307d6839dc7ff4d10d905f5bfafc6fb497fdbfec5eed2'
assert sha(MANIFEST)=='289ce8642cd63c370892dc5d26030cbce47ef6504e7846dda56b2f413be2cd62'
manifest=json.loads(MANIFEST.read_bytes());assert manifest['published_base']==BASE and len(manifest['files'])==21
assert not ROOT.exists();subprocess.run(['git','clone','--no-hardlinks','/tmp/djai-intro-downstream-closure-git-20261014',str(ROOT)],check=True)
assert git('rev-parse','HEAD')==BASE and not git('status','--porcelain')
unchanged={name:sha(ROOT/name) for name in git('ls-tree','-r','--name-only',BASE,'--','src','tests','scripts','.github/workflows').splitlines()}
old=(ROOT/NAME).read_bytes()
with zipfile.ZipFile(ZIP) as archive:
    assert set(archive.namelist())=={row['path'] for row in manifest['files']} and archive.testzip() is None
    names=[]
    for row in manifest['files']:
        relative=PurePosixPath(row['path']);assert not relative.is_absolute() and '..' not in relative.parts and relative.parts[0] in ('development','evidence')
        raw=archive.read(row['path']);assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
        target=ROOT/relative
        if row['path']!=NAME:assert not target.exists()
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);names.append(row['path'])
assert old.replace(b'3b3036f4603b7ca62a59c93d45fa9abaa164c74851d2875f41ba2e4d18efa6b1',b'eb3b73bf89acfb9f58d8a719507329b56d124cafb8d58c19bd90d0d06dbcdc0f')==(ROOT/NAME).read_bytes()
assert sha(ROOT/NAME)=='aa7e145e7a5118bc01850bc879b0dbce24fad19c955e02a13de6ed59b73badae'
assert (ROOT/'development/ci-first-voice-qualification-pin-successor/predecessor'/ (NAME+'.txt')).read_bytes()==old
assert unchanged=={name:sha(ROOT/name) for name in unchanged}
subprocess.run(['git','-C',str(ROOT),'add','--',*names],check=True)
assert set(git('diff','--cached','--name-only').splitlines())==set(names)
subprocess.run(['git','-C',str(ROOT),'diff','--cached','--check'],check=True)
subprocess.run(['git','-C',str(ROOT),'commit','-m','bind_qualification_bootstrap_to_reviewed_current_policy'],check=True)
assert not git('status','--porcelain')
subprocess.run(['git','-C',str(ROOT),'bundle','create','/tmp/djai-intro-qualification-pin-20261014.bundle',BRANCH],check=True)
print(json.dumps({'status':'cloud_pin_commit_ready','commit':git('rev-parse','HEAD'),'base':BASE,'files':21,
                  'only_live_source_delta':'one reviewed policy hash literal','guards_and_acceptance_predicates_unchanged':True,
                  'full_ci_green':False,'merge_clearance':False}))
