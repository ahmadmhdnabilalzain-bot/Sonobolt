"""Retain original natural diagnostic metadata only; do not infer musical acceptance."""
from pathlib import Path
import base64
import hashlib
import io
import json
import zipfile

root = Path(r'C:\Users\Opera\Projects\DJAI')
folder = root / '.runtime/natural-variable-clock-loader-stream-actual-00b299ba2dd84e6da3fe7d3a0879ea0d-corrected-zip-order'
raw = (folder / 'SSH.stdout.txt').read_bytes()
rc = int((folder / 'SSH.EXIT.txt').read_text().strip())
lines = raw.decode('utf-8-sig', errors='strict').splitlines()
begins = [(i, v.split()) for i, v in enumerate(lines) if v.startswith('NATURAL_VARIABLE_CLOCK_METADATA_BEGIN ')]
ends = [(i, v.split()) for i, v in enumerate(lines) if v.startswith('NATURAL_VARIABLE_CLOCK_METADATA_END ')]
assert len(begins) == len(ends) == 1
(first, begin), (last, end) = begins[0], ends[0]
assert first < last == len(lines)-1 and len(begin) == len(end) == 3 and begin[1:] == end[1:]
packed = base64.b64decode(''.join(lines[first+1:last]), validate=True)
assert len(packed) == int(begin[1]) <= 32 * 1024**2
assert hashlib.sha256(packed).hexdigest() == begin[2]
with zipfile.ZipFile(io.BytesIO(packed)) as archive:
    names = archive.namelist()
    assert len(set(names)) == len(names) <= 512 and archive.testzip() is None
    assert all(not Path(name).is_absolute() and '..' not in Path(name).parts and '\\' not in name for name in names)
    bodies = {name: archive.read(name) for name in names}
    assert all(len(body) <= 16*1024**2 for body in bodies.values())
    assert sum(map(len, bodies.values())) <= 32*1024**2
    collection = json.loads(bodies['COLLECTION.json'])
    assert {r['archive_member'] for r in collection['original_records']} == set(names)-{'COLLECTION.json'}
    for item in collection['original_records']:
        body = bodies[item['archive_member']]
        ref = item['original_reference']
        assert len(body) == ref['bytes'] and hashlib.sha256(body).hexdigest() == ref['sha256']
    guard = json.loads(bodies['guard/result.json'])
    terminal = json.loads(bodies['operator/TERMINAL.json'])
    assert rc == terminal['returncode'] == collection['operator_returncode']
    assert not terminal['source_postflight']['errors']
with (folder/'ORIGINAL-METADATA.zip').open('xb') as stream:
    stream.write(packed)
for name, body in bodies.items():
    target = folder/'metadata'/name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('xb') as stream:
        stream.write(body)
receipt = {'schema':'root-natural-variable-clock-stream-retention-v1', 'ssh_returncode':rc,
    'raw_stream_bytes':len(raw),'raw_stream_sha256':hashlib.sha256(raw).hexdigest(),
    'original_zip_bytes':len(packed),'original_zip_sha256':begin[2],'members':names,
    'guard_status':guard['status'],'guard_returncode':guard.get('returncode'),
    'diagnostic_independent_qualification_pending':True,'natural_acceptance_claimed':False}
with (folder/'ROOT-RETENTION.json').open('x', encoding='utf-8') as stream:
    json.dump(receipt,stream,sort_keys=True,indent=2)
    stream.write('\n')
print(json.dumps(receipt,sort_keys=True))
