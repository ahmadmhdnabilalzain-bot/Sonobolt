"""Read-only stdlib association review of the actual first chorus control RED."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path.cwd()
prefix = root / '.runtime/cloud-reports/second-chorus-initial-red-'
paths = {name: Path(str(prefix) + suffix) for name, suffix in {
    'guard': 'result.json', 'stdout': 'stdout.txt', 'stderr': 'stderr.txt',
    'xml': 'tests.xml'}.items()}
raw = {name: path.read_bytes() for name, path in paths.items()}
guard = json.loads(raw['guard'])
pins = json.loads((root / 'development/MUSIC-PLANNING-PRODUCTION-PINS.json').read_bytes())['files']
assert guard['status'] == 'failed' and guard['returncode'] == 1
assert guard['limits'] == {'process_tree_mib': 3072, 'available_floor_mib': 256,
                         'deadline_seconds': 600, 'minimum_launch_mib': 1536}
source = {name.removeprefix('/workspaces/djai-engine/'): value
          for name, value in guard['source_hashes_at_launch'].items()}
assert len(source) == 113
assert source == {name: row['sha256'] for name, row in pins.items()
                  if name.startswith('src/djai/')}
tree = ET.fromstring(raw['xml'])
cases = list(tree.iter('testcase'))
failures = [case for case in cases if case.find('failure') is not None]
errors = [case for case in cases if case.find('error') is not None]
skips = [case for case in cases if case.find('skipped') is not None]
assert (len(cases), len(failures), len(errors), len(skips)) == (19, 8, 0, 0)
assert raw['stderr'] == b''
assert b'8 failed, 11 passed' in raw['stdout']
assert guard['peak_process_tree_rss_mib'] <= 3072 and guard['elapsed_seconds'] < 600
print(json.dumps({
    'kind': 'literal_red_metadata_association_review',
    'test_count': 19, 'failures': 8, 'passes': 11, 'errors': 0, 'skips': 0,
    'launch_source_hashes_matched': 113,
    'post_run_source_epoch': 'separately passed original146 remote freeze check',
    'guard_elapsed_seconds': guard['elapsed_seconds'],
    'peak_sampled_tree_mib': guard['peak_process_tree_rss_mib'],
    'guard_terminal_stdout_hash_present': 'stdout_sha256' in guard,
    'raw_identities': {name: {'path': str(paths[name]), 'bytes': len(value),
        'sha256': hashlib.sha256(value).hexdigest()} for name, value in raw.items()},
    'failures_at_assertions': [{'name': case.attrib['name'],
        'message': case.find('failure').attrib.get('message', '')} for case in failures],
    'scope': 'owned functional controls only; no musical recognition or quality claim'
}, indent=2))
