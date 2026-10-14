"""Apply only the held proof repair to the held ordering compiler; stdlib only."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
REPAIR = ROOT / '.runtime/customer-readiness-next-step/natural-original-proof-roundtrip-successor'
ORDERING = ROOT / '.runtime/customer-readiness-next-step/natural-automatic-order-preparation'
HERE = REPAIR / 'ordering-composition'
TARGET = 'src/djai/prepared_set/natural_render_contract.py'


def record(path):
    body = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
            'sha256': hashlib.sha256(body).hexdigest()}


before = (ORDERING / 'proposed' / TARGET).read_bytes()
assert len(before) == 17092
assert hashlib.sha256(before).hexdigest() == '7250f1495d1048601b8d96b946950a663f934a7249076eec9899d3d18fb25b30'
text = before.decode('utf-8')
changes = [
    ('from .natural_admission import evaluate_window, load_application_catalogue, decide_role\n',
     'from .natural_admission import evaluate_window, load_application_catalogue, decide_role\nfrom .decision_authority import unique_original_proofs\n'),
    ("        C._verify(manifest['retained_dependencies'])\n        proofs += [mproof]+deepcopy(manifest['retained_dependencies'])\n",
     "        original_dependencies = unique_original_proofs(manifest['retained_dependencies'])\n        C._verify(original_dependencies)\n        proofs += [mproof]+original_dependencies\n"),
    ('\n    C._verify(proofs)\n', '\n    proofs = unique_original_proofs(proofs)\n    C._verify(proofs)\n'),
]
after = text
for old, new in changes:
    assert after.count(old) == 1
    after = after.replace(old, new)
reverted = after
for old, new in reversed(changes):
    assert reverted.count(new) == 1
    reverted = reverted.replace(new, old)
assert reverted.encode('utf-8') == before
base = (REPAIR / 'originals' / TARGET).read_text('utf-8')
base_after = base
for old, new in changes:
    assert base_after.count(old) == 1
    base_after = base_after.replace(old, new)
assert base_after.encode('utf-8') == (REPAIR / 'proposed' / TARGET).read_bytes()
for folder in ('originals', 'proposed', 'diffs'):
    (HERE / folder / Path(TARGET).parent).mkdir(parents=True, exist_ok=True)
(HERE / 'originals' / TARGET).write_bytes(before)
(HERE / 'proposed' / TARGET).write_bytes(after.encode('utf-8'))
(HERE / 'proposed/tests').mkdir(parents=True, exist_ok=True)
test_name = 'tests/test_natural_original_proofs.py'
(HERE / 'proposed' / test_name).write_bytes((REPAIR / 'proposed' / test_name).read_bytes())
for name in (TARGET, test_name):
    ast.parse((HERE / 'proposed' / name).read_bytes(), filename=name)
diff = ''.join(difflib.unified_diff(text.splitlines(True), after.splitlines(True),
                                 fromfile='held-ordering/' + TARGET, tofile='proof-repaired-ordering/' + TARGET))
(HERE / 'diffs' / (TARGET + '.patch')).write_bytes(diff.encode('utf-8'))
archive = HERE / 'SOURCE.zip'
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as handle:
    for name in (TARGET, test_name):
        info = zipfile.ZipInfo(name, (2026, 10, 13, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o600 << 16
        handle.writestr(info, (HERE / 'proposed' / name).read_bytes())
with zipfile.ZipFile(archive) as handle:
    assert handle.testzip() is None
    assert handle.namelist() == [TARGET, test_name]
    for name in handle.namelist():
        assert handle.read(name) == (HERE / 'proposed' / name).read_bytes()
direct = json.loads((REPAIR / 'SOURCE-PROPOSAL.json').read_bytes())
proposal = {
    'schema': 'natural-original-proof-roundtrip-ordering-composition-v1',
    'canonical_mutations': False, 'target_imports_or_numerical_execution': False,
    'direct_repair_proposal': record(REPAIR / 'SOURCE-PROPOSAL.json'),
    'held_ordering_proposal': record(ORDERING / 'SOURCE-PROPOSAL.json'),
    'change': 'Exactly the direct proof repair composed onto the held ordering compiler. Reversing only its three replacements reproduces the held ordering compiler byte-for-byte.',
    'targets': [
        {'target': TARGET, 'before': record(ORDERING / 'proposed' / TARGET),
         'retained_original': record(HERE / 'originals' / TARGET), 'after': record(HERE / 'proposed' / TARGET)},
        {'target': test_name, 'before': None, 'after': record(HERE / 'proposed' / test_name)},
    ],
    'unchanged_reuse_and_existing_controls': direct['unchanged_reuse_and_existing_controls'],
    'prospective_control_ids': direct['prospective_control_ids'], 'prospective_cases': direct['prospective_cases'],
    'maximum_final_renders': 0, 'optional_model_calls': 0,
    'source_archive': record(archive),
    'checks': ['Both Python bodies AST parsed without imports.', 'ZIP members, CRC, and source bodies exact.',
               'Direct repair replacement and ordering composition reversal are byte-identical to their respective held inputs.'],
    'unverified': ['Source-only proposal; no tests, cloud dispatch, activation, CI, customer acceptance, readiness, or merge clearance.'],
}
(HERE / 'SOURCE-PROPOSAL.json').write_bytes(json.dumps(proposal, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
print(json.dumps({'proposal': record(HERE / 'SOURCE-PROPOSAL.json'), 'archive': record(archive),
                  'targets': proposal['targets']}, sort_keys=True))
