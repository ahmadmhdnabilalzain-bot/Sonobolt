"""Freeze the reviewed native-clock successor before any new inference."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
old='382ae6d59d9e7297a8fd7ddafe5ef636794c11f6d8d302606bc2804448c9b841'
assert sha(ROOT/'SOURCE-FREEZE-V3.json')==old
prior=json.loads((ROOT/'SOURCE-FREEZE-V3.json').read_bytes())
for name,digest in prior['experiment_source_sha256'].items():
    assert sha(ROOT/'preserved-runner-v3'/name)==digest
previous_root=Path('/tmp/djai-acoustic-first-voice-benchmark-20261014')
ledger=previous_root/'batch-all/LEDGER.json'
assert sha(ledger)=='5f992de78ed0c7e43dd5ac83c47ebdfbc2f0f97eea7ae9ae0959dd0e1bb31a08'
assert not (ROOT/'cases').exists()
value={'schema':'djai.acoustic_first_voice.runner_successor.v4',
       'status':'frozen_before_publication_and_predictions',
       'predecessor_runtime_freeze_sha256':old,
       'policy_v2_sha256':'72dbab405603620f9a6e2c8b878064d0f388eaacf51dfa2998a4e4f9aa922ef0',
       'policy_source_sha256':'99fd36525ce8cffbcf32981904d36e982b7faac939171c9c1982660e3ff6e329',
       'changes':['Admit both WAV and WAVEX containers only, preserving FLOAT subtype and exact canonical hashes/44100Hz/stereo/fullframes.',
                  'Add a physical control produced by the installed FFmpeg pcm_f32le encoder; no thresholds or onset rules changed.',
                  'Use a fresh runtime root and rerun all eight cases without cached-stage adoption.'],
       'predecessor_runner_v3_sha256':sha(ROOT/'PROTOCOL-RUNNER-V3.json'),
       'preserved_failed_batch_ledger_sha256':sha(ledger),
       'predecessor_batch_dispositions':{'completed_model_stages':3,'completed_predictions':0,'unattempted_cases':7,
                                       'failure':'First PANNs stage refused legitimate WAVEX FLOAT before classifier construction.'},
       'decision_thresholds_changed':False,'cohort_changed':False,'models_changed':False,
       'prior_coordinator_manual_label_exposure_family_ids':['jamendo:1219578'],
       'exposure_disclosure':'Jonny reserve has never been inferred, but prior manual first-word timing was present in coordinator history. No timing value is in this protocol or passed to inference.',
       'strictly_new_label_unseen_heldout_family_ids':['jamendo:1559614','jamendo:1348566','jamendo:34276'],
       'human_labels_read':False,'predictions_seen':False,
       'professional_qualified':False,'production_ready':False,
       'publication_required_before_inference':True}
assert sha(ROOT/'policy.py')==value['policy_source_sha256']
with (ROOT/'PROTOCOL-RUNNER-V4.json').open('x') as stream:
    json.dump(value,stream,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps({'status':value['status'],'runner_v4_sha256':sha(ROOT/'PROTOCOL-RUNNER-V4.json')}))
