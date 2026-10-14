"""Preserved deadline/fatal successor; stdlib source checks only."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
BASE = ROOT / '.runtime/decoded-source-production-integration-design'
HERE = BASE / 'completion-grant-successor'
TARGET = 'src/djai/prepared_set/decoded_mix_inputs.py'
NEW_TEST = 'tests/test_decoded_bundle_deadline.py'


def record(path):
    body = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
            'sha256': hashlib.sha256(body).hexdigest()}


base_proposal = json.loads((BASE / 'SOURCE-PROPOSAL.json').read_bytes())
for target in base_proposal['targets']:
    before = (ROOT / target['after']['path']).read_bytes()
    assert len(before) == target['after']['bytes'] and hashlib.sha256(before).hexdigest() == target['after']['sha256']
    assert (HERE / 'originals' / target['target']).read_bytes() == before
    if target['target'] != TARGET:
        assert (HERE / 'proposed' / target['target']).read_bytes() == before
old = (HERE / 'originals' / TARGET).read_bytes()
new = (HERE / 'proposed' / TARGET).read_bytes()
old_tree, new_tree = ast.parse(old), ast.parse(new)
def top(tree, name):
    return next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
def nested(function, name):
    return next(node for node in function.body if isinstance(node, ast.FunctionDef) and node.name == name)
assert ast.dump(nested(top(old_tree, 'prepare_decoded_mix_inputs'), 'guard'), include_attributes=False) == \
       ast.dump(nested(top(new_tree, 'prepare_decoded_mix_inputs'), 'guard'), include_attributes=False)
old_class = next(node for node in old_tree.body if isinstance(node, ast.ClassDef))
new_class = next(node for node in new_tree.body if isinstance(node, ast.ClassDef))
old_init = next(node for node in old_class.body if isinstance(node, ast.FunctionDef) and node.name == '__init__')
new_init = next(node for node in new_class.body if isinstance(node, ast.FunctionDef) and node.name == '__init__')
assert ast.dump(old_init, include_attributes=False) == ast.dump(new_init, include_attributes=False)
original_targets = [target['target'] for target in base_proposal['targets']]
names = original_targets + [NEW_TEST]
for name in names:
    body = (HERE / 'proposed' / name).read_bytes()
    ast.parse(body, filename=name)
    assert body.endswith(b'\n')
    assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in body.splitlines(keepends=True))
test_ids = []
test_tree = ast.parse((HERE / 'proposed' / NEW_TEST).read_bytes())
for node in test_tree.body:
    if not isinstance(node, ast.FunctionDef) or not node.name.startswith('test_'):
        continue
    if not node.decorator_list:
        test_ids.append(NEW_TEST + '::' + node.name)
    else:
        assert len(node.decorator_list) == 1
        values = ast.literal_eval(node.decorator_list[0].args[1])
        assert values == ('verify', 'analysis_request', 'snapshot')
        test_ids.extend(NEW_TEST + '::' + node.name + '[' + value + ']' for value in values)
assert len(test_ids) == len(set(test_ids)) == 10
all_ids = base_proposal['prospective_control_ids'] + test_ids
assert len(all_ids) == len(set(all_ids)) == 33
(HERE / 'diffs').mkdir(exist_ok=True)
(HERE / 'diffs/decoded_mix_inputs.py.patch').write_bytes(''.join(difflib.unified_diff(
    old.decode('utf-8').splitlines(True), new.decode('utf-8').splitlines(True),
    fromfile='held23/' + TARGET, tofile='completion-grant-successor/' + TARGET)).encode('utf-8'))
archive = HERE / 'SOURCE.zip'
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as handle:
    for name in names:
        info = zipfile.ZipInfo(name, (2026, 10, 13, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o600 << 16
        handle.writestr(info, (HERE / 'proposed' / name).read_bytes())
with zipfile.ZipFile(archive) as handle:
    assert handle.testzip() is None and handle.namelist() == names
    for name in names:
        assert handle.read(name) == (HERE / 'proposed' / name).read_bytes()
targets = [{'target': name, 'before': record(BASE / 'proposed' / name) if name != NEW_TEST else None,
            'retained_original': record(HERE / 'originals' / name) if name != NEW_TEST else None,
            'after': record(HERE / 'proposed' / name)} for name in names]
proposal = {**base_proposal,
    'schema': 'decoded-source-private-input-binding-completion-grant-successor-v1',
    'base_proposal': record(BASE / 'SOURCE-PROPOSAL.json'),
    'independent_prior_hold': record(ROOT / '.runtime/decoded-input-bundle-independent/SOURCE-REVIEW-HOLD.json'),
    'targets': targets, 'source_archive': record(archive), 'design': record(HERE / 'README.md'),
    'original_design': record(BASE / 'DESIGN.md'), 'prospective_control_ids': all_ids, 'prospective_cases': 33,
    'new_deadline_control_ids': test_ids,
    'controls_scope': 'Original23 controlled bundle/fair-grant cases unchanged plus10 reached expiry/fatal/final-proof-cost controls; no numerical/process/musical acceptance.',
    'reuse_patterns': [record(ROOT / '.runtime/prepared-mix-connected-union-preparation/packet/src/djai/prepared_set/__init__.py'),
                      record(ROOT / '.runtime/prepared-mix-connected-union-preparation/packet/src/djai/prepared_set/natural_execution.py')],
    'checks': ['All4 held23 original bodies retained exactly; fair wrapper and both original tests unchanged.',
               'Original factory guard and class constructor AST unchanged.',
               'Five Python bodies AST parse; ZIP CRC/order/bodies and source whitespace pass.',
               '23 original IDs unchanged plus10 unique literal new IDs=33.'],
    'required_future_checks': ['Independent successor source peer review.', 'All33 controlled cases and the unchanged original decoder/wrapper controls.',
                              'Separate real public-launch binding and consumed frontend clock measurement before any customer integration.'],
    'unverified': ['No target imports, tests, cloud dispatch or source activation.',
                   'Public ExecutionContext launch contains a Path tuple; finite JSON launch serialization remains unsupported and is not bypassed here.',
                   'No frontend phase, inverse mapping, whole20-source performance, customer readiness, CI or merge clearance.']}
path = HERE / 'SOURCE-PROPOSAL.json'
path.write_bytes(json.dumps(proposal, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
print(json.dumps({'proposal': record(path), 'archive': record(archive), 'targets': targets,
                  'cases': len(all_ids), 'design': record(HERE / 'README.md')}, sort_keys=True))
