"""One-use literal preservation of combined original16+corner3 GREEN."""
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
assert isinstance(prior,list) and len(prior) == 1150
folder = root/'evidence/cloud/2026-10-08/post83eadaa/observed-word-final-nineteen'
assert not folder.exists()
raw = {name:(root/('.runtime/cloud-reports/observed-word-final-nineteen-'+name)).read_bytes()
       for name in ('result.json','stdout.txt','stderr.txt','tests.xml')}
guard = json.loads(raw['result.json'])
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
assert guard['output_directory'].endswith('guarded-22b48d9b08b84e7892f3049700c0d28f')
for name in ('stdout','stderr'):
    assert hashlib.sha256(raw[name+'.txt']).hexdigest() == guard[name+'_sha256']
cases = list(ET.fromstring(raw['tests.xml']).iter('testcase'))
assert len(cases) == 19 and not any(row.find(key) is not None for row in cases for key in ('failure','error','skipped'))
assert b'19 passed in 26.06s' in raw['stdout.txt'] and raw['stderr.txt'] == b''
freeze = root/'development/observed-word-unknown-coverage-candidate/GREEN-FREEZE.json'
freeze_raw = freeze.read_bytes()
assert (len(freeze_raw),hashlib.sha256(freeze_raw).hexdigest()) == (38314,'ea7440e5e9b0d7fcb029dfaf3623a8ee4be9a9b945fd44acc2038d9444a5f90d')
manifest = {'schema':'observed-word-final-nineteen-literal-receipts-v1',
    'guard_id':'22b48d9b08b84e7892f3049700c0d28f',
    'counts':{'tests':19,'passed':19,'failures':0,'errors':0,'skipped':0},
    'junit_seconds':26.060,'guard_seconds':guard['elapsed_seconds'],
    'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],
    'guard_complete_exit_zero_source_unchanged':True,
    'source_packet':{'path':freeze.relative_to(root).as_posix(),'bytes':len(freeze_raw),
        'sha256':hashlib.sha256(freeze_raw).hexdigest(),'members':215},
    'separate_parent_preflight_and_postflight':{'checked':215,'errors':0},
    'four_literal_transfers_finished_exit_zero':True,'command':guard['command'],
    'test_subjects':'New private four-source family; only direct accepted-interval cut predicate and terminal comparison changed from first GREEN. Original16 byte-exact cloned tests plus unchanged corner3 function/assertion bodies.',
    'scope':'Combined controlled-evidence software GREEN. Public unknown/countNone remains unknown, exact endpoints stay valid. No production activation, transcript accuracy, real singing improvement or artistic acceptance.',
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
                              else str(root/('.runtime/cloud-reports/observed-word-final-nineteen-'+name)),
        'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),
        **({'copy_kind':'explicitly_derived_manifest'} if name == 'MANIFEST.json' else {})})
assert registry['files'][:1150] == prior and len(registry['files']) == 1155
assert registry_path.read_bytes() == before_raw
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'new_literal_and_derived':5,'registry_before':1150,'registry_after':1155,
                  'all_prior_rows_unchanged':True,'actual_combined_tests':19}))
