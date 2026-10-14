"""Retain the original SSH metadata stream using stdlib only."""
from pathlib import Path
import base64
import hashlib
import io
import json
import zipfile

root = Path(r'C:\Users\Opera\Projects\DJAI')
folder = root / '.runtime/prepared-public7-stream-actual-4f264bf91436416c9da4afed088eee0b'
raw = (folder / 'SSH.stdout.txt').read_bytes()
assert (folder / 'SSH.EXIT.txt').read_text().strip() == '0'
assert not (folder / 'SSH.stderr.txt').read_bytes()
lines = raw.decode('utf-8-sig', errors='strict').splitlines()
begins = [(i, line.split()) for i, line in enumerate(lines) if line.startswith('PREPARED_PUBLIC7_METADATA_BEGIN ')]
ends = [(i, line.split()) for i, line in enumerate(lines) if line.startswith('PREPARED_PUBLIC7_METADATA_END ')]
assert len(begins) == len(ends) == 1
(first, begin), (last, end) = begins[0], ends[0]
assert first < last and len(begin) == len(end) == 3 and begin[1:] == end[1:]
assert last == len(lines) - 1
packed = base64.b64decode(''.join(lines[first+1:last]), validate=True)
assert len(packed) == int(begin[1]) <= 16 * 1024**2
assert hashlib.sha256(packed).hexdigest() == begin[2]
with zipfile.ZipFile(io.BytesIO(packed)) as archive:
    names = archive.namelist()
    assert len(set(names)) == len(names) <= 32 and archive.testzip() is None
    assert all(not Path(name).is_absolute() and '..' not in Path(name).parts and '\\' not in name for name in names)
    bodies = {name: archive.read(name) for name in names}
    assert all(len(body) <= 4 * 1024**2 for body in bodies.values())
    assert sum(map(len, bodies.values())) <= 16 * 1024**2
    collection = json.loads(bodies['COLLECTION.json'])
    for item in collection['original_records']:
        body = bodies[item['archive_member']]
        ref = item['original_reference']
        assert len(body) == ref['bytes'] and hashlib.sha256(body).hexdigest() == ref['sha256']
    guard = json.loads(bodies['guard/result.json'])
    assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
    for leaf in ('stdout', 'stderr'):
        assert hashlib.sha256(bodies['guard/' + leaf + '.txt']).hexdigest() == guard[leaf + '_sha256']
    terminal = json.loads(bodies['operator/TERMINAL.json'])
    assert terminal['returncode'] == 0 and not terminal['source_postflight']['errors']
    assert (folder / 'ORIGINAL-METADATA.zip').read_bytes() == packed
    for name, body in bodies.items():
        destination = folder / 'metadata' / name
        assert destination.read_bytes() == body
receipt = {'schema': 'root-public7-stream-retention-v1', 'ssh_returncode': 0,
           'raw_stream_bytes': len(raw), 'raw_stream_sha256': hashlib.sha256(raw).hexdigest(),
           'original_zip_bytes': len(packed), 'original_zip_sha256': begin[2], 'members': names,
           'guard_status': guard['status'], 'guard_returncode': guard['returncode'],
           'guard_elapsed_seconds': guard['elapsed_seconds'], 'guard_peak_mib': guard['peak_process_tree_rss_mib'],
           'independent_qualification_pending': True, 'natural_acceptance_claimed': False}
with (folder / 'ROOT-RETENTION.json').open('x', encoding='utf-8') as output:
    json.dump(receipt, output, indent=2, sort_keys=True)
    output.write('\n')
print(json.dumps(receipt, sort_keys=True))
