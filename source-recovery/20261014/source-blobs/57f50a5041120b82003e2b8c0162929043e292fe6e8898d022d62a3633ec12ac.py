"""Retain the original five-case records; preserve the failed original collector."""
from pathlib import Path
import base64
import hashlib
import io
import json
import stat
import zipfile

folder = Path('C:/Users/Opera/Projects/DJAI/.runtime/natural-five-continuation-cwd-stream-actual-498721749b5847358158255d8bfe3993')
raw = (folder/'SSH.stdout.txt').read_bytes()
rc = int((folder/'SSH.EXIT.txt').read_text().strip())
lines = raw.decode('utf-8-sig', errors='strict').splitlines()
begins = [(i, v.split()) for i,v in enumerate(lines) if v.startswith('NATURAL_CONTRACT_FIVE_METADATA_BEGIN ')]
ends = [(i, v.split()) for i,v in enumerate(lines) if v.startswith('NATURAL_CONTRACT_FIVE_METADATA_END ')]
assert len(begins) == len(ends) == 1
(first,begin),(last,end) = begins[0],ends[0]
assert first < last == len(lines)-1 and len(begin) == len(end) == 3 and begin[1:] == end[1:]
packed = base64.b64decode(''.join(lines[first+1:last]), validate=True)
assert len(packed) == int(begin[1]) <= 16*1024**2
assert hashlib.sha256(packed).hexdigest() == begin[2]
with zipfile.ZipFile(io.BytesIO(packed)) as archive:
    infos = archive.infolist(); names = [v.filename for v in infos]
    assert len(set(names)) == len(names) <= 32
    assert all(n and not n.startswith('/') and ':' not in n and '\\' not in n
               and all(p not in ('','.', '..') for p in n.split('/')) for n in names)
    assert all(not v.is_dir() and not v.flag_bits & 1 and v.file_size <= 4*1024**2
               and not stat.S_ISLNK(v.external_attr >> 16) for v in infos)
    assert sum(v.file_size for v in infos) <= 16*1024**2 and archive.testzip() is None
    bodies = {n:archive.read(n) for n in names}
    assert all(len(b) <= 4*1024**2 for b in bodies.values()) and sum(map(len,bodies.values())) <= 16*1024**2
collection = json.loads(bodies['COLLECTION.json'])
assert collection['schema'] == 'natural-contract-five-original-metadata-continuation-stream-v1'
assert len(collection['original_records']) == len(names)-1
assert {r['archive_member'] for r in collection['original_records']} == set(names)-{'COLLECTION.json'}
for item in collection['original_records']:
    body = bodies[item['archive_member']]; ref = item['original_reference']
    assert len(body) == ref['bytes'] and hashlib.sha256(body).hexdigest() == ref['sha256']
guard = json.loads(bodies['guard/result.json'])
continuation = json.loads(bodies['operator/CONTINUATION.json'])
assert rc == collection['continuation_returncode'] == 0
assert guard['returncode'] == collection['guard_returncode_as_recorded'] == continuation['original_guard_returncode'] == 0
assert collection['operator_returncode'] == continuation['original_dispatcher_returncode'] == 1
assert guard['status'] == 'complete' and guard['source_inventory_unchanged'] is True
assert continuation['no_test_or_model_replay'] is True and continuation['original_terminal_recreated'] is False
assert 'operator/TERMINAL.json' not in names
assert collection['source_postflight'] == continuation['source_postflight']
assert not collection['source_postflight']['errors']
assert collection['natural_acceptance'] is False and collection['canonical_activation'] is False
metadata = folder/'metadata'; metadata.mkdir(exist_ok=False)
assert not metadata.is_symlink() and not metadata.lstat().st_file_attributes & 1024
with (folder/'ORIGINAL-METADATA.zip').open('xb') as stream: stream.write(packed)
assert (folder/'ORIGINAL-METADATA.zip').read_bytes() == packed
for name,body in bodies.items():
    target = folder/'metadata'/name
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as stream: stream.write(body)
    assert target.read_bytes() == body
receipt = {'schema':'root-natural-five-continuation-retention-v1','ssh_returncode':rc,
    'raw_stream_bytes':len(raw),'raw_stream_sha256':hashlib.sha256(raw).hexdigest(),
    'original_zip_bytes':len(packed),'original_zip_sha256':begin[2],'members':names,
    'original_guard_returncode':0,'original_collector_returncode':1,'continuation_returncode':0,
    'independent_qualification_pending':True,'natural_acceptance_claimed':False}
with (folder/'ROOT-RETENTION.json').open('x',encoding='utf-8') as stream:
    json.dump(receipt,stream,sort_keys=True,indent=2); stream.write('\n')
print(json.dumps(receipt,sort_keys=True))
