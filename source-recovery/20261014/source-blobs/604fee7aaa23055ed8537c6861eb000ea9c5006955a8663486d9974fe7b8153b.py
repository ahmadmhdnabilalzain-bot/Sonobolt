import ast
import hashlib
import json
from pathlib import Path

folder = Path('development/ci-selector-final-current-contract-candidate')
prior = Path('development/ci-current-selector-contract-successor')
readme = '''# Inactive final current contract preparation

The reviewed287 predecessor remains immutable. The test payload is byte-exact.
The new conftest reads only a separately generated SOURCE-ORIGIN.json: current114
production, all125 permanent tests and four explicit tracked fixture/test/helper
leaves. Original origin bytes, exact memberships and full byte identities are
checked at collection and finish. Ignored gate receipts, old core, staged plugin
and old preparation files are not runtime dependencies.

Root finalization must follow literal complete63 and exact ccb7 + permanent4
integration. The metadata-only finalizer permits only that production delta and
new test; other113 and124 original tests remain exact. It imports no project code,
executes no tests, and writes only exclusive new metadata. No SOURCE-ORIGIN or
current SOURCE-FREEZE is produced yet. Fresh exact-commit CI remains required.

The five prior unexecuted preparation files are preserved literally. This loader
delta is intentional; it is not a claim that the new conftest is byte-identical
to old287 or that any new gate has executed. Use this final file in Ordinary
Repair after finalization, retaining both original other technique files.
'''
(folder / 'README.md').write_bytes(readme.encode())


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


for path in folder.glob('*.py'):
    ast.parse(path.read_bytes())
    compile(path.read_bytes(), str(path), 'exec')
assert (folder / 'test_public_selection.py').read_bytes() == (prior / 'test_public_selection.py').read_bytes()
owned = {p.relative_to(folder).as_posix(): pin(p) for p in sorted(folder.rglob('*'))
         if p.is_file() and p.name != 'PREPARATION-FREEZE.json'}
external = {(prior / name).as_posix(): pin(prior / name)
            for name in ('test_public_selection.py', 'conftest.py', 'SOURCE-FREEZE.json')}
data = {'schema': 'inactive-final-current-contract-preparation-v2',
        'status': 'actual63_and_root_integration_pending', 'files': owned, 'external_files': external,
        'runtime_not_historical_freeze': True, 'test_payload_byte_exact': True,
        'conftest_loader_changed_explicitly': True,
        'scope': 'Metadata-only preparation. No SOURCE-ORIGIN minted, no helpers executed, no production change.'}
path = folder / 'PREPARATION-FREEZE.json'
path.write_bytes((json.dumps(data, indent=2, allow_nan=False) + '\n').encode())
print(json.dumps({'freeze': pin(path), 'rows': len(owned) + len(external),
                  'finalizer': pin(folder / 'finalize_current.py'),
                  'conftest': pin(folder / 'conftest.py')}))
