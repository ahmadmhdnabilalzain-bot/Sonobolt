"""Apply an explicit reviewed source allowlist; no target imports or tests."""
from pathlib import Path, PurePosixPath
import ast
import hashlib
import json
import os
import stat
import sys
import uuid

ROOT=Path(sys.argv[1]).resolve(strict=True)
RECEIPT=ROOT/sys.argv[2]
assert not os.path.lexists(RECEIPT)
assert ROOT.is_absolute()
FOLDER=ROOT/'development/pyin-production-integration-candidate'
PROPOSAL=ROOT/'development/pyin-current-adjacent-metadata-proposal'

def identity(raw):return len(raw),hashlib.sha256(raw).hexdigest()
def hold(path):
    path.relative_to(ROOT)
    before=path.lstat();chain=[]
    assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=16*1024**2
    assert not path.is_symlink() and path.resolve(strict=True)==path
    for parent in reversed(path.parents):
        item=parent.lstat();assert stat.S_ISDIR(item.st_mode) and not parent.is_symlink() and parent.resolve(strict=True)==parent
        chain.append((str(parent),item.st_dev,item.st_ino,item.st_mode))
    fields=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno()))[:-1]==fields(before)[:-1]
        raw=stream.read(before.st_size+1)
        assert fields(os.fstat(stream.fileno()))[:-1]==fields(before)[:-1]
    assert fields(path.lstat())==fields(before) and len(raw)==before.st_size
    for name,dev,ino,mode in chain:
        item=Path(name).lstat();assert (item.st_dev,item.st_ino,item.st_mode)==(dev,ino,mode)
    return raw,fields(before),chain
def read(row,path=None):
    path=ROOT/row['path'] if path is None else path
    raw,stamp,parents=hold(path)
    assert identity(raw)==(row['bytes'],row['sha256'])
    return raw,(path,raw,stamp,parents)
def check(held):
    for path,raw,stamp,parents in held:assert hold(path)==(raw,stamp,parents)
def simple_ref(path,raw):return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def destination_parents(path):
    chain=[]
    for parent in reversed(path.parents):
        item=parent.lstat()
        assert stat.S_ISDIR(item.st_mode) and not parent.is_symlink() and parent.resolve(strict=True)==parent
        chain.append((str(parent),item.st_dev,item.st_ino,item.st_mode))
    return chain

review_refs=[
('.runtime/pyin-private28-actual/QUALIFIED.json',24297,'e6347f6aef94de2542039a1149cf7fd0af5087a00a5f563d594f17dc1b8e4c28'),
('.runtime/pyin-production-audio-source-peer/REVIEW.json',2685,'e2d55558e2fa7ad0f094b225e19985ea0382a19ae43c6c5518219e1ba238387d'),
('.runtime/pyin-production-independent/AUDIO-ARCHITECTURE-A1-F3-REVIEW.json',7220,'d335e5875b058c4353942b8441839386c022698bf352266c709d7eaab1da7362'),
('.runtime/pyin-adjacent-current-independent/FIVE-OVERLAYS-SOURCE-REVIEW.json',3617,'9dd2b137683372a8309ae2e365ba9ee84ea2a9c8e5fc0c9f9753e9eb6e788a83'),
('.runtime/pyin-current-adjacent-metadata-independent/REVIEW.json',6060,'51014eb2d302176264fe676b1207ef13b93a53ba8e0b5b8a7807c022a65fb97d')]
retained=[]
for name,size,sha in review_refs:
    _,proof=read({'path':name,'bytes':size,'sha256':sha});retained.append(proof)
origin_raw,origin_proof=read({'path':'development/pyin-production-integration-candidate/SOURCE-ORIGIN.json',
    'bytes':131343,'sha256':'4b0d3fd31a42b7cc34d2057ed4599d3af2bfeab86ea0fcdb6e480c2879e596a5'})
retained.append(origin_proof);origin=json.loads(origin_raw)
for row in origin['files'].values():
    _,proof=read(row);retained.append(proof)
