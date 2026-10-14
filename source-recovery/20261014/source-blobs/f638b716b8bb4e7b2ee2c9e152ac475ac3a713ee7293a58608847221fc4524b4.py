"""Read only selected status/budget fields; never emit lyrics or reference text."""
import json
from pathlib import Path
import sys

folder = Path('.runtime/verification')/('guarded-'+sys.argv[1])
guard = json.loads((folder/'result.json').read_bytes())
print(json.dumps({'guard':str(folder),'state':{key:guard.get(key) for key in
    ('status','returncode','error','elapsed_seconds','peak_process_tree_rss_mib')}}))
for path in sorted((folder/'worker/analysis').glob('automatic-map-*/result.json')):
    value = json.loads(path.read_bytes())
    print(json.dumps({'analysis':str(path),'status':value.get('status'),'error':value.get('error'),
        'branches':[{key:row.get(key) for key in ('name','status','timeout_seconds','elapsed_seconds')}
                    for row in value.get('branches',[])]}))
for path in (folder/'worker').glob('**/summary.json'):
    value = json.loads(path.read_bytes())
    print(json.dumps({'summary':str(path),'state':{key:value.get(key) for key in
         ('status','error','evaluations_completed','analysis_paths','prediction_references','scores')}}))
