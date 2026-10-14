"""Retain a complete read-only probe stream, including observed failures."""
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

folder = Path(r'C:\Users\Opera\Projects\DJAI\.runtime\natural-branch-inputs-probe-actual-282922150556441899ae2d1d7733d272')
raw = (folder / 'SSH.stdout.txt').read_bytes()
assert not (folder / 'SSH.stderr.txt').read_bytes()
returncode = int((folder / 'SSH.EXIT.txt').read_text().strip())
assert returncode in (0, 2)
lines = raw.decode('utf-8-sig', errors='strict').splitlines()
begins = [(i, line.split()) for i, line in enumerate(lines) if line.startswith('NATURAL_INPUT_METADATA_BEGIN ')]
ends = [(i, line.split()) for i, line in enumerate(lines) if line.startswith('NATURAL_INPUT_METADATA_END ')]
assert len(begins) == len(ends) == 1
(first, begin), (last, end) = begins[0], ends[0]
assert first == 0 and first < last == len(lines)-1
assert len(begin) == len(end) == 3 and begin[1:] == end[1:]
packed = base64.b64decode(''.join(lines[first+1:last]), validate=True)
assert len(packed) == int(begin[1]) <= 32 * 1024**2
assert hashlib.sha256(packed).hexdigest() == begin[2]
with zipfile.ZipFile(io.BytesIO(packed)) as archive:
    names = archive.namelist()
    assert len(set(names)) == len(names) <= 17 and archive.testzip() is None
    assert all(name == 'PROBE.json' or (name.startswith('metadata/') and name.endswith('.json') and name[9:-5].isdigit()) for name in names)
    bodies = {name: archive.read(name) for name in names}
    assert sum(map(len, bodies.values())) <= 32 * 1024**2
probe = json.loads(bodies['PROBE.json'])
assert probe['total'] == len(probe['references']) <= 180
assert probe['exact'] + probe['missing'] + probe['mismatches'] == probe['total']
assert (returncode == 0) == (probe['exact'] == probe['total'])
for row in probe['references']:
    if 'archive_member' in row:
        body = bodies[row['archive_member']]
        assert len(body) == row['bytes'] and hashlib.sha256(body).hexdigest() == row['sha256']
with (folder / 'ORIGINAL-METADATA.zip').open('xb') as output:
    output.write(packed)
for name, body in bodies.items():
    destination = folder / 'metadata' / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('xb') as output:
        output.write(body)
receipt = {'schema': 'natural-input-probe-root-retention-v1', 'ssh_returncode': returncode,
           'original_zip_bytes': len(packed), 'original_zip_sha256': begin[2],
           'raw_stream_bytes': len(raw), 'raw_stream_sha256': hashlib.sha256(raw).hexdigest(),
           'total': probe['total'], 'exact': probe['exact'], 'missing': probe['missing'],
           'mismatches': probe['mismatches'], 'elapsed_seconds': probe['elapsed_seconds'],
           'errors': [row for row in probe['references'] if row['status'] != 'exact'],
           'numerical_execution': False, 'collective_dispatch_admission_claimed': False}
with (folder / 'ROOT-RETENTION.json').open('x', encoding='utf-8') as output:
    json.dump(receipt, output, indent=2, sort_keys=True)
    output.write('\n')
print(json.dumps(receipt, sort_keys=True))
