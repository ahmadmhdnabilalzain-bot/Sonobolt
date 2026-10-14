"""Independent private decoder-bundle source peer; stdlib only."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
R=Path('C:/Users/Opera/Projects/DJAI');H=R/'.runtime/decoded-input-bundle-independent'
O=R/'.runtime/decoded-source-production-integration-design'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(row):assert ref(R/row['path'])==row,row
p=json.loads((O/'SOURCE-PROPOSAL.json').read_bytes())
assert ref(O/'SOURCE-PROPOSAL.json')['sha256']=='d370c693217588b67739c2217eeee90aac6b2f3ecc6b019c794645a6114430b7'
refs=[ref(O/'SOURCE-PROPOSAL.json'),p['source_archive'],p['design']]
trees={}
for row in p['targets']:
    for key in ('before','after','retained_original'):
        if row.get(key):check(row[key]);refs.append(row[key])
    b=(R/row['after']['path']).read_bytes();trees[row['target']]=ast.parse(b);compile(b,row['target'],'exec')
for row in p['unchanged_source_reuse_and_reviewed_controls']:check(row);refs.append(row)
check(p['source_archive']);check(p['design'])
before=ast.parse((R/p['targets'][0]['before']['path']).read_bytes());after=trees['src/djai/prepared_set/decoded_source.py']
def functions(t):return {n.name:n for n in t.body if isinstance(n,ast.FunctionDef)}
bf=functions(before);af=functions(after)
assert ast.dump(bf['_context_identity'])==ast.dump(af['_context_identity'])
def nested(fn):return {n.name:n for n in fn.body if isinstance(n,ast.FunctionDef)}
for name in ('prove_context','guard'):assert ast.dump(nested(bf['normalize_render_source'])[name])==ast.dump(nested(af['normalize_render_source'])[name])
assert [ast.literal_eval(v) for v in af['normalize_render_source'].args.kw_defaults]==[1,0]
cases=[]
for target in ('tests/test_decoded_mix_inputs.py','tests/test_decoded_fair_grant.py'):
    for fn in trees[target].body:
        if not isinstance(fn,ast.FunctionDef) or not fn.name.startswith('test_'):continue
        ds=[d for d in fn.decorator_list if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr=='parametrize']
        assert len(ds)<=1
        suffixes=['']
        if ds:
            d=ds[0];values=ast.literal_eval(d.args[1]);idskw=[k for k in d.keywords if k.arg=='ids']
            if idskw:
                ids=ast.literal_eval(idskw[0].value);assert len(ids)==len(values)
            else:ids=[str(v) for v in values]
            suffixes=['['+v+']' for v in ids]
        cases.extend(target+'::'+fn.name+s for s in suffixes)
assert cases==p['prospective_control_ids'] and len(set(cases))==23
with zipfile.ZipFile(R/p['source_archive']['path']) as z:
    assert z.testzip() is None and z.namelist()==[row['target'] for row in p['targets']]
    for row in p['targets']:assert z.read(row['target'])==(R/row['after']['path']).read_bytes()
receipt={'schema':'decoded-private-input-bundle-independent-source-review-v1','reviewer':'decoder_review','status':'HOLD_FINAL_OR_REUSED_VERIFICATION_GRANT_SEAM',
    'actual_target_execution':False,'references':refs,
    'checks':{'four_Python_bodies_AST_and_in_memory_compile':'PASS','twenty_three_case_IDs_AST_exact_unique':'PASS',
        'archive_CRC_literal_members_and_bodies':'PASS','original_wrapper_context_and_guard_AST_preserved':'PASS','default_operation_reservation_one_zero':'PASS'},
    'source_assessment':['Private factory retains original saved customer request and encoded owners, creates separate truthful canonical request identity and preserves IDs/order/target/instruction data. Unsupported frontend/inverse/musical admission is explicit.',
        'Normalizer fair grant reserves baseline startup and rendering, shares outstanding normalization/analysis operations, and validates exact integer reservation limits before worker. Fake transport controls do not establish actual decodes.',
        'Bundle stores original physical proofs, output/result/source bindings and private folder marker, rejects owner/reference/context/launch mutation, and exposes defensive request/snapshot copies.'],
    'findings':[{'id':'B1-final-grant','file':'src/djai/prepared_set/decoded_mix_inputs.py','symbols':['_DecodedMixInputs.verify','prepare_decoded_mix_inputs final return'],
        'issue':'verify compares context fields and hashes owners but does not observe current deadline or fatal state. Factory final sequence guard(); a.verify(proofs); result.verify(...); return permits final expensive full-source proof passes to consume the original deadline; reused analysis_request/snapshot can verify an expired unchanged context.',
        'required':'Preserve original inherited identity and fatal semantics; observe original context clock before final proof, validate after that callback, charge callback-free proof elapsed to the same original deadline before return. Reuse existing Completion/NaturalCompletion pattern. Add reached expired-after-binding and final-proof-overrun controls without resetting grants or weakening owner checks.',
        'scope':'Physical-only bundle currently grants no render and is not integrated. This is a source-level whole-job budget seam, not a claimed observed customer/runtime failure.'}],
    'unverified':['Twenty-three controls and unchanged nineteen worker/wrapper controls have not executed for this candidate.',
        'No mix_job/customer integration, frontend origin/coverage, native inverse, musical admission, real-song/20-source feasibility, full regression, CI, readiness or merge clearance.']}
for row in refs:check(row)
out=H/'SOURCE-REVIEW-HOLD.json'
with out.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
