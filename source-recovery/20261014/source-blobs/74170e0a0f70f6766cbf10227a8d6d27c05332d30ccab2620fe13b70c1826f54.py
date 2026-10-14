"""Read retained JSON only for independent actual qualification design."""
import json
from pathlib import Path
C=Path('C:/Users/Opera/Projects/DJAI/.runtime/prepared-mix-connected110-stream-actual-9c848a203985436588c8700e8f371ed7/metadata')
guard=json.loads((C/'guard/result.json').read_bytes())
print(json.dumps({k:guard.get(k) for k in ('status','returncode','error','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','source_inventory_unchanged')},sort_keys=True))
for path in sorted((C/'jobs').glob('*/result.json')):
    core=json.loads(path.read_bytes())
    print(json.dumps({'member':path.relative_to(C).as_posix(),'core_keys':list(core),
        'status':core.get('status'),'completed_analyses':core.get('completed_analyses'),'error':core.get('error'),
        'failed_at_stage':core.get('failed_at_stage'),'output_directory':core.get('output_directory'),
        'planning':core.get('execution',{}).get('planning'),'render':core.get('render'),
        'prepared_entry_policy_keys':list(core.get('prepared_entry_policy',{}))},sort_keys=True))
print(json.dumps({'names':[p.relative_to(C).as_posix() for p in C.rglob('*') if p.is_file() and p.relative_to(C).as_posix().startswith(('decoder/','producer/','jobs/'))]}))
