"""Record installed source and current canonical-control state without promotion."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

root=Path(r'C:\Users\Opera\Projects\DJAI')
def ref(name):
    raw=(root/name).read_bytes();return {'path':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
prior=json.loads((root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json').read_bytes())
record={**prior.get('pyin_integration_current',{}),
    'status':'source116_installed_canonical28_running',
    'canonical_source_mutations':True,'production_source_members':116,'permanent_python_files':125,
    'private_qualification':ref('.runtime/pyin-private28-actual/QUALIFIED.json'),
    'private_manifest_namespace_match':False,'private_unique_selected_file_function_mapping':True,
    'installer':ref('.runtime/install_pyin_reviewed_integration.py'),
    'installer_peer':ref('.runtime/pyin-production-independent/INSTALLER-SUCCESSOR-REVIEW.json'),
    'local_installation':ref('.runtime/pyin-integrated-source-install-local.json'),
    'cloud_installation_reference':{'path':'/workspaces/djai-engine/.runtime/pyin-integrated-source-install-cloud.json',
        'bytes':3850,'sha256':'788d888d68d831377ec29a5827e3afd0c4f5637a6cfa7e03df880735ff4c0c7d'},
    'current_ci_four_installation':ref('.runtime/pyin-current-ci-four-installed.json'),
    'current_ci_manifest':ref('development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json'),
    'current_ci_closure_rows':520,'current_ci_code_rows':325,
    'canonical28_freeze':ref('development/pyin-canonical28-connection-selection/SOURCE-FREEZE.json'),
    'canonical28_operator':ref('.runtime/dispatch_pyin_canonical28_once.py'),
    'canonical28_source_peer':ref('.runtime/pyin-canonical28-selection-independent/REVIEW.json'),
    'canonical28_qualification':None,'cloud_session':96261,'merge_clearance':False,
    'canonical_full_worker_proposal':ref('development/pyin-canonical-full-worker-candidate/DRIVER-DELTA.json'),
    'canonical_full_worker_peer':ref('.runtime/pyin-production-independent/CANONICAL-FULL-WORKER-SOURCE-REVIEW.json'),
    'ci_final_population_delta':ref('development/pyin-production-ci-candidate/FINAL-POPULATION-DELTA4.json'),
    'fresh_ci_executed':False,'git_head_unchanged':'96c1e07c34925614801fabf9b7c168e2de0d67b8'}
patch={'pyin_integration_current':record,'current_cloud_guarded_job':{
    'status':'running','scope':'freshcanonical28 actual116 source connection controls','session_id':96261,
    'source_freeze':record['canonical28_freeze'],'root_sole_numerical_dispatcher':True},
    'next_steps_current':['Collect and independently qualify originalcanonical28 rawguard3+JUnit; preserve any actual failures and narrowrepair.',
    'Seal reviewed canonicalfullinput worker source116/125 and runonce within original44.908 absolutedeadline, qualify originalmetadata withoutaudio transport.',
    'Run meaningful installedsource regressions and CI10 software controls, finalize source/policy/bootstrap/workflow reviews; exactcodexdraft publication/all9greenfreshCI required.',
    'Continue genuine naturalpair and retained97.612frame variabletempo waveform repair; no changedfreeze replay, deadline/oracle weakening, customeractivation or merge before applicableverifiedacceptance.']}
target=root/'.runtime/pyin-installed-checkpoint-patch.json';target.write_text(json.dumps(patch,indent=2)+'\n',encoding='utf-8')
subprocess.run([sys.executable,'-I','-B',str(root/'.runtime/record_checkpoint_metadata_patch.py'),str(target)],check=True)
