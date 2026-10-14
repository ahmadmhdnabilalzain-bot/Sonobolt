"""Export two explicit closed guards; no project imports or numerical work."""
from pathlib import Path
import hashlib
import json
import zipfile

root = Path('/workspaces/djai-engine')
cases = [
    ('4b4fb1a290ef4c658963fe64fa97aa80', 'merge-qualification-controls-successor', 15),
    ('fcefd503c5ca48bfa92c3ffcf1c5d094', 'connected-pytest-root-controls', 5),
]
selected = {}
for identifier, prefix, count in cases:
    source = root / '.runtime/verification' / ('guarded-' + identifier)
    guard = json.loads((source / 'result.json').read_bytes())
    assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
    assert guard['output_directory'] == str(source)
    for role in ['result.json', 'stdout.txt', 'stderr.txt']:
        raw = (source / role).read_bytes()
        if role != 'result.json':
            assert hashlib.sha256(raw).hexdigest() == guard[role.split('.')[0] + '_sha256']
        selected['.runtime/cloud-reports/' + prefix + '-' + role] = raw
    raw = (root / '.runtime/cloud-reports' / (prefix + '-tests.xml')).read_bytes()
    import xml.etree.ElementTree as ET
    suites = list(ET.fromstring(raw).iter('testsuite'))
    assert sum(int(s.attrib['tests']) for s in suites) == count
    assert all(int(s.attrib[key]) == 0 for s in suites for key in ['failures', 'errors', 'skipped'])
    selected['.runtime/cloud-reports/' + prefix + '-tests.xml'] = raw
manifest = {'files': {name: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} for name, raw in selected.items()}}
target = root / '.runtime/ci-closed-controls-results-transfer.zip'
with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED) as bundle:
    bundle.writestr('TRANSFER-MANIFEST.json', json.dumps(manifest, sort_keys=True))
    for name, raw in selected.items():
        bundle.writestr(name, raw)
value = target.read_bytes()
print(json.dumps({'members': len(selected), 'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()}))
