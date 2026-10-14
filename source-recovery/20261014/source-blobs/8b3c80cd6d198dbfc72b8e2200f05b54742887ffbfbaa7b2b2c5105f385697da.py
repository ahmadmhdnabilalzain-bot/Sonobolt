"""Review only the unsealed current142 refusal oracle draft."""
import ast
import hashlib
import json
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI')
H=R/'.runtime/prepared-mix-connected-union-independent'
D=R/'.runtime/prepared142-full-regression-assembly-preparation/refusal-successor/SOURCE-DRAFT.json'
def ref(p):
    body=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def check(row):assert ref(R/row['path'])==row,row
p=json.loads(D.read_bytes())
assert ref(D)['sha256']=='bc552e1f53b8b5fc42ad4bab0b38884725f904538f86d22a4c9204d54555911b'
for key in ('before','after','patch'):check(p[key])
before=(R/p['before']['path']).read_bytes();after=(R/p['after']['path']).read_bytes()
reversed_body=after.decode()
for change in reversed(p['changes']):
    assert reversed_body.count(change['after'])==1
    reversed_body=reversed_body.replace(change['after'],change['before'])
assert reversed_body.encode()==before
tree=ast.parse(after);compile(tree,p['after']['path'],'exec')
functions=[n for n in tree.body if isinstance(n,ast.FunctionDef)]
assert [n.name for n in functions]==['test_public_controller_refuses_unqualified_natural_entries_without_render']
assert functions[0].decorator_list==[] and functions[0].args.args==[]
freeze=json.loads((R/'.runtime/prepared-mix-connected-union-preparation/packet/SOURCE-FREEZE.json').read_bytes())
members=sorted(n[len('src/djai/'):] for n in freeze['candidate_source_members'])
assert len(members)==142
assert hashlib.sha256(json.dumps(members,sort_keys=True,separators=(',',':')).encode()).hexdigest()==p['production_membership_sha256']
receipt={'schema':'prepared142-refusal-draft-independent-source-review-v1','reviewer':'decoder_review',
    'status':'DRAFT_SOURCE_ONLY_NO_SEALED_PACKET_CLEARANCE','references':[ref(D),p['before'],p['after'],p['patch']],
    'checks':{'four_declared_replacements_reverse_byte_exact_original':'PASS','Python_AST_and_in_memory_compile':'PASS',
        'one_genuine_controller_control_no_decorators_or_patch_fixture':'PASS','current142_membership_digest_exact':'PASS'},
    'source_assessment':['Controller lifecycle, PID and birth observation, worker exit2 and unsupported status, verified cleanup, original reports/source hashes, parent grant and child implementation inventory checks remain byte exact outside four declared replacements.',
        'Refusal assertion replacement follows actual current natural_contract shape and strengthens source/report/closure order and semantics, all six missing authorities, exact empty application catalogue and zero worker/render/admitted policy.',
        'No ordinary planner, output_path, render or mix.wav allowance introduced; no skipped check or provider/worker replacement.'],
    'unverified':['Draft remains unsealed; future coherent source membership, operator, budget/model envelope and collector require separate peer.',
        'No execution or current142 full regression outcome; positive connected four mixes still fail and this refusal cannot replace those gates.',
        'No CI, readiness or merge clearance.']}
out=H/'REFUSAL-DRAFT-SOURCE-REVIEW.json'
with out.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
