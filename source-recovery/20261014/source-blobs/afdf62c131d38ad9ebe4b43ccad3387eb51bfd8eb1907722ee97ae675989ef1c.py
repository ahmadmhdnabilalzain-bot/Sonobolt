"""Hold both original integration attempts without reclassifying the failure."""
import ast,hashlib,json
from pathlib import Path
root=Path(r'C:\Users\Opera\Projects\DJAI')
old=(root/'.runtime/retain_ci799b_integration_original_archives_owned.py').read_bytes()
text=old.decode().replace('38038773490','38037858376').replace('ci-799b-integration-original-archives','ci-799b-push-integration-original-archives')
text=text.replace("run['run_attempt'] == 1", "run['run_attempt'] == 2").replace("run['event'] == 'workflow_dispatch'", "run['event'] == 'push'")
text=text.replace("'/attempts/1/jobs?per_page=100'", "'/attempts/2/jobs?per_page=100'")
text=text.replace("len(artifacts) == 1", "len(artifacts) == 2").replace("len({a['id'] for a in artifacts}) == 1", "len({a['id'] for a in artifacts}) == 2")
text=text.replace("expected_head, 1, 'completed'", "expected_head, 2, 'completed'").replace("'attempt': 1", "'attempt': 2").replace("'archive_count': 1", "'archive_count': 2").replace("'archives': 1", "'archives': 2")
insert="""assert {a['id']:a['digest'] for a in artifacts} == {11664967977:'sha256:bf0fc9d31699540587b6154d581e0d696eeffcdd9511c595bf17c5a636a8e9e5',11664650744:'sha256:9ac2af32b1f01761c6a26fdf8238f64c20388fc35e6eb3c60891815a5a0cbe1d'}
assert next(a for a in artifacts if a['id']==11664967977)['created_at'] >= run['run_started_at']
assert next(a for a in artifacts if a['id']==11664650744)['created_at'] < run['run_started_at']
"""
text=text.replace("jobs = api(",insert+"jobs = api(",1)
point="reprove()\nallowed = "
extra="""prior_run = api('/actions/runs/'+str(run_id)+'/attempts/1')
assert prior_run['head_sha']==expected_head and prior_run['run_attempt']==1 and prior_run['conclusion']=='failure'
held[folder/'RUN-ATTEMPT1.json'] = owned(folder/'RUN-ATTEMPT1.json', lambda stream: stream.write((json.dumps(prior_run,indent=2)+'\\n').encode()))
reprove()
allowed = """
text=text.replace(point,extra,1)
text=text.replace("value['original_owners'] =", "value['artifact_attempts'] = {'11664967977': 2, '11664650744': 1}\nvalue['previous_attempt_outcome'] = 'failure_preserved'\nvalue['original_owners'] =",1)
body=text.encode()
def funcs(raw):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
assert funcs(old)==funcs(body)
with (root/'.runtime/retain_ci799b_push_integration_original_archives_owned.py').open('xb') as stream:stream.write(body)
print(json.dumps({'source_clear':True,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),'helpers_unchanged':True,'held_artifact_attempts':2,'no_invocation':True}))
