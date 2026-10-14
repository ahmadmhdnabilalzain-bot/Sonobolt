"""Stage only the exact explicit metadata allowlist after fresh preservation checks."""
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
paths = json.loads((root/'.runtime/post95ff-evidence-forceadd-paths.json').read_bytes())['paths']
rows = {row['tracked_path']: row for row in json.loads((root/'evidence/cloud/2026-10-07/RECEIPTS.json').read_bytes())['files']}
assert len(paths) == len(set(paths)) == 18
for name in paths:
    path = root/name
    assert name.startswith('evidence/cloud/2026-10-07/post95ff/ci/')
    assert '..' not in Path(name).parts and path.resolve().is_relative_to(root)
    assert path.suffix in {'.json', '.xml', '.txt'} and not path.is_symlink()
    raw = path.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (rows[name]['bytes'], rows[name]['sha256'])
subprocess.run(['git', 'add', '-f', '--', *paths], cwd=root, check=True)
print(json.dumps({'explicit_metadata_paths_staged': len(paths), 'byte_checks_passed': True}))
