import json
from pathlib import Path
root=Path(__file__).resolve().parent.parent
p=root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json';body=p.read_bytes();value=json.loads(body)
if value['current_numerical_job']['status']!='CLOSED0':raise ValueError('prior job must be closed')
with (root/'.runtime/checkpoint-before-performance16-running.json').open('xb') as f:f.write(body)
selection=json.loads((root/'.runtime/adjacent-set-performance-check-selection.json').read_bytes())
value['current_numerical_job']={'session_id':95150,'status':'RUNNING','task':'performance212 original13 complement plus3 authority controls',
 'command':selection['groups'][0]['command'],'source_freeze':selection['source_freeze_reference'],
 'fresh_cloud_preflight':0,'independent_source_review':'Audio CLEAR','limits':selection['groups'][0]['limits']}
value['performance_wire212']={'status':'first16_running_twenty_not_run','original14_test_source_byte_exact':True,
 'added_authority_controls':3,'historical166_failures_preserved':True,'production_activation':False,
 'bridge187':'blocked_old166_prerequisite','merge_clearance':False}
p.write_bytes(json.dumps(value,sort_keys=True,indent=2).encode())
print('checkpoint RUNNING95150; no twenty or merge clearance')