base=origin['production_epochs']['baseline'];future=origin['production_epochs']['integrated']
assert len(base['members'])==114 and len(future['members'])==116
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))==base['members']
test_epoch=origin['permanent_test_epochs']['baseline'];assert len(test_epoch['members'])==125
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==test_epoch['members']
for row in list(base['files'].values())+list(test_epoch['files'].values()):
    _,proof=read(row);retained.append(proof)

materials=[]
original_targets={}
original_parents={}
def propose(name,source,new_reference,expected=None):
    relative=PurePosixPath(name)
    assert not relative.is_absolute() and '..' not in relative.parts and str(relative)==name
    raw,stamp,parents=hold(source);retained.append((source,raw,stamp,parents))
    assert identity(raw)==(new_reference['bytes'],new_reference['sha256'])
    if source.suffix=='.py':ast.parse(raw);compile(raw,str(source),'exec')
    target=ROOT/name
    original_parents[target]=destination_parents(target)
    if expected is None:assert not os.path.lexists(target)
    else:
        _,proof=read(expected,target);retained.append(proof)
        original_targets[target]=proof[1:]
    materials.append((target,raw,expected))
for path in sorted((FOLDER/'src/djai').glob('*.py')):
    name='src/djai/'+path.name
    propose(name,path,future['files'][name],base['files'].get(name))
    assert identity(materials[-1][1])==(future['files'][name]['bytes'],future['files'][name]['sha256'])
audio_raw,audio_proof=read({'path':'development/pyin-adjacent-current-epoch-candidate/DELTA.json',
    'bytes':11955,'sha256':'1ee84f644e5cd8e2a2b8c958a38df1a4287dbdea9ccf42c441c14a1320b86099'})
retained.append(audio_proof);audio=json.loads(audio_raw)
architecture_raw,architecture_proof=read({'path':'development/pyin-adjacent-current-authority-candidate/METADATA-CONTRACT.json',
    'bytes':11337,'sha256':'9853fdef5e465b569816b57684cb2c23cd9d3fcb90c04808faf741e033d3a4cb'})
retained.append(architecture_proof);architecture=json.loads(architecture_raw)
for value in audio['files']:
    _,archive_proof=read(value['original_archive']);retained.append(archive_proof)
    assert identity(archive_proof[1])==(value['original']['bytes'],value['original']['sha256'])
    propose(value['install_path'],ROOT/value['overlay']['path'],value['overlay'],value['original'])
for value in architecture['source_changes']:
    _,archive_proof=read(value['original']);retained.append(archive_proof)
    propose(value['install_target'],ROOT/value['proposed']['path'],value['proposed'],value['original'])
proposal_raw,proposal_proof=read({'path':'development/pyin-current-adjacent-metadata-proposal/PROPOSAL.json',
    'bytes':3248,'sha256':'69bab4b30a279b3004dbac00395132d443dd6e4ee9301fb9c8103159874f323a'})
retained.append(proposal_proof);proposal=json.loads(proposal_raw)
for row in proposal['files']:
    source=PROPOSAL/row['path'];raw,proof=read(row,source);retained.append(proof)
    propose(row['path'],source,row)
original_project,original_project_proof=read(origin['files']['development/pyin-production-integration-candidate/originals/pyproject.toml.txt'])
retained.append(original_project_proof)
propose('pyproject.toml',FOLDER/'pyproject.toml',{'bytes':1034,
    'sha256':'6c00f13cb6ba0dc41eb4dbc234e936e8ced4a20794f0fac39dd3d8293417cb6c'},simple_ref(ROOT/'pyproject.toml',original_project))
assert len(materials)==17 and len({str(p) for p,_,_ in materials})==17
library='development/adjacent-tempo-set-performance-candidate'
bridge='development/adjacent-tempo-set-performance-subprocess-candidate'
twenty='development/adjacent-tempo-set-twenty-subprocess-candidate'
fixed_targets={'src/djai/'+name for name in ('pyin_exact.py','pyin_frontend.py','pitch_tracking.py','pitch_worker.py','mix_controller.py','automatic_analysis.py')}
fixed_targets.update({library+'/test_set_connection.py',bridge+'/test_set_subprocess.py',twenty+'/test_twenty_subprocess.py',
    bridge+'/authority.py',bridge+'/connection.py',library+'/CURRENT-SOURCE-ORIGIN.json',
    bridge+'/CURRENT-SOURCE-ORIGIN.json',twenty+'/CURRENT-SOURCE-ORIGIN.json',
    bridge+'/CURRENT-LIBRARY-PINS.json',twenty+'/CURRENT-PREREQUISITE.json','pyproject.toml'})
