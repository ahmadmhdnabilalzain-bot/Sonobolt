"""One-use literal preservation of the earned accepted-word projection gates."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path.cwd()
registry_path = root / 'evidence/cloud/2026-10-07/RECEIPTS.json'
registry = json.loads(registry_path.read_bytes())
assert len(registry['files']) == 1125 and 'accepted_word_projection_epoch' not in registry
prior = list(registry['files'])
destination = root / 'evidence/cloud/2026-10-08/post83eadaa/accepted-word-projection'
assert not destination.exists()
prepared = {}
for label, prefix, expected_failures, guard_id, freeze, freeze_bytes, freeze_sha, checked in [
    ('initial-red', 'accepted-word-initial-red-', 4, '02e912fabc5f4d8daa00bbc3c31d7e60', 'frozen-initial-red-epoch/RED-FREEZE.json', 21521, '07f061db8211c60c65fa05c5743f63ed835a8da68cb06a905fcbdea65d0c51fb', 136),
    ('fixed-green', 'accepted-word-fixed-green-', 0, 'cf0a9d8a6a7342e79e557566fdfcef3c', 'GREEN-FREEZE.json', 23509, '749b27568fd83f41663cb96743710974393dc4b5a01644b93fd246a789d473d8', 149)]:
    raw = {name: (root / '.runtime/cloud-reports' / (prefix + name)).read_bytes()
           for name in ('result.json', 'stdout.txt', 'stderr.txt', 'tests.xml')}
    guard = json.loads(raw['result.json'])
    cases = list(ET.fromstring(raw['tests.xml']).iter('testcase'))
    assert len(cases) == 10 and sum(case.find('failure') is not None for case in cases) == expected_failures
    assert all(case.find('error') is None and case.find('skipped') is None for case in cases)
    assert guard['returncode'] == (1 if expected_failures else 0)
    assert guard['status'] == ('failed' if expected_failures else 'complete')
    if not expected_failures:
        assert guard['source_inventory_unchanged'] is True
        for name in ('stdout', 'stderr'):
            assert hashlib.sha256(raw[name+'.txt']).hexdigest() == guard[name+'_sha256']
    source = root / 'development/accepted-word-projection-candidate' / freeze
    assert (source.stat().st_size, hashlib.sha256(source.read_bytes()).hexdigest()) == (freeze_bytes, freeze_sha)
    manifest = {'kind': 'literal_projection_gate_with_derived_manifest', 'guard_id': guard_id,
        'counts': {'collected': 10, 'failed': expected_failures, 'passed': 10-expected_failures, 'errors': 0, 'skipped': 0},
        'source_packet': {'path': source.relative_to(root).as_posix(), 'bytes': freeze_bytes, 'sha256': freeze_sha},
        'preflight_and_separate_postflight_identities': checked, 'pre_post_errors': 0, 'literal_copies_exit_zero': 4,
        'guard': {key: guard[key] for key in ('status', 'returncode', 'elapsed_seconds', 'peak_process_tree_rss_mib', 'limits')},
        'guard_final_source_assertion_present': 'source_inventory_unchanged' in guard,
        'scope': 'Genuine public report validation and cut evidence/query APIs on invented-token source-bound controls. Unaccepted-status words borrowing accepted coverage reproduced then repaired. No current lyric-worker rejection contamination, audio recognition, connected planner, phrase/chorus or artistic acceptance claim.',
        'files': {name: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} for name, value in raw.items()}}
    raw['MANIFEST.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    prepared[label] = (raw, prefix)
destination.mkdir(parents=True)
for label, (raw, prefix) in prepared.items():
    folder = destination / label
    folder.mkdir()
    for name, value in raw.items():
        path = folder / name
        with path.open('xb') as stream:
            stream.write(value)
        registry['files'].append({'tracked_path': path.relative_to(root).as_posix(),
            'original_local_path': str(Path(__file__) if name == 'MANIFEST.json' else root / '.runtime/cloud-reports' / (prefix+name)),
            'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(),
            **({'copy_kind': 'explicitly_derived_manifest'} if name == 'MANIFEST.json' else {})})
assert registry['files'][:1125] == prior and len(registry['files']) == 1135
registry['accepted_word_projection_epoch'] = {'initial_failed': 4, 'initial_controls': 6, 'fixed_passed': 10,
    'production_unchanged': True, 'connected_planner_gate_pending': True}
registry_path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print(json.dumps({'new_receipts': 10, 'prior_rows_preserved': 1125, 'total_rows': 1135}))
