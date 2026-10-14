"""One-use actual HDEMUCS execution/clock receipts; no semantic acceptance."""
import hashlib,json
from pathlib import Path
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json';before=reg.read_bytes();data=json.loads(before);prior=data['files'][:]
assert len(prior)==1340
label='installed-hdemucs-observation-initial'
names=('result.json','stdout.txt','stderr.txt','summary.json','result0.json','status0.json','request0.json','result1.json','status1.json','request1.json')
raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in names}
guard=json.loads(raw['result.json']);summary=json.loads(raw['summary.json']);footer=json.loads(raw['stdout.txt'].splitlines()[-1])
assert guard['output_directory'].endswith('guarded-84b043d6bfd94dc9821376aeb4d239de')
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged']
for n in ('stdout.txt','stderr.txt'):assert hashlib.sha256(raw[n]).hexdigest()==guard[n.replace('.txt','_sha256')]
assert footer['terminal_hdemucs_observation_complete']
assert (len(raw['summary.json']),hashlib.sha256(raw['summary.json']).hexdigest())==(footer['summary_reference']['bytes'],footer['summary_reference']['sha256'])
assert len(summary['sources'])==2 and summary['qualification']=={'generated_intro':False,'stem_semantics':False,'vocal_removal':False}
for i,source in enumerate(summary['sources']):
 for prefix,field in [('result','result_reference'),('status','job_status_reference'),('request','job_request_reference')]:
  value=raw[f'{prefix}{i}.json'];ref=source[field]
  assert (len(value),hashlib.sha256(value).hexdigest())==(ref['bytes'],ref['sha256'])
 assert source['cleanup']['complete'] and source['canonical_mapping']['original_samples_equal']
 assert source['source_window']['start_native_frame']==0 and source['source_window']['end_native_frame']==source['canonical_mapping']['frames']
 assert len(source['stem_references'])==4 and source['normalization_lineage']['independent_stem_gain'] is False
 assert json.loads(raw[f'status{i}.json'])['status']=='complete'
folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
manifest={'schema':'closed-genuine-hdemucs-observation-v1','guard_id':'84b043d6bfd94dc9821376aeb4d239de','scope':'Two real HDEMUCS_HIGH_MUSDB source calls, original entire native32/31.304s controlled tones. Canonical original PCM equality,4finite aligned stems, no independent gain, fullhashes, reconstruction arithmetic and observed-process cleanup qualified. No natural-song stem semantics, vocal absence/removal quality, musical bars, generated intro or artistic acceptance. Entry start occurs before admission; enclosing original600 guard remains hardwall, not exact entry/outer clock equality.','guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':True,'packet_preflight_postflight':{'members':140,'errors':0},'source_native_frames':[s['source_window']['end_native_frame'] for s in summary['sources']],'independent_reconstruction_relative_rms':[s['reconstruction']['independent_relative_rms'] for s in summary['sources']],'files':{}}
for n,value in raw.items():
 path=folder/f'{label}-{n}'
 with path.open('xb') as stream:stream.write(value)
 assert path.read_bytes()==value
 row={'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(root/'.runtime/cloud-reports'/path.name)}
 data['files'].append(row);manifest['files'][path.name]=row
value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
with path.open('xb') as stream:stream.write(value)
data['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1340]==prior and len(data['files'])==1351 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1340,'after':1351,'literal_raw_files':10,'derived_manifests':1,'preserved_prior_rows':True}))
