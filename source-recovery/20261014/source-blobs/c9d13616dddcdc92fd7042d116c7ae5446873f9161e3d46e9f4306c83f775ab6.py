"""Read-only admission of retained branch inputs; no project or DSP imports."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import time
import zipfile

started = time.monotonic()
deadline = started + 180
root = Path('/workspaces/djai-engine')
input_path = Path(sys.argv[1])
raw = input_path.read_bytes()
assert len(raw) == 88481 and hashlib.sha256(raw).hexdigest() == '9f448a2ddfa466d8ccf44ca24f6c0b0606440d0d4b0a69764c5abbb8ed4993f0'
value = json.loads(raw)
references = {}
metadata_paths = set()
for group in ('probe_metadata_references', 'probe_audio_references', 'model_asset_references'):
    for ref in value[group]:
        assert set(('path', 'sha256')).issubset(ref)
        previous = references.setdefault(ref['path'], ref)
        assert previous.get('bytes') == ref.get('bytes') and previous['sha256'] == ref['sha256']
        if group == 'probe_metadata_references':
            metadata_paths.add(ref['path'])
for row in value['historical_implementation_references']:
    ref = row['retained_body_reference']
    previous = references.setdefault(ref['path'], ref)
    assert previous.get('bytes') == ref.get('bytes') and previous['sha256'] == ref['sha256']
ref = value['beat_checkpoint_reference']
references[ref['path']] = ref
assert len(references) <= 180 and len(metadata_paths) == 16
rows, bodies, total = [], {}, 0
def physical(stamp):
    return (stamp.st_dev, stamp.st_ino, stamp.st_mode, stamp.st_nlink, stamp.st_size,
            stamp.st_mtime_ns, stamp.st_ctime_ns)

for index, (name, expected) in enumerate(sorted(references.items())):
    assert time.monotonic() < deadline
    path = Path(name)
    assert path.is_absolute() and path.is_relative_to(root)
    if 'bytes' in expected:
        assert type(expected['bytes']) is int and 0 <= expected['bytes'] <= 2 * 1024**3
    assert isinstance(expected['sha256'], str) and len(expected['sha256']) == 64
    record = {'reference': expected, 'status': 'unread'}
    try:
        original = path.lstat()
        assert stat.S_ISREG(original.st_mode) and original.st_nlink == 1 and path.resolve(strict=True) == path
        assert 0 <= original.st_size <= 2 * 1024**3
        parents = []
        for parent in path.parents:
            stamp = parent.lstat()
            assert stat.S_ISDIR(stamp.st_mode) and parent.resolve(strict=True) == parent
            parents.append((str(parent), stamp.st_dev, stamp.st_ino, stamp.st_mode))
        digest, count = hashlib.sha256(), 0
        collected = bytearray() if name in metadata_paths else None
        with path.open('rb') as source:
            assert physical(os.fstat(source.fileno())) == physical(original)
            while block := source.read(1024**2):
                assert time.monotonic() < deadline
                count += len(block)
                total += len(block)
                assert count <= original.st_size and total <= 4 * 1024**3
                digest.update(block)
                if collected is not None:
                    assert count <= 16 * 1024**2
                    collected.extend(block)
            assert physical(os.fstat(source.fileno())) == physical(original)
        assert physical(path.lstat()) == physical(original)
        assert [(str(p), p.lstat().st_dev, p.lstat().st_ino, p.lstat().st_mode) for p in path.parents] == parents
        actual_hash = digest.hexdigest()
        assert count == original.st_size and actual_hash == expected['sha256']
        if 'bytes' in expected:
            assert count == expected['bytes']
        record.update(status='exact', bytes=count, sha256=actual_hash,
                      physical=[original.st_dev, original.st_ino, original.st_mode, original.st_nlink,
                                original.st_size, original.st_mtime_ns, original.st_ctime_ns], parents=parents)
        if collected is not None:
            bodies[f'metadata/{index:03d}.json'] = bytes(collected)
            record['archive_member'] = f'metadata/{index:03d}.json'
    except (OSError, AssertionError) as error:
        record.update(status='missing' if isinstance(error, FileNotFoundError) else 'mismatch', error=repr(error))
    rows.append(record)
result = {'schema': 'natural-branch-input-readonly-probe-v1', 'references': rows,
          'exact': sum(r['status'] == 'exact' for r in rows), 'total': len(rows),
          'missing': sum(r['status'] == 'missing' for r in rows),
          'mismatches': sum(r['status'] == 'mismatch' for r in rows),
          'elapsed_seconds': time.monotonic() - started, 'original_pair_failure_preserved': True,
          'snapshot_scope': 'Each leaf proved before and after its own read; collective dispatch admission is not claimed.',
          'numerical_execution': False, 'canonical_mutations': False}
bodies['PROBE.json'] = json.dumps(result, sort_keys=True, indent=2, allow_nan=False).encode()
assert sum(map(len, bodies.values())) <= 32 * 1024**2
buffer = io.BytesIO()
with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
    for name, body in bodies.items():
        archive.writestr(name, body)
packed = buffer.getvalue()
with zipfile.ZipFile(io.BytesIO(packed)) as archive:
    assert archive.testzip() is None
digest = hashlib.sha256(packed).hexdigest()
print(f'NATURAL_INPUT_METADATA_BEGIN {len(packed)} {digest}', flush=True)
encoded = base64.b64encode(packed).decode('ascii')
for offset in range(0, len(encoded), 65536):
    print(encoded[offset:offset+65536], flush=True)
print(f'NATURAL_INPUT_METADATA_END {len(packed)} {digest}', flush=True)
raise SystemExit(0 if result['exact'] == result['total'] else 2)
