import ast
import hashlib
import json
from pathlib import Path

root = Path(r'C:\Users\Opera\Projects\DJAI')
base = root / '.runtime/automatic-learned-rhythm-bridge-preparation/runtime-closure-successor/fixture-identity-successor'
proposal = base / 'SOURCE-PROPOSAL.json'
out = root / '.runtime/automatic-learned-rhythm-bridge-root-independent'

def proof(path):
    body = path.read_bytes()
    return {'path': str(path), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}

original = proof(proposal)
assert (original['bytes'], original['sha256']) == (7283, '7ba1e739888c65bdde4015695c530eae54e158d4242085bf80e9160cce3e9bb2')
value = json.loads(proposal.read_bytes())
assert len(value['targets']) == 6
rows = []
trees = {}
for target in value['targets']:
    after = target['after']
    path = root / after['path']
    actual = proof(path)
    assert actual['bytes'] == after['bytes'] and actual['sha256'] == after['sha256'], target['target']
    trees[target['target']] = ast.parse(path.read_bytes(), filename=target['target'])
    before = target['before']
    if before is not None:
        old = proof(root / before['path'])
        assert old['bytes'] == before['bytes'] and old['sha256'] == before['sha256'], target['target']
    rows.append(actual)

auto = trees['src/djai/automatic_analysis.py']
branches = next(node.value for node in auto.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'BRANCHES' for t in node.targets))
assert [node.args[0].value for node in branches.elts] == ['dedicated_voice', 'sound_candidates', 'lyrics', 'stems', 'sections', 'pitch', 'notes', 'rhythm_model']
worker = trees['src/djai/rhythm_worker.py']
analyzes = [n for n in ast.walk(worker) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'analyze']
assert len(analyzes) == 1
assert {kw.arg: ast.literal_eval(kw.value) for kw in analyzes[0].keywords} == {'rhythm_method': 'beat-this', 'rhythm_threads': 2, 'use_cache': False, 'sound_tags': False, 'pitch': False, 'voice_activity': False}
assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ('install_model', 'download', 'urlopen') for tree in trees.values() for n in ast.walk(tree))
for row in rows:
    assert proof(Path(row['path'])) == row
assert proof(proposal) == original
out.mkdir(exist_ok=False)
receipt = {'schema': 'root-independent-learned-rhythm-source-review-v1', 'status': 'source_review_clear_for_finite_controlled_execution', 'proposal': original, 'checked_files': rows, 'manual_source_review': ['Separate analysis.rhythm_model retains primary baseline and its timing observations.', 'Installed model and runtime registry assets are held around existing full-source engine analysis.', 'Two-thread opt-in preserves original four-thread default and cache-key distinction.', 'Shared queue grant and supervisor remain the worker execution authority.', 'Fourteen authored controlled cases cover wiring, resource deferral, source integrity, uncertainty and same-byte checkpoint replacement.'], 'performed': ['Read full worker and controls; read proposed automatic, engine and model changes.', 'Six exact prospective bodies, existing before references, AST syntax and selected call/branch assertions.', 'Final body equality check.'], 'not_performed': ['Target imports, tests, numerical audio processing, model calls, cloud execution, activation, calibration or customer acceptance.']}
result = out / 'SOURCE-REVIEW.json'
with result.open('xb') as handle:
    handle.write((json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps(proof(result), sort_keys=True))
