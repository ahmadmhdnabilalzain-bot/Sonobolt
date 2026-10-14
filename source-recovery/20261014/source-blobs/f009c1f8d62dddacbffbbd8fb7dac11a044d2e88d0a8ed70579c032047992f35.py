"""Record a bounded private-control state, preserving prior checkpoint bytes."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

root=Path(r'C:\Users\Opera\Projects\DJAI')
phase=sys.argv[1]
assert phase in ('running','closed')
def ref(name):
    raw=(root/name).read_bytes()
    return {'path':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
prior=json.loads((root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json').read_bytes())
record={**prior.get('pyin_integration_current',{}),
    'status':'private28_'+phase,
    'current_origin':ref('development/pyin-production-integration-candidate/SOURCE-ORIGIN.json'),
    'private_freeze':ref('development/pyin-production-integration-candidate/SOURCE-FREEZE.json'),
    'command_manifest':ref('development/pyin-production-integration-candidate/CONTROL-MANIFEST.json'),
    'operator':ref('.runtime/dispatch_pyin_private28_once.py'),
    'a1_f3_peer':ref('.runtime/pyin-production-independent/AUDIO-ARCHITECTURE-A1-F3-REVIEW.json'),
    'final286_peer':ref('.runtime/pyin-production-integration-independent/FINAL286-SOURCE-REVIEW.json'),
    'operator_peer':ref('.runtime/pyin-private28-operator-independent/REVIEW.json'),
    'canonical_source_mutations':False,'merge_clearance':False,
    'blocker':None,'cloud_session':75877,'expected_private_count':28}
if len(sys.argv)>2:record.update(json.loads(Path(sys.argv[2]).read_bytes()))
patch={'pyin_integration_current':record,'current_cloud_guarded_job':{
    'status':'running' if phase=='running' else 'none',
    'scope':'one private28 software-control guard',
    'session_id':75877,'source_freeze':record['private_freeze'],
    'root_sole_numerical_dispatcher':True},
    'next_steps_current':['Independently qualify actualprivate28; preserve failed evidence and narrowly fix any genuine failures.',
    'Review five adjacent prospective current metadata records and finalize new116 CI source closure with canonical28 and10 gate controls.',
    'Integrate only reviewed source overlays, then genuinecanonical/fullsource and scoped regression; draft publish only after literal pins and exactcommit verification.',
    'Continue naturalpair/retained waveform repair without loosening original limits/oracles; no merge until freshfullygreenCI and applicable verification.']}
target=root/'.runtime/pyin-private28-checkpoint-patch.json'
target.write_text(json.dumps(patch,indent=2)+'\n',encoding='utf-8')
subprocess.run([sys.executable,'-I','-B',str(root/'.runtime/record_checkpoint_metadata_patch.py'),str(target)],check=True)
