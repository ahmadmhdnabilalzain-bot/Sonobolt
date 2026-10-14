import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent
p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json';body=p.read_bytes();value=json.loads(body)
if value['current_numerical_job']['status']!='CLOSED1':raise ValueError('previous failed attempt must be closed')
with (root/'.runtime/checkpoint-before-snapshot268-running.json').open('xb') as f:f.write(body)
selection=json.loads((root/'.runtime/adjacent-set-snapshot-scratch-selection.json').read_bytes())
value['current_numerical_job']={'session_id':6195,'status':'RUNNING','task':'snapshot268 original13 complement plus3 authority controls',
 'command':selection['groups'][0]['command'],'source_freeze':selection['source_freeze_reference'],
 'fresh_cloud268_preflight':0,'fresh_scratch_preflight':0,'available_scratch_bytes_at_preflight':115655184384,
 'independent_source_and_path_review':'Audio CLEAR','limits':selection['groups'][0]['limits']}
value['snapshot_repair268']={'status':'sixteen_running_twenty_not_run','source_delta':'loop-local rename preserves original final snapshot',
 'original14_plus3_tests_byte_exact':True,'scratch_filesystem':'existing /tmp host volume; changed from /workspaces',
 'source_only_speedup_claim':False,'bridge233':'pending old212 prerequisite; not admitted','production_activation':False,'merge_clearance':False}
q=root/'.runtime/failed-set-scratch-cleanup/QUALIFIED-EXECUTION.json';b=q.read_bytes()
value['cloud_failed_scratch_cleanup']={'status':'complete_independently_qualified','deleted_files':264,'logical_bytes':4156497936,
 'retained_metadata_files':583,'directories_deleted':0,'qualification':{'path':str(q),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},
 'actual_available_bytes_after':4157026304,'fresh_cloud212_postflight':0,'local_laptop_cleanup_performed':False}
p.write_bytes(json.dumps(value,sort_keys=True,indent=2).encode())
print('checkpoint: numerical6195RUNNING; cloud scratch cleanup qualified; no merge clearance')
