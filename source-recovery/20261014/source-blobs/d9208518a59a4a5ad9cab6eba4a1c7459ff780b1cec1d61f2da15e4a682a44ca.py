"""Seal only the status of the reviewed new-control selection; stdlib metadata."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

root=Path(__file__).resolve().parents[1]
template=root/'development/artbeat-timing-extent-runtime-composition-candidate/SELECTION-TEMPLATE.json'
raw=template.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest()) == (1619,'f6d7602e60c1f3e163d155b3c9966e5026b172624012d35ecdf4e0721ae01703')
value=json.loads(raw);before=deepcopy(value)
assert value['status']=='pending_root_selected_new_extent_controls'
qraw=(root/'.runtime/timing-extent411-controls-actual/QUALIFIED.json').read_bytes()
assert (len(qraw),hashlib.sha256(qraw).hexdigest())==(7897,'adb8b701cdb0abda916e6c8922c9d06563729d8b897c73c2f94bb9250dd47e06')
q=json.loads(qraw)
assert q['status']=='qualified_actual_eight_software_controls'
assert q['outcomes']==dict(passed=8,failed=0,errors=0,skipped=0)
assert value['records']=={key:q['original_cloud_records'][key+'_reference'] for key in ('guard','stdout','stderr','junit')}
value['status']='root_selected_actual_eight_extent_controls'
out=root/'.runtime/cloud-reports/artbeat-timing-extent-runtime-composition-selection.json'
payload=(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
with out.open('xb') as stream:
    stream.write(payload)
after=json.loads(out.read_bytes());after['status']=before['status']
assert after==before and template.read_bytes()==raw
print(json.dumps({'path':out.relative_to(root).as_posix(),'bytes':len(payload),
    'sha256':hashlib.sha256(payload).hexdigest(),'only_status_changed':True}))
