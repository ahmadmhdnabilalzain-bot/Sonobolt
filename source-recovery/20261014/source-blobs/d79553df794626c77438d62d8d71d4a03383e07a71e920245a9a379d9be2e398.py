from pathlib import Path
import hashlib
import json
import xml.etree.ElementTree as ET

root = Path.cwd()
prefix = root / '.runtime/cloud-reports/ci-veracity-current-'
files = {name: Path(str(prefix) + name).read_bytes() for name in ('result.json', 'stdout.txt', 'stderr.txt', 'tests.xml')}
guard = json.loads(files['result.json'])
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged']
assert guard['output_directory'].endswith('guarded-43db88e7136044b39dbaeefcc81d2e65')
assert guard['limits'] == {'process_tree_mib': 3072, 'available_floor_mib': 256, 'deadline_seconds': 600, 'minimum_launch_mib': 1536}
for name in ('stdout', 'stderr'):
    assert hashlib.sha256(files[name + '.txt']).hexdigest() == guard[name + '_sha256']
capture = json.loads((root / '.runtime/HDEMUCS-ADMISSION-INTEGRATED-PINS.json').read_bytes())
expected = {'/workspaces/djai-engine/' + name: row['sha256'] for name, row in capture['files'].items() if name.startswith('src/djai/')}
assert len(expected) == 114 and guard['source_hashes_at_launch'] == expected
cases = list(ET.fromstring(files['tests.xml']).iter('testcase'))
assert len(cases) == 41
assert not any(case.find(name) is not None for case in cases for name in ('failure', 'error'))
skipped = [case for case in cases if case.find('skipped') is not None]
assert len(skipped) == 1 and skipped[0].get('name') == 'test_installed_original_checkpoint_loads_restricted_cpu'
assert 'Explicitly installed original checkpoint unavailable' in skipped[0].find('skipped').get('message')
required = ('test_synthetic_source_operation_parity_and_unused_bias', 'test_restricted_loader_rejects_unexpected_global',
            'test_voice_probe_accepts_same_native_clock_and_retains_canonical_geometry',
            'test_voice_probe_keeps_original20ms_canonical_bound',
            'test_voice_worker_consumes_shared_clock_once_and_retains_original_evidence')
for name in required:
    matched = [case for case in cases if case.get('name') == name]
    assert len(matched) == 1 and not any(matched[0].find(tag) is not None for tag in ('failure', 'error', 'skipped'))
review = {'schema': 'ci-veracity-current-software-qualified-v1', 'guard': '43db88e7136044b39dbaeefcc81d2e65',
          'collected': 41, 'passed': 40, 'skipped': 1, 'failed': 0, 'errors': 0,
          'skip_reason': 'Original HTDemucs checkpoint unavailable; no actual checkpoint loading claimed.',
          'required_previous_skip_and_software_cases_passed': list(required),
          'outer_seconds': guard['elapsed_seconds'], 'sampled_peak_tree_mib': guard['peak_process_tree_rss_mib'],
          'source_count': 114, 'source_packet_preflight_and_postflight': {'members': 246, 'errors': 0},
          'files': {name: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} for name, raw in files.items()},
          'claim_boundary': 'Actual cloud CPU software with source-only parity fixture; no GitHub successor head CI yet, no learned-model musical accuracy.'}
payload = (json.dumps(review, indent=2, allow_nan=False) + '\n').encode()
with (root / '.runtime/cloud-reports/ci-veracity-current-qualified.json').open('xb') as stream:
    stream.write(payload)
print(json.dumps(review))
