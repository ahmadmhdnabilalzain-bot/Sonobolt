"""One-use failed public20 literal provenance archive, without acceptance claims."""
import hashlib,json
from pathlib import Path
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json';before=reg.read_bytes();data=json.loads(before);prior=data['files'][:]
assert len(prior)==1313
label='public20-paired-initial'
names=('result.json','stdout.txt','stderr.txt','evaluation.json','worker.log','worker-results.json')
raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in names}
guard=json.loads(raw['result.json']);evaluation=json.loads(raw['evaluation.json']);worker=json.loads(raw['worker-results.json'])
assert guard['output_directory'].endswith('guarded-91b4cf3a3ba64cb093d4836fb357db41')
assert guard['status']=='failed' and guard['returncode']==1 and evaluation['status']=='failed'
assert evaluation['cleanup']['cleanup_complete'] and not evaluation['cleanup']['remaining_observed_pids']
assert len(worker['cases'])==1 and worker['cases'][0]['status']=='failed'
assert worker['cases'][0]['failure_or_abstention']=={'type':'FatalAnalysisError','message':'Local worker aborted (WorkerResourceError): Worker exceeded its time budget.'}
folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
manifest={'schema':'failed-public20-paired-v1','guard_id':'91b4cf3a3ba64cb093d4836fb357db41','scope':'Actual unchanged public20 driver against current paired production failed at individual analysis worker time budget. No full20 render or acceptance. Wholeguard13.89985928s;258-member pre/postflight passed. Exact timed-out optional branch pending journal diagnosis.','successful_terminal_source_assertion':False,'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'packet_preflight_postflight':{'members':258,'errors':0},'environment_provenance':{'frozen_declared':{'PYTHONPATH':'src','PYTHONDONTWRITEBYTECODE':'1'},'additional_actual_root_fields':{'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','DJAI_TECHNIQUES_REAL':'1'},'impact':'Not assumed causal. No rewrite of original driver or protocol.'},'files':{}}
for n,value in raw.items():
 path=folder/f'{label}-{n}'
 with path.open('xb') as stream:stream.write(value)
 assert path.read_bytes()==value
 row={'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(root/'.runtime/cloud-reports'/path.name)}
 manifest['files'][path.name]=row;data['files'].append(row)
value=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();path=folder/'MANIFEST.json'
with path.open('xb') as stream:stream.write(value)
data['files'].append({'tracked_path':path.relative_to(root).as_posix(),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1313]==prior and len(data['files'])==1320 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1313,'after':1320,'literal_raw_files':6,'derived_manifests':1,'preserved_prior_rows':True}))
