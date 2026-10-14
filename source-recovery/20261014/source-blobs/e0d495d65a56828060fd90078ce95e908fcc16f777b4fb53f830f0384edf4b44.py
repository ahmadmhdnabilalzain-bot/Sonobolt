"""Prepare bounded fresh source selection; no target imports or local tests."""
import ast,hashlib,json,sys,uuid,zipfile
from pathlib import Path
root=Path(__file__).absolute().parent.parent
scope=sys.argv[1]
assert scope in ('software91','library_sixteen','library_twenty','process_six','process_twenty')
policy_path='development/pyin-production-ci-candidate/POLICY.json'
publication_path='development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json'
policy=json.loads((root/policy_path).read_bytes());publication=json.loads((root/publication_path).read_bytes())
selection=[
 'development/adjacent-set-ci-admission-candidate/test_replay_controls.py',
 'development/adjacent-set-ci-qualification-candidate/test_adjacent_qualification_controls.py',
 'development/adjacent-set-ci-qualification-candidate/test_discovery_controls.py',
 'development/merge-qualification-controls-successor/test_qualifier_controls.py',
 'development/pyin-production-ci-candidate/test_current_gate_controls.py',
 'development/pyin-production-integration-candidate/tests/test_exact_viterbi.py',
 'development/pyin-production-integration-candidate/tests/test_pitch_connection.py',
 'development/pyin-production-integration-candidate/tests/test_pyin_implementation_closure.py',
] if scope=='software91' else policy['adjacent_scopes'][scope]['node_ids']
def row(path):
 b=(root/path).read_bytes();return {'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
canonical=sorted([p.relative_to(root).as_posix() for base,pattern in [('src/djai','*.py'),('tests','**/*.py'),('scripts','*.py')] for p in (root/base).glob(pattern)]+['pyproject.toml'])
assert len(canonical)==295
rows={p:row(p) for p in canonical}
for r in publication['current_closure']:
 assert row(r['path'])=={k:r[k] for k in ('path','bytes','sha256')},r['path']
 rows[r['path']]={k:r[k] for k in ('path','bytes','sha256')}
for p in [policy_path,publication_path,*[v.split('::')[0] for v in selection]]:rows[p]=row(p)
# Direct canonical28 private origin rows are executable dependencies too.
origin=json.loads((root/'development/pyin-production-integration-candidate/SOURCE-ORIGIN.json').read_bytes())
for key,value in origin.items():
 if isinstance(value,list):
  for r in value:
   if isinstance(r,dict) and set(('path','bytes','sha256'))<=set(r):
    assert row(r['path'])=={k:r[k] for k in ('path','bytes','sha256')},r['path']
    rows[r['path']]={k:r[k] for k in ('path','bytes','sha256')}
for r in rows.values():
 p=root/r['path'];b=p.read_bytes()
 if p.suffix=='.py':ast.parse(b,filename=str(p))
attempt='current-'+scope+'-'+uuid.uuid4().hex
folder=root/'.runtime'/attempt;folder.mkdir()
operator=(root/'.runtime/turbo_phase_cloud.py').read_bytes()
old=b"assert m['scope'] in ('turbo-red','turbo-green','turbo-full')"
assert operator.count(old)==1
operator=operator.replace(old,b"assert m['scope'] in ('software91','library_sixteen','library_twenty','process_six','process_twenty')")
old=b"    paths={r['path'] for r in rows}"
assert operator.count(old)==1
operator=operator.replace(old,b"    paths={r['path'] for r in rows if r['path'] in m['canonical_paths']}")
old=b"    for r in rows:read(r)"
assert operator.count(old)==1
operator=operator.replace(old,b"    for r in rows:read(r,owners.get(r['path']))")
if scope=='software91':
 old=b"environment.update(PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1')"
 assert operator.count(old)==1
 operator=operator.replace(old,b"environment.update(PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1',DJAI_PYIN_CANONICAL='1')")
ast.parse(operator)
manifest={'scope':scope,'attempt':attempt,'operator_sha256':hashlib.sha256(operator).hexdigest(),'canonical_paths':canonical,'limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},'before':[rows[p] for p in sorted(rows)],'after':[rows[p] for p in sorted(rows)],'changes':[],'selection':['--import-mode=importlib',*selection],'activation':False,'merge_clearance':False,'expected_cases':91 if scope=='software91' else len(policy['adjacent_scopes'][scope]['case_ids'])}
manifest['canonical_pyin_fixture_environment']={'DJAI_PYIN_CANONICAL':'1'} if scope=='software91' else {}
b=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
(folder/'manifest.json').write_bytes(b);(folder/'run.py').write_bytes(operator)
with zipfile.ZipFile(folder/'bodies.zip','x'):pass
freeze={'schema':'current-connected-scope-source-intake-v1','files':list(rows.values()),'no_target_imports':True}
f=(json.dumps(freeze,sort_keys=True,indent=2)+'\n').encode();(folder/'SOURCE-FREEZE.json').write_bytes(f)
print(json.dumps({'folder':str(folder),'attempt':attempt,'manifest_bytes':len(b),'manifest_sha256':hashlib.sha256(b).hexdigest(),'freeze_bytes':len(f),'freeze_sha256':hashlib.sha256(f).hexdigest(),'rows':len(rows),'expected_cases':manifest['expected_cases']}))
