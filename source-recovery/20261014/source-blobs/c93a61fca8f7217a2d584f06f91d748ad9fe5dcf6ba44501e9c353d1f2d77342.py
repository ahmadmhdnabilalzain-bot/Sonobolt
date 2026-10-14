from pathlib import Path
import json
import sys

root = Path('/workspaces/djai-engine/benchmarks/autonomous-mix')
experiment = root/sys.argv[1]
if experiment.parent != root:
    raise ValueError('Invalid experiment directory')
value = json.loads((experiment/'worker-results.json').read_text())
for case in value['cases']:
    print(json.dumps({key: case.get(key) for key in ('case','status','elapsed_seconds','failure_or_abstention')}, ensure_ascii=False))
    if case['status'] != 'complete':
        directory = experiment/'cli-cases'/case['case']
        for path in directory.rglob('result.json'):
            row = json.loads(path.read_text())
            if row.get('policy_version') == 'automatic-evidence-bridge-v1' and row.get('status') == 'failed':
                print(json.dumps({'manifest':str(path),'error':row.get('error'),'branches':[
                    {key: item.get(key) for key in ('name','status','timeout_seconds','elapsed_seconds','reason')}
                    for item in row['branches']]},ensure_ascii=False))
