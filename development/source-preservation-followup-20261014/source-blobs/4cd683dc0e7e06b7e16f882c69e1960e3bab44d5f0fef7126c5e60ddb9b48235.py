"""Bind the root-verified GitHub publication to the unchanged eight-case runtime."""
from pathlib import Path
import hashlib,json,subprocess
ROOT=Path('/tmp/djai-acoustic-first-voice-benchmark-v4-20261014')
PUBLICATION=Path('/tmp/djai-acoustic-first-voice-v4-publication-20261014')
COMMIT='054a594d00ce9775a895827e473b405ea0717a79'
PREFIX='development/acoustic-first-voice-benchmark-v4-candidate'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
assert subprocess.check_output(['git','-C',str(PUBLICATION),'rev-parse','HEAD'],text=True).strip()==COMMIT
assert not (ROOT/'ROOT-PUBLICATION-AUTHORIZATION.json').exists()
bound={'protocol_sha256':('PROTOCOL-FREEZE.json','5bff1080b6a6e5bf07036f37c6727d55c780a7e8c0d3a1429aeff47237abc28d'),
       'admission_sha256':('PROTOCOL-ADMISSION-FREEZE.json','bc60330e52e4c3b7eb9e286c33c4e7e9218ebe8a986fbf14325cdca289133868'),
       'policy_v2_sha256':('PROTOCOL-POLICY-V2.json','72dbab405603620f9a6e2c8b878064d0f388eaacf51dfa2998a4e4f9aa922ef0'),
       'runner_v4_sha256':('PROTOCOL-RUNNER-V4.json','b14f6e9bb8df19e99cdbae5b06e32734764eb8f35651869c6d101f734ee8e357'),
       'source_freeze_sha256':('SOURCE-FREEZE-V4.json','09b89449df0a44b355c491fc99afb9f03f2bf987b4023485c050b709713a4337')}
for name,(file,digest) in bound.items():
    assert sha(ROOT/file)==digest
    assert (ROOT/file).read_bytes()==subprocess.check_output(['git','-C',str(PUBLICATION),'show',COMMIT+':'+PREFIX+'/metadata/'+file])
freeze=json.loads((ROOT/'SOURCE-FREEZE-V4.json').read_bytes())
assert len(freeze['experiment_source_sha256'])==13
for name,digest in freeze['experiment_source_sha256'].items():
    assert sha(ROOT/name)==digest
    assert (ROOT/name).read_bytes()==subprocess.check_output(['git','-C',str(PUBLICATION),'show',COMMIT+':'+PREFIX+'/source/'+name])
catalogue=json.loads((ROOT/'BOUND-SOURCE-CATALOGUE.json').read_bytes())
assert sha(ROOT/'BOUND-SOURCE-CATALOGUE.json')=='cae2f76f0f42b91aefb5cef2d48bdd61dce2fee7c9a2cb2a76977aa1e848b651'
families=[row['recording_family_id'] for row in catalogue['tracks']]
assert len(families)==len(set(families))==8 and catalogue['ground_truth_included'] is False
authority={'schema':'djai.root.exact_publication_authorization.v4',
           **{name:digest for name,(_,digest) in bound.items()},'published_github_commit':COMMIT,
           'published_github_branch':'codex/intro-acoustic-voice-benchmark-20261014',
           'authorized_family_ids':families,'existing_cloud_and_installed_models_only':True,
           'sequential_stages_required':True,'original_supervision_limits_unchanged':True,
           'independent_frozen_source_review':'passed_for_finite_experiment_only',
           'coordinator_prior_label_exposure_family_ids':['jamendo:1219578'],
           'professional_qualified':False,'production_cue_admitted':False,'merge_clearance':False}
with (ROOT/'ROOT-PUBLICATION-AUTHORIZATION.json').open('x') as stream:
    json.dump(authority,stream,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps({'status':'root_authorized_exact_published_eight_case_experiment',
                  'published_commit':COMMIT,'authorized_cases':len(families),
                  'authorization_sha256':sha(ROOT/'ROOT-PUBLICATION-AUTHORIZATION.json')}))
