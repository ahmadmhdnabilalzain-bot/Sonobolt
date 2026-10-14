"""Independent order and connected source receipts; no target imports."""
import ast
import hashlib
import json
import zipfile
from pathlib import Path

R = Path('C:/Users/Opera/Projects/DJAI')
H = R / '.runtime/decoded-pcm-normalizer-independent/callback-closure-review'
B = R / '.runtime/customer-readiness-next-step'

def ref(p):
    data = p.read_bytes()
    return {'path': p.relative_to(R).as_posix(), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def check(row):
    assert ref(R / row['path']) == row, row

def read_packet(name):
    o = B / name
    association = json.loads((o / 'PACKET-ASSOCIATION.json').read_bytes())
    rows = [ref(o / 'PACKET-ASSOCIATION.json')]
    for key in ('proposal', 'freeze', 'archive'):
        check(association[key]); rows.append(association[key])
    freeze = json.loads((o / 'SOURCE-FREEZE.json').read_bytes())
    for row in freeze['owned_files']:
        check(row); rows.append(row)
        if row['path'].endswith('.py'):
            data = (R / row['path']).read_bytes()
            compile(ast.parse(data), row['path'], 'exec')
    extras = freeze.get('prerequisites', [freeze.get('external_prerequisite')])
    for row in extras:
        check(row); rows.append(row)
    with zipfile.ZipFile(o / 'SOURCE.zip') as z:
        assert z.testzip() is None
        names = z.namelist()
        expected = sorted([(R / row['path']).relative_to(o).as_posix() for row in freeze['owned_files']] + ['SOURCE-FREEZE.json'], key=str.casefold)
        assert names == expected and len(names) == association['archive_members']
        for name in names:
            assert z.read(name) == (o / name).read_bytes()
    return o, rows, len(names)

o, order_rows, count = read_packet('natural-automatic-order-preparation')
proposal = json.loads((o / 'SOURCE-PROPOSAL.json').read_bytes())
for row in proposal['targets']:
    if row['before']: check(row['before'])
    check(row['after'])
for name in ('natural_program.py', 'natural_render_contract.py'):
    assert (o / 'originals' / name).read_bytes() == (B / 'natural-production-kernels-first-connected-retained-refusal-successor/packet/src/djai/prepared_set' / name).read_bytes()
test = ast.parse((o / 'tests/test_natural_order.py').read_bytes())
functions = [n for n in test.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]
assert len(functions) == 5
assert len(ast.literal_eval(functions[-1].decorator_list[0].args[1])) == 2
receipt = {
    'schema': 'natural-automatic-order-independent-source-review-v1', 'reviewer': 'decoder_review',
    'status': 'CLEAR_SOURCE_ONLY', 'actual_target_execution': False,
    'references': order_rows, 'checks': {'all_ten_owned_rows_exact': True,
        'zip_exact_member_order_body_and_CRC': 'PASS', 'archive_members': count,
        'Python_AST_and_in_memory_compile': 'PASS', 'two_original_production_bodies_exact': True,
        'prospective_cases': 6, 'model_calls': 0, 'final_renders': 0},
    'source_assessment': [
        'One deterministic exact-Fraction tempo ordering helper validates request IDs, exact source path/size/hash association, original entry ordering, ratio domain and stable logical-ID ties; it returns a separate ordered view.',
        'Allocator reuses existing rational clock arithmetic, common-tempo mean and five-percent limit; original request/report/closure order remains preserved by original_entries evidence buffer.',
        'Compiler independently recomputes order, checks ordering-policy marker and actual chronological original occurrence IDs; existing source-owned introduction, native-coordinate, complete-bar, no-vocal-overlap and word-range checks remain.',
        'Prospective controls cover all six input permutations internally, each original and incoming intro source association, distant all-track refusal, substituted hash, equivalent-rational ties, Boolean and zero-denominator refusal.'
    ],
    'unverified': ['Six controls have not executed; original dependency repair and explicit coherent source association are prerequisites.',
        'Ascending tempo is one deterministic path, not global duration, harmonic, energy, phrase or artistry optimization.',
        'No model quality, catalogue calibration, customer-ready acceptance, CI or merge clearance.']
}
out = H / 'ORDER-SOURCE-REVIEW.json'
for row in order_rows: check(row)
with out.open('xb') as f: f.write((json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps(ref(out), sort_keys=True))

c, rows, count = read_packet('natural-order-connected-control-preparation')
for name in ('controlled_sources.py', 'test_natural_execution.py'):
    assert (c / name).read_bytes() == (B / 'natural-production-kernels-first-connected-retained-refusal-successor/packet/tests' / name).read_bytes()
tree = ast.parse((c / 'test_natural_order_connected.py').read_bytes())
tests = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]
assert [n.name for n in tests] == ['test_shuffled_upload_renders_automatic_order_with_original_source_owned_carriers']
receipt = {
    'schema': 'natural-order-connected-control-independent-source-review-v1', 'reviewer': 'decoder_review',
    'status': 'CLEAR_SOURCE_ONLY', 'actual_target_execution': False, 'references': rows,
    'checks': {'all_five_owned_rows_exact': True, 'two_helper_bodies_exact_to_held_first_source': True,
        'zip_exact_member_order_body_and_CRC': 'PASS', 'archive_members': count,
        'four_Python_sources_AST_and_in_memory_compile': 'PASS', 'prospective_cases': 1,
        'genuine_baseline_analyses': 3, 'maximum_final_renders': 1, 'optional_model_calls': 0},
    'source_assessment': [
        'Reuses held connected fixture without changing producer/analysis callbacks; explicit source fixture permutes original rows94/90/92, and selected new test alone calls execute5 once.',
        'Checks request/report/automatic closure/planning-entry source hashes remain upload order, chronological originals and copied intros90/92/94, source-owned rendered event references and all six-channel prepared assets.',
        'Exact75-second stereo PCM checks tagged instrumental carriers, outgoing voice and absent incoming original voice during overlap; original support boundary intervals retain one voice owner.',
        'Bass handoff ratio uses rendered prepared component as denominator at four fixed quarter-second windows, inherited smoothstep tolerance0.015, with disjoint linear counterfactual bands; thresholds are not fitted to runtime outcomes.'
    ],
    'unverified': ['One rendered test has not executed; depends on repaired common original dependency verification and explicit source union.',
        'Fixtures replace catalogue and producer with controlled software observations; no natural calibration or customer music quality is demonstrated.',
        'No learned-selector/decoder integration, whole-suite result, CI or merge clearance.']
}
out = H / 'ORDER-CONNECTED-SOURCE-REVIEW.json'
for row in rows: check(row)
with out.open('xb') as f: f.write((json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps(ref(out), sort_keys=True))
