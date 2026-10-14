"""Build only staged fixture/test copies; never edit the active checkout."""
import ast
import copy
import difflib
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BASE = '0153f549fd9794feb34e17ad878e98252a030c6b'
CANDIDATE = '3843405d16badf710e067d742fc45bab6fa0cbf0'
OLD = 'tests/fixtures/queue-source-population.json'
NEW = 'tests/fixtures/queue-source-population-v3.json'
TEST = 'tests/test_analysis_obligation_queue.py'
OLD_SHA = '3f833146e3a198b151198c74571a176292e9c86bf290f74c03b36ed480765dd3'
ADDITIONS = [
    'tests/test_independent_uniform_gain_audit.py',
    'tests/test_uniform_output_headroom.py',
    'tests/test_uniform_output_public_worker.py',
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(folder, name, raw):
    path = HERE / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


old_raw = subprocess.check_output(['git', 'show', f'{BASE}:{OLD}'], cwd=ROOT)
test_raw = subprocess.check_output(['git', 'show', f'{BASE}:{TEST}'], cwd=ROOT)
assert sha(old_raw) == OLD_SHA
assert (ROOT / OLD).read_bytes() == old_raw
assert (ROOT / TEST).read_bytes() == test_raw
freeze_path = ROOT / '.runtime/intro-corpus-20261014/combined-candidate-v3/SOURCE-FREEZE.json'
freeze = json.loads(freeze_path.read_bytes())
assert freeze['candidate_commit'] == CANDIDATE
assert freeze['base_commit'] == BASE and freeze['published'] is False
previous = json.loads(old_raw)
assert previous['schema'] == 'djai.queue-source-population.v2'
assert len(previous['baseline_source_members']) == 116
assert len(previous['baseline_test_members']) == 126
assert len(previous['added_source_members']) == 5
assert len(previous['added_test_members']) == 5
source_members = sorted(row['path'] for row in previous['baseline_source_members'])
source_members = sorted(source_members + previous['added_source_members'])
assert source_members == sorted(freeze['source_files_sha256'])
base_tests = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', BASE, 'tests'], cwd=ROOT).decode().splitlines()
base_tests = sorted(name for name in base_tests if name.endswith('.py'))
assert len(base_tests) == 131
assert base_tests == sorted([row['path'] for row in previous['baseline_test_members']] + previous['added_test_members'])
assert not set(ADDITIONS).intersection(base_tests)
added_hashes = {}
for name in ADDITIONS:
    raw = (ROOT / '.runtime/intro-corpus-20261014/combined-candidate-v3' / name).read_bytes()
    ast.parse(raw, filename=name)
    added_hashes[name] = sha(raw)

successor = copy.deepcopy(previous)
successor['schema'] = 'djai.queue-source-population.v3'
successor['added_test_members'] = previous['added_test_members'] + ADDITIONS
successor['successor'] = {
    'predecessor_fixture': OLD,
    'predecessor_fixture_sha256': OLD_SHA,
    'predecessor_schema': previous['schema'],
    'candidate_commit': CANDIDATE,
    'added_test_members': ADDITIONS,
    'added_test_members_sha256': added_hashes,
    'source_member_count': 121,
    'test_member_count': 134,
}
successor['scope'] = (
    'Exact named 121-source/134-test membership successor of the retained v2 fixture. '
    'The three added test hashes record the unpublished candidate provenance, not immutable future bytes. '
    'All current source/test bytes and both population fixtures are held and reproved during every queue control. '
    'Historical 116/126 and 121/131 qualification remain unchanged; this fixture does not extend receipts.'
)
new_raw = (json.dumps(successor, indent=2) + '\n').encode()
new_sha = sha(new_raw)
text = test_raw.decode()
old_header = 'membership successor names that baseline and five intro source/test additions\nexplicitly; it does not extend historical receipts. The fixture and every\ncurrent Python source/test file are retained before imports and reproved.'
new_header = 'membership successor retains that baseline and the five intro additions,\nthen explicitly names three independent audit/headroom test additions. Both\npopulation fixtures and every current Python source/test file are retained\nbefore imports and reproved; historical receipts remain unchanged.'
assert text.count(old_header) == 1
text = text.replace(old_header, new_header)
old_block = "    population_hold = _hold(ROOT/'tests/fixtures/queue-source-population.json')\n    assert hashlib.sha256(population_hold[2]).hexdigest() == '" + OLD_SHA + "'\n    population = json.loads(population_hold[2])\n    assert population['schema'] == 'djai.queue-source-population.v2'"
new_block = """    predecessor_hold = _hold(ROOT/'tests/fixtures/queue-source-population.json')
    assert hashlib.sha256(predecessor_hold[2]).hexdigest() == 'OLD_SHA'
    predecessor = json.loads(predecessor_hold[2])
    assert predecessor['schema'] == 'djai.queue-source-population.v2'
    population_hold = _hold(ROOT/'tests/fixtures/queue-source-population-v3.json')
    assert hashlib.sha256(population_hold[2]).hexdigest() == 'NEW_SHA'
    population = json.loads(population_hold[2])
    assert population['schema'] == 'djai.queue-source-population.v3'
    successor = population['successor']
    assert successor['predecessor_fixture'] == 'tests/fixtures/queue-source-population.json'
    assert successor['predecessor_fixture_sha256'] == 'OLD_SHA'
    assert successor['predecessor_schema'] == predecessor['schema']
    assert successor['candidate_commit'] == 'CANDIDATE'
    assert successor['added_test_members'] == [
        'tests/test_independent_uniform_gain_audit.py',
        'tests/test_uniform_output_headroom.py',
        'tests/test_uniform_output_public_worker.py',
    ]
    assert successor['source_member_count'] == 121
    assert successor['test_member_count'] == 134
    for key in ('baseline_commit', 'baseline_source_members', 'baseline_test_members', 'added_source_members'):
        assert population[key] == predecessor[key]
    assert population['added_test_members'] == predecessor['added_test_members'] + successor['added_test_members']""".replace('OLD_SHA', OLD_SHA).replace('NEW_SHA', new_sha).replace('CANDIDATE', CANDIDATE)
assert text.count(old_block) == 1
text = text.replace(old_block, new_block)
assert text.count('len(expected_tests) == len(set(expected_tests)) == 131') == 1
text = text.replace('len(expected_tests) == len(set(expected_tests)) == 131', 'len(expected_tests) == len(set(expected_tests)) == 134')
assert text.count('held = [population_hold] + ') == 1
text = text.replace('held = [population_hold] + ', 'held = [predecessor_hold, population_hold] + ')
candidate_test = text.encode()
ast.parse(candidate_test, filename=TEST)
write('baseline', OLD, old_raw)
write('baseline', TEST, test_raw)
write('candidate', OLD, old_raw)
write('candidate', NEW, new_raw)
write('candidate', TEST, candidate_test)

patch = b''
for name, before, after in [(TEST, test_raw, candidate_test), (NEW, b'', new_raw)]:
    patch += f'diff --git a/{name} b/{name}\n'.encode()
    if not before:
        patch += b'new file mode 100644\n'
    patch += b''.join(difflib.diff_bytes(difflib.unified_diff, before.splitlines(keepends=True), after.splitlines(keepends=True), fromfile=(f'a/{name}' if before else '/dev/null').encode(), tofile=f'b/{name}'.encode(), lineterm=b'\n'))
(HERE / 'successor.patch').write_bytes(patch)
manifest = {
    'status': 'staged_unexecuted_population_successor',
    'target_candidate_commit': CANDIDATE,
    'baseline_copy_git_commit': BASE,
    'candidate_commit_available_locally': False,
    'target_baseline_condition': 'Queue test and v2 fixture unchanged from base0153 in combined384; verify exact baseline hashes before applying.',
    'source_files_unchanged': True,
    'old_fixture_retained_sha256': OLD_SHA,
    'successor_fixture_sha256': new_sha,
    'successor_schema': successor['schema'],
    'source_member_count': 121,
    'test_member_count': 134,
    'added_test_members_sha256': added_hashes,
    'files': [
        {'path': TEST, 'baseline_sha256': sha(test_raw), 'candidate_sha256': sha(candidate_test)},
        {'path': NEW, 'baseline_sha256': None, 'candidate_sha256': new_sha},
    ],
    'patch_sha256': sha(patch),
    'source_freeze_sha256': sha(freeze_path.read_bytes()),
    'tests_executed': False,
    'ci_qualified': False,
    'musical_qualified': False,
}
(HERE / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
print(json.dumps({'fixture_sha256': new_sha, 'patch_sha256': sha(patch), 'test_sha256': sha(candidate_test), 'source_count': len(source_members), 'test_count': len(base_tests) + len(ADDITIONS), 'ast_passed': True}))
