"""Root source-only peer: bytes and ASTs, without importing proposed code."""
from pathlib import Path
import ast
import hashlib
import json

root = Path('C:/Users/Opera/Projects/DJAI')
proposal = root/'.runtime/pulse-lattice-agreement-preparation/SOURCE-PROPOSAL.json'
raw = proposal.read_bytes()
assert len(raw) == 3224 and hashlib.sha256(raw).hexdigest() == 'c8d7a069961d1e5d5fc2817603f80aecab8f3fe61538d4036a83a0b3a7cedecb'
p = json.loads(raw); held = {proposal:raw}
for row in p['files'] + [p['immutable_original_scorer_reference'],p['diagnosis_reference'],p['independent_actual_gtzan_qualification_reference']]:
    path = root/row['path']; body = path.read_bytes()
    assert len(body) == row['bytes'] and hashlib.sha256(body).hexdigest() == row['sha256'], row['path']
    held[path] = body
module = ast.parse(held[root/p['files'][0]['path']])
tests = ast.parse(held[root/p['files'][1]['path']])
original = ast.parse(held[root/p['immutable_original_scorer_reference']['path']])
functions = lambda tree:{v.name:v for v in tree.body if isinstance(v,ast.FunctionDef)}
for name in ('events','match'):
    assert ast.dump(functions(module)[name],include_attributes=False) == ast.dump(functions(original)[name],include_attributes=False)
assert [v.name for v in tests.body if isinstance(v,ast.FunctionDef) and v.name.startswith('test_')] == p['case_names']
assert len(p['case_names']) == 12
assert not any(isinstance(v,(ast.Import,ast.ImportFrom)) and (getattr(v,'module','') or '').startswith(('numpy','torch','djai')) for v in ast.walk(module))
for path,body in held.items(): assert path.read_bytes() == body
folder = root/'.runtime/pulse-lattice-agreement-root-source-review'
folder.mkdir(exist_ok=False)
result = {'schema':'pulse-lattice-nonauthor-source-peer-v1','source_clear':True,
    'proposal':{'path':str(proposal),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
    'checks':{'all_six_declared_body_references':True,'events_match_ASTs_exact':True,'twelve_cases_declared_only':True,'source_rechecked_after_parse':True},
    'manual_review':'Reviewed full ordered matching, interior extra/missing events, ambiguity at edges and reverse matches, semantic source/logit/method/window seals, and explicit lack of bar or eligibility authority. Tests cover shared wrong grids, offset, drift and half/double discrepancies.',
    'limitations':'Pure semantic observer requires original physical admission and retained expected seal from genuine caller; shared-model agreement cannot establish calibrated correctness.',
    'target_imports':False,'tests_executed':False,'model_calls':0,'source_activation':False,'natural_acceptance':False}
with (folder/'SOURCE-REVIEW.json').open('x',encoding='utf-8') as stream:
    json.dump(result,stream,sort_keys=True,indent=2); stream.write('\n')
print(json.dumps(result,sort_keys=True))
