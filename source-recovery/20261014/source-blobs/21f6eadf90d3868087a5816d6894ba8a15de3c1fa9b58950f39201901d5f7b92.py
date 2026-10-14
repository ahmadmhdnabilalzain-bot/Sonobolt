"""Independent source peer of compiled-to-execution snapshot repair."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
R=Path('C:/Users/Opera/Projects/DJAI')
H=R/'.runtime/prepared-mix-connected-union-independent'
O=R/'.runtime/natural-compiled-transport-snapshot-successor'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(row):assert ref(R/row['path'])==row,row
p=json.loads((O/'SOURCE-PROPOSAL.json').read_bytes())
assert ref(O/'SOURCE-PROPOSAL.json')['sha256']=='ba82759bde5c384dbb2d931d966d0baf64184a562c1c8c150ded3b7fc371b34d'
refs=[ref(O/'SOURCE-PROPOSAL.json'),p['source_archive']]
check(p['source_archive'])
for row in p['targets']:
    for key in ('after','before','retained_original'):
        if row.get(key):check(row[key]);refs.append(row[key])
for row in p['unchanged_original_source_and_controls']:check(row);refs.append(row)
before=(R/p['targets'][0]['before']['path']).read_bytes()
after=(R/p['targets'][0]['after']['path']).read_bytes()
old="            supplied['map_references']=deepcopy(map_references)\n            seal(supplied); guard()\n            return execute_from_reports(request,reports,automatic_closures,folder,context,supplied,\n                guard=guard,publish=publish_original)\n"
new="            execution_transport = deepcopy(supplied)\n            execution_transport['map_references'] = deepcopy(map_references)\n            seal(execution_transport); guard()\n            return execute_from_reports(request,reports,automatic_closures,folder,context,execution_transport,\n                guard=guard,publish=publish_original)\n"
assert after.decode().count(new)==1 and after.decode().replace(new,old).encode()==before
bt=ast.parse(before);at=ast.parse(after)
def nested(tree):
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='from_reports')
    return {n.name:n for n in fn.body if isinstance(n,ast.FunctionDef)}
bn=nested(bt);an=nested(at)
for name in ('seal','pure','guard','publish','stage'):assert ast.dump(bn[name])==ast.dump(an[name])
test=(R/p['targets'][1]['after']['path']).read_bytes();tt=ast.parse(test)
fn=next(n for n in tt.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_'))
conditions=ast.literal_eval(fn.decorator_list[0].args[1])
assert conditions==('unchanged_handoff','compiled_mutated','transport_mutated','saved_map_owner_replaced','report_mutated','context_mutated','source_owner_replaced')
ids=['tests/test_natural_compiled_transport.py::'+fn.name+'['+c+']' for c in conditions]
assert ids==p['prospective_control_ids'] and len(set(ids))==p['prospective_cases']==7
compile(after,p['targets'][0]['after']['path'],'exec');compile(test,p['targets'][1]['after']['path'],'exec')
with zipfile.ZipFile(R/p['source_archive']['path']) as z:
    assert z.testzip() is None and z.namelist()==[row['target'] for row in p['targets']]
    for row in p['targets']:assert z.read(row['target'])==(R/row['after']['path']).read_bytes()
    archive_members=z.namelist()
receipt={'schema':'natural-compiled-transport-snapshot-independent-source-review-v1','reviewer':'decoder_review','status':'CLEAR_SOURCE_ONLY',
    'actual_target_execution':False,'references':refs,
    'checks':{'single_declared_replacement_reverse_byte_exact_original110':'PASS',
        'seal_pure_guard_publish_stage_AST_preserved':'PASS','both_Python_bodies_AST_and_in_memory_compile':'PASS',
        'seven_literal_unique_case_IDs':'PASS','archive_CRC_member_bodies':'PASS','archive_members':archive_members},
    'source_assessment':['Original compiled result remains independently sealed. New full deepcopy execution view receives deep-copied original map references and its own seal before unchanged guard and handoff. Original producer/observer/context/source/closure/code bindings and old semantic seals are unchanged.',
        'Positive bookkeeping handoff requires separate object and nested program, original compiled bytes without map annotation, separate map-reference objects, original caller object identities and exactly one terminal call.',
        'Six negative cases inject changes only after terminal boundary is reached, then call genuine from_reports guard. Expected semantic/input/context/physical authority error is asserted and every condition requires exactly one terminal call. Same-byte map/source owner replacement preserves original owner in separate leaf, avoiding inode reuse.',
        'Fake report validator, closure verifier, observer/producer/compiler and terminal execution are explicit test seams. Original file/source/map/code proof and semantic guard machinery is genuine; no audio, baseline analysis, model or final render occurs in these seven controls.'],
    'unverified':['Seven controls and four original unchanged rendered cases still require corrected-source execution.',
        'This source review does not demonstrate renderer output, musical calibration, native Windows flow, whole regression, CI, readiness or merge clearance.']}
for row in refs:check(row)
out=H/'TRANSPORT-SNAPSHOT-SOURCE-REVIEW.json'
with out.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
