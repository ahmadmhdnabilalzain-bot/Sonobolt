"""Preserve the executed cleanup packet byte-exact; no removal operations."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root/'.runtime/cleanup-post79a8b83-preparation'
destination = root/'evidence/cleanup/post79a8b83'
run = '2163e01877844d7db635805d3a1eeec6'
freeze = source/'EXECUTION-FREEZE.json'
raw = freeze.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (1871, 'ccf1f7fb7cc427a518b798e53902a6877b857f2c7e7cf5a952d80e9be33e7727')
declared = json.loads(raw)['files']
names = list(declared) + ['EXECUTION-FREEZE.json', 'preflight-'+run+'.json',
                        'ledger-'+run+'.jsonl', 'result-'+run+'.json',
                        'independent-postflight.json']
assert len(names) == len(set(names)) == 14
result = json.loads((source/('result-'+run+'.json')).read_bytes())
assert result['status'] == 'complete_126_files_removed_archives_and_retained_verified'
assert result['removed_file_count'] == 126 and result['removed_logical_bytes'] == 831941
assert result['directory_removal_count'] == 0 and not result['error'] and not result['postcheck_error']
assert not destination.exists()
destination.mkdir()
records = []
for name in names:
    path = source/name
    assert path.is_file() and not path.is_symlink() and path.stat().st_size < 2*1024*1024
    contents = path.read_bytes()
    identity = {'bytes': len(contents), 'sha256': hashlib.sha256(contents).hexdigest()}
    if name in declared:
        assert identity == declared[name]
    with (destination/name).open('xb') as output:
        output.write(contents)
    assert (destination/name).read_bytes() == path.read_bytes() == contents
    records.append({'file': name, **identity})
(destination/'MANIFEST.json').write_text(json.dumps({
    'status': 'historical_completed_cleanup_exact_metadata_copies',
    'publication_commit_at_removal': result['publication_commit'], 'run_id': run,
    'removed_files': 126, 'removed_logical_bytes': 831941, 'removed_directories': 0,
    'cumulative_files': 1120, 'cumulative_logical_bytes': 209180569,
    'records': records,
    'limits': 'Logical byte accounting; no physical disk-free, exhaustive filesystem, open-handle, model/environment leaf or product-readiness claim.'
}, indent=2)+'\n', encoding='utf-8')
(destination/'ARCHIVE-NOTE.md').write_text(
    '# Completed sixth local cleanup\n\n'
    'The native executor completed once with exit 0. An independent postflight verified all 126 originals absent, '
    'their working/index/published archives exact, and 56 retained physical/hash authorities unchanged. '
    'Zero directories were removed. The total across six cleanups is 1,120 files / 209,180,569 logical bytes.\n\n'
    'These are exact historical execution and verification records. Do not replay the executor, its allowlist or '
    'its old source pins: the targets are already absent. Paths and physical identities describe the original '
    'Windows epoch. Later authorized test edits do not alter the completed cleanup snapshot. All originals, '
    'music, models, environments, current pilot and unpublished work were excluded.\n\n'
    'GitHub publication covered source and metadata. This operation does not establish music understanding, '
    'artistic quality or preserved model/environment leaf bytes.\n', encoding='utf-8')
print(json.dumps({'exact_records': len(records), 'removed_files': 126,
                  'removed_logical_bytes': 831941, 'cumulative_files': 1120,
                  'cumulative_logical_bytes': 209180569}))
