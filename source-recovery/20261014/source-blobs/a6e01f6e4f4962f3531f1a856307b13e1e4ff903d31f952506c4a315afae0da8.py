"""One-use literal public20 and private ten-case gate preservation."""
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as E
root=Path.cwd();reg=root/'evidence/cloud/2026-10-07/RECEIPTS.json';before=reg.read_bytes();data=json.loads(before);prior=data['files'][:]
assert len(prior)==1375
def identity(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
pins=json.loads((root/'.runtime/cloud-reports/hdemucs-admission-integrated-cloud-pins.json').read_bytes())
source={'/workspaces/djai-engine/'+n:r['sha256'] for n,r in pins['files'].items() if n.startswith('src/djai/')};assert len(source)==114
specs=[('public-twenty-stems-admission','d821d114d1b24114bf5104e6f175947b',267,('result.json','stdout.txt','stderr.txt','evaluation.json','worker.json','mix.json','cli.json','controller.json','launch.json'),'Same original twenty synthetic carriers, original120.456s public CLI/controller/core path. All20 prepared/planned and independently present in5312110-frame44.1kHz stereo export, one constant gain, observed PID/birth cleanup complete. Partial analyses and deferred branches remain explicit. This is technical customer-route verification, not natural-song expert DJ, learned bar/no-intro or vocal-removal acceptance.'),
('generated-intro-connected-post-floor','7e0b877caff84414a655a10d4ae2a5e5',293,('result.json','stdout.txt','stderr.txt','tests.xml'),'Fresh same unchanged ten private connected controls against current114 production/124 tests. Genuine six-channel shared native events, strict pitch/pulse/whole-output bass-EQ/fade PCM and terminal mutation/retraction controls; discovery/stems are controlled test evidence. No learned eligibility, public intro activation or artistic acceptance.'),
('real-separation-adapter','127f86dce2d74c16bfb9c7335d70054b',133,('result.json','stdout.txt','stderr.txt','tests.xml'),'Ten real-manifest structural controls through genuine automatic closure/from_launch/stems_worker FFmpeg/chunk/FLOAT output/binder/consumer PCM. Explicit tiny learned callable and in-process supervision schema fixture; not actual trained HDEMUCS inference, child-process cleanup, natural vocal-removal quality or intro eligibility.')]
for label,gid,members,names,scope in specs:
 raw={n:(root/'.runtime/cloud-reports'/f'{label}-{n}').read_bytes() for n in names};guard=json.loads(raw['result.json'])
 assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] and guard['source_hashes_at_launch']==source and guard['output_directory'].endswith('guarded-'+gid)
 for n in ('stdout.txt','stderr.txt'):assert identity(raw[n])['sha256']==guard[n.replace('.txt','_sha256')]
 manifest={'schema':'closed-post-floor-customer-gate-v1','guard_id':gid,'scope':scope,'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],'successful_terminal_source_assertion':True,'packet_preflight_postflight':{'members':members,'errors':0},'files':{}}
 if 'tests.xml' in raw:
  cases=list(E.fromstring(raw['tests.xml']).iter('testcase'));assert len(cases)==10 and not any(c.find(k) is not None for c in cases for k in ('failure','error','skipped'));manifest['actual_tests']={'collected':10,'passed':10,'failures':0,'errors':0,'skipped':0}
 else:
  evaluation=json.loads(raw['evaluation.json']);assert evaluation['status']=='complete' and evaluation['frozen_inputs_unchanged'] and len(evaluation['cases'])==1
  case=evaluation['cases'][0];assert case['status']==case['validation_status']=='complete' and case['requested_frames']==case['actual_frames']==5312110 and case['planned_source_count']==case['prepared_source_count']==20 and case['gain_application_count']==1 and case['sample_rate_hz']==44100 and case['channels']==2 and len(case['actual_source_carrier_checks'])==20
  assert identity(raw['worker.json'])['sha256']==evaluation['worker_results_sha256']
  for n,key in [('mix.json','manifest_sha256'),('cli.json','stdout_sha256')]:assert identity(raw[n])['sha256']==case[key]
  for n,key in [('controller.json','controller_manifest_sha256'),('launch.json','worker_launch_sha256')]:assert identity(raw[n])['sha256']==case['public_execution'][key]
  assert evaluation['cleanup']['cleanup_complete'] and not evaluation['cleanup']['remaining_observed_pids'] and not evaluation['cleanup']['errors']
  manifest['public_result']={'requested_frames':5312110,'actual_frames':5312110,'sample_rate_hz':44100,'channels':2,'prepared_source_count':20,'planned_source_count':20,'actual_carrier_checks':20,'gain_application_count':1,'observed_cleanup_count':evaluation['cleanup']['observed_process_count'],'observed_cleanup_remaining':0,'environment_fields':{'PYTHONPATH':'src','PYTHONDONTWRITEBYTECODE':'1'},'prior_extra_fields_explicitly_unset':['HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','DJAI_TECHNIQUES_REAL']}
 folder=root/'evidence/cloud/2026-10-09/post524b1de'/label;folder.mkdir(exist_ok=False)
 for n,b in raw.items():
  p=folder/f'{label}-{n}'
  with p.open('xb') as f:f.write(b)
  assert p.read_bytes()==b
  row={'tracked_path':p.relative_to(root).as_posix(),**identity(b),'original_local_path':str(root/'.runtime/cloud-reports'/p.name)};data['files'].append(row);manifest['files'][p.name]=row
 b=(json.dumps(manifest,indent=2,allow_nan=False)+'\n').encode();p=folder/'MANIFEST.json'
 with p.open('xb') as f:f.write(b)
 assert p.read_bytes()==b
 data['files'].append({'tracked_path':p.relative_to(root).as_posix(),**identity(b),'original_local_path':str(Path(__file__).resolve()),'copy_kind':'explicitly_derived_manifest'})
assert data['files'][:1375]==prior and len(data['files'])==1395 and reg.read_bytes()==before
reg.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'before':1375,'after':1395,'literal_raw_files':17,'derived_manifests':3,'preserved_prior_rows':True}))
