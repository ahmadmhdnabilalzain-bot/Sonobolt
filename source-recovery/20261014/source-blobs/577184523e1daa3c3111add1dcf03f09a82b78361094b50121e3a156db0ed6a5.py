"""Independent root source review of agent-authored inactive operators; stdlib only."""
import ast
import hashlib
import json
from pathlib import Path
root=Path(r'C:\Users\Opera\Projects\DJAI')
folder=root/'.runtime/root-current-source-reviews';folder.mkdir(exist_ok=True)
def load(path,size=None,sha=None):
    raw=(root/path).read_bytes()
    if size is not None:assert len(raw)==size
    if sha is not None:assert hashlib.sha256(raw).hexdigest()==sha
    return raw
def ref(path):
    raw=load(path)
    return {'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def funcs(raw):
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
delta_path='.runtime/collect_public_88087_metadata_SOURCE-DELTA.json'
delta=json.loads(load(delta_path,3377,'ef31a8c7f390638845ec1cfac9ab628c234cbb06faa15ebf63ddeee3f2f1d8b9'))
original=load(delta['original_reference']['path'],17993,'9038b40da3855bd2d32046851348dd5640621cd5300acffb07f98916d544c7e5')
current=load(delta['successor_reference']['path'],18005,'87ea92c33105d73705986a026fbe48ac6daf87fc6e72810f17836cc1168e0ba9')
projected=original.decode()
for before,after in delta['literal_replacements']:
    assert projected.count(before)==1
    projected=projected.replace(before,after)
assert projected.encode()==current
old,new=funcs(original),funcs(current)
assert old.keys()==new.keys() and [k for k in old if old[k]!=new[k]]==['main']
tail='    target=OUTPUT;owner=None'
assert original.decode().split(tail)[1]==current.decode().split(tail)[1]
sources=sorted((root/'src/djai').rglob('*.py'));assert len(sources)==116
driver=delta['verifier_reference'];load(driver['path'],driver['bytes'],driver['sha256'])
hashes={'/workspaces/djai-engine/'+driver['path']:driver['sha256']}
for p in sources:hashes['/workspaces/djai-engine/'+p.relative_to(root).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
assert hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()==delta['source_inventory_sha256']
collector={'schema':'root-independent-fixed-tmp-public-collector-source-review-v1','status':'CLEAR_SOURCE_ONLY_UNINVOKED',
 'subject':delta['successor_reference'],'delta':ref(delta_path),'exact_replacement_count':9,'unchanged_function_ASTs':[k for k in old if k!='main'],
 'checks':['Fixed evaluation namespace and actual117 source epoch match.', 'All original caps, terminal result/self pins, complete/failed handling and metadata allowlist remain.',
           'ZIP owner, complete readback, original-tree/full-held-input reproof, post-footer proof and original-only cleanup tail are byte-exact.'],
 'limitations':['No cloud invocation or producer acceptance; terminal result identity remains required.','Launch semantics independently qualified later; no PCM/model/frozen-code bodies read.']}
path=folder/'TMP-PUBLIC-COLLECTOR-SOURCE-REVIEW.json'
with path.open('xb') as stream:stream.write((json.dumps(collector,sort_keys=True,indent=2)+'\n').encode())
prep='.runtime/discovery-retention-canonical-installation-preparation/'
freeze=json.loads(load(prep+'SOURCE-FREEZE.json',4272,'b3462cfa6098b6cd1b66bdde7ecb606136c0beed14d72ac4c085bc67c19227e2'))
rows=freeze['owned_files']+freeze['external_files'];assert len(rows)==freeze['row_count']==18
assert len({r['path'] for r in rows})==18
for row in rows:load(row['path'],row['bytes'],row['sha256'])
installer=load(prep+'install_once.py',16392,'831761dde30b085e9e916d921d68292b3f7b1e6f3f640f91e714255236225d7e')
association=json.loads(load(prep+'SOURCE-ASSOCIATION.json',2982,'d041ad05e5c360045f925a1293cef28a42fa79b226a1aff8b74c432ee37b5ba2'))
basis=association['inherited_installer'];basis_funcs=funcs(load(basis['path'],basis['bytes'],basis['sha256']));newfuncs=funcs(installer)
for name in association['exact_inherited_helper_ASTs']:assert basis_funcs[name]==newfuncs[name]
private=funcs(load('development/automatic-discovery-proof-reuse-retention-successor/test_discovery_proof_reuse.py',14929,'74b093031f0b096897e5dfed47ca8ef769e74da173828990b237037bd6bd53b4'))
controls=funcs(load('development/automatic-discovery-proof-reuse-canonical-controls/test_discovery_proof_reuse.py',17297,'fe0cd7bdac431e22af13eccff2abbb5f1017bcd4947747f5df5d378b31d7d755'))
cases=[name for name in private if name.startswith('test_')];assert len(cases)==10
for name in cases:assert private[name]==controls[name]
assert [n for n in private if private[n]!=controls[n]]==['subject']
load('src/djai/automatic_analysis.py',77008,'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb')
assert len(list((root/'tests').rglob('*.py')))==126
review={'schema':'root-independent-discovery-canonical-installer-controls-source-review-v1','status':'CLEAR_SOURCE_ONLY_REQUIRES_FRESH_BEFORE_EPOCH',
 'installer':ref(prep+'install_once.py'),'source_freeze':ref(prep+'SOURCE-FREEZE.json'),'helper_ASTs_exact':association['exact_inherited_helper_ASTs'],
 'source_rows_exact':18,'ten_case_ASTs_exact':cases,'scope':['One canonical target only; no permanent127th test.',
 'Supplied exact before epoch must contain all116 production/126 permanent members; installer re-proves membership through receipt/footer.',
 'Original first owner remains retained; all original backup/stage before replacement; controlled current epoch derives exactly one after row.',
 'Actual canonical import required by sibling fixture (__file__/spec/body), no private fallback; old source retained solely as original comparator.',
 'Original backup/published owner/receipt/epoch proofs remain active; failure retracts only owned metadata or stage and preserves actual source publication.'],
 'limitations':['No installation, target import, canonical controls run, performance/natural/CI acceptance or merger.',
 'After current public closure: supply fresh root epoch and required cloud staging capacity; refresh evolving current associations separately.']}
path=folder/'DISCOVERY-CANONICAL-SOURCE-REVIEW.json'
with path.open('xb') as stream:stream.write((json.dumps(review,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps([ref('.runtime/root-current-source-reviews/TMP-PUBLIC-COLLECTOR-SOURCE-REVIEW.json'),ref('.runtime/root-current-source-reviews/DISCOVERY-CANONICAL-SOURCE-REVIEW.json')]))
