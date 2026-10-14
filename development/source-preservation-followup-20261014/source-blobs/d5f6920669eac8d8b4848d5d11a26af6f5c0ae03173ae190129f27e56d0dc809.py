"""Publish five current reference rebindings and the resulting bootstrap pin."""
from pathlib import Path,PurePosixPath
import hashlib,json,subprocess,zipfile
BASE='fbf5196b8a94f608cdf43379aabd6dd386dba2b8'
ROOT=Path('/tmp/djai-intro-qualification-dag-git-20261014')
ZIP=Path('/tmp/djai-fbf-qualification-policy-dag-repair-20261014.zip')
MANIFEST=Path('/tmp/djai-fbf-qualification-policy-dag-repair-20261014.manifest.json')
POLICY='development/pyin-production-ci-candidate/POLICY.json'
WRAPPER='development/pyin-production-ci-candidate/discover_and_qualify.py'
BRANCH='codex/intro-review-and-cue-candidates-20261014'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(ROOT),*args],text=True).strip()
assert sha(ZIP)=='609d216a65146a6a6dd3e57ade54fc72159ff94c53b2cc4da27d47a2ae15fb5e'
assert sha(MANIFEST)=='db60e3c9d947d16df17465854dfbde4817e1339854b30b34e90600ea4b4f382c'
manifest=json.loads(MANIFEST.read_bytes());assert manifest['published_base']==BASE and len(manifest['files'])==16
assert not ROOT.exists();subprocess.run(['git','clone','--no-hardlinks','/tmp/djai-intro-qualification-pin-git-20261014',str(ROOT)],check=True)
assert git('rev-parse','HEAD')==BASE and not git('status','--porcelain')
unchanged={name:sha(ROOT/name) for name in git('ls-tree','-r','--name-only',BASE,'--','src','tests','scripts','.github/workflows').splitlines()}
old={name:(ROOT/name).read_bytes() for name in (POLICY,WRAPPER)}
with zipfile.ZipFile(ZIP) as archive:
    assert set(archive.namelist())=={row['path'] for row in manifest['files']} and archive.testzip() is None
    names=[]
    for row in manifest['files']:
        relative=PurePosixPath(row['path']);assert not relative.is_absolute() and '..' not in relative.parts and relative.parts[0] in ('development','evidence')
        raw=archive.read(row['path']);assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
        target=ROOT/relative
        if row['path'] not in old:assert not target.exists()
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);names.append(row['path'])
assert old[WRAPPER].replace(b'eb3b73bf89acfb9f58d8a719507329b56d124cafb8d58c19bd90d0d06dbcdc0f',b'ee465a1c60ca6eb05d67cfb9f63804489245f39f2d01205276994d869cf3c78a')==(ROOT/WRAPPER).read_bytes()
changed=[]
def compare(left,right,path=()):
    assert type(left) is type(right)
    if isinstance(left,dict):
        assert set(left)==set(right)
        for key in left:compare(left[key],right[key],path+(key,))
    elif isinstance(left,list):
        assert len(left)==len(right)
        for i,(a,b) in enumerate(zip(left,right)):compare(a,b,path+(i,))
    elif left!=right:
        assert path[-1]=='sha256' and isinstance(left,str) and isinstance(right,str) and len(left)==len(right)==64
        changed.append(path)
compare(json.loads(old[POLICY]),json.loads((ROOT/POLICY).read_bytes()));assert len(changed)==5
assert sha(ROOT/POLICY)=='ee465a1c60ca6eb05d67cfb9f63804489245f39f2d01205276994d869cf3c78a'
assert sha(ROOT/WRAPPER)=='472fd43c50a6a7ae4e2d87f8aa32d5b5fe389530a91fa96caff9d0c6da902d5e'
for name in old:assert (ROOT/'development/ci-current-qualification-policy-dag-successor/predecessor'/(name+'.txt')).read_bytes()==old[name]
assert unchanged=={name:sha(ROOT/name) for name in unchanged}
subprocess.run(['git','-C',str(ROOT),'add','--',*names],check=True)
assert set(git('diff','--cached','--name-only').splitlines())==set(names)
subprocess.run(['git','-C',str(ROOT),'diff','--cached','--check'],check=True)
subprocess.run(['git','-C',str(ROOT),'commit','-m','close_current_qualification_reference_graph_after_voice_fix'],check=True)
assert not git('status','--porcelain')
subprocess.run(['git','-C',str(ROOT),'bundle','create','/tmp/djai-intro-qualification-dag-20261014.bundle',BRANCH, '^'+BASE],check=True)
print(json.dumps({'status':'cloud_dag_commit_ready','commit':git('rev-parse','HEAD'),'base':BASE,'files':16,
                  'live_files':2,'policy_changed_sha_leaves':len(changed),'predicates_unchanged':True,
                  'full_ci_green':False,'merge_clearance':False}))
