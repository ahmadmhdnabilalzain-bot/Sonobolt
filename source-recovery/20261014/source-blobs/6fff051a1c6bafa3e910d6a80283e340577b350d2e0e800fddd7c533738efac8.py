"""Preserve exact failed110 operator for finite corrected rerun, no dispatch."""
import ast
import hashlib
import json
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=Path(__file__).parent
OLD=ROOT/'.runtime/prepared-mix-connected-union-preparation'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
source=(OLD/'dispatch_once.py').read_bytes()
assert len(source)==44842 and hashlib.sha256(source).hexdigest()=='e6329c24482dd88486ed0b1a436c4b5b4cbec44c68b9e54c0e810df62d67a984'
write(BASE/'preserved/dispatch110.py',source)
tree=ast.parse(source)
helpers={n.name:hashlib.sha256(ast.dump(n,include_attributes=False).encode()).hexdigest() for n in tree.body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert len(helpers)==10
manifest=json.loads((OLD/'packet/COMMAND-MANIFEST.json').read_bytes())
expected=[r for r in manifest['expected_cases'] if r['classname'] in ('tests.test_natural_execution','tests.test_natural_order_connected')]
assert len(expected)==4
record={'schema':'four-render-semantic-authority-recovery-dispatch-draft-v1','status':'metadata_draft_no_runnable_operator_or_seal',
 'preserved_operator':ref(BASE/'preserved/dispatch110.py'),'source_input':ref(OLD/'SOURCE-PROPOSAL.json'),'source_freeze_input':ref(OLD/'packet/SOURCE-FREEZE.json'),
 'known_failed_cases':expected,'maximum_final_renders':4,'maximum_optional_model_calls':0,'maximum_create_mix_calls':4,
 'limits':manifest['limits'],'cpu_threads':2,'ten_original_helper_AST_digests':helpers,
 'required_changes_after_reviewed_dependency_source':['Overlay only exact reviewed immutable compiled-transport copy fix and reached semantic mutation controls onto held142 source.','Derive new semantic control IDs from exact AST; select four original failed cases plus those controls only.','Bind fresh exclusive attempt/archive/operator/candidate paths and exact current boot, recheck every candidate/canonical original owner before/after.','Preserve full candidate recursive membership, existing96metadata4MiBleaf32MiBtotal cap and finite core4/order-observation collection.','Omit unchanged producer/decoder numerical controls; their source remains held and their original106 pass outcomes stay separate.','Reconstruct new child/guard argv and SOURCE-FREEZE/COMMAND-MANIFEST/source ZIP exact refs; nonauthor source peer before invocation.'],
 'not_done':['No dependency successor source yet available in this draft.','No new operator, archive, final source proposal, target import, numerical job, cloud action, canonical activation or readiness claim.']}
write(BASE/'DISPATCH-DRAFT.json',(json.dumps(record,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps(ref(BASE/'DISPATCH-DRAFT.json')))