assert {p.relative_to(ROOT).as_posix() for p,_,_ in materials}==fixed_targets
check(retained)
result={'schema':'pyin-reviewed-source-integration-allowlist-v1','status':'prepared','root':str(ROOT),
    'mutations':[simple_ref(p,raw) for p,raw,_ in materials],
    'private_qualification':{'path':review_refs[0][0],'bytes':review_refs[0][1],'sha256':review_refs[0][2]},
    'tests_executed':False,'merge_clearance':False,'canonical_verification_pending':True}
published=[]
for target,raw,old in materials:
    assert destination_parents(target)==original_parents[target]
    if old is None:assert not os.path.lexists(target)
    else:assert hold(target)==original_targets[target]
    temporary=target.with_name(target.name+'.pyin-install-'+uuid.uuid4().hex)
    with temporary.open('xb') as stream:
        descriptor=os.fstat(stream.fileno())
        temporary_owner=(descriptor.st_dev,descriptor.st_ino,descriptor.st_mode,descriptor.st_nlink)
        assert stat.S_ISREG(temporary_owner[2]) and temporary_owner[3]==1
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
        descriptor=os.fstat(stream.fileno())
        assert (descriptor.st_dev,descriptor.st_ino,descriptor.st_mode,descriptor.st_nlink)==temporary_owner
        temporary_descriptor=(descriptor.st_dev,descriptor.st_ino,descriptor.st_mode,descriptor.st_nlink,
                              descriptor.st_size,descriptor.st_mtime_ns)
    temporary_proof=hold(temporary)
    assert temporary_proof[0]==raw and temporary_proof[1][:6]==temporary_descriptor and temporary_proof[2]==original_parents[target]
    if old is None:assert not os.path.lexists(target)
    else:assert hold(target)==original_targets[target]
    assert destination_parents(target)==original_parents[target]
    os.replace(temporary,target)
    publication=hold(target)
    assert publication[0]==raw and publication[1][:-1]==temporary_proof[1][:-1] and publication[2]==temporary_proof[2]
    published.append((target,*publication))
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))==future['members']
for row in list(future['files'].values())+list(test_epoch['files'].values()):read(row)
for path,raw,stamp,parents in retained:
    if path not in {p for p,_,_ in materials}:assert hold(path)==(raw,stamp,parents)
result['status']='installed_source_only_canonical_verification_pending'
result['production_source_members']=116;result['permanent_python_files']=125
receipt_raw=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
receipt_parents=destination_parents(RECEIPT)
with RECEIPT.open('xb') as stream:
    descriptor=os.fstat(stream.fileno())
    owner=(descriptor.st_dev,descriptor.st_ino,descriptor.st_mode,descriptor.st_nlink)
    assert stat.S_ISREG(owner[2]) and owner[3]==1
    stream.write(receipt_raw);stream.flush();os.fsync(stream.fileno())
    descriptor=os.fstat(stream.fileno())
    assert (descriptor.st_dev,descriptor.st_ino,descriptor.st_mode,descriptor.st_nlink)==owner
receipt_proof=hold(RECEIPT)
assert receipt_proof[0]==receipt_raw and receipt_proof[1][:4]==owner and receipt_proof[2]==receipt_parents
check([row for row in retained if row[0] not in {p for p,_,_ in materials}])
check(published)
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))==future['members']
assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==test_epoch['members']
assert hold(RECEIPT)==receipt_proof
print(json.dumps({'receipt':simple_ref(RECEIPT,receipt_raw),'installed':17,'source_members':116,
                  'permanent_python_files':125,'no_target_imports':True,'tests_executed':False,'merge_clearance':False}))
