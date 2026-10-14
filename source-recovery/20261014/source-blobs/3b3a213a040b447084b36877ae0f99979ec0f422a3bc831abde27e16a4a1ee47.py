"""Preserve exact evaluated source epochs in Git-eligible development folders."""
import hashlib
import json
from pathlib import Path
import shutil

root = Path(__file__).resolve().parents[1]
rows = [
    ('staged-native-clock-contract', 'jam-alt-native-clock-contract-candidate', 'VERIFIED-RELEASE.json', '331a3f693bcbda711ab347481f05bc6ffdb810880d44e6f146da5411512a784c'),
    ('staged-native-clock-workers', 'jam-alt-native-clock-workers-candidate', 'VERIFIED-RELEASE.json', 'd521aa46d41e66b259011e699efe83e937fa6e74bbd3d04278e6e4b07fd25fe8'),
    ('staged-native-clock-lyric-endpoint', 'jam-alt-native-clock-endpoint-fixture-attempt-candidate', 'GREEN-FREEZE.json', '83f685b9e46a8d42f41af1a0a4249826e9df177f81d88b3924357f8b29b608e3'),
    ('staged-native-clock-endpoint-corrected', 'jam-alt-native-clock-endpoint-candidate', 'VERIFIED-RELEASE.json', '65974b72c054633e15412436b7bffab8b7947acfa2cf062ba6c32920d573a6d9'),
    ('staged-native-clock-word-boundary', 'jam-alt-native-clock-word-boundary-candidate', 'VERIFIED-RELEASE.json', '31fdec1d7d713529bf26fc35a1eb445d84ec7fd992ee1f5ddc707a52d994fdb7'),
]
result = []
for stage, name, manifest_name, expected in rows:
    source = root / '.runtime' / stage
    target = root / 'development' / name
    raw = (source / manifest_name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    manifest = json.loads(raw)
    for path, row in manifest['files'].items():
        data = (source / path).read_bytes()
        assert {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()} == row
    assert not target.exists(), 'Do not overwrite a historical source epoch: ' + name
    shutil.copytree(source, target)
    copied = 0
    for path in source.rglob('*'):
        if path.is_file():
            assert path.read_bytes() == (target / path.relative_to(source)).read_bytes()
            copied += 1
    note = '''# Archived evaluated source epoch

These are literal source, fixture and metadata copies from the named staged
epoch. The frozen manifests and recorded runs retain their original byte
identities. Production source is now integrated separately; historical
SOURCE-PINS and .runtime fixture references are provenance, not a fresh
current-checkout admission or standalone release. The live pilot will use a
separately tested current source family. Original media, models and environments
are excluded. Raw cloud evidence is registered under evidence/cloud/2026-10-07/
RECEIPTS.json, including the new 2026-10-08/post5e38d records.

The endpoint-fixture-attempt archive includes withdrawn causal interpretations.
EVIDENCE-CORRECTION.md supersedes those descriptions: both original runs failed
the geometry assertion, and neither earned an endpoint repair. Corrected
source/frame/model-binding epochs and genuine RED/GREEN appear in the separate
endpoint archive. Synthetic learned-boundary results do not establish music
accuracy, authentic paired success, universal language coverage or expert mixing.
'''
    (target / 'ARCHIVE-NOTE.md').write_text(note, encoding='utf-8', newline='\n')
    result.append({'stage': stage, 'tracked_folder': 'development/' + name, 'exact_copies': copied, 'manifest_sha256': expected})
output = root / '.runtime/cloud-reports/native-clock-source-archives.json'
assert not output.exists()
output.write_text(json.dumps({'status': 'complete', 'folders': result}, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'status': 'complete', 'folders': len(result), 'exact_files': sum(x['exact_copies'] for x in result)}))
