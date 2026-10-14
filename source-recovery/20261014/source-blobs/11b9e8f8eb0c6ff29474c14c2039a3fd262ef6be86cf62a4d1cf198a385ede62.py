import ast
import hashlib
import json
from pathlib import Path

folder = Path('development/ci-current-selector-integration-preparation')
initial = folder / 'initial-inactive-integrate_once.py.txt'
raw = (folder / 'integrate_once.py').read_bytes()
with initial.open('xb') as stream:
    stream.write(raw)
assert initial.read_bytes() == raw


def pin(path):
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


for path in folder.glob('*.py'):
    ast.parse(path.read_bytes())
    compile(path.read_bytes(), str(path), 'exec')
owned = {path.relative_to(folder).as_posix(): pin(path) for path in sorted(folder.iterdir()) if path.is_file()}
external_paths = [
    'development/ci-repair-current-fixtures-candidate/SOURCE-FREEZE.json',
    'development/ci-current-selector-contract-successor/SOURCE-FREEZE.json',
    'development/ci-repair-current-fixtures-candidate/mix_job.py',
    'development/ci-repair-current-fixtures-candidate/test_selector_authority.py',
    '.runtime/cloud-reports/hdemucs-admission-integrated-cloud-pins.json']
data = {'schema': 'inactive-exact-selector-integration-preparation-v1',
        'status': 'actual63_and_root_activation_pending', 'files': owned,
        'external_files': {name: pin(Path(name)) for name in external_paths},
        'permanent_test_target': 'tests/test_selector_word_authority.py',
        'source_only_ast_checked': True, 'helpers_executed': False,
        'production_mutated': False, 'scope': 'Metadata builder and one-use two-file root integration; no current GREEN claim.'}
out = folder / 'PREPARATION-FREEZE.json'
with out.open('xb') as stream:
    stream.write((json.dumps(data, indent=2, allow_nan=False) + '\n').encode())
print(json.dumps({'freeze': pin(out), 'rows': len(owned) + len(external_paths),
                  'builder': pin(folder / 'build_admission.py'),
                  'inactive_helper': pin(folder / 'integrate_once.py'),
                  'permanent_test': pin(folder / 'test_selector_word_authority.py')}))
