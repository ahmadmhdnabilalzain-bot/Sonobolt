"""Root metadata-only selection; no test execution or target imports."""
import hashlib,json,shlex
from pathlib import Path
root=Path(__file__).resolve().parent.parent
p=root/'development/adjacent-set-ci-qualification-candidate/POLICY.json'
raw=p.read_bytes()
assert(len(raw),hashlib.sha256(raw).hexdigest())==(46936,'9a5ee907e91c016935fefe3d036bdb024e0369655ded20f822aaee0c87566582')
v=json.loads(raw)['adjacent_software_controls'];assert len(v['case_ids'])==len(set(v['case_ids']))==53
child=['.venv/bin/python']+v['child_command_suffix']
assert child[-4:]==[
 'development/adjacent-set-ci-admission-candidate/test_replay_controls.py',
 'development/adjacent-set-ci-qualification-candidate/test_adjacent_qualification_controls.py',
 'development/adjacent-set-ci-qualification-candidate/test_discovery_controls.py',
 'development/merge-qualification-controls-successor/test_qualifier_controls.py']
argv=['.venv/bin/python','-B','scripts/run_guarded_check.py','--minimum-launch-mib','1536','--']+child
selection={'schema':'root-adjacent-ci-software-selection-v1','status':'source_sealed_not_executed',
 'policy':{'path':p.relative_to(root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
 'case_ids':v['case_ids'],'case_count':53,'parent_argv':argv,'child_argv':child,
 'command':'PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 '+shlex.join(argv),
 'limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},
 'ci_source_freeze':{'path':'development/adjacent-set-ci-qualification-candidate/SOURCE-FREEZE.json','bytes':111766,'sha256':'a2a47afb2a7c5e774ccb0304ba611c3c91d25c783807c65a05433d5d4e1d1079'},
 'scope':'53 artificial metadata/software controls, no actual CI/native build/music claim'}
target=root/'.runtime/adjacent-ci-software53-selection.json'
with target.open('xb') as stream:stream.write((json.dumps(selection,indent=2,sort_keys=True)+'\n').encode())
print('53 exact IDs sealed; no test dispatch')
