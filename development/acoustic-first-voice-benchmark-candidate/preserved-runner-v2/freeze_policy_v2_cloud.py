"""Preserve the never-executed v1 criterion and freeze defensive v2 before labels."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path('/tmp/djai-acoustic-first-voice-benchmark-20261014')
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
assert not (ROOT/'PROTOCOL-POLICY-V2.json').exists()
assert sha(ROOT/'policy.py')=='aea88d2913786cf0d355493fce7ec7c103c9f14ee9aa2f681708c06d9ecff660'
preserved=ROOT/'preserved-v1';preserved.mkdir(exist_ok=False);shutil.copyfile(ROOT/'policy.py',preserved/'policy.py')
shutil.copyfile('/tmp/djai-acoustic-policy-v2.py',ROOT/'policy.py')
assert sha(preserved/'policy.py')=='aea88d2913786cf0d355493fce7ec7c103c9f14ee9aa2f681708c06d9ecff660'
result={'schema':'djai.first_voice_experimental_benchmark.policy_successor.v2',
    'predecessor_protocol_sha256':sha(ROOT/'PROTOCOL-FREEZE.json'),'admission_protocol_sha256':sha(ROOT/'PROTOCOL-ADMISSION-FREEZE.json'),
    'preserved_v1_policy_source_sha256':sha(preserved/'policy.py'),'policy_source_sha256':sha(ROOT/'policy.py'),
    'revision_reason':'Before any new inference: enforce native150ms first-interval persistence; preserve all earlier short threshold crossings as transient uncertainty; reject duplicate views and invalid native geometry.',
    'fixed_rules':['Derive every original smoothed>.51 native-clock threshold interval, with no persistence prefilter.',
        'The earliest interval must span at leastceil(.15*nativeRate)frames; otherwise refuse, retain short event as unknown, never inspect later candidates for acceptance.',
        'The0–120s decision coverage clips crossing intervals at120s; insufficient in-scope persistence there is an explicit scope refusal, while full untruncated intervals remain in evidence.',
        'Classifier straddle must have exactly one original and one separated-vocal row with identical bounds and contained.25–10s geometry.',
        'Installed model, original/canonical/stem, actual native PCM and supervised origin bindings belong to the typed runner evidence, not the pure policy.',
        'Same fixed stem maxvoice-class≥.5 engineering midpoint; no class threshold tuning.',
        'Legacy ASR-first comparison keeps its published150ms filter and actual original-source lexical words/scores; acoustic evidence remains a distinct kind.'],
    'artist_assignments_or_rights_changed':False,'thresholds_fitted':False,'new_predictions_seen':False,'ground_truth_read':False,
    'professional_qualified':False,'production_ready':False,'implementation_sha256':sha(Path(__file__))}
with (ROOT/'PROTOCOL-POLICY-V2.json').open('x') as stream:json.dump(result,stream,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps({'policy_v2_protocol_sha256':sha(ROOT/'PROTOCOL-POLICY-V2.json'),'policy_source_sha256':sha(ROOT/'policy.py'),
    'v1_preserved':True,'new_inference_started':False},indent=2))
