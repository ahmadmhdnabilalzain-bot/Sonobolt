"""One-use exact six-file integration; no runtime or test execution."""
import ast,hashlib,json
from pathlib import Path
root=Path.cwd();folder=root/'development/paired-word-production-integration-candidate'
raw=(folder/'ARCHIVE-FREEZE.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(52520,'e30c90fc7fd239d402f5aff16b598fb50944d44c1a98f17dbd87d75fde41e375')
freeze=json.loads(raw)
def row(path):
    value=path.read_bytes();return {'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}
for name,expected in freeze['files'].items():assert row(folder/name)==expected,name
original={name:expected for name,expected in freeze['external_files'].items() if name.startswith('src/djai/')}
assert len(original)==114
assert sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').rglob('*.py'))==sorted(original)
for name,expected in original.items():assert row(root/name)==expected,name
origin=json.loads((folder/'SOURCE-ORIGIN.json').read_bytes());mapping=origin['integration'];assert len(mapping)==6
replacement={};old={}
for source,destination in mapping.items():
    src=folder/source;dest=root/destination;value=src.read_bytes()
    if dest.suffix=='.py':ast.parse(value)
    assert not dest.is_symlink() and dest.resolve()==dest
    if destination.startswith('src/djai/'):
        assert destination in original;old[destination]=dest.read_bytes()
    else:assert not dest.exists(),destination
    replacement[destination]=value
out=root/'.runtime/paired-production-originals';assert not out.exists()
out.mkdir(exist_ok=False)
for name,value in old.items():
    path=out/Path(name).name
    with path.open('xb') as stream:stream.write(value)
    assert path.read_bytes()==value,name
for name,value in replacement.items():
    path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
    if name in old:path.write_bytes(value)
    else:
        with path.open('xb') as stream:stream.write(value)
    assert path.read_bytes()==value,name
for name,expected in original.items():
    if name not in replacement:assert row(root/name)==expected,name
for name,value in old.items():assert (out/Path(name).name).read_bytes()==value,name
receipt={'schema':'exact-paired-word-integration-v1','status':'integrated_pending_runtime_checks','private_green_guard':'c67b9e0ec42f40f59c50535aea1c9eba','files':{name:row(root/name) for name in mapping.values()},'original_core':original,'scope':'Exact three earned modules, permanent seven-case test and two original witnesses. Fresh runtime/full/customer gates pending. Historical source authorities remain unchanged.'}
value=(json.dumps(receipt,indent=2,allow_nan=False)+'\n').encode()
with (out/'INTEGRATION.json').open('xb') as stream:stream.write(value)
print(json.dumps({'integrated':6,'preserved_originals':3,'source_modules':114,'status':receipt['status'],'receipt_bytes':len(value),'receipt_sha256':hashlib.sha256(value).hexdigest()}))
