"""Exact six-source promotion after earned gates; no target imports or tests."""
import ast
import hashlib
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
pack = root / '.runtime'
sources = [
    ('audio.py', 'staged-native-clock-contract/audio_candidate.py', 'staged-native-clock-contract/frozen-original-audio_candidate.py.txt', '9f7651b6de7cbc90e07a1fa9a8a06d994afd74e512614b6632b6f36345325df3'),
    ('veracity_activity_worker.py', 'staged-native-clock-contract/worker_candidate.py', 'staged-native-clock-contract/frozen-original-worker_candidate.py.txt', 'f268cd186b1113111badb6ca8e3f19812afcaff7f8f26f722d79ec4412a96f5b'),
    ('lyrics_worker.py', 'staged-native-clock-word-boundary/lyrics_worker.py', 'staged-native-clock-workers/frozen-original-lyrics_worker.py.txt', '7907b1b7a1772c72973217aae61081f790dd66241b8dc8364e143bd020566281'),
    ('vocal_worker.py', 'staged-native-clock-workers/vocal_worker.py', 'staged-native-clock-workers/frozen-original-vocal_worker.py.txt', 'e11417f24b2e66a6e8ac713f199b08ee9509444953898d967d53d91588b7ae39'),
    ('turbo_probe_worker.py', 'staged-native-clock-endpoint-corrected/turbo_probe_worker.py', 'staged-native-clock-workers/frozen-original-turbo_probe_worker.py.txt', '68e6971206cfa564bbb55dee8e756148aadd5399b45deb8823e2b38c5a5006c4'),
    ('veracity_probe_worker.py', 'staged-native-clock-workers/veracity_probe_worker.py', 'staged-native-clock-workers/frozen-original-veracity_probe_worker.py.txt', '67efce675e638ac962c067ae0a3378d6d3b135d1d1867906b6b808e0635ac759'),
]
gates = [
    ('native-clock-contract-green', '80a9379bb351472d92cbc02aa83788a4', 17),
    ('native-clock-workers-green', '6e155ae7ddc44e309633599e903f9bb9', 16),
    ('native-clock-endpoint-final-green', '8a5ab9c4ac544c2aaa0a4d42ba1bc39f', 4),
    ('native-clock-word-boundary-green', '09e54ceda5cf4cbc803d4798a54c6d2a', 3),
]
def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

gate_rows = []
for stem, guard_id, count in gates:
    path = pack / ('cloud-reports/' + stem + '-guard.json') if os.name == 'nt' else pack / ('verification/guarded-' + guard_id + '/result.json')
    raw = path.read_bytes(); guard = json.loads(raw)
    assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
    xml = pack / ('cloud-reports/' + stem + '-tests.xml')
    cases = list(ET.parse(xml).getroot().iter('testcase'))
    assert len(cases) == count and all(not any(c.find(tag) is not None for tag in ['failure', 'error', 'skipped']) for c in cases)
    gate_rows.append({'guard_id': guard_id, 'guard': identity(raw), 'junit': identity(xml.read_bytes()), 'passed': count})

prepared = []
for name, candidate, original, expected in sources:
    target = root / 'src/djai' / name
    before = (pack / original).read_bytes(); after = (pack / candidate).read_bytes()
    assert target.read_bytes() == before, 'Active source differs from preserved original: ' + name
    assert hashlib.sha256(after).hexdigest() == expected, candidate
    ast.parse(after, filename=name)
    prepared.append((target, before, after, candidate, original))
result = {'status': 'pending', 'scope': 'exact_six_sources_no_numerical_execution', 'gates': gate_rows, 'files': []}
receipt = pack / 'cloud-reports/native-clock-production-integration.json'
assert not receipt.exists(), 'Do not replay a historical integration.'
try:
    for target, before, after, candidate, original in prepared:
        assert target.read_bytes() == before, 'Source changed before promotion: ' + str(target)
        target.write_bytes(after)
        assert target.read_bytes() == after
        result['files'].append({'target': str(target.relative_to(root)).replace('\\', '/'), 'before': identity(before), 'after': identity(after), 'candidate': candidate, 'preserved_original': original})
    result['status'] = 'complete'
finally:
    receipt.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'status': result['status'], 'files': len(result['files']), 'receipt': str(receipt)}))
