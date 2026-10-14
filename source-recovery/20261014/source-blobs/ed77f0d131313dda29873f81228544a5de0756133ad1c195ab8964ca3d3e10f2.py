"""Stdlib-only source sealing for a subsequent, unexecuted producer control."""
import ast,hashlib,json,shutil
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI');D=Path(__file__).resolve().parent
FIRST=D.parent/'natural-production-kernels-first-connected-successor'
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
for name in ('controlled_sources.py','test_natural_execution.py'):
 target=D/name;assert not target.exists();shutil.copyfile(FIRST/'packet/tests'/name,target)
rows=[]
for p in (D/'test_natural_producer_branch.py',D/'controlled_sources.py',D/'test_natural_execution.py'):
 compile(ast.parse(p.read_text()),str(p),'exec');rows.append(ref(p))
source=FIRST/'packet/src/djai/prepared_set/natural_producer.py'
proposal={'schema':'subsequent-natural-producer-branch-control-source-v1','owned_files':rows,
 'genuine_producer_reference':ref(source),'held_first_packet_association':ref(FIRST/'PACKET-ASSOCIATION.json'),
 'selected_test':'test_natural_producer_branch.py::test_genuine_producer_selects_original_window_and_binds_one_residual_call_per_source',
 'expected_cases':1,'maximum_model_calls':0,'maximum_final_renders':0,'controlled_worker_adapter_calls':2,
 'original_budget':{'timeout_seconds':600,'memory_mib':3072,'cpu_threads':2,'render_reserve_seconds':90},
 'source_only_checks':['AST/in-memory compilation of three source leaves; no target imports or tests.','Copied helper and fake catalogue factory are byte-identical to held first packet.'],
 'scope':['Genuine producer/selection/admission/component packing/float32 accompaniment sum/allocator.','Explicit synthetic original reports, fake source-policy calibration and saved worker/query adapter outputs; no learned-model or human-label quality.','Exact samples compared against original three separate stems, excluding original vocal carrier.','One residual adapter per source, immutable input digest and saved result/status cleanup, grants from the same deadline minus90.','Selected earliest full eight-cycle window and full original-range decoder coverage; no master rendering.'],
 'not_covered':['Actual Veracity process cancellation/process-tree behavior; unchanged worker and outer controller containment need actual connected testing.','Positive application catalogue loading from independent calibration, genuine learned-rhythm bridge, source-domain generalization.','Customer-positive or musical readiness.'],
 'execution_state':'unexecuted; parent owns future bounded guard/transfer, no operator or cloud ownership asserted'}
p=D/'SOURCE-PROPOSAL.json';assert not p.exists();p.write_bytes(json.dumps(proposal,sort_keys=True,indent=2).encode()+b'\n')
print(json.dumps({'proposal':ref(p),'test':rows[0]}))
