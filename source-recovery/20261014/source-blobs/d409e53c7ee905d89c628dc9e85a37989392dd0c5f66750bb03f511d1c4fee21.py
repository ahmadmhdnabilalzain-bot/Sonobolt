"""Stdlib-only preparation; no target imports, test execution, or cloud work."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
BASE = ROOT / '.runtime/customer-readiness-next-step/natural-production-kernels-first-connected-retained-refusal-successor/packet'
HERE = ROOT / '.runtime/customer-readiness-next-step/natural-original-proof-roundtrip-successor'
TARGET = 'src/djai/prepared_set/natural_render_contract.py'


def record(path):
    body = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
            'sha256': hashlib.sha256(body).hexdigest()}


before = (BASE / TARGET).read_bytes()
text = before.decode('utf-8')
old_import = 'from .natural_admission import evaluate_window, load_application_catalogue, decide_role\n'
old_dependency = "        C._verify(manifest['retained_dependencies'])\n        proofs += [mproof]+deepcopy(manifest['retained_dependencies'])\n"
assert text.count(old_import) == text.count(old_dependency) == 1
assert text.count('\n    C._verify(proofs)\n') == 1
after = text.replace(old_import, old_import + 'from .decision_authority import unique_original_proofs\n')
after = after.replace(old_dependency, "        original_dependencies = unique_original_proofs(manifest['retained_dependencies'])\n        C._verify(original_dependencies)\n        proofs += [mproof]+original_dependencies\n")
after = after.replace('\n    C._verify(proofs)\n', '\n    proofs = unique_original_proofs(proofs)\n    C._verify(proofs)\n')
for folder in ('originals', 'proposed', 'diffs'):
    (HERE / folder / Path(TARGET).parent).mkdir(parents=True, exist_ok=True)
(HERE / 'originals' / TARGET).write_bytes(before)
(HERE / 'proposed' / TARGET).write_bytes(after.encode('utf-8'))
assert (BASE / TARGET).read_bytes() == before
test = HERE / 'proposed/tests/test_natural_original_proofs.py'
for path in (HERE / 'proposed' / TARGET, test):
    ast.parse(path.read_bytes(), filename=str(path))
diff = ''.join(difflib.unified_diff(text.splitlines(True), after.splitlines(True),
                                 fromfile='original/' + TARGET, tofile='proposed/' + TARGET))
(HERE / 'diffs' / (TARGET + '.patch')).write_bytes(diff.encode('utf-8'))
test_ids = [
    'tests/test_natural_original_proofs.py::test_persisted_original_proof_roundtrip_keeps_every_owner_value',
    'tests/test_natural_original_proofs.py::test_normalized_saved_proof_rejects_same_byte_owner_replacement',
    *['tests/test_natural_original_proofs.py::test_wire_normalization_does_not_replace_any_original_owner_field[' + field + ']'
      for field in ('device', 'inode', 'size', 'mtime', 'ctime', 'links', 'ancestor_path', 'ancestor_device', 'ancestor_inode')],
    'tests/test_natural_original_proofs.py::test_mixed_wire_and_tuple_duplicates_keep_original_and_reject_contradiction',
]
unchanged = [record(BASE / path) for path in (
    'src/djai/prepared_set/decision_authority.py', 'src/djai/prepared_set/intro_contract.py',
    'tests/test_natural_execution.py', 'tests/test_natural_default_refusal.py',
    'tests/test_pulse_lattice.py', 'tests/controlled_sources.py')]
archive = HERE / 'SOURCE.zip'
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as handle:
    for path in (HERE / 'proposed' / TARGET, test):
        info = zipfile.ZipInfo(path.relative_to(HERE / 'proposed').as_posix(), (2026, 10, 13, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o600 << 16
        handle.writestr(info, path.read_bytes())
with zipfile.ZipFile(archive) as handle:
    assert handle.testzip() is None
    assert handle.namelist() == [TARGET, 'tests/test_natural_original_proofs.py']
    for name in handle.namelist():
        assert handle.read(name) == (HERE / 'proposed' / name).read_bytes()
proposal = {
    'schema': 'natural-original-proof-roundtrip-source-successor-v1',
    'canonical_mutations': False, 'target_imports_or_numerical_execution': False,
    'source_basis': str(BASE.relative_to(ROOT).as_posix()),
    'observed_failure': 'Three first-connected 5/6/7-bar positives failed Original intro dependency changed after analyses; component-manifest JSON changed tuple representation to lists.',
    'change': 'Reuse existing lossless unique_original_proofs before component dependency verification and final proof union. Retain every original owner field; no current-path proof adoption and no verifier relaxation.',
    'targets': [
        {'target': TARGET, 'before': record(BASE / TARGET), 'retained_original': record(HERE / 'originals' / TARGET), 'after': record(HERE / 'proposed' / TARGET)},
        {'target': 'tests/test_natural_original_proofs.py', 'before': None, 'after': record(test)},
    ],
    'unchanged_reuse_and_existing_controls': unchanged,
    'selected_test_path': 'tests/test_natural_original_proofs.py',
    'prospective_control_ids': test_ids, 'prospective_cases': len(test_ids),
    'maximum_final_renders': 0, 'optional_model_calls': 0,
    'unchanged_original_connected_cases': 'Original three 5/6/7-bar connected controls and their assertions remain byte-identical; corrected-source rerun is still required.',
    'source_archive': record(archive),
    'unverified': ['No tests executed here.', 'No source activation, cloud dispatch, CI, customer calibration, readiness, or merge clearance.'],
}
payload = json.dumps(proposal, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n'
(HERE / 'SOURCE-PROPOSAL.json').write_bytes(payload)
print(json.dumps({'proposal': record(HERE / 'SOURCE-PROPOSAL.json'), 'archive': record(archive),
                  'targets': proposal['targets'], 'cases': len(test_ids)}, sort_keys=True))
