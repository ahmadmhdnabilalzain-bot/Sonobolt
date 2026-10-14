"""Stage the explicit native-clock publication packet; standard library only."""
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
source = [
    'src/djai/audio.py', 'src/djai/veracity_activity_worker.py',
    'src/djai/lyrics_worker.py', 'src/djai/vocal_worker.py',
    'src/djai/turbo_probe_worker.py', 'src/djai/veracity_probe_worker.py',
    'tests/test_vocal_worker_identity.py', 'tests/test_lyrics_worker_backends.py',
    'tests/test_turbo_probe_worker.py', 'tests/test_native_decoded_timeline.py',
    'tests/test_native_clock_workers.py', 'tests/test_native_clock_endpoints.py',
    'tests/test_lyric_word_boundaries.py', 'docs/ACTIVE-CHECKPOINT.md',
    'docs/PROGRESS.md', 'evidence/cloud/2026-10-07/README.md',
    'evidence/cloud/2026-10-07/RECEIPTS.json',
    'development/jam-alt-lyric-runtime-first-measurement.py',
    'development/NATIVE-CLOCK-PORTABILITY-PINS.json',
]
folders = [
    'development/jam-alt-native-clock-contract-candidate',
    'development/jam-alt-native-clock-workers-candidate',
    'development/jam-alt-native-clock-endpoint-fixture-attempt-candidate',
    'development/jam-alt-native-clock-endpoint-candidate',
    'development/jam-alt-native-clock-word-boundary-candidate',
    'development/jam-alt-native-clock-pilot-candidate',
    'evidence/cleanup/post79a8b83',
]
paths = list(source)
for name in folders:
    folder = root/name
    assert folder.is_dir(), name
    for path in sorted(folder.rglob('*')):
        if path.is_dir():
            continue
        assert path.suffix in {'.py', '.json', '.md', '.txt', '.xml', '.ps1', '.jsonl'}, str(path)
        assert not path.is_symlink(), str(path)
        paths.append(path.relative_to(root).as_posix())
rows = json.loads((root/'evidence/cloud/2026-10-07/RECEIPTS.json').read_bytes())['files']
for row in rows:
    name = row['tracked_path']
    path = root/name
    assert path.resolve().is_relative_to(root) and not path.is_symlink(), name
    raw = path.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256']), name
    if name.startswith(('evidence/cloud/2026-10-08/post5e38d/',
                        'evidence/cloud/2026-10-08/post79a8b83/')):
        assert path.suffix in {'.json', '.txt', '.xml', '.log'}, name
        paths.append(name)
assert len(paths) == len(set(paths))
for path in paths:
    assert (root/path).is_file(), path
force = [name for name in paths
         if name.startswith('evidence/cloud/2026-10-08/post79a8b83/ci/')
         and '/verification/' in name]
assert len(force) in {0, 5}, force
ordinary = [name for name in paths if name not in force]
for offset in range(0, len(ordinary), 40):
    subprocess.run(['git', 'add', '--', *ordinary[offset:offset+40]], cwd=root, check=True)
if force:
    subprocess.run(['git', 'add', '-f', '--', *force], cwd=root, check=True)
print(json.dumps({'explicit_files_staged': len(paths), 'cloud_receipts_checked': len(rows),
                  'paths': paths}, indent=2))
