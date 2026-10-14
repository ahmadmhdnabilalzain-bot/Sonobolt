"""One-use preservation of the separate actual three-case control gate."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path.cwd()
registry_path = root / 'evidence/cloud/2026-10-07/RECEIPTS.json'
registry = json.loads(registry_path.read_bytes())
assert len(registry['files']) == 1120 and 'second_chorus_core_three_epoch' not in registry
prior = list(registry['files'])
raw = {name: (root / ('.runtime/cloud-reports/second-chorus-core-three-' + name)).read_bytes()
       for name in ('result.json', 'stdout.txt', 'stderr.txt', 'tests.xml')}
guard = json.loads(raw['result.json'])
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
for name in ('stdout', 'stderr'):
    assert hashlib.sha256(raw[name+'.txt']).hexdigest() == guard[name+'_sha256']
cases = list(ET.fromstring(raw['tests.xml']).iter('testcase'))
assert len(cases) == 3 and all(not list(case) for case in cases)
assert {case.attrib['name'].split('[')[-1] for case in cases} == {'unsafe_source]', 'unsafe_return]', 'safe]'}
pins = json.loads((root / 'development/MUSIC-PLANNING-PRODUCTION-PINS.json').read_bytes())['files']
assert {name.removeprefix('/workspaces/djai-engine/'): sha for name, sha in guard['source_hashes_at_launch'].items()} == {
    name: row['sha256'] for name, row in pins.items() if name.startswith('src/djai/')}
manifest = {'kind': 'separate_actual_three_case_connected_control_gate',
    'guard_id': '1bb49fde252d4cf59c1de7d77df8998f', 'passed': 3, 'failed': 0, 'errors': 0, 'skipped': 0,
    'source_packet': {'path': 'development/second-chorus-control-candidate/CORE-THREE-FREEZE.json',
        'bytes': 29636, 'sha256': 'eb71c019df910ba1e4285a5b554aa4a4379f3a1be43e78468117807e4fea8aa8'},
    'preflight_and_separate_postflight_identities': 176, 'pre_post_errors': 0, 'literal_copies_exit_zero': 4,
    'guard': {key: guard[key] for key in ('status', 'returncode', 'source_inventory_unchanged', 'elapsed_seconds', 'peak_process_tree_rss_mib', 'limits')},
    'scope': 'Real private create_mix, original selector first, explicit test perturbation, real rendering and original audit. Two unsafe cases retract reached complete WAVs without complete notification; safe same-boundary case completes. Unsafe return also changes overlap. Separate from earlier19; no combined22 execution inferred. No chorus recognition, public CLI, Arabic or artistic qualification.',
    'files': {name: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} for name, value in raw.items()}}
raw['MANIFEST.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
dest = root / 'evidence/cloud/2026-10-08/post3f82cb3/second-chorus-core-three'
assert not dest.exists()
dest.mkdir()
for name, value in raw.items():
    target = dest / name
    with target.open('xb') as stream:
        stream.write(value)
    registry['files'].append({'tracked_path': target.relative_to(root).as_posix(),
        'original_local_path': str(Path(__file__) if name == 'MANIFEST.json' else root / ('.runtime/cloud-reports/second-chorus-core-three-' + name)),
        'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(),
        **({'copy_kind': 'explicitly_derived_manifest'} if name == 'MANIFEST.json' else {})})
assert registry['files'][:1120] == prior and len(registry['files']) == 1125
registry['second_chorus_core_three_epoch'] = {key: manifest[key] for key in ('guard_id', 'passed', 'source_packet', 'scope')}
registry_path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print(json.dumps({'new_receipts': 5, 'prior_rows_preserved': 1120, 'total_rows': 1125}))
