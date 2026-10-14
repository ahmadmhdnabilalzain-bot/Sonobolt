"""One-use literal preservation of the admitted first R3 control RED metadata."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

root = Path.cwd()
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root).decode().strip() == '3f82cb390244bbdb9b46a653d42b1264d72a2103'
registry_path = root / 'evidence/cloud/2026-10-07/RECEIPTS.json'
registry = json.loads(registry_path.read_bytes())
prior = deepcopy(registry['files'])
assert len(prior) == 1108 and 'second_chorus_initial_red_epoch' not in registry
review = subprocess.check_output([sys.executable, '-B', str(root / '.runtime/review_second_chorus_red.py')], cwd=root)
data = json.loads(review)
dest = root / 'evidence/cloud/2026-10-08/post3f82cb3/second-chorus-initial-red'
assert not dest.exists()
identities = {
    'result.json': (14939, 'a1d0751df37c0a876cf69a6c1552862de43dc9dfa64c08b17a6c4a97dcc11ee3'),
    'stdout.txt': (20518, '3e6987b9e8ec0a3ae13598f5ad8fa8249efb377a5f979108f13451f7cde3ebb5'),
    'stderr.txt': (0, 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
    'tests.xml': (23051, 'bfb8623879f75d5dda89a8a93cc4caa06facaff508ed9c419a9ee0ed70a78711')}
raw = {}
for name, expected in identities.items():
    source = root / ('.runtime/cloud-reports/second-chorus-initial-red-' + name)
    value = source.read_bytes()
    assert (len(value), hashlib.sha256(value).hexdigest()) == expected
    raw[name] = (value, source)
raw['ROOT-REVIEW.json'] = (review, root / '.runtime/review_second_chorus_red.py')
manifest = {
    'kind': 'literal_actual_red_receipts_with_explicit_derived_review',
    'guard_id': 'f35d3e98653644c9b93213725b272cf9',
    'admitted_source_packet': {'path': 'development/second-chorus-control-candidate/INITIAL-RED-FREEZE.json',
        'bytes': 22528, 'sha256': '5777b9f753eb90c40dfba87d8906859012d2ae25cf0f9ff875378792d6690633'},
    'local_preflight_identities': 146, 'remote_preflight_identities': 146,
    'remote_postflight_identities': 146, 'pre_post_errors': 0,
    'literal_copy_commands_exit_zero': 4, 'counts': {'collected': 19, 'failed': 8, 'passed': 11, 'errors': 0, 'skipped': 0},
    'guard_source_inventory_at_launch': 113,
    'guard_source_inventory_unchanged_field_present': False,
    'postflight_is_separate_root_command': True,
    'guard_stdout_terminal_digest_present': False,
    'scope': 'Two owned-composition controls and explicitly substituted pulse observations. Missing section planning and actual rendered intrusion checks reproduced. No model/chorus accuracy, Arabic, musical quality, public CLI or expert acceptance.',
    'files': {name: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(),
        'copy_kind': 'derived_review' if name == 'ROOT-REVIEW.json' else 'literal_original'}
        for name, (value, source) in raw.items()}}
raw['MANIFEST.json'] = ((json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode(), Path(__file__))
dest.mkdir(parents=True)
existing = {row['tracked_path'] for row in prior}
for name, (value, source) in raw.items():
    target = dest / name
    with target.open('xb') as stream:
        stream.write(value)
    assert target.read_bytes() == value
    relative = target.relative_to(root).as_posix()
    assert relative not in existing
    registry['files'].append({'tracked_path': relative, 'original_local_path': str(source),
        'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(),
        **({'copy_kind': 'explicitly_derived_review_or_manifest'} if name in ('ROOT-REVIEW.json', 'MANIFEST.json') else {})})
assert registry['files'][:1108] == prior and len(registry['files']) == 1114
registry['second_chorus_initial_red_epoch'] = {'guard_id': manifest['guard_id'], 'counts': manifest['counts'],
    'admitted_source_packet': manifest['admitted_source_packet'], 'receipt_count': 6, 'scope': manifest['scope']}
registry_path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print(json.dumps({'literal_receipts': 4, 'derived_records': 2, 'prior_rows_preserved': 1108, 'total_rows': 1114}))
