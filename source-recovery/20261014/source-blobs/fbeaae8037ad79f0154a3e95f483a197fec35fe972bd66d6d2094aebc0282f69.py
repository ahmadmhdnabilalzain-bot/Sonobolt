"""Publish explicit literal metadata copies; never select recordings or models."""
from pathlib import Path
import hashlib
import json

root = Path.cwd().resolve()
target = root / 'evidence/cloud/2026-10-09/earned-admission-integration'
assert not target.exists()
selected = {}
for family in ['full', 'effects', 'focused', 'focused-real', 'arabic', 'connected', 'connected-metadata']:
    for leaf in ['result.json', 'stdout.txt', 'stderr.txt', 'tests.xml']:
        selected['gates/' + family + '-' + leaf] = root / ('.runtime/cloud-reports/earned-integrated-' + family + '-' + leaf)
for leaf in ['result.json', 'stdout.txt', 'stderr.txt']:
    selected['public20/outer-' + leaf] = root / ('.runtime/cloud-reports/earned-public20-' + leaf)
for name, original in {
    'qualifications/full-effects.json': '.runtime/earned-integrated-full-effects-review/QUALIFIED.json',
    'qualifications/focused-arabic.json': '.runtime/earned-integrated-focused-arabic-review/QUALIFIED.json',
    'qualifications/connected-initial.json': '.runtime/earned-integrated-connected-review/QUALIFIED-INITIAL.json',
    'qualifications/connected-composite.json': '.runtime/earned-integrated-connected-review/QUALIFIED-COMPOSITE.json',
    'qualifications/public20-preliminary.json': '.runtime/earned-public20-review/QUALIFIED-PRELIMINARY.json',
    'source-capture.json': '.runtime/EARNED-ADMISSION-INTEGRATED-PINS.json',
    'admission/calibration-qualified.json': 'development/hdemucs-single-source-calibration-candidate/ACTUAL-CALIBRATION.json',
    'admission/predeclared-margin.json': '.runtime/hdemucs-calibration-admission-margin.json',
    'admission/staged-green-qualified.json': 'development/hdemucs-earned-admission-repair-candidate/ACTUAL-GREEN.json',
}.items():
    selected[name] = root / original
public = root / '.runtime/cloud-reports/public20-selector-terminal-e5d8c77e75cf44739b5deeef831ee92f'
manifest = json.loads((public / 'MANIFEST.json').read_bytes())
assert len(manifest['files']) == 37
selected['public20/literal/MANIFEST.json'] = public / 'MANIFEST.json'
for name, row in manifest['files'].items():
    assert '/' not in name and '\\' not in name
    value = (public / name).read_bytes()
    assert (len(value), hashlib.sha256(value).hexdigest()) == (row['bytes'], row['sha256'])
    selected['public20/literal/' + name] = public / name
buffers = {name: path.read_bytes() for name, path in selected.items()}
assert sum(map(len, buffers.values())) < 8 * 1024**2
for name, value in buffers.items():
    destination = target / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('xb') as output:
        output.write(value)
    assert destination.read_bytes() == value and selected[name].read_bytes() == value
receipt = {'schema': 'literal-pre-ci-integration-evidence-v1', 'status': 'cloud_software_and_synthetic_execution_evidence_not_GitHub_CI_or_musical_acceptance', 'files': {name: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(), 'original_local_path': str(selected[name])} for name, value in sorted(buffers.items())}, 'scope': 'Explicit literal records only. Local physical capture observations remain historical metadata. No audio/maps/models/environments selected. Detailed public qualification may follow as a separate record.'}
with (target / 'MANIFEST.json').open('x', encoding='utf-8') as output:
    json.dump(receipt, output, indent=2, sort_keys=True)
    output.write('\n')
print(json.dumps({'literal_files': len(buffers), 'bytes': sum(map(len, buffers.values())), 'target': str(target), 'numerical_execution': False}))
