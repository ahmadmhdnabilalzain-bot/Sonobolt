"""Nonauthor source peer: exact direct repair and ordering composition."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
ROOT=Path('C:/Users/Opera/Projects/DJAI')
OUT=ROOT/'.runtime/pulse-natural-seventeen-actual-independent'
DIRECT=ROOT/'.runtime/customer-readiness-next-step/natural-original-proof-roundtrip-successor'
COMPOSE=DIRECT/'ordering-composition'
def ref(path):
    body=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def read(row):
    path=ROOT/row['path'];assert ref(path)==row;return path.read_bytes()
def repair(body):
    text=body.decode()
    original='from .natural_admission import evaluate_window, load_application_catalogue, decide_role\n'
    old="        C._verify(manifest['retained_dependencies'])\n        proofs += [mproof]+deepcopy(manifest['retained_dependencies'])\n"
    assert text.count(original)==text.count(old)==text.count('\n    C._verify(proofs)\n')==1
    return text.replace(original,original+'from .decision_authority import unique_original_proofs\n').replace(old,"        original_dependencies = unique_original_proofs(manifest['retained_dependencies'])\n        C._verify(original_dependencies)\n        proofs += [mproof]+original_dependencies\n").replace('\n    C._verify(proofs)\n','\n    proofs = unique_original_proofs(proofs)\n    C._verify(proofs)\n').encode()
proposals=[]
for folder,size,digest in ((DIRECT,6028,'ad7e9a775c197c3b535b68ccfc465d329b0f2c573c23b29102cb63bbf290936a'),(COMPOSE,6211,'c18b349d23a68823590beca7a51bac1304628453898f16eeb4afd512c5891fe0')):
    ppath=folder/'SOURCE-PROPOSAL.json';r=ref(ppath);assert (r['bytes'],r['sha256'])==(size,digest)
    proposal=json.loads(ppath.read_bytes());targets=proposal['targets']
    assert len(targets)==2
    before=read(targets[0]['before']);after=read(targets[0]['after'])
    assert read(targets[0]['retained_original'])==before and repair(before)==after
    ast.parse(before);ast.parse(after)
    test=read(targets[1]['after']);assert targets[1]['before'] is None;ast.parse(test)
    for row in proposal['unchanged_reuse_and_existing_controls']:read(row)
    archive=read(proposal['source_archive'])
    with zipfile.ZipFile(ROOT/proposal['source_archive']['path']) as z:
        assert z.testzip() is None and z.namelist()==[t['target'] for t in targets]
        assert all(z.read(t['target'])==read(t['after']) for t in targets)
    ids=[]
    for n in ast.parse(test).body:
        if not isinstance(n,ast.FunctionDef) or not n.name.startswith('test_'):continue
        ds=[d for d in n.decorator_list if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr=='parametrize']
        assert len(ds)<=1
        suffixes=[''] if not ds else ['['+str(v)+']' for v in ast.literal_eval(ds[0].args[1])]
        ids+=['tests/test_natural_original_proofs.py::'+n.name+s for s in suffixes]
    assert ids==proposal['prospective_control_ids'] and len(ids)==proposal['prospective_cases']==12
    proposals.append({'proposal':r,'targets':targets,'archive':proposal['source_archive']})
assert read(proposals[0]['targets'][1]['after'])==read(proposals[1]['targets'][1]['after'])
report={'schema':'natural-dependency-wire-repair-nonauthor-source-peer-v1','status':'clear_source_only_requires_corrected_source_guard','proposals':proposals,'checks':['Exact only three compiler changes: import existing helper, normalize saved component dependencies before strict verification, normalize final proof union before strict verification.','Direct and ordering compiler bodies independently reconstructed byte-for-byte; preserved original bodies exact.','Existing verifier and lossless contradiction-rejecting helper unchanged; no live-path restat adopted to rewrite original owner.','Twelve static controls preserve all original owner fields, same-byte replacement rejection, nine field mutations, duplicate contradiction rejection; original three failed connected controls unchanged.','Two source archives CRC, literal members and every target body exact; source AST parsed without imports.'],'unverified':['No tests or target imports executed.','Actual failure has no inner exception stack and cannot identify a specific original row.','No numerical, cloud, canonical activation, CI or merge clearance.'],'engine_ready':False,'merge_clearance':False}
body=(json.dumps(report,indent=2,sort_keys=True)+'\n').encode();path=OUT/'DEPENDENCY-SOURCE-REVIEW.json'
with path.open('xb') as f:f.write(body)
assert path.read_bytes()==body
print(json.dumps(ref(path)))
