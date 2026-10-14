"""Independent literal metadata review. No target import or Linux leaf reads."""
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]
REPORTS=ROOT/'.runtime/cloud-reports'
FAMILY=ROOT/'development/generated-intro-tempo-candidate/musical_qualification/temporal_comparison/dependency_preparation/runtime_composition_candidate'
CLOUD='/workspaces/djai-engine/'
LOCAL=[]

def load(path, expected=None):
    raw=path.read_bytes()
    row={'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    if expected:assert (row['bytes'],row['sha256'])==(expected['bytes'],expected['sha256'])
    LOCAL.append(row)
    return json.loads(raw)

def cloud_row(path):
    raw=path.read_bytes()
    return {'path':CLOUD+path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

runtime_path=REPORTS/'b03-fixed-dbn-runtime-admission1.json'
runtime=load(runtime_path,{'bytes':7771802,'sha256':'99c85441800edbaac8451ba03c5d90005cfcd25c845aa7fde371dc6b91ed6457'})
terminal=load(REPORTS/'dbn-composer-observed-terminal.json')
assert terminal['exit_code']==0 and 'not a separately captured raw Linux stdout' in terminal['origin']
assert terminal['footer']=={'status':'metadata_composed_NO_inference','admission_reference':cloud_row(runtime_path),'files':20299,'source_members':114,'test_members':125,'actual_distribution_count':45,'target_imports_executed':False}
assert runtime['schema']=='b03-fixed-dbn-runtime-admission-v1' and runtime['status']=='metadata_composed_not_inference_admitted'
assert runtime['madmom_models_included'] is False and runtime['madmom_source_revision']=='27f032e8947204902c675e5e341a3faf5dc86dae'
files=runtime['files'];assert len(files)==20299 and len({r['path'] for r in files})==20299
for row in files:
    assert set(row)=={'path','bytes','sha256'} and row['path'].startswith('/')
    assert isinstance(row['bytes'],int) and not isinstance(row['bytes'],bool) and 0<=row['bytes']<=2*1024**3
    assert re.fullmatch('[0-9a-f]{64}',row['sha256'])
assert sum(r['bytes'] for r in files)<=5*1024**3
admitted={r['path']:r for r in files}

def require_ref(row):
    normalized={k:row[k] for k in ('path','bytes','sha256')}
    assert admitted.get(row['path'])==normalized,row['path']

inputs=load(REPORTS/'b03-fixed-dbn-composition-inputs1.json',runtime['composition_inputs_reference'])
assert runtime['composition_inputs_reference']==cloud_row(REPORTS/'b03-fixed-dbn-composition-inputs1.json')
assert runtime['composition_source_reference']==cloud_row(FAMILY/'compose_runtime.py')
assert runtime['source_selection_reference']==cloud_row(FAMILY/'SOURCE-SELECTION.json')
selection=load(FAMILY/'SOURCE-SELECTION.json',runtime['source_selection_reference'])
assert runtime['source_members']==sorted(n for n in selection['files'] if n.startswith('src/djai/')) and len(runtime['source_members'])==114
assert runtime['test_members']==sorted(n for n in selection['files'] if n.startswith('tests/')) and len(runtime['test_members'])==125
for name,row in selection['files'].items():
    assert cloud_row(ROOT/name)=={'path':CLOUD+name,**row}
    require_ref({'path':CLOUD+name,**row})
for row in inputs['bootstrap_and_native_references']:require_ref(row)
assert len(inputs['bootstrap_and_native_references'])==21
for key,value in runtime.items():
    if key.endswith('_reference') or key=='compiled_import_receipt':
        require_ref(value)
        if key in inputs:assert value==inputs[key]
for key in ('native_import_stdout_reference','native_import_stderr_reference','original_distribution_observation_reference','prior_inference_mapping_reference','closed_b03_measurement_reference'):
    require_ref(inputs[key])

requirements=load(FAMILY.parents[1]/'two_case_admission/ADMISSION-REQUIREMENTS.json')
versions=requirements['original_forty_versions'];assert len(versions)==40 and runtime['original_forty_versions']==versions
closure=runtime['distribution_closure'];new={'Cython':'3.3.0','wheel':'0.48.0','pytest-runner':'6.0.1','mido':'1.3.3','madmom':'0.17.dev0+djai.dbncode1'}
assert set(closure)==set(versions)|set(new) and len(closure)==45
member_counts={}
for name,d in closure.items():
    assert d['version']==({**versions,**new})[name]
    members=d['members'];assert members and len({r['record_member'] for r in members})==len(members)
    assert len({r['resolved_path'] for r in members})==len(members)
    assert sum(r['record_member'].endswith('.dist-info/RECORD') for r in members)==1
    assert sum(r['record_member'].endswith('.dist-info/METADATA') for r in members)==1
    for row in members:
        assert set(row)=={'record_member','resolved_path'} and row['resolved_path'] in admitted
        assert not row['record_member'].endswith(('.pyc','.pyo')) and '__pycache__' not in row['record_member']
    member_counts[name]=len(members)
assert not any(r['record_member'].startswith('madmom/models') for r in closure['madmom']['members'])
fingerprints=runtime['fingerprint_metadata']
names={'numpy','scipy','librosa','soundfile','torch','torchaudio','beat-this','openai-whisper','tiktoken','faster-whisper','ctranslate2','tokenizers','all-in-one-infer','madmom-infer','demucs-infer','omegaconf','onnxruntime','soxr'}
assert set(fingerprints)==names
for name,row in fingerprints.items():
    assert row['status']=='present' and row['metadata_path'] in admitted and row['metadata_path'].endswith('.dist-info/METADATA')
    if name in closure:assert row['version']==closure[name]['version']

native=load(REPORTS/'b03-fixed-dbn-native-import-observation.json',runtime['native_import_observation_reference'])
assert runtime['import_roots']==native['import_roots'] and len(runtime['import_roots'])==9
for path in runtime['import_roots'].values():assert path in admitted
for row in native['mapped_files']:require_ref(row)
assert len(native['mapped_files'])==340
original=load(REPORTS/'intro-runtime-distribution-observation.json',inputs['original_distribution_observation_reference'])
for row in original['files']:require_ref(row)
prior=load(REPORTS/'installed-beat-observation-durable-summary.json',inputs['prior_inference_mapping_reference'])
for row in prior['post_inference_mapped_files']:require_ref(row['reference'])
action_base=REPORTS/'madmom-build-action-64fb5f56078047ff9a98bf0aaf8895cc'
action=load(action_base/'ACTION.json',runtime['build_action_reference'])
assert action['status']=='dependency_action_completed_fresh_runtime_admission_required' and action['no_new_deadline'] is True
stages=['source_prepare','independent_written_tree','fixed_build_tools','code_only_wheel','built_wheel_inspection','install_inspected_wheel','mandatory_actual_abi_dbn']
assert [s['name'] for s in action['stages']]==stages
for stage in action['stages']:
    assert stage['returncode']==0
    for role in ('stdout','stderr'):
        require_ref(stage[role]);raw=(action_base/(stage['name']+'-'+role+'.txt')).read_bytes()
        assert (len(raw),hashlib.sha256(raw).hexdigest())==(stage[role]['bytes'],stage[role]['sha256'])
abi=load(action_base/'mandatory_actual_abi_dbn-stdout.txt',runtime['compiled_import_receipt'])
assert action['stages'][-1]['stdout']==runtime['compiled_import_receipt']
assert abi['version']==new['madmom'] and abi['hypotheses']==[3,4] and abi['fps']==50 and abi['no_audio_gold_model_or_decoder_inference'] is True
assert abi['parameters']==dict(min_bpm=55,max_bpm=215,num_tempi=60,transition_lambda=100,observation_lambda=16,threshold=.05,correct=True,num_threads=1)
for k in ('compiled_hmm','madmom_initializer','official_dbn_source','installed_beat_this_postprocessor'):require_ref(abi[k])
wheel=load(action_base/'wheel/WHEEL-INSPECTION.json',runtime['wheel_inspection_reference'])
assert wheel['version']==new['madmom'] and wheel['original_notice_retained'] is True and wheel['models_and_test_data_absent'] is True
require_ref(wheel['wheel'])
site='/workspaces/djai-engine/.venv/lib/python3.11/site-packages/'
for row in wheel['member_rows']:
    if row['path'].startswith('madmom/'):require_ref({'path':site+row['path'],'bytes':row['bytes'],'sha256':row['sha256']})
provenance=load(REPORTS/'dbn-build-source-provenance.json',runtime['build_provenance_reference'])
assert provenance['publisher_revision']==runtime['madmom_source_revision'] and provenance['trained_model_material_copied'] is False and provenance['test_data_copied'] is False
assert len(provenance['packaging_patches'])==2 and {p['path'] for p in provenance['packaging_patches']}=={'setup.py','madmom/__init__.py'}
protocol_path=FAMILY.parents[2]/'B03-PROTOCOL.json'
protocol=load(protocol_path,{'bytes':3160,'sha256':'dbe5bbc3b379760a7e6f0a09c0504dd2b6938fce018f0f3229450ac3d4709670'})
require_ref(cloud_row(protocol_path))
require_ref({'path':CLOUD+protocol['manifest_relative_path'],'bytes':protocol['manifest_bytes'],'sha256':protocol['manifest_sha256']})
for case in protocol['cases']:
    for role in ('audio','annotation'):require_ref({'path':CLOUD+case[role+'_relative_path'],'bytes':case[role+'_bytes'],'sha256':case[role+'_sha256']})
closed=load(REPORTS/'b03-natural-initial-measurement.json',inputs['closed_b03_measurement_reference'])
assert closed['selected_model']['sha256']==runtime['checkpoint_reference']['sha256'] and closed['selected_model']['bytes']==runtime['checkpoint_reference']['bytes']
assert (runtime['checkpoint_reference']['bytes'],runtime['checkpoint_reference']['sha256'])==(8451101,'6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b')
assert (runtime['model_manifest_reference']['bytes'],runtime['model_manifest_reference']['sha256'])==(648,'c1bcaeb5cb11a273e2c176571ea022c4160244a6320d881022e256c68f9bc423')
record={'status':'composed_runtime_literal_metadata_qualified','runtime_reference':cloud_row(runtime_path),'observed_terminal_reference':LOCAL[1],'terminal_capture_scope':terminal['origin'],'files':len(files),'logical_bytes':sum(r['bytes'] for r in files),'distribution_count':len(closure),'distribution_member_counts':member_counts,'fingerprint_states':{n:r['status'] for n,r in fingerprints.items()},'source_count':114,'permanent_test_count':125,'actual_native_mappings_retained':340,'prior_inference_mappings_retained':len(prior['post_inference_mapped_files']),'bootstrap_references_retained':21,'original_build_stages_retained':stages,'local_literal_metadata_read':LOCAL,'limits_of_claim':['No raw composer Linux stdout was separately captured; terminal semantic footer originated in completed PTY49235 tool output.','Linux file fullbyte/physical proofs are recorded by reviewed cloud composer; no independent local Linux leaf opening.','No inference, decoding, musical metric, reference semantic parsing, installer, clock reset or product activation by review.'],'first_attempt_scope':'Missing historical c798 alias caused metadata setup failure; exact restored alias belongs to original closed B03 epoch.'}
payload=json.dumps(record,indent=2).encode()+b'\n'
destination=Path(__file__).with_name('QUALIFIED.json')
with destination.open('xb') as stream:stream.write(payload)
print(json.dumps({'status':record['status'],'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}))
