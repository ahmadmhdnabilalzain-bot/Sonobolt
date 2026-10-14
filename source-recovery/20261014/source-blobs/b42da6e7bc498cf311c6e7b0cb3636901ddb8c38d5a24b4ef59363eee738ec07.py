"""Copy literal admitted metadata, not local integrated production, to cloud."""
from pathlib import Path
import hashlib
import json
import zipfile

root = Path.cwd()
here = root / 'development/ci-current-selector-integration-preparation'
prep = (here / 'PREPARATION-FREEZE.json').read_bytes()
assert (len(prep), hashlib.sha256(prep).hexdigest()) == (2387, '45db4deb0d216c97a753932046b20cba1ec39b46b591060c7631d893bd540412')
selected = {}
for name, row in json.loads(prep)['files'].items():
    value = (here / name).read_bytes()
    assert (len(value), hashlib.sha256(value).hexdigest()) == (row['bytes'], row['sha256'])
    selected[(here / name).relative_to(root).as_posix()] = value
selected[(here / 'PREPARATION-FREEZE.json').relative_to(root).as_posix()] = prep
for name, size, digest in [('ADMISSION.json', 83489, 'c24bbb0f65e350868ecabbf9cb6515ce14f7f49594af67dc5bacd05c3194f16f'), ('integrate_admitted_once.py', 9939, '420d9c87eb173c56effecd183ae504283536eb1f12d3ddd0f1684049b2a8d048')]:
    value = (here / name).read_bytes()
    assert (len(value), hashlib.sha256(value).hexdigest()) == (size, digest)
    selected[(here / name).relative_to(root).as_posix()] = value
selected[(here / 'ACTIVATION.json').relative_to(root).as_posix()] = (here / 'ACTIVATION.json').read_bytes()
qualified = json.loads((root / '.runtime/cloud-reports/ci-current-selector-contract-qualified.json').read_bytes())
for name, row in qualified['raw_files'].items():
    value = (root / name).read_bytes()
    assert (len(value), hashlib.sha256(value).hexdigest()) == (row['bytes'], row['sha256'])
    selected[name] = value
assert len(selected) == 15
manifest = {'files': {name: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} for name, value in selected.items()}}
target = root / '.runtime/ci-selector-admitted-integration-transfer.zip'
with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED) as archive:
    archive.writestr('TRANSFER-MANIFEST.json', json.dumps(manifest, sort_keys=True))
    for name, value in selected.items():
        archive.writestr(name, value)
raw = target.read_bytes()
print(json.dumps({'literal_members': len(selected), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}))
