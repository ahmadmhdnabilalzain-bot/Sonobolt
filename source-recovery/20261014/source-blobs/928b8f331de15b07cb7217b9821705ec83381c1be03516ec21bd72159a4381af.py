"""One-use preservation of the seven-case causal RED gate."""
from copy import deepcopy
import hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd(); regpath=root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before=regpath.read_bytes(); registry=json.loads(before); prior=deepcopy(registry['files']); assert len(prior)==1208
label='paired-word-overlap-initial-red'; folder=root/'evidence/cloud/2026-10-08/post04e30b0'/label
assert not folder.exists()
raw={name:(root/'.runtime/cloud-reports'/f'{label}-{name}').read_bytes() for name in ('result.json','stdout.txt','stderr.txt','tests.xml')}
guard=json.loads(raw['result.json']); assert guard['status']=='failed' and guard['returncode']==1
assert guard['output_directory'].endswith('guarded-6a5ff3d732074afe8b75535330c7561c')
assert 'source_inventory_unchanged' not in guard and 'stdout_sha256' not in guard and 'stderr_sha256' not in guard
cases=list(ET.fromstring(raw['tests.xml']).iter('testcase'))
expected={'test_connected_choice_reduces_strict_paired_union_on_feasible_original_pulses','test_positive_pair_outside_coverage_survives_unknown_observation','test_nonunit_tempo_uses_actual_integer_placement_and_native_projection','test_real_selector_geometry_intrusion_is_retracted_after_actual_render'}
assert len(cases)==7 and {c.attrib['name'] for c in cases if c.find('failure') is not None}==expected
assert not any(c.find(tag) is not None for c in cases for tag in ('error','skipped'))
assert raw['stderr.txt']==b'' and b'4 failed, 3 passed in 33.43s' in raw['stdout.txt']
pins=json.loads((root/'development/observed-word-fixture-compatibility/FULL-SUITE-COMPATIBILITY-PINS.json').read_bytes())['files']
assert {k.removeprefix('/workspaces/djai-engine/'):v for k,v in guard['source_hashes_at_launch'].items()}=={k:v['sha256'] for k,v in pins.items() if k.startswith('src/djai/')}
freeze=root/'development/paired-word-overlap-tests/INITIAL-RED-FREEZE.json'; frozen=freeze.read_bytes()
assert (len(frozen),hashlib.sha256(frozen).hexdigest())==(39631,'a8ea950afe1c4ed3c30ac2205751b6c321ac48e25e75d9e74b5c5ed6052d941c')
manifest={'schema':'paired-word-initial-causal-red-receipts-v1','guard_id':'6a5ff3d732074afe8b75535330c7561c',
    'counts':{'tests':7,'passed':3,'failures':4,'errors':0,'skipped':0},'junit_seconds':33.425,
    'guard_failed_exit_one':True,'guard_final_source_assertion_present':False,'guard_terminal_stream_digests_present':False,
    'guard_seconds':guard['elapsed_seconds'],'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],
    'separate_cloud_preflight_postflight':{'checked':254,'errors':0},'four_literal_transfers_actual_exit_zero':True,
    'source_packet':{'path':freeze.relative_to(root).as_posix(),'bytes':len(frozen),'sha256':hashlib.sha256(frozen).hexdigest(),'members':254},
    'scope':'Four intended feature failures after genuine planner/selector/render/core completion or audit reach; endpoint, one-sided and unknown-alternative controls pass. No collection/setup failures. The paired decision feature is missing; no candidate repair, musical recognition or artistic acceptance is established.',
    'failed_test_names':sorted(expected),'command':guard['command'],
    'files':{f'{label}-{name}':{'original_local_path':str(root/'.runtime/cloud-reports'/f'{label}-{name}'),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()} for name,value in raw.items()}}
folder.mkdir(parents=True,exist_ok=False)
for name,value in raw.items():
    destination=folder/f'{label}-{name}'
    with destination.open('xb') as stream: stream.write(value)
    registry['files'].append({'tracked_path':destination.relative_to(root).as_posix(),**manifest['files'][destination.name]})
value=(json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode(); destination=folder/'MANIFEST.json'
with destination.open('xb') as stream: stream.write(value)
registry['files'].append({'tracked_path':destination.relative_to(root).as_posix(),'original_local_path':str(Path(__file__).resolve()),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'copy_kind':'explicitly_derived_manifest'})
assert registry['files'][:1208]==prior and len(registry['files'])==1213
assert regpath.read_bytes()==before
regpath.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':5,'before':1208,'after':1213,'prior_rows_unchanged':True,'actual_feature_failures':4,'actual_controls_passed':3}))
