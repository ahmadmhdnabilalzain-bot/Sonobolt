"""Freeze the reviewed native-clock successor before any new inference."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
old='2166b9e96e209bafe11023cf8dfe603d2ad3a8cdd240d6cd092b229574c5eea6'
assert sha(ROOT/'SOURCE-FREEZE.json')==old
assert sha(ROOT/'preserved-runner-v2/SOURCE-FREEZE.json')==old
prior=json.loads((ROOT/'SOURCE-FREEZE.json').read_bytes())
for name,digest in prior['experiment_source_sha256'].items():
    assert sha(ROOT/'preserved-runner-v2'/name)==digest
value={'schema':'djai.acoustic_first_voice.runner_successor.v3',
       'status':'frozen_before_publication_and_predictions',
       'predecessor_runtime_freeze_sha256':old,
       'policy_v2_sha256':'72dbab405603620f9a6e2c8b878064d0f388eaacf51dfa2998a4e4f9aa922ef0',
       'policy_source_sha256':'99fd36525ce8cffbcf32981904d36e982b7faac939171c9c1982660e3ff6e329',
       'changes':['Both original PANNs read passes use supervised FFmpeg separation canonical WAV.',
                  'Actual canonical SHA/FLOAT WAV/44100Hz/stereo/fullframes match saved source SVD clock.',
                  'Original recording SHA is distinct from decoded-input file SHA.',
                  'Sustained activity crossing 120s with insufficient in-scope persistence is an explicit coverage refusal.',
                  'Unexpected supervisor or receipt transport failure preserves diagnostics and stops new launches.'],
       'decision_thresholds_changed':False,'cohort_changed':False,'models_changed':False,
       'prior_coordinator_manual_label_exposure_family_ids':['jamendo:1219578'],
       'exposure_disclosure':'Jonny reserve has never been inferred, but prior manual first-word timing was present in coordinator history. No timing value is in this protocol or passed to inference.',
       'strictly_new_label_unseen_heldout_family_ids':['jamendo:1559614','jamendo:1348566','jamendo:34276'],
       'human_labels_read':False,'predictions_seen':False,
       'professional_qualified':False,'production_ready':False,
       'publication_required_before_inference':True}
assert sha(ROOT/'policy.py')==value['policy_source_sha256']
with (ROOT/'PROTOCOL-RUNNER-V3.json').open('x') as stream:
    json.dump(value,stream,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps({'status':value['status'],'runner_v3_sha256':sha(ROOT/'PROTOCOL-RUNNER-V3.json')}))
