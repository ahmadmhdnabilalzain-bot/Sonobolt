"""Apply explicit top-level checkpoint metadata; retain every preceding body."""
from pathlib import Path
import hashlib
import json
import sys
from datetime import datetime, timezone

root = Path(r'C:\Users\Opera\Projects\DJAI')
patch_path = Path(sys.argv[1]).resolve(strict=True)
patch_path.relative_to(root / '.runtime')
assert patch_path.suffix == '.json' and patch_path.stat().st_size < 1024 * 1024
updates = json.loads(patch_path.read_bytes())
assert isinstance(updates, dict)
path = root / '.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
old = path.read_bytes()
backup = root / '.runtime/recovery-snapshots' / ('checkpoint-' + hashlib.sha256(old).hexdigest() + '.json')
if backup.exists():
    assert backup.read_bytes() == old
else:
    with backup.open('xb') as stream:
        stream.write(old)
value = json.loads(old)
value.update(updates)
value['updated_utc'] = datetime.now(timezone.utc).isoformat()
assert path.read_bytes() == old
path.write_text(json.dumps(value, sort_keys=True, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'backup': str(backup), 'keys': sorted(updates)}))
