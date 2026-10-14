"""Unsealed full-regression overlay, blocked on corrected focused11 outcome."""
import ast
import hashlib
import json
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI');BASE=Path(__file__).parent
FOCUSED=ROOT/'.runtime/prepared-mix-render-recovery-preparation/corrected-source-successor'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
draft=json.loads((BASE/'DRAFT-ASSEMBLY.json').read_bytes())
cases=json.loads((BASE/'DRAFT-CASES.json').read_bytes())
proposal=json.loads((FOCUSED/'SOURCE-PROPOSAL.json').read_bytes())
overlays=[]
for name in ('src/djai/prepared_set/__init__.py','tests/test_natural_compiled_transport.py'):
    p=FOCUSED/'packet'/name;ast.parse(p.read_bytes());overlays.append({'target':name,'source':ref(p)})
refusal=BASE/'refusal-successor/tests/test_canonical_prepared_refusal.py';ast.parse(refusal.read_bytes())
overlays.append({'target':'tests/test_canonical_prepared_refusal.py','source':ref(refusal)})
new=[r for r in proposal['expected_cases'] if r['classname']=='tests.test_natural_compiled_transport']
assert len(new)==7
original=cases['prospective_case_set']
complete=sorted(original+new,key=lambda r:(r['classname'],r['name']))
assert len(complete)==1718 and len({tuple(r.values()) for r in complete})==1718
record={'schema':'prepared142-full-regression-semantic-overlay-unsealed-v1','status':'draft_only_requires_corrected11_original_gate',
 'assembly_reference':ref(BASE/'DRAFT-ASSEMBLY.json'),'case_reference':ref(BASE/'DRAFT-CASES.json'),
 'corrected_focused11_proposal':ref(FOCUSED/'SOURCE-PROPOSAL.json'),'overlays':overlays,
 'prospective_counts':{'production_python':142,'permanent_test_python':140,'script_python':53,'body_files':365,'external_original_model_rows':1,'full_cases':1718},
 'case_set':complete,'runtime_case_order_or_outcomes_claimed':False,
 'not_done':['No draft body overwritten; original earlier assembly and canonical128 refusal preserved.','No archive/finalmanifest/operator or full-regression source proposal sealed.','No target imports, numerical/cloud actions, activation, CI or readiness claim.','Full runtime envelope and original ownership remain unverified.']}
body=(json.dumps(record,indent=2,sort_keys=True)+'\n').encode();p=BASE/'SEMANTIC-OVERLAY-DRAFT.json'
with p.open('xb') as f:f.write(body)
assert p.read_bytes()==body
print(json.dumps(ref(p)))
