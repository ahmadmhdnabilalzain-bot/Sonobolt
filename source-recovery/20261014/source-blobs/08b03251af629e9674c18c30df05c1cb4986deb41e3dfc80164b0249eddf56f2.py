"""Finite inactive ordering source seal; source/stdlib only."""
import ast,difflib,hashlib,json,zipfile
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI');O=Path(__file__).resolve().parent
B=R/'.runtime/customer-readiness-next-step/natural-production-kernels-first-connected-retained-refusal-successor'
assert not (O/'SOURCE-PROPOSAL.json').exists()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def dump(p,v):p.write_bytes(json.dumps(v,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n')
P=O/'proposed/src/djai/prepared_set'
for name in ('natural_program.py','natural_render_contract.py'):
 old=O/'originals'/name;new=P/name
 assert old.read_bytes()==(B/'packet/src/djai/prepared_set'/name).read_bytes()
 patch=''.join(difflib.unified_diff(old.read_text().splitlines(True),new.read_text().splitlines(True),fromfile='original/'+name,tofile='proposed/'+name))
 (O/'diffs').mkdir(exist_ok=True);(O/'diffs'/(name+'.patch')).write_text(patch,encoding='utf-8',newline='\n')
for file in O.rglob('*.py'):compile(ast.parse(file.read_text()),str(file),'exec')
targets=[{'target':'src/djai/prepared_set/'+p.name,'after':ref(p),
          'before':ref(B/'packet/src/djai/prepared_set'/p.name) if (B/'packet/src/djai/prepared_set'/p.name).is_file() else None}
         for p in sorted(P.glob('*.py'))]
scope={'schema':'natural-source-bound-automatic-tempo-order-source-v1','status':'inactive_source_only_unexecuted',
 'targets':targets,'prerequisite':ref(B/'PACKET-ASSOCIATION.json'),
 'selected_test':'tests/test_natural_order.py','prospective_cases':6,'maximum_model_calls':0,'maximum_renders':0,
 'scope':['Deterministic ascending exact Fraction native tempo, then stable logical track identity for ties.',
          'All source entries remain in original request/report/closure order; allocator uses a separate ordered view only.',
          'Exact original source bytes/path/hash bindings and all tracks once enforced before ordering.',
          'Existing pair arithmetic mean and five-percent relative clock limit unchanged; distant disconnected set remains unsupported.',
          'Compiler verifies automatic ordered IDs and actual original occurrence sequence; all entry/report/closure proof mappings retained.',
          'Six software controls cover all6 input permutations, same-source intro mapping, distant gap, identity substitution, rational ties and invalid ratios.'],
 'limits':{'timeout_seconds':600,'memory_mib':3072,'cpu_threads':2,'render_reserve_seconds':90},
 'limitations':['90/130/92 cannot form a complete feasible all-track sequence under current five-percent clock policy; ordering cannot waive that gap.',
                'No harmonic/energy ranking or musical-role confidence granted; catalogue remains unqualified.',
                'Ascending tempo chooses one deterministic path, not a globally optimized duration/energy/phrase set.',
                'Source-only preparation separate from first17 and learned selector packet; no actual collection/pass credit.'],
 'future_integrated_checks':['Fresh connected rendered shuffled-source regression after learned selection/first guard; these controls exercise pure allocator only.'],
 'checks':['AST and in-memory compile only; no target imports/tests/audio/models/cloud/canonical mutations.']}
dump(O/'SOURCE-PROPOSAL.json',scope)
owned=[p for p in sorted(O.rglob('*')) if p.is_file() and p.name not in ('SOURCE-FREEZE.json','SOURCE.zip','PACKET-ASSOCIATION.json')]
dump(O/'SOURCE-FREEZE.json',{'owned_files':[ref(p) for p in owned],'external_prerequisite':scope['prerequisite']})
with zipfile.ZipFile(O/'SOURCE.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for p in sorted(O.rglob('*')):
  if p.is_file() and p.name not in ('SOURCE.zip','PACKET-ASSOCIATION.json'):z.writestr(p.relative_to(O).as_posix(),p.read_bytes())
with zipfile.ZipFile(O/'SOURCE.zip') as z:assert z.testzip() is None;count=len(z.namelist())
dump(O/'PACKET-ASSOCIATION.json',{'proposal':ref(O/'SOURCE-PROPOSAL.json'),'freeze':ref(O/'SOURCE-FREEZE.json'),'archive':ref(O/'SOURCE.zip'),'archive_members':count})
print(json.dumps({'proposal':ref(O/'SOURCE-PROPOSAL.json'),'freeze':ref(O/'SOURCE-FREEZE.json'),'archive':ref(O/'SOURCE.zip'),'targets':targets,'test':ref(O/'tests/test_natural_order.py')}))
