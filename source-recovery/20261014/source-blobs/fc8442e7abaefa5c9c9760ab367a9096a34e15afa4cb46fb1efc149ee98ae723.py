"""One-use preservation of the fixed R3 GREEN and immutable RED location."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

root = Path.cwd()
registry_path = root / 'evidence/cloud/2026-10-07/RECEIPTS.json'
registry = json.loads(registry_path.read_bytes())
assert len(registry['files']) == 1114 and 'second_chorus_fixed_green_epoch' not in registry
published = json.loads(subprocess.check_output(['git', 'show', 'HEAD:evidence/cloud/2026-10-07/RECEIPTS.json'], cwd=root))
assert len(published['files']) == 1108 and registry['files'][:1108] == published['files']
archive = root / 'development/second-chorus-control-candidate/frozen-initial-red-epoch/INITIAL-RED-FREEZE.json'
assert (archive.stat().st_size, hashlib.sha256(archive.read_bytes()).hexdigest()) == (22528, '5777b9f753eb90c40dfba87d8906859012d2ae25cf0f9ff875378792d6690633')
for name, row in json.loads(archive.read_bytes())['files'].items():
    value = (archive.parent / name).read_bytes()
    assert (len(value), hashlib.sha256(value).hexdigest()) == (row['bytes'], row['sha256'])
red_manifest_path = root / 'evidence/cloud/2026-10-08/post3f82cb3/second-chorus-initial-red/MANIFEST.json'
red_manifest = json.loads(red_manifest_path.read_bytes())
red_manifest['immutable_preserved_source_packet'] = {'path': archive.relative_to(root).as_posix(),
    'bytes': archive.stat().st_size, 'sha256': hashlib.sha256(archive.read_bytes()).hexdigest()}
red_manifest_path.write_text(json.dumps(red_manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')
red_row = next(row for row in registry['files'][1108:] if row['tracked_path'] == red_manifest_path.relative_to(root).as_posix())
red_row.update(bytes=red_manifest_path.stat().st_size, sha256=hashlib.sha256(red_manifest_path.read_bytes()).hexdigest())
prior = deepcopy(registry['files'])
identities = {
    'result.json': (15065, '96249118b4cb8b0a88717d471c90058a610fb8f02ce005084de65b53cb44ecb9'),
    'stdout.txt': (209, '14cb32fbb357fba5428e53e9946edafb65353ab53751c9cdfa4dd5b7d3849a4d'),
    'stderr.txt': (0, 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
    'tests.xml': (3645, '7d274023fb338d71494d1cc45cc594cf18a5e90c6aeefd48951f1110bbdd7710')}
raw = {}
for name, expected in identities.items():
    path = root / ('.runtime/cloud-reports/second-chorus-fixed-green-' + name)
    value = path.read_bytes()
    assert (len(value), hashlib.sha256(value).hexdigest()) == expected
    raw[name] = (value, path)
guard = json.loads(raw['result.json'][0])
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
for name in ('stdout', 'stderr'):
    assert hashlib.sha256(raw[name+'.txt'][0]).hexdigest() == guard[name+'_sha256']
cases = list(ET.fromstring(raw['tests.xml'][0]).iter('testcase'))
assert len(cases) == 19 and all(not list(case) for case in cases)
manifest = {'kind': 'literal_fixed_nineteen_green_receipts', 'guard_id': '4cb8990b4a044b56952679b0f336341a',
    'source_freeze': {'path': 'development/second-chorus-control-candidate/SOURCE-GREEN-FREEZE.json',
        'bytes': 26478, 'sha256': 'e7b2e1a55445872a85c3f5b4f291ed28f7884f23be2b95c297c1102947b9c0d7'},
    'preflight_and_separate_postflight': {'identities_each': 170, 'errors_each': 0},
    'literal_retrievals_exit_zero': 4,
    'counts': {'passed': 19, 'failed': 0, 'errors': 0, 'skipped': 0},
    'guard': {key: guard[key] for key in ('status', 'returncode', 'source_inventory_unchanged', 'elapsed_seconds', 'peak_process_tree_rss_mib', 'limits')},
    'reached_scope': 'Durable real library publication and late-reference callback output retraction, plus direct actual rendered intrusion audits. Known composition controls and explicit rhythm substitution only.',
    'not_verified': 'Production chorus recognition, public CLI instruction execution, Arabic musical accuracy and expert artistic performance.',
    'files': {name: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} for name, (value, path) in raw.items()}}
review = {'kind': 'derived_green_association_review', 'test_names': [case.attrib['name'] for case in cases],
    'source_test_bodies_unchanged_from_initial_red': True, 'independent_peer_review_confirmed': True,
    'original_red_late_callback_reached': False, 'green_late_callback_reached': True,
    'scope': manifest['reached_scope'], 'limitations': manifest['not_verified']}
for name, value in [('MANIFEST.json', manifest), ('ROOT-REVIEW.json', review)]:
    raw[name] = ((json.dumps(value, indent=2, sort_keys=True) + '\n').encode(), Path(__file__))
dest = root / 'evidence/cloud/2026-10-08/post3f82cb3/second-chorus-fixed-green'
assert not dest.exists()
dest.mkdir()
for name, (value, path) in raw.items():
    target = dest / name
    with target.open('xb') as stream:
        stream.write(value)
    registry['files'].append({'tracked_path': target.relative_to(root).as_posix(), 'original_local_path': str(path),
        'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(),
        **({'copy_kind': 'explicitly_derived_review_or_manifest'} if name in ('MANIFEST.json', 'ROOT-REVIEW.json') else {})})
assert registry['files'][:1114] == prior and len(registry['files']) == 1120
registry['second_chorus_fixed_green_epoch'] = {key: manifest[key] for key in ('guard_id', 'counts', 'source_freeze', 'reached_scope', 'not_verified')}
registry_path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print(json.dumps({'literal_receipts': 4, 'derived_records': 2, 'prior_published_rows_unchanged': 1108, 'total_rows': 1120}))
