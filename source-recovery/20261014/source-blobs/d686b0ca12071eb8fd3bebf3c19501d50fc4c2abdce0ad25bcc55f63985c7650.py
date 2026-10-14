"""One-use literal preservation of the reached accepted-interval coverage RED."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path.cwd()
registry_path = root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before_raw = registry_path.read_bytes()
registry = json.loads(before_raw)
prior = deepcopy(registry['files'])
assert isinstance(prior,list) and len(prior) == 1145
folder = root/'evidence/cloud/2026-10-08/post83eadaa/observed-word-coverage-red'
assert not folder.exists()
raw = {name:(root/('.runtime/cloud-reports/observed-word-coverage-red-'+name)).read_bytes()
       for name in ('result.json','stdout.txt','stderr.txt','tests.xml')}
guard = json.loads(raw['result.json'])
assert guard['status'] == 'failed' and guard['returncode'] == 1
assert guard['output_directory'].endswith('guarded-28633b8cf3a445798829302da13b32b0')
assert guard['limits'] == {'process_tree_mib':3072,'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536}
assert 'source_inventory_unchanged' not in guard and 'stdout_sha256' not in guard
cases = list(ET.fromstring(raw['tests.xml']).iter('testcase'))
failed = [row for row in cases if row.find('failure') is not None]
assert len(cases) == 3 and len(failed) == 2
assert not any(row.find(key) is not None for row in cases for key in ('error','skipped'))
assert b'2 failed, 1 passed in 10.10s' in raw['stdout.txt'] and raw['stderr.txt'] == b''
freeze = root/'development/observed-word-unknown-coverage-candidate/frozen-initial-red-epoch/INITIAL-RED-FREEZE.json'
freeze_raw = freeze.read_bytes()
assert (len(freeze_raw),hashlib.sha256(freeze_raw).hexdigest()) == (31754,'1800767aa8935b8d15fa8cd0644cec7020fef934ea4a20d547f8d8ada049a744')
pins = json.loads((root/'development/MUSIC-PLANNING-PRODUCTION-PINS.json').read_bytes())['files']
launch = {name.removeprefix('/workspaces/djai-engine/'):value for name,value in guard['source_hashes_at_launch'].items()}
assert launch == {name:row['sha256'] for name,row in pins.items() if name.startswith('src/djai/')}
manifest = {'schema':'observed-word-coverage-red-literal-receipts-v1',
    'guard_id':'28633b8cf3a445798829302da13b32b0',
    'counts':{'tests':3,'failures':2,'passed':1,'errors':0,'skipped':0},
    'junit_seconds':10.097,'guard_seconds':guard['elapsed_seconds'],
    'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],
    'initial_source_packet':{'path':freeze.relative_to(root).as_posix(),'bytes':len(freeze_raw),
        'sha256':hashlib.sha256(freeze_raw).hexdigest(),'members':188},
    'separate_parent_preflight_and_postflight':{'checked':188,'errors':0},
    'four_literal_transfers_finished_exit_zero':True,
    'failed_guard_final_source_assertion_and_terminal_digests_present':False,
    'launch_production_core_digests_matched':len(launch),'command':guard['command'],
    'failure_attributions':[{'name':row.attrib['name'],'message':row.find('failure').attrib.get('message','')}
                            for row in failed],
    'scope':'Accepted positive interval outside declared coverage. Planner and real-core terminal defects reached; exact-endpoint control passed. No recognition accuracy, production activation or artistic acceptance.',
    'raw_files':{name:{'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}
                 for name,value in raw.items()}}
raw['MANIFEST.json'] = (json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
folder.mkdir(parents=True,exist_ok=False)
for name,value in raw.items():
    path = folder/name
    with path.open('xb') as stream:
        stream.write(value)
    registry['files'].append({'tracked_path':path.relative_to(root).as_posix(),
        'original_local_path':str(Path(__file__).resolve()) if name == 'MANIFEST.json'
                              else str(root/('.runtime/cloud-reports/observed-word-coverage-red-'+name)),
        'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),
        **({'copy_kind':'explicitly_derived_manifest'} if name == 'MANIFEST.json' else {})})
assert registry['files'][:1145] == prior and len(registry['files']) == 1150
assert registry_path.read_bytes() == before_raw
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'new_literal_and_derived':5,'registry_before':1145,'registry_after':1150,
                  'prior_rows_unchanged':True,'archived_initial_packet_bound':True}))
