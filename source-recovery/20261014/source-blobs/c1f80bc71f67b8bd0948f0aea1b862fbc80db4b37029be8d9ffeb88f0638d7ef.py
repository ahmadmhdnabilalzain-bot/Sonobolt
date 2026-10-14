"""Read-only verification of partition receipts and exact JUnit coverage."""
from pathlib import Path
import json
import hashlib
import xml.etree.ElementTree as ET

root = Path('/tmp/djai-intro-candidate-qa-20261014')
plan = json.loads((root/'suite-partitions/PLAN.json').read_text())
results = json.loads((root/'suite-partitions/RESULTS.json').read_text())
assert results['status'] == 'all_partition_commands_passed'
assert plan['candidate_commit'] == 'ac8ccd3db2e05f7cd96a77cd52224bf923843c99'
assert hashlib.sha256((root/'SOURCE-FREEZE.json').read_bytes()).hexdigest() == plan['source_freeze_sha256']
rows = []
for entry in results['results']:
    guard = json.loads(Path(entry['guard_stdout']).read_text())
    assert guard['status'] == 'complete' and guard['returncode'] == 0
    assert guard['source_inventory_unchanged'] is True
    for name, expected in (('stdout.txt',guard['stdout_sha256']),('stderr.txt',guard['stderr_sha256'])):
        assert hashlib.sha256((Path(entry['guard_stdout']).parent/name).read_bytes()).hexdigest() == expected
    xml = root/'suite-partitions'/f"partition-{entry['partition']}.xml"
    suites = ET.parse(xml).getroot().findall('testsuite')
    counts = {key:sum(int(s.attrib.get(key,0)) for s in suites) for key in ('tests','failures','errors','skipped')}
    assert counts['tests'] == entry['expected_nodes']
    assert counts['errors'] == counts['failures'] == 0
    rows.append({'partition':entry['partition'], 'counts':counts, 'guard':guard,
                 'junit_sha256':hashlib.sha256(xml.read_bytes()).hexdigest()})
assert sum(r['counts']['tests'] for r in rows) == len(plan['collected_nodes'])
print(json.dumps({'commit':plan['candidate_commit'], 'collected':len(plan['collected_nodes']),
                  'counts':{key:sum(r['counts'][key] for r in rows) for key in rows[0]['counts']},
                  'guards':[{'partition':r['partition'],'counts':r['counts'],'junit_sha256':r['junit_sha256'],
                             'status':r['guard']['status'],'returncode':r['guard']['returncode'],
                             'source_inventory_unchanged':r['guard']['source_inventory_unchanged'],
                             'elapsed_seconds':r['guard']['elapsed_seconds']} for r in rows]}, indent=2))
