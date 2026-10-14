import hashlib
import json
from pathlib import Path

root=Path(r'C:\Users\Opera\Projects\DJAI')
cloud='/workspaces/djai-engine/'
qualification=root/'.runtime/beat-unit-pareto-controls-actual-qualification/QUALIFIED.json'
b=qualification.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(7469,'037656069e3b9f0ab440ac976a20a90fb2c4541da506c756e7e453f4744f1b22')
template=root/'development/beat-unit-pareto-runtime-composition-candidate/CONTROLS-SELECTION-TEMPLATE.json'
d=json.loads(template.read_bytes())
assert d['schema']=='saved-logit-pareto-audit-controls-selection-v1'
assert all(v is None for v in d['records'].values())
for key,name in [('guard','result.json'),('stdout','stdout.txt'),('stderr','stderr.txt')]:
    local=root/'.runtime/cloud-reports/guarded-05213229bbd7403d8f7704b627065a2f'/name
    raw=local.read_bytes()
    d['records'][key]={'path':cloud+'.runtime/verification/guarded-05213229bbd7403d8f7704b627065a2f/'+name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
local=root/'.runtime/cloud-reports/beat-unit-pareto-audit-controls-tests.xml'
raw=local.read_bytes()
d['records']['junit']={'path':cloud+'.runtime/cloud-reports/beat-unit-pareto-audit-controls-tests.xml','bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
d['status']='root_selected_actual_controls_for_independent_reproof'
raw=(json.dumps(d,sort_keys=True,indent=2)+'\n').encode()
out=root/'.runtime/cloud-reports/beat-unit-pareto-audit-controls-selection.json'
with out.open('xb') as stream:stream.write(raw)
print(json.dumps({'path':str(out),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'scope':'literal metadata selection, no runtime composition'}))
