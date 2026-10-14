"""Finite independent source review; no engine imports or tests."""
from pathlib import Path
import ast, hashlib, json, stat
R=Path.cwd(); H=R/'.runtime/canonical128-fixture-migration-preparation'; O=Path(__file__).resolve().parent
held={}
def read(p):
    def st():
        s=p.lstat();assert stat.S_ISREG(s.st_mode)
        return s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns
    first=st();raw=p.read_bytes();assert st()==first
    if p in held:assert held[p]==(first,raw)
    else:held[p]=(first,raw)
    return raw
def ref(p):
    b=read(p);return dict(path=p.relative_to(R).as_posix(),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def check(r):assert ref(R/r['path'])==r
def funcs(raw):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
p=json.loads(read(H/'SOURCE-PROPOSAL.json'));assert len(p['changes'])==4
details=[]
for row in p['changes']:
    for k in ('before','frozen_original','patch','proposed'):check(row[k])
    old=read(R/row['frozen_original']['path']);new=read(R/row['proposed']['path'])
    assert old==read(R/row['before']['path'])
    a,b=funcs(old),funcs(new);assert set(a)==set(b)
    changed=[k for k in a if a[k]!=b[k]];assert changed==row['changed_fixture_functions']
    tests=[k for k in a if k.startswith('test_')];assert all(a[k]==b[k] for k in tests)
    assert not any(n.name.startswith(('test_','pytest_')) for n in ast.walk(ast.parse(new)) if isinstance(n,ast.FunctionDef) and n.name not in a)
    details.append(dict(target=row['target'],before=row['before'],proposed=row['proposed'],changed_fixture_functions=changed,original_test_function_ASTs_unchanged=len(tests)))
queue=read(H/'proposed/tests/test_analysis_obligation_queue.py').decode()
assert "held = [_hold(ROOT/name) for name in source_members+test_members]" in queue
assert "assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) == source_members" in queue
assert "assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')) == test_members" in queue
assert "assert _stamp(path) == stamp and path.read_bytes() == original_raw" in queue
launch=read(H/'proposed/tests/test_mix_execution.py').decode()
assert "monkeypatch.setattr(module, '_source_inventory'" not in launch
assert "assert inventory and module._source_inventory() == inventory" in launch
assert "assert path.read_bytes() == Path(row['archive_path']).read_bytes() == original_sources[path]" in launch
for path in ['tests/test_analysis_obligation_queue.py','tests/test_mix_automatic_job.py','development/technique-integration-candidate/harness.py']:
    b=read(H/'proposed'/path).decode()
    assert "monkeypatch.setattr(prepared_set, 'observe_entry_evidence'" in b
    assert "'purpose': 'internal_technical_compatibility_fixture'" in b
    assert "'refuse_playable_output':" not in b
projection=R/'.runtime/customer-readiness-next-step/canonical128-projection/proposed/src/djai/prepared_set/__init__.py'
source=read(projection).decode();assert "if supplied.get('refuse_playable_output') is True:" in source
assert "'purpose': 'natural_report_observation_only', 'refuse_playable_output': True" in source
newtest=R/'.runtime/canonical128-full-regression-preparation/test_canonical_prepared_refusal.py'
assert ref(newtest)['sha256']=='525aead45bdc02e974e2f61f0c4c34eff470259d214641b22994e44cc796c0cc'
result={'schema':'canonical128-controlled-fixture-migration-independent-source-review-v1','status':'clear_source_only_requires_fresh_actual_regression',
 'proposal_reference':ref(H/'SOURCE-PROPOSAL.json'),'changes_verified':details,
 'actual_failure_reference':ref(R/'.runtime/canonical128-full-regression-actual-independent/FAILED-QUALIFIED.json'),
 'semantic_review':[
 'All four actual full diffs are confined to declared fixture functions plus queue explanatory docstring; all original test function ASTs exact.',
 'Queue subject captures all recursive source/test members before imports and compares the same full membership/owners/bytes afterward. Exact prospective128/126 admission remains the root launch manifest responsibility.',
 'Launch fixture removes the impossible outside-package fake inventory, retains genuine recursive sources and verifies every relative archive/name/body while retaining original deliberate Popen stop.',
 'Three already controlled technical fixtures supply unsupported without the optional literal refusal flag, exercising the previously tested absent-flag fallback. No positive natural evidence, production default change or public option introduced.',
 'The real public refusal control is unchanged and does not use these fixtures. Pytest monkeypatch cleanup confines observation replacement to the controlled cases.',
 'Existing analysis/planner/render/deadline/word/late mutation oracles remain verbatim; fixture repair allows them to be reached rather than treating earlier unsupported as their success.' ],
 'limitations':['This is source review, not a run. Fresh full1635 may expose later defects.','Existing queue hold/teardown helpers remain unchanged; this review does not confer a stronger FD guarantee than their original implementation.','Natural positive policy/renderer remains unavailable; public refusal success cannot imply musical completion.'],
 'target_imports_tests_cloud_numerics':False,'canonical_files_mutated':False,'production_activation':False}
for path in list(held):read(path)
raw=(json.dumps(result,indent=2,allow_nan=False)+'\n').encode();out=O/'SOURCE-REVIEW.json'
with out.open('xb') as f:f.write(raw)
print(json.dumps(dict(path=str(out),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())))
