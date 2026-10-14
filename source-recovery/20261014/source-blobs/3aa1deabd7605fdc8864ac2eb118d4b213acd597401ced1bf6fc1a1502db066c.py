"""Build inactive GREEN sources after the independently qualified actual RED."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
ROOT=Path('C:/Users/Opera/Projects/DJAI')
OWN=ROOT/'.runtime/prepared-public-controller-integration-preparation'
RED=OWN/'red';GREEN=OWN/'green'
RED_ROOT='/tmp/djai-connected-prepared-red-6b3efb4584e545718a54f1e459381607'
GREEN_ROOT='/tmp/djai-connected-prepared-green-bec4d7d8c9f24839bf6cb51b622b0991'
def sha(body):return hashlib.sha256(body).hexdigest()
def encoded(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def pin(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
q=ROOT/'.runtime/connected-prepared-red-actual-independent/RED-QUALIFIED.json'
assert (q.stat().st_size,sha(q.read_bytes()))==(30890,'9e841bb4cddac89cbed3bda4e333c2df60d9b09daf696189533408884c20dff5')
freeze=json.loads((RED/'SOURCE-FREEZE.json').read_bytes());assert len(freeze['candidate_files'])==134
assert not GREEN.exists()
sources={}
for row in freeze['candidate_files']:
    body=(RED/row['path']).read_bytes();assert (len(body),sha(body))==(row['bytes'],row['sha256'])
    sources[row['path']]=body
assert (len(sources['tests/test_connected_prepared_controller.py']),sha(sources['tests/test_connected_prepared_controller.py']))==(8043,'9479fd0e104161a25aaebeed2d39a1b962d63637b178fe6ce8a1be8cdf459b76')
controller=sources['src/djai/mix_controller.py'].decode()
def change(old,new,count=1):
    global controller
    assert controller.count(old)==count,(old,controller.count(old))
    controller=controller.replace(old,new)
change("TERMINAL = {'complete', 'unsupported', 'infeasible', 'failed', 'cancelled'}","TERMINAL = {'complete', 'complete_TEST_set', 'unsupported', 'infeasible', 'failed', 'cancelled'}")
change('        self._private_prepared_control = None','        self._private_prepared_control = None\n        self._private_test_receipt = None')
change("            verify(self._private_prepared_control)","            verify(self._private_prepared_control)\n            if self._private_test_receipt is not None:\n                from .private_prepared_control import verify_test_receipt\n                verify_test_receipt(self._private_test_receipt,self._private_prepared_control)")
change("value.get('status') not in {'complete', 'unsupported', 'infeasible', 'failed'}","value.get('status') not in {'complete', 'complete_TEST_set', 'unsupported', 'infeasible', 'failed'}")
change("        if value['status'] != 'complete':", """        if value['status'] == 'complete_TEST_set':
            return self._prepared_test_result(value,manifest,returncode,context_authorities)
        if value['status'] != 'complete':""")
new_method='''    def _prepared_test_result(self,value,manifest,returncode,context_authorities):
        from .private_prepared_control import completed_test_receipt, verify_test_receipt
        if returncode!=0:raise ValueError('Private TEST worker did not exit successfully.')
        self._guard()
        receipt=completed_test_receipt(value,self._private_prepared_control,manifest.parent,
            [str(p) for p in self.paths],self.duration_seconds,self.instructions,context_authorities,self._private_test_receipt)
        self._private_test_receipt=receipt
        self._guard();self._verify_provenance()
        if (_read_json(manifest)!=value or _read_json(Path(self._state['stdout_path']))!=value):
            raise ValueError('Private TEST core result changed during completion checks.')
        for row in receipt['proofs']+receipt['component_proofs']:
            path=Path(row['path']);old=self._pending_authorities.get(path)
            if old is not None and old!=row['sha256']:raise ValueError('Private TEST dependency contradicts existing authority.')
            self._pending_authorities[path]=row['sha256']
        verify_test_receipt(receipt,self._private_prepared_control)
        rendered=value['render']
        self._pending_completion={'output_path':rendered['path'],'output_sha256':rendered['sha256'],
            'frames':rendered['frames'],'sample_rate_hz':rendered['sample_rate_hz']}
        return 'complete_TEST_set'

'''
change('    def _verify_context_publication(self, value, manifest):',new_method+'    def _verify_context_publication(self, value, manifest):')
change("or (value['status'] == 'complete' and len(maps) != len(self._sources))", "or (value['status'] in {'complete','complete_TEST_set'} and len(maps) != len(self._sources))")
change("        expected.update(status='complete', stage='complete', **self._pending_completion)","""        status=self._core_receipt[0]['status']
        if status not in {'complete','complete_TEST_set'}:raise ValueError('No successful original core receipt.')
        if status=='complete_TEST_set' and self._private_test_receipt is None:raise ValueError('No qualified private TEST receipt.')
        expected.update(status=status, stage=status, **self._pending_completion)""")
change("if final_status == 'complete':","if final_status in {'complete','complete_TEST_set'}:",2)
change("if value['status'] == 'complete': self._check_cancellation_deadline()","if value['status'] in {'complete','complete_TEST_set'}: self._check_cancellation_deadline()")
# Reprove original TEST owners after terminal writer/deadline/source callbacks.
change('        with self._lock:\n            self._state = expected',"""        if self._private_test_receipt is not None:
            from .private_prepared_control import verify_test_receipt
            verify_test_receipt(self._private_test_receipt,self._private_prepared_control)
        with self._lock:
            self._state = expected""")
change('                return deepcopy(value)',"""                if value['status']=='complete_TEST_set':
                    from .private_prepared_control import verify_test_receipt
                    verify_test_receipt(self._private_test_receipt,self._private_prepared_control)
                return deepcopy(value)""")
sources['src/djai/mix_controller.py']=controller.encode()
worker=sources['src/djai/mix_job_worker.py'].decode()
old="""    # Core owns the last context/file audit and failure cleanup. No resource,
    # model or caller callbacks run between its verified return and serialization.
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if result['status'] == 'complete' else 2"""
new="""    # The private TEST gate reads only the already bound scope labels. Parent
    # receipt verification remains mandatory before it publishes TEST success.
    is_test=result['status']=='complete_TEST_set'
    if is_test:
        from .private_prepared_control import require_test_result_scope
        require_test_result_scope(result,launch['private_prepared_control'])
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if result['status'] == 'complete' or is_test else 2"""
assert worker.count(old)==1;sources['src/djai/mix_job_worker.py']=worker.replace(old,new).encode()
sources['src/djai/private_prepared_control.py']+=(OWN/'operator/green_test_receipt.py.inc').read_bytes()
negative='''"""Malformed TEST labels cannot cross the worker's real success-status gate.

