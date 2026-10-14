"""One-use literal preservation of the actual public twenty-source replay."""
import hashlib, json
from copy import deepcopy
from pathlib import Path
root = Path.cwd()
def sha(value): return hashlib.sha256(value).hexdigest()
registry_path=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before=registry_path.read_bytes(); registry=json.loads(before); prior=deepcopy(registry['files'])
assert len(prior)==1189
label='public-twenty-word-production'
folder=root/'evidence/cloud/2026-10-08/post4466c31'/label
assert not folder.exists()
names=('result.json','stdout.txt','stderr.txt','results.json','worker-results.json','protocol.json','cli-stdout.json','cli-stderr.txt')
raw={name:(root/'.runtime/cloud-reports'/f'{label}-{name}').read_bytes() for name in names}
guard=json.loads(raw['result.json']); result=json.loads(raw['results.json']); worker=json.loads(raw['worker-results.json']); protocol=json.loads(raw['protocol.json'])
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
assert guard['output_directory'].endswith('guarded-ca4742c56a3d49f8b687d7679be07445')
assert guard['stdout_sha256']==sha(raw['stdout.txt']) and guard['stderr_sha256']==sha(raw['stderr.txt'])
assert result['status']=='complete' and result['frozen_inputs_unchanged'] is True
assert result['protocol_sha256']==sha(raw['protocol.json']) and result['worker_results_sha256']==sha(raw['worker-results.json'])
assert result['cases']==worker['cases'] and len(result['cases'])==1
case=result['cases'][0]
assert case['case']=='20-source' and case['status']==case['validation_status']=='complete' and case['returncode']==0
assert case['requested_frames']==case['actual_frames']==5312110 and case['sample_rate_hz']==44100 and case['channels']==2
assert case['planned_source_count']==case['prepared_source_count']==len(case['actual_source_carrier_checks'])==20
assert case['stdout_sha256']==sha(raw['cli-stdout.json']) and case['stderr_sha256']==sha(raw['cli-stderr.txt'])
assert result['cleanup']['cleanup_complete'] is True and result['cleanup']['remaining_observed_pids']==[] and result['cleanup']['errors']==[]
pins=json.loads((root/'development/observed-word-fixture-compatibility/FULL-SUITE-COMPATIBILITY-PINS.json').read_bytes())['files']
assert {k.removeprefix('/workspaces/djai-engine/'):v for k,v in guard['source_hashes_at_launch'].items()}=={k:v['sha256'] for k,v in pins.items() if k.startswith('src/djai/')}
freeze=root/'development/public-twenty-word-production-candidate/CURRENT-FREEZE.json'; frozen=freeze.read_bytes()
assert (len(frozen),sha(frozen))==(27986,'76d9607a0a679f561b01f4208dae34f223d2342ef30268c994dac51d4f5a49af')
manifest={'schema':'actual-public-twenty-word-production-receipts-v1','guard_id':'ca4742c56a3d49f8b687d7679be07445',
    'guard_complete_exit_zero_source_unchanged':True,'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],
    'inner_driver_seconds':result['elapsed_seconds'],'inner_sampled_peak_tree_mib':result['peak_process_tree_rss_mib'],
    'counts':{'sources':20,'actual_carrier_checks':20,'requested_frames':5312110,'actual_frames':5312110},
    'source_packet':{'path':freeze.relative_to(root).as_posix(),'bytes':len(frozen),'sha256':sha(frozen),'members':143},
    'separate_cloud_preflight_postflight':{'checked':143,'errors':0,'independent_physical_byte_checker_passed':True},
    'eleven_source_and_eight_literal_receipt_transfers_actual_exit_zero':True,
    'sampled_process_cleanup':result['cleanup'],
    'scope':'Genuine public CLI/controller/worker/core using the same twenty owned synthetic regular-pulse carriers in original order. Exact output duration and source contribution checks. Partial music maps, unavailable model branches, estimated-word recognition accuracy, real-song/Arabic quality and artistic acceptance remain outside this synthetic software result.',
    'files':{f'{label}-{name}':{'original_local_path':str(root/'.runtime/cloud-reports'/f'{label}-{name}'),'bytes':len(value),'sha256':sha(value)} for name,value in raw.items()}}
folder.mkdir(parents=True,exist_ok=False)
for name,value in raw.items():
    destination=folder/f'{label}-{name}'
    with destination.open('xb') as stream: stream.write(value)
    registry['files'].append({'tracked_path':destination.relative_to(root).as_posix(),**manifest['files'][destination.name]})
value=(json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode(); destination=folder/'MANIFEST.json'
with destination.open('xb') as stream: stream.write(value)
registry['files'].append({'tracked_path':destination.relative_to(root).as_posix(),'original_local_path':str(Path(__file__).resolve()),'bytes':len(value),'sha256':sha(value),'copy_kind':'explicitly_derived_manifest'})
assert registry['files'][:1189]==prior and len(registry['files'])==1198
assert registry_path.read_bytes()==before
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':9,'before':1189,'after':1198,'prior_rows_unchanged':True,'manifest_bytes':len(value),'manifest_sha256':sha(value)}))
