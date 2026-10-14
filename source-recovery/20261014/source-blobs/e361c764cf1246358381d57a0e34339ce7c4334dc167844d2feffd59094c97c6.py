from pathlib import Path
import hashlib
import json
import zipfile

root = Path.cwd()
capture = json.loads((root / '.runtime/HDEMUCS-ADMISSION-INTEGRATED-PINS.json').read_bytes())
files = {name: {'bytes': row['bytes'], 'sha256': row['sha256']} for name, row in capture['files'].items()
         if name != 'development/hdemucs-admission-integration-preparation/capture_integrated_admission.py'}
added = ('third_party/veracity-svd/model.py', 'third_party/veracity-svd/SOURCE.json',
         'third_party/veracity-svd/LICENSE', 'scripts/prepare_veracity_test_source.py')
for name in added:
    raw = (root / name).read_bytes()
    files[name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
assert len(files) == 246
for name, row in files.items():
    raw = (root / name).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256']), name
manifest = {'schema': 'ci-veracity-software-source-packet-v1', 'files': files,
            'scope': 'Unchanged CPU software tests with pinned upstream architecture; no model weights or quality claim.'}
raw = (json.dumps(manifest, indent=2) + '\n').encode()
path = root / '.runtime/CI-VERACITY-SOURCE-PINS.json'
with path.open('xb') as stream:
    stream.write(raw)
zip_path = root / '.runtime/ci-veracity-source-packet.zip'
with zipfile.ZipFile(zip_path, 'x', zipfile.ZIP_DEFLATED) as archive:
    for name in (*added, '.runtime/CI-VERACITY-SOURCE-PINS.json'):
        archive.writestr(name, (root / name).read_bytes())
payload = zip_path.read_bytes()
print(json.dumps({'members': len(files), 'manifest_bytes': len(raw), 'manifest_sha256': hashlib.sha256(raw).hexdigest(),
                  'zip_bytes': len(payload), 'zip_sha256': hashlib.sha256(payload).hexdigest()}))
