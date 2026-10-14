"""Read small status/protocol journals only; no music/maps/model imports."""
import hashlib
import json
from pathlib import Path

root = Path.cwd()
driver = root/'development/public-twenty-current-candidate/verify_public_twenty.py'
sha = 'f7552f80f1552cb851eeafcfcb04ad413cdbec70f162770bf17c06b9488aaf1a'
assert hashlib.sha256(driver.read_bytes()).hexdigest() == sha
def read(path):
    assert path.stat().st_size <= 2*1024**2
    return json.loads(path.read_bytes())
guards = []
for path in (root/'.runtime/verification').glob('guarded-*/result.json'):
    value = read(path)
    if any(str(x).endswith('development/public-twenty-current-candidate/verify_public_twenty.py') for x in value.get('command',[])):
        guards.append((path.stat().st_mtime_ns,path,value))
assert guards
_,path,guard = max(guards,key=lambda row: row[0])
result = {'outer_guard': str(path), 'outer_status':guard['status'],
          'scope':'Read-only intermediate journals; no terminal acceptance inferred.'}
experiments = []
for protocol in (root/'benchmarks/autonomous-mix').glob('evaluation-*/protocol.json'):
    value = read(protocol)
    if value.get('code_hashes',{}).get(str(driver)) == sha:
        experiments.append((protocol.stat().st_mtime_ns,protocol,value))
if experiments:
    _,protocol,value = max(experiments,key=lambda row:row[0])
    assert len(value['cases']) == 1 and value['cases'][0]['case'] == '20-source'
    folder = protocol.parent
    status = read(folder/'results.json')
    assert status['protocol_sha256'] == hashlib.sha256(protocol.read_bytes()).hexdigest()
    result.update(experiment_directory=str(folder), experiment_status=status['status'], source_count=20,
        requested_frames=5312110)
    journals = list((folder/'cli-cases/20-source').glob('ui-job-*/controller-result.json'))
    if journals:
        journal = max(journals,key=lambda p:p.stat().st_mtime_ns)
        controller = read(journal)
        result['controller'] = {k:controller[k] for k in ('status','returncode','elapsed_seconds','peak_process_tree_rss_mib','error') if k in controller}
    results = list((folder/'cli-cases/20-source').glob('ui-job-*/worker/mix-job-*/analysis/automatic-map-*/result.json'))
    result['analysis_journals_observed'] = len(results)
    result['analysis_status_counts'] = {}
    for journal in results:
        name = read(journal)['status']
        result['analysis_status_counts'][name] = result['analysis_status_counts'].get(name,0)+1
print(json.dumps(result))
