"""Register already-written RED copies after the list-schema preparation error."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path.cwd()
registry_path = root/'evidence/cloud/2026-10-07/RECEIPTS.json'
original = registry_path.read_bytes()
registry = json.loads(original)
before = deepcopy(registry['files'])
assert isinstance(before,list) and len(before) == 1135
folder = root/'evidence/cloud/2026-10-08/post83eadaa/observed-word-initial-red'
assert {p.name for p in folder.iterdir()} == {'result.json','stdout.txt','stderr.txt','tests.xml','MANIFEST.json'}
manifest_path = folder/'MANIFEST.json'
manifest = json.loads(manifest_path.read_bytes())
assert manifest['guard_id'] == '5617b376bbc74ca1bfbfa3ec308f9c6c'
assert manifest['cases'] == 16 and manifest['failures'] == manifest['passes'] == 8
for name in ('result.json','stdout.txt','stderr.txt','tests.xml'):
    raw = (folder/name).read_bytes()
    assert raw == (root/('.runtime/cloud-reports/observed-word-initial-red-'+name)).read_bytes()
    assert manifest['raw_files'][name] == {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
cases = list(ET.fromstring((folder/'tests.xml').read_bytes()).iter('testcase'))
assert len(cases) == 16 and sum(row.find('failure') is not None for row in cases) == 8
assert not any(row.find('error') is not None or row.find('skipped') is not None for row in cases)
guard = json.loads((folder/'result.json').read_bytes())
assert guard['status'] == 'failed' and guard['returncode'] == 1
archive = root/manifest['initial_freeze']['path']
raw = archive.read_bytes()
assert len(raw) == manifest['initial_freeze']['bytes']
assert hashlib.sha256(raw).hexdigest() == manifest['initial_freeze']['sha256']
manifest['registration_recovery'] = {
    'initial_helper':'.runtime/preserve_observed_word_initial_red.py',
    'outcome':'Literal copies and manifest written; list registry was mistaken for a mapping before any registry write.',
    'existing_five_files_verified_before_registration':True,
    'recovery_helper':'.runtime/register_preserved_observed_word_red.py'}
manifest_path.write_text(json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
paths = {row['tracked_path'] for row in before}
for path in sorted(folder.iterdir()):
    relative = path.relative_to(root).as_posix()
    assert relative not in paths
    raw = path.read_bytes()
    registry['files'].append({'tracked_path':relative,
        'original_local_path':str(Path(__file__).resolve()) if path.name == 'MANIFEST.json'
                              else str(root/('.runtime/cloud-reports/observed-word-initial-red-'+path.name)),
        'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
        **({'copy_kind':'explicitly_derived_manifest'} if path.name == 'MANIFEST.json' else {})})
assert registry['files'][:1135] == before and len(registry['files']) == 1140
assert registry_path.read_bytes() == original
registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'existing_five_registered':5,'registry_before':1135,'registry_after':1140,
                  'all_prior_rows_unchanged':True,'no_original_receipt_rewrite':True}))
