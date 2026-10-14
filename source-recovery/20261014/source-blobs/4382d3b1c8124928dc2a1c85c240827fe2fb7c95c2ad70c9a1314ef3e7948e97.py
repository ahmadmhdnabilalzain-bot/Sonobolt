"""Preserve original connected110 results, including nonzero return codes."""
from pathlib import Path
import base64
import hashlib
import io
import json
import re
import stat
import zipfile

folder = Path(r'C:\Users\Opera\Projects\DJAI\.runtime\prepared-mix-connected110-stream-actual-9c848a203985436588c8700e8f371ed7')
stream_path = folder / 'SSH.stdout.txt'
assert stream_path.stat().st_size <= 48 * 1024**2
raw = stream_path.read_bytes()
rc = int((folder / 'SSH.EXIT.txt').read_text().strip())
lines = raw.decode('utf-8-sig', errors='strict').splitlines()
begins = [(i, line.split()) for i, line in enumerate(lines) if line.startswith('PREPARED_MIX_CONNECTED_110_METADATA_BEGIN ')]
ends = [(i, line.split()) for i, line in enumerate(lines) if line.startswith('PREPARED_MIX_CONNECTED_110_METADATA_END ')]
assert len(begins) == len(ends) == 1
(first, begin), (last, end) = begins[0], ends[0]
assert first == 0 and first < last == len(lines) - 1
assert len(begin) == len(end) == 3 and begin[1:] == end[1:]
assert re.fullmatch('[0-9a-f]{64}', begin[2])
size = int(begin[1]); assert 0 < size <= 32 * 1024**2
assert all(0 < len(line) <= 65536 for line in lines[first + 1:last])
packed = base64.b64decode(''.join(lines[first + 1:last]), validate=True)
assert len(packed) == size and hashlib.sha256(packed).hexdigest() == begin[2]
fixed = {'COLLECTION.json', 'COMMAND-MANIFEST.json', 'tests.xml',
    'guard/result.json', 'guard/stdout.txt', 'guard/stderr.txt',
    *('operator/' + name for name in ('RESERVATION.json', 'RUNTIME.json', 'DISPATCH.json',
        'TERMINAL.json', 'guard-parent-stdout.txt', 'guard-parent-stderr.txt'))}
job_name = re.compile(r'jobs/[0-4]/(?:result\.json|request\.json|map-[0-2]\.json|planning\.json|ORDER-CONNECTED-(?:RESULT|PCM-OBSERVATION)\.json|prepared/(?:natural-result|unsupported|planning)\.json)')
producer_name = re.compile(r'producer/(?:NOT-A-(?:MODEL|RUNTIME)\.json|learned-[0-1]\.json|producer/native-identity-[0-1]\.json|producer/residual-worker-[0-1]/(?:voice-activity|job-status)\.json)')
decoder_name = re.compile(r'decoder/[0-5]/normalized-pcm\.json')
with zipfile.ZipFile(io.BytesIO(packed)) as archive:
    infos = archive.infolist(); names = [item.filename for item in infos]
    assert len(names) == len(set(names)) <= 96
    assert all(name in fixed or job_name.fullmatch(name) or producer_name.fullmatch(name) or decoder_name.fullmatch(name) for name in names)
    assert all(not item.is_dir() and not item.flag_bits & 1 and item.file_size <= 4 * 1024**2
        and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG) for item in infos)
    assert sum(item.file_size for item in infos) <= 32 * 1024**2
    assert archive.testzip() is None
    bodies = {name: archive.read(name) for name in names}
collection = json.loads(bodies['COLLECTION.json'])
assert collection['schema'] == 'prepared-mix-connected-110-original-metadata-stream-v1'
records = collection['original_records']
assert len(records) == len(names) - 1
assert {item['archive_member'] for item in records} == set(names) - {'COLLECTION.json'}
assert len({item['original_reference']['path'] for item in records}) == len(records)
for item in records:
    body = bodies[item['archive_member']]; reference = item['original_reference']
    assert len(body) == reference['bytes'] and hashlib.sha256(body).hexdigest() == reference['sha256']
guard = json.loads(bodies['guard/result.json'])
terminal = json.loads(bodies['operator/TERMINAL.json'])
assert rc == collection['operator_returncode'] == terminal['returncode']
assert guard['status'] == collection['guard_status_as_recorded']
assert guard.get('returncode') == collection['guard_returncode_as_recorded']
assert collection['source_postflight'] == terminal['source_postflight']
assert collection['source_postflight'] == {'canonical_external_rows': 295, 'candidate_rows': 158,
    'canonical_source_count': 116, 'canonical_test_count': 126, 'canonical_script_count': 53,
    'candidate_source_count': 142, 'errors': []}
assert collection['media_or_model_bodies_collected'] is False
assert collection['qualification_claimed'] is False and collection['counts_not_inferred'] is True
assert stream_path.read_bytes() == raw
metadata = folder / 'metadata'; metadata.mkdir(exist_ok=False)
with (folder / 'ORIGINAL-METADATA.zip').open('xb') as handle:
    handle.write(packed)
assert (folder / 'ORIGINAL-METADATA.zip').read_bytes() == packed
for name, body in bodies.items():
    destination = metadata / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('xb') as handle:
        handle.write(body)
    assert destination.read_bytes() == body
receipt = {'schema': 'root-prepared-mix-connected110-original-retention-v1',
    'ssh_returncode': rc, 'raw_stream_bytes': len(raw), 'raw_stream_sha256': hashlib.sha256(raw).hexdigest(),
    'original_zip_bytes': len(packed), 'original_zip_sha256': begin[2], 'members': names,
    'guard_status_as_recorded': guard['status'], 'guard_returncode_as_recorded': guard.get('returncode'),
    'outcomes_not_reclassified': True, 'independent_qualification_pending': True,
    'natural_acceptance_claimed': False}
with (folder / 'ROOT-RETENTION.json').open('x', encoding='utf-8') as handle:
    json.dump(receipt, handle, sort_keys=True, indent=2); handle.write('\n')
print(json.dumps({key: value for key, value in receipt.items() if key != 'members'}, sort_keys=True))
