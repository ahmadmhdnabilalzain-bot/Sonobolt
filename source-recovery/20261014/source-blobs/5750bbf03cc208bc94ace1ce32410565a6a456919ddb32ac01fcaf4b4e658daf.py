"""Record explicit current private full-input experiment metadata only."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

root=Path(r'C:\Users\Opera\Projects\DJAI')
phase=sys.argv[1]
assert phase in {'prepared','running','closed'}
extra=json.loads(sys.argv[2]) if len(sys.argv)>2 else {}
def ref(name):
    p=root/name; body=p.read_bytes()
    return {'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
current=json.loads((root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json').read_bytes())
item=current.get('pyin_full176_current',{})
item.update({'status':phase,'source_freeze':ref('development/pyin-exact-full-worker-candidate/SOURCE-FREEZE.json'),
    'root_operator':ref('.runtime/dispatch_pyin_full_worker_once.py'),
    'worker_allowance_seconds':44.908077999250054,'merge_clearance':False,'natural_accuracy_verified':False,
    'scope':'Private full-input performance experiment; original failed runs remain failed.'})
item.update(extra)
patch={'pyin_full176_current':item}
if phase=='running':
    patch['current_cloud_guarded_job']={'status':'running','scope':'pyin-full176','ssh_session_id':extra['ssh_session_id']}
elif phase=='closed':
    patch['current_cloud_guarded_job']={'status':'none','last_closed_session':extra['ssh_session_id'],'last_returncode':extra['returncode']}
patch['next_steps_current']=['Independently qualify actual full-input original-allowance worker result.',
    'Integrate only the qualified performance route with genuine customer controller/export and preserved original/derived clock lineage.',
    'Verify natural paired render, unchanged retained waveform oracles, full capabilities and fresh exact-commit CI before merge.']
path=root/'.runtime/pyin-full176-checkpoint-patch.json'
path.write_text(json.dumps(patch,indent=2)+'\n',encoding='utf-8')
subprocess.run([sys.executable,'-I','-B',str(root/'.runtime/record_checkpoint_metadata_patch.py'),str(path)],check=True)
