"""One-use exact four-module promotion plus five preserved regression files."""
import ast
import hashlib
import json
from pathlib import Path

root=Path.cwd()
out=root/'development/observed-word-production-integration'
assert not out.exists(), 'Integration cannot be replayed.'
family=root/'development/observed-word-unknown-coverage-candidate'
prep=root/'development/observed-word-production-regression-preparation'
raw=(prep/'PREPARATION-FREEZE.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(6419,'ad38b884cabb497ff3521a60d15c3dfbea9cee35ae07b0b24e7edd2bebe1b7dd')
freeze=json.loads(raw)
def pin(path):
    value=path.read_bytes()
    return {'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}
for group,base in (('files',prep),('external_files',root)):
    for name,row in freeze[group].items():
        assert pin(base/name)==row, name
before_raw=(root/'.runtime/MUSIC-PLANNING-PRODUCTION-PINS.json').read_bytes()
assert (len(before_raw),hashlib.sha256(before_raw).hexdigest())==(19585,'db4ae1ce37ff97b6859df61e0d0709fe8b61358bf05fb30627c57ed9be1b6c5d')
before=json.loads(before_raw)
for name,row in before['files'].items(): assert pin(root/name)==row, name
old_sources={name for name in before['files'] if name.startswith('src/djai/')}
assert len(old_sources)==113
assert {p.relative_to(root).as_posix() for p in (root/'src/djai').glob('*.py')}==old_sources
projections={
 'cut_boundaries.py':(14731,'2d339e3eeddd8972ae37d1c4dbfbe33aa6e9433dd98b959f4f2278b45b6edd24'),
 'set_planner.py':(13984,'b833d6dcf7e4ee1992ba2cee52b93fb7fb27778d13733548cc627cdbf07beb22'),
 'word_execution.py':(7665,'c86a6d70b61eb464a7865efeafe01c6fd47922fed3f28afa0943190e8194164c'),
 'mix_job.py':(17653,'102a82c94fbb6e3949046965cfe3f037a1c0d5474a0cfe240607861ececd0b36'),
}
writes=[]
for name,expected in projections.items():
    source=family/name; value=source.read_bytes()
    assert (len(value),hashlib.sha256(value).hexdigest())==expected
    ast.parse(value)
    dest=root/'src/djai'/name
    if name=='word_execution.py': assert not dest.exists()
    else:
        original=root/'development/observed-word-planner-candidate/originals'/name
        assert dest.read_bytes()==original.read_bytes(), name
    writes.append((source,dest,value))
prepared=sorted(p for p in (prep/'tests').rglob('*') if p.is_file())
assert len(prepared)==5
for source in prepared:
    dest=root/'tests'/source.relative_to(prep/'tests')
    assert not dest.exists(), str(dest)
    value=source.read_bytes()
    if source.suffix=='.py': ast.parse(value)
    writes.append((source,dest,value))
assert len(writes)==9
out.mkdir(exist_ok=False)
for source,dest,value in writes:
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(value)
    assert dest.read_bytes()==value
paths=sorted((root/'src/djai').glob('*.py'))
paths += [root/name for name in before['files'] if not name.startswith('src/djai/')]
paths += [dest for _,dest,_ in writes if dest.is_relative_to(root/'tests')]
assert len(paths)==133 and len(set(paths))==133
document={'schema':'observed-word-production-integration-v1','status':'integrated_not_runtime_verified',
 'changed_core':['src/djai/'+name for name in projections],
 'installed_regressions':[dest.relative_to(root).as_posix() for _,dest,_ in writes if dest.is_relative_to(root/'tests')],
 'prior_epoch':{'path':'.runtime/MUSIC-PLANNING-PRODUCTION-PINS.json','bytes':len(before_raw),'sha256':hashlib.sha256(before_raw).hexdigest()},
 'earned_source_family':'development/observed-word-unknown-coverage-candidate',
 'earned_combined_green_guard':'22b48d9b08b84e7892f3049700c0d28f',
 'retained_pair_guard':'2051c8d5377b4f9895825cc1eba7b4d8',
 'files':{p.relative_to(root).as_posix():pin(p) for p in sorted(paths)},
 'counts':{'core':114,'regression_and_affected_files':19,'total':133},
 'scope':'Exact earned sources and preserved regression installation. Fresh production runtime gates pending. Historical grants, maps, closures, source pins and receipts are not rebased.'}
value=(json.dumps(document,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
(out/'PRODUCTION-PINS.json').write_bytes(value)
(root/'.runtime/OBSERVED-WORD-PRODUCTION-PINS.json').write_bytes(value)
print(json.dumps({'copied':9,'changed_core':4,'installed_test_and_fixture_files':5,
                  'fresh_pins':len(document['files']),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),
                  'status':document['status']}))
