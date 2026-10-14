"""Freeze the separate three-case connected control regression, without edits."""
import hashlib
import json
from pathlib import Path

root = Path.cwd()
family = root / 'development/second-chorus-control-candidate'
target = family / 'CORE-THREE-FREEZE.json'
assert not target.exists()
def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
parent = family / 'SOURCE-GREEN-FREEZE.json'
assert pin(parent) == {'bytes': 26478, 'sha256': 'e7b2e1a55445872a85c3f5b4f291ed28f7884f23be2b95c297c1102947b9c0d7'}
old = json.loads(parent.read_bytes())
assert len(old['files']) == 36 and len(old['external_files']) == 134
external = dict(old['external_files'])
for name, row in old['files'].items():
    assert pin(family / name) == row
    external[(family / name).relative_to(root).as_posix()] = row
external[parent.relative_to(root).as_posix()] = pin(parent)
for suffix in ('result.json', 'stdout.txt', 'stderr.txt', 'tests.xml'):
    path = root / ('.runtime/cloud-reports/second-chorus-fixed-green-' + suffix)
    external[path.relative_to(root).as_posix()] = pin(path)
for name, row in external.items():
    assert pin(root / name) == row
test = family / 'test_core_selector_intrusion.py'
assert pin(test) == {'bytes': 10426, 'sha256': 'b476ab8993f75c427c7f23e5336d5544ff73b2b660df077dc647e5a951b2368c'}
value = {'kind': 'separate_three_case_connected_selector_control_gate',
    'files': {test.name: pin(test)}, 'external_files': external,
    'owned_content_count': 1, 'external_content_count': 175, 'expected_case_count': 3,
    'scope': 'Actual selector then explicit owned-test perturbation; actual create_mix analysis/render/publication/audit/cleanup. Unsafe return also moves overlap, not isolated return-only audit. No learned chorus, public CLI or musical-accuracy qualification.',
    'cloud_command': ['.venv/bin/python', 'scripts/run_guarded_check.py', '--', '.venv/bin/python', '-m', 'pytest', '-q',
        'development/second-chorus-control-candidate/test_core_selector_intrusion.py', '--junitxml=.runtime/cloud-reports/second-chorus-core-three-tests.xml']}
assert len(external) == 175
target.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
print(json.dumps({'path': target.relative_to(root).as_posix(), **pin(target), 'identities': 176}))
