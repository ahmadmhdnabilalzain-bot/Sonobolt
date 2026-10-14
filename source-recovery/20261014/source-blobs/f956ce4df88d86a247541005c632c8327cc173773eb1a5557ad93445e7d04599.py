"""Qualify literal cloud results only; never import project/numerical modules."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import xml.etree.ElementTree as ET

root = Path.cwd()
folder = root / '.runtime/cloud-reports'
prefix = 'ci-current-selector-contract-'
names = ['result.json', 'stdout.txt', 'stderr.txt', 'tests.xml']
buffers = {name: (folder / (prefix + name)).read_bytes() for name in names}
guard = json.loads(buffers['result.json'])
prior = json.loads((folder / 'ci-current-selector-core-first-result.json').read_bytes())
command = list(prior['command'])
command[command.index('--junitxml=.runtime/cloud-reports/ci-current-selector-core-tests.xml')] = '--junitxml=.runtime/cloud-reports/ci-current-selector-contract-tests.xml'
command[command.index('development/technique-integration-candidate/test_public_selection.py')] = 'development/ci-current-selector-contract-successor/test_public_selection.py'
assert guard['command'] == command
assert guard['status'] == 'complete' and guard['returncode'] == 0
assert guard['source_inventory_unchanged'] is True
assert guard['limits'] == {'process_tree_mib': 3072, 'available_floor_mib': 256, 'deadline_seconds': 600, 'minimum_launch_mib': 1536}
assert guard['source_hashes_at_launch'] == prior['source_hashes_at_launch']
assert len(guard['source_hashes_at_launch']) == 114
for name in ['stdout', 'stderr']:
    assert hashlib.sha256(buffers[name + '.txt']).hexdigest() == guard[name + '_sha256']
suites = list(ET.fromstring(buffers['tests.xml']).iter('testsuite'))
assert sum(int(s.attrib['tests']) for s in suites) == 63
assert all(int(s.attrib[key]) == 0 for s in suites for key in ['failures', 'errors', 'skipped'])
cases = list(ET.fromstring(buffers['tests.xml']).iter('testcase'))
original_cases = list(ET.fromstring((folder / 'ci-current-selector-core-first-tests.xml').read_bytes()).iter('testcase'))
assert len(cases) == 63 and Counter(c.attrib['name'] for c in cases) == Counter(c.attrib['name'] for c in original_cases)
assert all(not any(c.find(key) is not None for key in ['failure', 'error', 'skipped']) for c in cases)
assert '63 passed' in buffers['stdout.txt'].decode() and not buffers['stderr.txt']
receipt = {'status': 'qualified_actual63_source_epoch_unchanged', 'guard': guard['output_directory'], 'cases': 63, 'passed': 63, 'failed': 0, 'skipped': 0, 'errors': 0, 'outer_seconds': guard['elapsed_seconds'], 'peak_mib': guard['peak_process_tree_rss_mib'], 'command': command, 'raw_files': {'.runtime/cloud-reports/' + prefix + name: {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()} for name, value in buffers.items()}, 'scope': 'Staged exact core under explicit plugin and reviewed one-case A/B successor. Not integrated production or GitHub acceptance.'}
target = folder / 'ci-current-selector-contract-qualified.json'
with target.open('x', encoding='utf-8', newline='\n') as stream:
    json.dump(receipt, stream, indent=2, allow_nan=False)
    stream.write('\n')
print(json.dumps(receipt, allow_nan=False))
