"""Source-only independent genuine decoder parent-control peer."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
R=Path('C:/Users/Opera/Projects/DJAI');H=R/'.runtime/decoded-supervised-parent-independent'
O=R/'.runtime/decoded-supervised-parent-control-preparation'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(row):assert ref(R/row['path'])==row,row
p=json.loads((O/'SOURCE-PROPOSAL.json').read_bytes())
assert ref(O/'SOURCE-PROPOSAL.json')['sha256']=='a26c51f741ff1e3a6e1731ee4546fa2982266fd6a81cb7ee6b61386132f49bcf'
refs=[ref(O/'SOURCE-PROPOSAL.json'),p['source_archive'],p['documentation'],p['targets'][0]['after'],*p['unchanged_source_reuse_and_controls']]
for row in refs:check(row)
b=(R/p['targets'][0]['after']['path']).read_bytes();t=ast.parse(b);compile(t,p['targets'][0]['target'],'exec')
fn=next(n for n in t.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_'))
d=fn.decorator_list[0]
assert ast.literal_eval(d.args[1])==(('mp3',44100,2),('flac',48000,2),('wav',48000,1))
ids=ast.literal_eval(next(k.value for k in d.keywords if k.arg=='ids'))
assert ['tests/test_decoded_supervised_parent.py::'+fn.name+'['+i+']' for i in ids]==p['prospective_control_ids']
assert not any(isinstance(n,ast.Name) and n.id=='monkeypatch' for n in ast.walk(t))
assert not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='work' for n in ast.walk(t))
normalizations=[n for n in ast.walk(t) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='normalize_render_source']
assert len(normalizations)==1 and normalizations[0].keywords==[]
with zipfile.ZipFile(R/p['source_archive']['path']) as z:
    assert z.testzip() is None and z.namelist()==[p['targets'][0]['target']]
    assert z.read(p['targets'][0]['target'])==b
receipt={'schema':'decoded-supervised-parent-independent-source-review-v1','reviewer':'decoder_review','status':'CLEAR_SOURCE_ONLY_WITH_EXACT_CANONICAL_GUARD_REQUIREMENT',
    'actual_target_execution':False,'references':refs,
    'checks':{'single_Python_body_AST_and_in_memory_compile':'PASS','three_literal_case_IDs_and_format_matrix':'PASS',
        'no_monkeypatch_direct_work_or_fake_clock':'PASS','one_genuine_default_normalizer_call_site':'PASS','archive_CRC_member_body':'PASS'},
    'source_assessment':['One shared real-monotonic caller context is created before generated-media work; independent enclosing canonical guard retains earlier global600second enforcement. Cooperative callback holds actual parent PID/birth/code and unchanged thread environment.',
        'Three generated two-second format/channel cases invoke unchanged normalizer default, genuine jobs.run_worker, actual worker module and FFmpeg; no real music, model, final render or musical admission.',
        'Observation publishes original job/result/status and physical references, request/raw-result/final-result hashes, actual decoded frames and tone measurements before result assertions. Recursive implementation references, cleanup-complete and remembered PID/birth nonliveness, original caller/worker grants and source ownership are checked.',
        'Raw result hash reconstruction matches inspected _queue_publish JSON encoding; recursive jobs implementation inventory includes held caller/jobs/worker files. Explicit observed-identity cleanup limits remain.'],
    'operator_requirement':'Fixture matches parent basename run_guarded_check.py and exact declared canonical scripts/run_guarded_check.py5768 body. Existing run_guarded_check_tmp.py operator is incompatible; a future operator must use the declared canonical guard with fresh ROOT output-space admission or a separately preserved/reviewed test successor.',
    'unverified':['All three actual child cases and original metadata qualification remain pending.',
        'Source/operator/runtime and finite collector require separate peer; canonical guard ROOT output path differs from TMP guard.',
        'No public MixController workflow, frontend/native inverse or musical phase, full regression, CI, readiness or merge clearance.']}
for row in refs:check(row)
out=H/'SOURCE-REVIEW.json'
with out.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
