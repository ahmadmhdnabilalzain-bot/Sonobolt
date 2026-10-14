"""One-use preservation of the actual focused compatibility PASS."""
import hashlib, json
from copy import deepcopy
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path.cwd()
registry_path = root/'evidence/cloud/2026-10-07/RECEIPTS.json'
before = registry_path.read_bytes()
registry = json.loads(before)
prior = deepcopy(registry['files'])
assert len(prior) == 1179
label = 'observed-word-fixture-compatibility'
folder = root/'evidence/cloud/2026-10-08/post4466c31'/label
assert not folder.exists()
raw = {name:(root/'.runtime/cloud-reports'/f'{label}-{name}').read_bytes()
       for name in ('result.json','stdout.txt','stderr.txt','tests.xml')}
guard = json.loads(raw['result.json'])
assert guard['status'] == 'complete' and guard['returncode'] == 0
assert guard['source_inventory_unchanged'] is True
assert guard['output_directory'].endswith('guarded-136dc511bcf944eb8aacaee2a3362e52')
for stream in ('stdout','stderr'):
    assert hashlib.sha256(raw[stream+'.txt']).hexdigest() == guard[stream+'_sha256']
cases = list(ET.fromstring(raw['tests.xml']).iter('testcase'))
assert len(cases) == 149 and not any(c.find(tag) is not None for c in cases for tag in ('failure','error','skipped'))
pinpath = root/'development/observed-word-fixture-compatibility/FULL-SUITE-COMPATIBILITY-PINS.json'
pinsraw = pinpath.read_bytes()
assert (len(pinsraw), hashlib.sha256(pinsraw).hexdigest()) == (37734,'d97b16f62746b85fb0bc29a09aaed609324801cacdb5e2455a72eccbd4ccad42')
pins = json.loads(pinsraw)['files']
core = {k:v['sha256'] for k,v in pins.items() if k.startswith('src/djai/')}
assert len(core) == 114
assert {k.removeprefix('/workspaces/djai-engine/'):v for k,v in guard['source_hashes_at_launch'].items()} == core
for name,row in pins.items():
    value = (root/name).read_bytes()
    assert (len(value),hashlib.sha256(value).hexdigest()) == (row['bytes'],row['sha256'])
manifest = {'schema':'focused-fixture-compatibility-receipts-v1','guard_id':'136dc511bcf944eb8aacaee2a3362e52',
    'counts':{'tests':149,'passed':149,'failures':0,'errors':0,'skipped':0},
    'guard_complete_exit_zero_source_unchanged':True,'guard_seconds':guard['elapsed_seconds'],
    'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],
    'source_packet':{'path':pinpath.relative_to(root).as_posix(),'bytes':len(pinsraw),'sha256':hashlib.sha256(pinsraw).hexdigest(),'members':240},
    'separate_cloud_preflight_postflight':{'fixture_packet_checked':20,'full_source_checked':240,'errors':0},
    'four_literal_transfers_actual_exit_zero':True,
    'scope':'Six existing test modules with genuine observed-word plan and terminal audit. All original assertions retained; four fixture constructors updated. Full suite, public 20-track replay and artistic acceptance remain separate.',
    'command':guard['command'],
    'files':{f'{label}-{name}':{'original_local_path':str(root/'.runtime/cloud-reports'/f'{label}-{name}'),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()} for name,value in raw.items()}}
folder.mkdir(parents=True,exist_ok=False)
for name,value in raw.items():
    destination = folder/f'{label}-{name}'
    with destination.open('xb') as stream: stream.write(value)
    row = manifest['files'][destination.name]
    registry['files'].append({'tracked_path':destination.relative_to(root).as_posix(),**row})
value = (json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
destination = folder/'MANIFEST.json'
with destination.open('xb') as stream: stream.write(value)
registry['files'].append({'tracked_path':destination.relative_to(root).as_posix(),'original_local_path':str(Path(__file__).resolve()),'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest(),'copy_kind':'explicitly_derived_manifest'})
assert registry['files'][:1179] == prior and len(registry['files']) == 1184
assert registry_path.read_bytes() == before
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'registered':5,'before':1179,'after':1184,'prior_rows_unchanged':True,'manifest_bytes':len(value),'manifest_sha256':hashlib.sha256(value).hexdigest(),'guard_seconds':guard['elapsed_seconds']}))
