"""Independent source/stdlib metadata review; never import target modules."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/decoded-pcm-normalizer-independent/callback-closure-review'
P = ROOT / '.runtime/decoded-pcm-normalizer-preparation/callback-closure-successor/SOURCE-PROPOSAL.json'

def ref(path):
    path = Path(path)
    data = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(data),
            'sha256': hashlib.sha256(data).hexdigest()}

def check(row):
    assert ref(ROOT / row['path']) == row, row

proposal = json.loads(P.read_bytes())
check(proposal['predecessor'])
refs = [ref(P), proposal['predecessor']]
trees = {}
for row in proposal['targets']:
    check(row['before']); check(row['after'])
    refs += [row['before'], row['after']]
    body = (ROOT / row['after']['path']).read_bytes()
    trees[row['target']] = ast.parse(body)
    compile(body, row['target'], 'exec')
    if row['target'] in ('src/djai/pcm_normalize_worker.py', 'tests/test_pcm_normalize.py'):
        assert row['before']['sha256'] == row['after']['sha256']

wrapper = trees['src/djai/prepared_set/decoded_source.py']
snapshot = next(n for n in wrapper.body if isinstance(n, ast.FunctionDef) and n.name == '_context_identity')
assert any(isinstance(n, ast.Attribute) and n.attr == '_supervisor_guard' for n in ast.walk(snapshot))
test = trees['tests/test_decoded_source.py']
fn = next(n for n in test.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_'))
param = fn.decorator_list[0]
conditions = ast.literal_eval(param.args[1])
assert conditions == ['complete', 'cleanup_incomplete', 'source_replaced', 'cancelled',
    'extended_grant', 'result_mutated_on_final_guard', 'supervisor_replaced',
    'source_reference_mutated_on_final_guard']
assert proposal['expected_total_cases'] == 19 and len(conditions) == 8
receipt = {
    'schema': 'decoded-pcm-callback-closure-independent-source-review-v1',
    'reviewer': 'decoder_review', 'status': 'CLEAR_SOURCE_ONLY',
    'review_mode': 'Direct source reading plus stdlib hashes, AST and in-memory compile',
    'actual_target_execution': False, 'references': refs,
    'checks': {'original_proposal_and_eight_before_after_rows_exact': True,
        'four_python_sources_AST_and_compile': 'PASS',
        'worker_and_eleven_direct_controls_byte_exact_to_predecessor': True,
        'prospective_worker_controls': 11, 'prospective_wrapper_controls': 8,
        'total_prospective_controls': 19},
    'closed_findings': [
        'Original underlying context._supervisor_guard now captured before supplied callbacks; prove_context checks every wrapper guard before and after invocation. Replacement first guard is reached with zero transport.',
        'Caller source-reference canonical semantics and deep original snapshot captured before callbacks; prove_context rejects final callback row mutation, and returned encoded source reference comes from retained original snapshot.',
        'Existing numeric start/deadline/clock/memory/floor, result semantic buffers, source/decoder/result/status/PCM original physical authority, cleanup and cancellation checks remain. Final proof and return are callback-free.'
    ],
    'scope': 'Complete full-source FFmpeg normalization to stereo44100 FLOAT within inherited parent job deadline minus ninety-second render reservation; no padding or trim; generated format controls only.',
    'unverified': [
        'Nineteen controls have not executed for this exact successor.',
        'Worker whitelist and producer/decoded frontend integration remain pending.',
        'Source review grants no musical phase, beat/bar/word/phrase, instrumental admission, customer acceptance, whole-suite green CI or merge clearance.',
        'Parent supervisor owns process cleanup; callback guards do not prove kernel containment or arbitrary concurrent race freedom.'
    ]
}
for row in refs: check(row)
out = HERE / 'SOURCE-REVIEW.json'
with out.open('xb') as f:
    f.write((json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps(ref(out), sort_keys=True))
