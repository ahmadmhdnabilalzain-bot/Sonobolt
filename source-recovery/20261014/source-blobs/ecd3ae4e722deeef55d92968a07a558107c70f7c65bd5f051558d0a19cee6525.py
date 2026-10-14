"""Seal one unexecuted rendered control with original helper byte checks."""
import ast,hashlib,json,zipfile
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI');O=Path(__file__).resolve().parent
B=R/'.runtime/customer-readiness-next-step/natural-production-kernels-first-connected-retained-refusal-successor'
A=R/'.runtime/customer-readiness-next-step/natural-automatic-order-preparation'
assert not (O/'SOURCE-PROPOSAL.json').exists()
def ref(p):
 body=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def dump(p,value):p.write_bytes(json.dumps(value,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n')
for name in ('test_natural_execution.py','controlled_sources.py'):
 assert (O/name).read_bytes()==(B/'packet/tests'/name).read_bytes()
for p in O.glob('*.py'):compile(ast.parse(p.read_text()),str(p),'exec')
functions=[node.name for node in ast.parse((O/'test_natural_order_connected.py').read_text()).body if isinstance(node,ast.FunctionDef) and node.name.startswith('test_')]
assert functions==['test_shuffled_upload_renders_automatic_order_with_original_source_owned_carriers']
proposal={'schema':'natural-shuffled-order-connected-control-source-v1','status':'inactive_source_only_unexecuted',
 'selected_test':'tests/test_natural_order_connected.py::'+functions[0],'expected_cases':1,
 'maximum_final_renders':1,'output_seconds':75,'optional_model_calls':0,'genuine_baseline_analyses':3,
 'original_budget':{'timeout_seconds':600,'memory_mib':3072,'cpu_threads':2,'render_reserve_seconds':90},
 'owned_files':[ref(p) for p in sorted(O.glob('*.py'))],
 'prerequisites':[ref(B/'PACKET-ASSOCIATION.json'),ref(A/'PACKET-ASSOCIATION.json')],
 'source_overlay':'Latest held137 source plus exact3 ordering targets, separately proposed; no learned-selector/bridge or normalizer change implicitly included.',
 'scope':['Reuse exact held module-scoped connected fixture; override only the sources fixture to permute original generated rows94/90/92.',
          'Genuine3-track create_mix/default baseline analysis/component packing/tempo clocks/shared PCM with explicit fake catalogue/producer, no natural-model calibration.',
          'Verify request, original saved reports, closure track identities/source hashes and planning entries all remain upload94/90/92 order.',
          'Verify program and actual original events90/92/94, source-owned incoming copied intro matches logical ID and original prepared SHA, never zip position.',
          'Verify75-second stereo master, all3 full8-cycle prepared assets, tagged bass/other/vocal identity, no incoming original vocal during copied intro, one original voice owner.',
          'Inherited quarter-second smoothstep .015 bands at3/20,1/4,3/4,17/20; linear alternative bands must stay disjoint, without fitted thresholds.'],
 'observations':['ORDER-CONNECTED-RESULT.json','ORDER-CONNECTED-PCM-OBSERVATION.json'],
 'limitations':['Catalogue remains empty in production; fake fixtures establish renderer software behavior only.',
                'Current first17 reported3 positive render failures with Original intro dependency changed; this control shares that path and future execution must use independently reviewed repair/explicit new source association.',
                'No actual pass, source installation, model-quality/customer acceptance or canonical activation.'],
 'checks':['Copied two helpers byte-exact; AST/in-memory compile only; no target imports/tests/models/audio/cloud/Git/canonical writes.']}
dump(O/'SOURCE-PROPOSAL.json',proposal)
owned=[p for p in sorted(O.glob('*')) if p.is_file()]
dump(O/'SOURCE-FREEZE.json',{'owned_files':[ref(p) for p in owned],'prerequisites':proposal['prerequisites']})
with zipfile.ZipFile(O/'SOURCE.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for p in sorted(O.glob('*')):
  if p.is_file() and p.name not in ('SOURCE.zip','PACKET-ASSOCIATION.json'):z.writestr(p.name,p.read_bytes())
with zipfile.ZipFile(O/'SOURCE.zip') as z:assert z.testzip() is None;count=len(z.namelist())
dump(O/'PACKET-ASSOCIATION.json',{'proposal':ref(O/'SOURCE-PROPOSAL.json'),'freeze':ref(O/'SOURCE-FREEZE.json'),'archive':ref(O/'SOURCE.zip'),'archive_members':count})
print(json.dumps({'proposal':ref(O/'SOURCE-PROPOSAL.json'),'test':ref(O/'test_natural_order_connected.py'),'freeze':ref(O/'SOURCE-FREEZE.json'),'archive':ref(O/'SOURCE.zip'),'association':ref(O/'PACKET-ASSOCIATION.json')}))
