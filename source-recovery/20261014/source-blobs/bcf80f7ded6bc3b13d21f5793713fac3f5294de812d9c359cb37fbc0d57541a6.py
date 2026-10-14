"""Record current bounded integration work without execution claims."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

root=Path(r'C:\Users\Opera\Projects\DJAI')
def ref(name):
    body=(root/name).read_bytes()
    return {'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
patch={'pyin_integration_current':{'status':'private_source_draft_held_A1_repair_pending',
    'performance_qualification':ref('.runtime/pyin-full176-actual/QUALIFIED.json'),
    'audio_delta':ref('development/pyin-production-integration-candidate/AUDIO-DELTA.json'),
    'architecture_delta':ref('development/pyin-production-integration-candidate/ARCHITECTURE-DELTA.json'),
    'original_origin_v1':ref('development/pyin-production-integration-candidate/SOURCE-ORIGIN.json'),
    'blocked_independent_review':ref('.runtime/pyin-production-independent/AUDIO-ARCHITECTURE-REVIEW.json'),
    'ci_draft':ref('development/pyin-production-ci-candidate/DRAFT-DELTA2.json'),
    'canonical_source_mutations':False,'tests_executed':False,'merge_clearance':False,
    'blocker':'A1: final installed-source original-owner proofs precede later launch/completion/public-result observers; narrow repair and reached controls assigned.',
    'source_contract':'Exactly one whole baseline114 or integrated116 production epoch with125 permanent tests; CI explicit28canonical controls plus10 CI gate controls and freshfour adjacent scopes.'},
    'next_steps_current':['Review A1 repair, regenerate origin preserving predecessor, seal and run one private28 software-control guard.',
    'Apply only independently reviewed source overlays on codex branch, run genuine canonical controls/full-source performance and scoped regression.',
    'Finalize current116 source admission and mandatory Linux/Windows28 plus10CI gate controls, publish draft exactcommit and require freshfullygreenCI/allfour scopes.',
    'Continue genuine natural fixed-pair and retained variable-tempo waveform repairs without oldattempt replay or loosening deadlines/oracles; no merge before all applicable verification clears.']}
path=root/'.runtime/pyin-integration-checkpoint-patch.json'
path.write_text(json.dumps(patch,indent=2)+'\n',encoding='utf-8')
subprocess.run([sys.executable,'-I','-B',str(root/'.runtime/record_checkpoint_metadata_patch.py'),str(path)],check=True)
