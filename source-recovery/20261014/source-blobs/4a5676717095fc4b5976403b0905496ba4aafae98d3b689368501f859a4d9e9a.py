"""Install four reviewed current metadata bodies, preserving the helper draft."""
from pathlib import Path
import hashlib
import json
import os
import stat
import uuid

root=Path(r'C:\Users\Opera\Projects\DJAI')
proposal=root/'.runtime/pyin-current-ci-proposal-3f1d746722fe4d24973fb8d19ce922a0'
ci='development/pyin-production-ci-candidate/'
expected={
    ci+'CONTROL-SOURCE-ORIGIN.json':(48519,'dfebeebd2edba22a094cdf245fe7834276a697e41f2b49014965c557269f6185'),
    ci+'CURRENT-SOURCE-ASSOCIATION.json':(40782,'b2c0298cda3c094c2c0b9036add01abb6c3eacd34d42f29287722ba328b0e625'),
    ci+'PUBLICATION-MANIFEST.json':(305737,'e79f25281daca6880a3e949ef3f88895d68a312027881f6b1857545cbfd1a2be'),
    ci+'prepare_current_ci.py':(27527,'4844974e145296db81b0c0f21194684e90ae881b56bf3b512815255ec7fc1863')}
def chain(path):
    rows=[]
    for parent in path.parents:
        s=parent.lstat();assert stat.S_ISDIR(s.st_mode) and not parent.is_symlink() and parent.resolve()==parent
        rows.append((str(parent),s.st_dev,s.st_ino,s.st_mode))
    return rows
def hold(path):
    parents=chain(path);before=path.lstat()
    fields=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=16*1024**2
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno()))[:-1]==fields(before)[:-1]
        raw=stream.read(before.st_size+1)
        assert fields(os.fstat(stream.fileno()))[:-1]==fields(before)[:-1]
    assert len(raw)==before.st_size and fields(path.lstat())==fields(before) and chain(path)==parents
    return raw,fields(before),parents
def digest(raw):return len(raw),hashlib.sha256(raw).hexdigest()
peer=hold(root/'.runtime/pyin-production-independent/CURRENT-CI-FOUR-PROPOSAL-REVIEW.json')
assert digest(peer[0])==(5868,'4044304c3e5e5ddc671edf6f9e606ce2b533d4187bc926fe01cd01ade1435cc5')
materials={name:hold(proposal/name) for name in expected}
assert all(digest(value[0])==expected[name] for name,value in materials.items())
old_helper=hold(root/(ci+'prepare_current_ci.py'))
assert digest(old_helper[0])==(27529,'70f5cf85d335ba19e3f484cd6a39824e447a2e8ca5f231c4964af5efd5377aa2')
assert materials[ci+'prepare_current_ci.py'][0].replace(b'CURRENT_CLOSURE_COUNT = 520',b'CURRENT_CLOSURE_COUNT = None').replace(b'CURRENT_CODE_FILES_COUNT = 325',b'CURRENT_CODE_FILES_COUNT = None')==old_helper[0]
archive=root/'.runtime/frozen-unexecuted-pyin-ci-finalcounts'
archive.mkdir(exist_ok=False)
with (archive/'prepare_current_ci.py.txt').open('xb') as stream:stream.write(old_helper[0])
assert (archive/'prepare_current_ci.py.txt').read_bytes()==old_helper[0]
parents={name:chain(root/name) for name in expected}
for name in expected:
    if name.endswith('prepare_current_ci.py'):assert hold(root/name)==old_helper
    else:assert not os.path.lexists(root/name)
published={}
for name,(raw,_,_) in materials.items():
    target=root/name;temporary=target.with_name(target.name+'.reviewed-'+uuid.uuid4().hex)
    assert chain(target)==parents[name] and hold(proposal/name)==materials[name]
    with temporary.open('xb') as stream:
        s=os.fstat(stream.fileno());owner=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink)
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    staging=hold(temporary);assert staging[0]==raw and staging[1][:4]==owner and staging[2]==parents[name]
    if name.endswith('prepare_current_ci.py'):assert hold(target)==old_helper
    else:assert not os.path.lexists(target)
    assert chain(target)==parents[name]
    os.replace(temporary,target)
    current=hold(target);assert current[0]==raw and current[1][:-1]==staging[1][:-1] and current[2]==staging[2]
    published[name]=current
manifest=json.loads(materials[ci+'PUBLICATION-MANIFEST.json'][0]);assert len(manifest['current_closure'])==520
for row in manifest['current_closure']:
    assert digest(hold(root/row['path'])[0])==(row['bytes'],row['sha256'])
for name,value in materials.items():assert hold(proposal/name)==value and hold(root/name)==published[name]
assert hold(root/'.runtime/pyin-production-independent/CURRENT-CI-FOUR-PROPOSAL-REVIEW.json')==peer
receipt=root/'.runtime/pyin-current-ci-four-installed.json'
value={'schema':'pyin-current-ci-four-metadata-install-v1','status':'metadata_installed_no_ci_execution',
    'installed':[{'path':name,'bytes':expected[name][0],'sha256':expected[name][1]} for name in sorted(expected)],
    'source_members':116,'permanent_python_files':125,'current_closure_rows':520,'code_rows':325,
    'tests_executed':False,'ci_execution':False,'merge_clearance':False}
with receipt.open('x',encoding='utf-8',newline='\n') as stream:json.dump(value,stream,indent=2,sort_keys=True);stream.write('\n')
for name,value in published.items():assert hold(root/name)==value
print(json.dumps({'installed':4,'closure':520,'code':325,'receipt':str(receipt),'merge_clearance':False}))
