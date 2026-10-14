"""One-use preservation of scoped unchanged16 GREEN, retaining its known corner."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path.cwd()
registry_path = root/'evidence/cloud/2026-10-07/RECEIPTS.json'
registry_raw = registry_path.read_bytes()
registry = json.loads(registry_raw)
prior = deepcopy(registry['files'])
assert len(prior) == 1140 and isinstance(prior,list)
destination = root/'evidence/cloud/2026-10-08/post83eadaa/observed-word-first-green'
assert not destination.exists()
raw = {name:(root/('.runtime/cloud-reports/observed-word-first-green-'+name)).read_bytes()
       for name in ('result.json','stdout.txt','stderr.txt','tests.xml')}
guard = json.loads(raw['result.json'])
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
assert guard['output_directory'].endswith('guarded-f79b24ad22fd4c64830dd70681e6bc2f')
for name in ('stdout','stderr'):
    assert hashlib.sha256(raw[name+'.txt']).hexdigest() == guard[name+'_sha256']
cases = list(ET.fromstring(raw['tests.xml']).iter('testcase'))
assert len(cases) == 16 and not any(c.find(k) is not None for c in cases for k in ('failure','error','skipped'))
assert b'16 passed in 17.62s' in raw['stdout.txt'] and raw['stderr.txt'] == b''
freeze = root/'development/observed-word-planner-candidate/GREEN-FREEZE.json'
contents = freeze.read_bytes()
assert (len(contents),hashlib.sha256(contents).hexdigest()) == (29705,'40b8480831706fabc0df708b35869edf855caeba87d63434a459437f8eccfd01')
manifest = {'schema':'observed-word-first-green-literal-receipts-v1',
    'guard_id':'f79b24ad22fd4c64830dd70681e6bc2f',
    'counts':{'tests':16,'passed':16,'failures':0,'errors':0,'skipped':0},
    'junit_seconds':17.617,'guard_seconds':guard['elapsed_seconds'],
    'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],
    'guard_complete_exit_zero_source_unchanged':True,
    'source_packet':{'path':freeze.relative_to(root).as_posix(),'bytes':len(contents),
                     'sha256':hashlib.sha256(contents).hexdigest(),'members':183},
    'separate_parent_preflight_and_postflight':{'checked':183,'errors':0},
    'four_literal_transfers_finished_exit_zero':True,'command':guard['command'],
    'known_unresolved_corner':'Accepted interval outside declared segment coverage produces public cut count=None. Current cut checks can miss it; separate causal regression required before integration.',
    'scope':'Scoped unchanged16 real analysis/selector/render/customer-core controls. No complete word protection, production activation, recognition accuracy, retained singing result or artistic acceptance.',
    'raw_files':{name:{'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}
                 for name,value in raw.items()}}
raw['MANIFEST.json'] = (json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
destination.mkdir(parents=True,exist_ok=False)
for name,value in raw.items():
    path = destination/name
    with path.open('xb') as stream:
        stream.write(value)
    registry['files'].append({'tracked_path':path.relative_to(root).as_posix(),
        'original_local_path':str(Path(__file__).resolve()) if name == 'MANIFEST.json'
                              else str(root/('.runtime/cloud-reports/observed-word-first-green-'+name)),
        'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),
        **({'copy_kind':'explicitly_derived_manifest'} if name == 'MANIFEST.json' else {})})
assert registry['files'][:1140] == prior and len(registry['files']) == 1145
assert registry_path.read_bytes() == registry_raw
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'new_literal_and_derived':5,'registry_before':1140,'registry_after':1145,
                  'all_prior_rows_unchanged':True,'unresolved_corner_explicit':True}))
