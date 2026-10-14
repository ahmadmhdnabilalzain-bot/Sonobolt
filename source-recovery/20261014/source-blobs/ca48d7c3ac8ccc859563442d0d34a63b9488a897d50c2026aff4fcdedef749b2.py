"""Stdlib source sealing only; never imports the target package."""
import ast,difflib,hashlib,json,zipfile
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI');O=Path(__file__).resolve().parent
B=R/'.runtime/customer-readiness-next-step/natural-production-kernels-first-connected-retained-refusal-successor'
L=R/'.runtime/automatic-learned-rhythm-bridge-preparation/runtime-closure-successor/fixture-identity-successor'
assert not (O/'SOURCE-PROPOSAL.json').exists()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def dump(p,v):p.write_bytes(json.dumps(v,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n')
P=O/'proposed/src/djai/prepared_set'
for name in ('natural_roles.py','natural_producer.py'):
 old=O/'originals'/name;new=P/name
 assert old.read_bytes()==(B/'packet/src/djai/prepared_set'/name).read_bytes()
 diff=''.join(difflib.unified_diff(old.read_text().splitlines(True),new.read_text().splitlines(True),fromfile='original/'+name,tofile='proposed/'+name))
 (O/'diffs'/(name+'.patch')).write_text(diff,encoding='utf-8',newline='\n')
for f in [*P.glob('*.py'),*(O/'tests').glob('*.py')]:compile(ast.parse(f.read_text()),str(f),'exec')
old_funcs={n.name:ast.dump(n,include_attributes=False) for n in ast.parse((O/'originals/natural_roles.py').read_text()).body if isinstance(n,ast.FunctionDef)}
new_funcs={n.name:ast.dump(n,include_attributes=False) for n in ast.parse((P/'natural_roles.py').read_text()).body if isinstance(n,ast.FunctionDef)}
assert all(old_funcs[k]==new_funcs[k] for k in old_funcs if k!='observe_reports')
assert (O/'tests/controlled_sources.py').read_bytes()==(B/'packet/tests/controlled_sources.py').read_bytes()
assert (O/'tests/test_natural_execution.py').read_bytes()==(B/'packet/tests/test_natural_execution.py').read_bytes()
bridge=json.loads((L/'SOURCE-PROPOSAL.json').read_bytes())
for row in bridge['targets']:
 p=Path(row['after']['path']);p=p if p.is_absolute() else R/p
 assert ref(p)['bytes']==row['after']['bytes'] and ref(p)['sha256']==row['after']['sha256']
tests={p.name:[n.name for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')] for p in (O/'tests').glob('test_natural_learned*.py')}
targets=[{'target':'src/djai/prepared_set/'+p.name,'after':ref(p),
          'before':ref(B/'packet/src/djai/prepared_set'/p.name) if (B/'packet/src/djai/prepared_set'/p.name).is_file() else None}
         for p in sorted(P.glob('*.py'))]
prerequisites=[ref(B/'SOURCE-PROPOSAL.json'),ref(B/'packet/SOURCE-FREEZE.json'),ref(B/'PACKET-ASSOCIATION.json'),
               ref(L/'SOURCE-PROPOSAL.json'),ref(L/'SOURCE-FREEZE.json'),ref(L/'SOURCE6.zip')]
proposal={'schema':'natural-original-learned-selector-source-v1','status':'inactive_source_only_unexecuted',
 'targets':targets,'prerequisites':prerequisites,'bridge_targets':bridge['targets'],
 'selected_tests':['tests/test_natural_learned_observation.py','tests/test_natural_learned_producer.py'],
 'test_function_names':tests,'new_cases':7,'bridge_cases_separate':14,'suggested_selected_union_cases':21,
 'source_count_note':'First137 plus bridge rhythm_worker and new natural_learned_observation =139; union builder must independently derive recursive membership.',
 'scope':['Select only exact report.analysis.rhythm_model bound to completed rhythm_model artifact, original source/duration, model and all declared runtime asset closure rows.',
          'Call the unchanged bridge observation validator; retain original artifact/runtime proofs before any producer guard.',
          'Derive selected pulse cycles freshly from learned observations; baseline report rhythm/pulse_cycles/timing remain unchanged.',
          'Genuine producer software control has absent baseline beats and checks actual deterministic learned window, packing, sum, two saved residual/query adapters and original grants.',
          'Six selector controls cover exact proof retention, missing learned observation, changed prediction/source, missing runtime and same-byte foreign artifact owner.'],
 'maximum_model_calls':0,'controlled_residual_adapter_calls':2,'maximum_final_renders':0,
 'limits':{'timeout_seconds':600,'memory_mib':3072,'cpu_threads':2,'render_reserve_seconds':90},
 'preserved':['Immutable latest first137 renderer/refusal packet and all17 controls.','Old7670 genuine producer control unmodified.','Bridge14 source/tests unmodified; original baseline remains primary.'],
 'limitations':['Catalogue remains empty; no genuine learned method calibration or customer-positive output admitted.',
                'Software calibration/report/model/runtime/query fixtures never establish meter or word/voice quality.',
                'Word decoder coverage including unintelligible text is not confidence; omission/uncertainty/language/cut-error calibration remains missing.',
                'No dual logits available; no pulse-lattice hypothesis fabricated.','Track order remains fixed until next separately reviewed finite ordering slice.',
                'Native stereo44100 PCM identity/no effects/quarter-note4/4 applicability unchanged.'],
 'checks':['Only source AST/in-memory compile/hash/byte checks; no target imports/tests/model/audio/cloud.','All other natural_roles function ASTs and copied helpers exact.']}
dump(O/'SOURCE-PROPOSAL.json',proposal)
owned=[p for p in sorted(O.rglob('*')) if p.is_file() and p.name not in ('SOURCE-FREEZE.json','SOURCE.zip','PACKET-ASSOCIATION.json')]
dump(O/'SOURCE-FREEZE.json',{'schema':'finite-learned-selector-source-freeze-v1','owned_files':[ref(p) for p in owned],'external_prerequisites':prerequisites})
with zipfile.ZipFile(O/'SOURCE.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for p in sorted(O.rglob('*')):
  if p.is_file() and p.name not in ('SOURCE.zip','PACKET-ASSOCIATION.json'):z.writestr(p.relative_to(O).as_posix(),p.read_bytes())
with zipfile.ZipFile(O/'SOURCE.zip') as z:
 assert z.testzip() is None;assert len(z.namelist())==len(set(z.namelist()))
 count=len(z.namelist())
dump(O/'PACKET-ASSOCIATION.json',{'proposal':ref(O/'SOURCE-PROPOSAL.json'),'freeze':ref(O/'SOURCE-FREEZE.json'),'archive':ref(O/'SOURCE.zip'),'archive_members':count,'target_refs':targets})
print(json.dumps({'proposal':ref(O/'SOURCE-PROPOSAL.json'),'freeze':ref(O/'SOURCE-FREEZE.json'),'archive':ref(O/'SOURCE.zip'),'association':ref(O/'PACKET-ASSOCIATION.json'),'targets':targets,'tests':{p.name:ref(p) for p in (O/'tests').glob('test_natural_learned*.py')}}))
