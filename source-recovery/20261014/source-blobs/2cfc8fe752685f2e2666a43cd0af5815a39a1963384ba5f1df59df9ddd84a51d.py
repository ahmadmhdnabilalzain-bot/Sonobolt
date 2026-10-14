"""Create exactly the reviewed composition selection, metadata only."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
root = Path(__file__).resolve().parents[1]
template = root / 'development/artbeat-timing-runtime-composition-candidate/SELECTION-TEMPLATE.json'
raw = template.read_bytes()
assert len(raw) == 1609 and hashlib.sha256(raw).hexdigest() == '3bb158d517e42cfa82e06d487fdef8e73aaa92c3de1878173066dd4e44e3ba93'
value = json.loads(raw)
original = deepcopy(value)
assert value['status'] == 'pending_root_sealed_actual_eight_timing_controls'
value['status'] = 'root_selected_actual_eight_timing_controls'
out = root / '.runtime/cloud-reports/artbeat-timing-runtime-composition-selection.json'
out.parent.mkdir(parents=True, exist_ok=True)
body = (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()
with out.open('xb') as stream:
    stream.write(body)
after = json.loads(out.read_bytes())
after['status'] = original['status']
assert after == original and template.read_bytes() == raw
print(json.dumps({'path': out.relative_to(root).as_posix(), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(), 'only_status_changed': True}))
