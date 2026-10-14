from pathlib import Path
import hashlib
import json
import shutil

root = Path(__file__).resolve().parents[1]
manifest_path = root / 'evidence/TRANSFER-MANIFEST.json'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
reports = '''accompanied-vocal-gates/RESULTS.md
lyrics-policy-diagnostic/RESULTS.md
openmic-calibration/RESULTS.md
openmic-pilot/RESULTS.md
pjs-turbo-comparison/RESULTS.md
sound-model-development/RESULTS.md
stem-vocal-development/RESULTS.md
turbo-production-gates/RESULTS.md
veracity-resource-probe/RESULTS.md
jam-alt-pilot/ATTRIBUTION.md
world-instrument-pilot/ATTRIBUTION.md
jam-alt-pilot/prepare_excerpts.py
veracity-vocals/preparation_checks.py
deck-eof-ab/protocol.json
deck-failure-diagnostic/result.json
guitarset-pilot/basic-pitch-first-development.json
guitarset-pilot/initial-audio-attempt.json
guitarset-pilot/selection.json
jam-alt-pilot/container-tag-observations.json
jam-alt-pilot/replacement-container-tag-observations.json
librosa-examples/explicit-set-plan.json
librosa-examples/inventory.json
openmic-calibration/protocol.json
openmic-calibration/acquisition-summary.json
openmic-pilot/acquisition-plan.json
openmic-pilot/archive-acquisition.json
openmic-pilot/metadata-inventory.json
pitch-modulation-fixture-c5edecf307594479aad331d0f4696346/manifest.json
pjs-pilot/selection-frozen.json
rendered-pulse-pilot/selection.json
sound-context-development/selection.json
sound-model-development/selection.json
stem-vocal-development/selection.json
synthetic-v1/manifest.json
synthetic-v1/baseline-result.json
synthetic-v1/beat-this-result.json
turbo-int8-resource-probe/protocol.json
turbo-resource-probe/protocol.json
veracity-resource-probe/protocol.json
veracity-streaming-probe/protocol.json
veracity-vocals/preparation-verification.json
vocalset-pilot/acquisition-decision.json
vocalset-pilot/selection.json
word-overlap/saved-speech-replay.json'''.splitlines()
directories = '''accompanied-vocal-gates/frozen-code
autonomous-mix/evaluation-ad640869fcfe47578394b3c639a6881d/frozen-code
autonomous-mix/evaluation-c62b3a95d2f44d2c9c18c4bcd0bdaac4/frozen-code
jam-alt-pilot/frozen-code
jam-alt-production/frozen-code
pjs-turbo-comparison/evaluation-02ea357885d94513b86946a595fc0dc3/frozen-code
turbo-int8-resource-probe/evaluation-ff712ff3a3624a2592060d4a022c8ba0/frozen-code
turbo-production-gates/evaluation-51a631144bbe4e0e8b89eb66616d808a/frozen-code
turbo-resource-probe/evaluation-3a739fe748fd427baad24d4596a67f08/frozen-code
veracity-resource-probe/frozen-code
veracity-streaming-probe/frozen-code
veracity-vocals/frozen-code'''.splitlines()
paths = [root / 'benchmarks' / name for name in reports]
for name in directories:
    paths.extend(sorted((root / 'benchmarks' / name).rglob('*.py')))
existing = {record['tracked'] for record in manifest['records']}
count = 0
for source in paths:
    if '__pycache__' in source.parts:
        continue
    destination = root / 'evidence/benchmark-history' / source.relative_to(root / 'benchmarks')
    data = source.read_bytes()
    if destination.exists() and destination.read_bytes() != data:
        raise RuntimeError('Differing preserved destination: ' + str(destination))
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        shutil.copyfile(source, destination)
    tracked = destination.relative_to(root).as_posix()
    if tracked not in existing:
        manifest['records'].append({'original': source.relative_to(root).as_posix(),
                                   'tracked': tracked, 'bytes': len(data),
                                   'sha256': hashlib.sha256(data).hexdigest()})
        count += 1
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'added_benchmark_history_files': count, 'total_preserved': len(manifest['records'])}))