The positive predecessor is the unchanged genuine connected run. These cases
use its actual receipt and original launch, and perform no analysis or render.
"""
from copy import deepcopy
import json
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('mutation',['missing-launch-authority','natural-label','production-promotion','unqualified-launch'])
def test_private_test_status_rejects_unqualified_real_receipt(mutation):
    from djai.private_prepared_control import require_test_result_scope
    observation=json.loads((ROOT/'CONNECTED-OBSERVATION.json').read_bytes())
    assert observation['controller_state']['status']=='complete_TEST_set'
    original_result=observation['public_result']
    launch=json.loads(Path(observation['controller_state']['worker_launch_path']).read_bytes())
    original=launch['private_prepared_control']
    require_test_result_scope(original_result,original)
    result=deepcopy(original_result);authority=deepcopy(original)
    if mutation=='missing-launch-authority':authority=None
    elif mutation=='natural-label':result['qualification']='natural_music_accepted'
    elif mutation=='production-promotion':result['production_activation']=True
    else:authority['purpose']='customer_selected_profile'
    with pytest.raises(ValueError,match='Unqualified private TEST result'):
        require_test_result_scope(result,authority)
    assert observation['public_result']==original_result and launch['private_prepared_control']==original
'''
sources['tests/test_private_test_status_contract.py']=negative.encode()
plan=json.loads(sources['COMMAND-MANIFEST.json']);plan=json.loads(json.dumps(plan).replace(RED_ROOT,GREEN_ROOT))
plan['schema']='connected-prepared-controller-green-command-v1';plan['status']='source_only_actual_GREEN_required';plan.pop('expected_RED')
plan['expected_count']=5
for name in ['missing-launch-authority','natural-label','production-promotion','unqualified-launch']:
    plan['expected_cases'].append({'classname':'tests.test_private_test_status_contract','name':'test_private_test_status_rejects_unqualified_real_receipt['+name+']'})
oldtest=GREEN_ROOT+'/tests/test_connected_prepared_controller.py'
plan['child_argv'].insert(plan['child_argv'].index(oldtest)+1,GREEN_ROOT+'/tests/test_private_test_status_contract.py')
plan['guard_argv']=plan['guard_argv'][:6]+plan['child_argv']
plan['RED_qualification_reference']=pin(q)
sources['COMMAND-MANIFEST.json']=encoded(plan)
for name,body in sources.items():
    if name.endswith('.py'):ast.parse(body)
GREEN.mkdir()
for name,body in sources.items():
    target=GREEN/name;target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as stream:stream.write(body)
newfreeze={**freeze,'schema':'connected-prepared-controller-green-source-freeze-v1','candidate_root':GREEN_ROOT,
    'candidate_files':[{'path':name,'bytes':len(body),'sha256':sha(body)} for name,body in sorted(sources.items())],
    'RED_qualification_reference':pin(q),'RED_source_freeze_reference':pin(RED/'SOURCE-FREEZE.json')}
assert len(newfreeze['candidate_files'])==135
frozen=encoded(newfreeze)
with (GREEN/'SOURCE-FREEZE.json').open('xb') as stream:stream.write(frozen)
archive=OWN/'GREEN-SOURCE-PACKET.zip'
with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,body in sorted(sources.items()):z.writestr(name,body)
    z.writestr('SOURCE-FREEZE.json',frozen)
with zipfile.ZipFile(archive) as z:
    assert len(z.namelist())==136 and z.testzip() is None
changed=[name for name,body in sources.items() if name in {r['path'] for r in freeze['candidate_files']} and body!=(RED/name).read_bytes()]
assert changed==['COMMAND-MANIFEST.json','src/djai/mix_controller.py','src/djai/mix_job_worker.py','src/djai/private_prepared_control.py']
unchanged=[]
old_ast=ast.parse((RED/'src/djai/mix_controller.py').read_bytes());new_ast=ast.parse(sources['src/djai/mix_controller.py'])
old_cls=next(n for n in old_ast.body if isinstance(n,ast.ClassDef) and n.name=='MixController');new_cls=next(n for n in new_ast.body if isinstance(n,ast.ClassDef) and n.name=='MixController')
new_methods={n.name:n for n in new_cls.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
for node in old_cls.body:
    if isinstance(node,ast.FunctionDef) and ast.dump(node,include_attributes=False)==ast.dump(new_methods[node.name],include_attributes=False):unchanged.append(node.name)
proposal={'schema':'connected-prepared-controller-green-source-proposal-v1','status':'source_only_peer_required',
    'RED_qualification_reference':pin(q),'source_packet_reference':pin(archive),'source_freeze_reference':pin(GREEN/'SOURCE-FREEZE.json'),
    'command_manifest_reference':pin(GREEN/'COMMAND-MANIFEST.json'),'unchanged_connected_test':pin(GREEN/'tests/test_connected_prepared_controller.py'),
    'changed_existing_source_files':[p for p in changed if p.endswith('.py')],
    'unchanged_controller_method_ASTs':unchanged,'new_negative_test':pin(GREEN/'tests/test_private_test_status_contract.py'),
    'candidate_production_count':129,'candidate_rows':135,'canonical_external_rows':314,'source_total_rows':449,'source_packet_members':136,
    'private_scope':'Original fixed-root descriptor and worker launch required. Complete_TEST_set remains TEST-only; no customer complete or natural acceptance.',
    'changes':['Worker returns0 for an explicitly scoped private TEST result.','Controller validates the original prepared request, full maps, clock, entry/source proofs, word/tail metadata and actual WAV header under the original context before TEST success.','Original admitted parent/producer proofs persist through terminal and public-result callbacks.','Four malformed actual-receipt scope cases add no analysis or render.'],
    'no_extra_numerical_render':True,'maximum_GREEN_renders':1,'original_caps':plan['limits'],'CPU_threads':2,
    'canonical_activation':False,'natural_acceptance':False,'numeric_invoked':False,'source_dispatcher_pending':True}
destination=OWN/'GREEN-SOURCE-PROPOSAL.json'
with destination.open('xb') as stream:stream.write(encoded(proposal))
print(json.dumps({'proposal':pin(destination),'packet':pin(archive),'freeze':pin(GREEN/'SOURCE-FREEZE.json'),'manifest':pin(GREEN/'COMMAND-MANIFEST.json')},indent=2))
