import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

base = Path('.runtime/cloud-reports')
rows = {}
for role in ('result.json', 'stdout.txt', 'stderr.txt', 'tests.xml'):
    raw = (base / ('ci-current-selector-contract-' + role)).read_bytes()
    rows[role] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
guard = json.loads((base / 'ci-current-selector-contract-result.json').read_bytes())
xml = ET.parse(base / 'ci-current-selector-contract-tests.xml')
suites = [x.attrib for x in xml.iter('testsuite')]
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
assert guard['stdout_sha256'] == rows['stdout.txt']['sha256']
assert guard['stderr_sha256'] == rows['stderr.txt']['sha256']
assert sum(int(s['tests']) for s in suites) == 63
assert all(int(s[k]) == 0 for s in suites for k in ('failures', 'errors', 'skipped'))
cases = list(xml.iter('testcase'))
authority = [case.get('name') for case in cases if 'test_selector_authority' in case.get('classname', '')]
assert len(authority) == 4
contract = [case for case in cases if 'context_free_public_library' in case.get('name', '')]
assert len(contract) == 1 and len(contract[0]) == 0
paired = [case for case in cases if case.get('classname', '').endswith('.test_paired_word_overlap')]
assert len(paired) == 7
print(json.dumps({'rows': rows, 'suites': suites, 'status': guard['status'],
                  'source_inventory_unchanged': guard['source_inventory_unchanged'],
                  'elapsed_seconds': guard['elapsed_seconds'],
                  'peak_process_tree_rss_mib': guard['peak_process_tree_rss_mib'],
                  'four_authority_case_names': authority,
                  'context_free_contract_cases': len(contract), 'paired_cases': len(paired),
                  'scope': 'Literal controlled63 candidate epoch, not integrated production or model quality.'}))
