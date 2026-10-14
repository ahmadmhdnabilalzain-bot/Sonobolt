"""One-use literal B03 development measurement archive; no musical promotion."""
import hashlib,json
from pathlib import Path
root=Path.cwd(); registry=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before=registry.read_bytes(); data=json.loads(before); prior=data['files'][:]
assert len(prior)==1351
label='b03-natural-initial'
names=('result.json','stdout.txt','stderr.txt','measurement.json','prediction0.json','prediction1.json','launch.json')
raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in names}
def identity(value):return {'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}
def matches(value,ref):assert identity(value)=={k:ref[k] for k in ('bytes','sha256')}
guard=json.loads(raw['result.json']); result=json.loads(raw['measurement.json']); launch=json.loads(raw['launch.json'])
footer=json.loads(raw['stdout.txt'].splitlines()[-1])
assert guard['output_directory'].endswith('guarded-54b7a14786e7485e8ceb8089d08ba8d0')
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged']
for n in ('stdout.txt','stderr.txt'):assert identity(raw[n])['sha256']==guard[n.replace('.txt','_sha256')]
assert footer['terminal_finite_b03_complete']
matches(raw['measurement.json'],footer['result_reference']);matches(raw['launch.json'],result['launch_reference'])
assert footer['original_deadline_monotonic']==footer['original_started_monotonic']+600
assert result['original_deadline_monotonic']==footer['original_deadline_monotonic']
assert result['status']=='complete_development_measurement' and result['qualification']=='development_only_no_provider_promotion'
assert result['case_count']==result['completed_cases']==result['scored_cases']==2 and result['confident_automatic_profiles']==0
inventory=launch['execution']['implementation']['source_inventory']
assert len(inventory)==114 and {r['path']:r['sha256'] for r in inventory}==guard['source_hashes_at_launch']
assert next(r['sha256'] for r in inventory if r['path'].endswith('/automatic_analysis.py'))=='b8dc5d03a875ab8b06031d40e7f4abd7f1e937685d90a1176b17a79a8349e7f7'
scores=[]
for i,case in enumerate(result['cases']):
 matches(raw[f'prediction{i}.json'],case['prediction_reference'])
 assert case['prediction_semantic_sha256']==identity(raw[f'prediction{i}.json'])['sha256']
 prediction=json.loads(raw[f'prediction{i}.json'])
 assert prediction['source']['sha256']==case['source_reference']['sha256']
 assert case['scores']['template_windows_passing']==0 and case['scores']['window_denominator']==4
 scores.append({'id':case['id'],'beat_f1':case['scores']['beat_scores']['f1'],'downbeat_f1':case['scores']['downbeat_scores']['f1'],'template_windows_passing':0,'window_denominator':4})
folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
manifest={'schema':'closed-b03-development-measurement-v1','guard_id':'54b7a14786e7485e8ceb8089d08ba8d0','scope':'Two genuine BeatThis small0 GuitarSet performances, original predictions saved before reference parsing by frozen driver. Same-composition model-training-overlap quarter-template references. Process completion is not musical success:0/8 full eight-bar windows qualified, zero confident profiles. No learned musical bars, phrase/no-intro truth, vocal absence, held-out generalization or provider promotion. Old114 source epoch retained, not rebased to later admission integration.','guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':True,'packet_preflight_postflight':{'members':143,'errors':0},'scores':scores,'files':{}}
for n,value in raw.items():
 path=folder/f'{label}-{n}'
 with path.open('xb') as stream:stream.write(value)
 assert path.read_bytes()==value
 row={'tracked_path':path.relative_to(root).as_posix(),**identity(value),'original_local_path':str(root/'.runtime/cloud-reports'/path.name)}
 data['files'].append(row);manifest['files'][path.name]=row
payload=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
with path.open('xb') as stream:stream.write(payload)
assert path.read_bytes()==payload
data['files'].append({'tracked_path':path.relative_to(root).as_posix(),**identity(payload),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1351]==prior and len(data['files'])==1359 and registry.read_bytes()==before
registry.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1351,'after':1359,'literal_raw_files':7,'derived_manifests':1,'preserved_prior_rows':True,'qualified_eight_bar_windows':0,'window_denominator':8}))
