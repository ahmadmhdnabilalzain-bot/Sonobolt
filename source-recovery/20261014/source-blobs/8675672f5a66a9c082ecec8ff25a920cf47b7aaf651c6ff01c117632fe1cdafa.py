"""Source-only peer of corrected four renders and seven snapshot controls."""
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile
R=Path('C:/Users/Opera/Projects/DJAI')
O=R/'.runtime/prepared-mix-render-recovery-preparation/corrected-source-successor'
OLD=R/'.runtime/prepared-mix-connected-union-preparation'
H=R/'.runtime/prepared-mix-connected-union-independent'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(row):assert ref(R/row['path'])==row,row
def load(p):return json.loads(p.read_bytes())
def functions(t):return {n.name:n for n in t.body if isinstance(n,ast.FunctionDef)}
p=load(O/'SOURCE-PROPOSAL.json')
assert ref(O/'SOURCE-PROPOSAL.json')['sha256']=='2df9fe713f9753ae7d6db9bf1f4d8be5de21e933c807d20d79d183abcb121477'
refs=[ref(O/'SOURCE-PROPOSAL.json')]
for key in ('operator','source_archive','source_freeze','command_manifest','predecessor','semantic_fix','cwd_wrapper_reference'):
    check(p[key]);refs.append(p[key])
f=load(R/p['source_freeze']['path']);plan=load(R/p['command_manifest']['path'])
assert len(f['owned_files'])==159 and len(f['canonical_external_files'])==295
for row in f['owned_files']+f['canonical_external_files']:check(row)
owned={row['path'].split('/packet/',1)[1]:row for row in f['owned_files']}
assert len(owned)==159
assert len([n for n in owned if n.startswith('src/djai/') and n.endswith('.py')])==142
assert len([n for n in owned if n.startswith('tests/') and n.endswith('.py')])==15
old=load(OLD/'packet/SOURCE-FREEZE.json');delta=[]
for row in old['owned_files']:
    check(row);name=row['path'].split('/packet/',1)[1]
    if (R/row['path']).read_bytes()!=(O/'packet'/name).read_bytes():delta.append(name)
assert delta==['src/djai/prepared_set/__init__.py']
assert set(owned)-{r['path'].split('/packet/',1)[1] for r in old['owned_files']}=={'tests/test_natural_compiled_transport.py'}
fix=load(R/p['semantic_fix']['path'])
for row in fix['targets']:
    check(row['after']);assert (O/'packet'/row['target']).read_bytes()==(R/row['after']['path']).read_bytes()
tree=ast.parse((O/'dispatch_once.py').read_bytes())
constants={}
for n in tree.body:
    if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
        try:constants[n.targets[0].id]=ast.literal_eval(n.value)
        except ValueError:pass
assert constants['EXPECTED_BOOT']==p['boot_id_required']=='1c890479-4686-4cb8-974c-130a193a7898'
for prefix,key in [('FREEZE','source_freeze'),('MANIFEST','command_manifest'),('ARCHIVE','source_archive')]:
    assert constants[prefix+'_BYTES']==p[key]['bytes'] and constants[prefix+'_SHA']==p[key]['sha256']
with zipfile.ZipFile(R/p['source_archive']['path']) as z:
    assert z.namelist()==constants['ZIP_NAMES'] and len(z.namelist())==161 and len(set(z.namelist()))==161 and z.testzip() is None
    assert set(z.namelist())==set(owned)|{'SOURCE-FREEZE.json','COMMAND-MANIFEST.json'}
    for name in z.namelist():assert z.read(name)==(O/'packet'/name).read_bytes()
for name in owned:
    if name.endswith('.py'):compile(ast.parse((O/'packet'/name).read_bytes()),name,'exec')
compile(tree,str(O/'dispatch_once.py'),'exec')
oldop=functions(ast.parse((OLD/'dispatch_once.py').read_bytes()));newop=functions(tree)
helpers=['parents','read','physical','fields','hold','capture','prove','publish','encode','members']
for name in helpers:assert ast.dump(oldop[name])==ast.dump(newop[name])
cases=[]
for filename,specific in [('tests/test_natural_execution.py','test_software_calibrated_natural_execution_full_set_pcm'),('tests/test_natural_order_connected.py',None),('tests/test_natural_compiled_transport.py',None)]:
    t=ast.parse((O/'packet'/filename).read_bytes())
    for n in t.body:
        if not isinstance(n,ast.FunctionDef) or not n.name.startswith('test_') or (specific and specific!=n.name):continue
        d=[x for x in n.decorator_list if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr=='parametrize']
        assert len(d)<=1
        suffixes=[''] if not d else ['['+str(v)+']' for v in ast.literal_eval(d[0].args[1])]
        cases.extend({'classname':filename[:-3].replace('/','.'),'name':n.name+s} for s in suffixes)
assert cases==p['expected_cases']==plan['expected_cases']==constants['EXPECTED_CASES'] and len(cases)==11
oldcases=load(OLD/'packet/COMMAND-MANIFEST.json')['expected_cases']
assert cases[:4]==oldcases[69:72]+oldcases[-1:]
assert Counter(r['classname'] for r in cases)==Counter({'tests.test_natural_execution':3,'tests.test_natural_order_connected':1,'tests.test_natural_compiled_transport':7})
assert plan['limits']==p['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert plan['maximum_final_renders']==plan['maximum_create_mix_calls']==4 and plan['maximum_optional_model_calls']==0
assert plan['metadata_bounds']==p['metadata_bounds']=={'members':96,'leaf_bytes':4194304,'total_bytes':33554432,'media_or_models':False}
assert all(plan['environment'][k]=='2' for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'))
assert plan['guard_argv'][9:]==plan['child_argv']
assert p['root_invocation_cwd_independent'][:7]==['/workspaces/djai-engine/.venv/bin/python','-I','-B',p['cwd_wrapper_remote'],'/workspaces/djai-engine/.venv/bin/python','-I','-B']
receipt={'schema':'prepared-mix-render-eleven-independent-source-review-v1','reviewer':'decoder_review','status':'CLEAR_SOURCE_ONLY','actual_target_execution':False,'references':refs,
    'checks':{'all_454_recorded_original_bodies_exact':'PASS','owned_rows':159,'canonical_rows':295,'recursive_production':142,'test_files':15,
        'archive161_literal_order_CRC_and_all_bodies':'PASS','all157_python_bodies_plus_operator_AST_and_compile':'PASS',
        'original157_of158_bodies_preserved_only_init_changed':'PASS','new_semantic_control_and_init_exact_reviewed_source':'PASS',
        'ten_original_operator_helpers_AST_exact':'PASS','eleven_case_IDs_AST_exact_order':'PASS','four_previous_failed_IDs_and_assertions_unchanged':'PASS'},
    'source_assessment':['One corrected immutable compiled-to-execution transport source and one new seven-case test added over exact110 candidate; all other original source/test bodies preserved.',
        'Only four previously failed render controls and seven reached bookkeeping controls selected. No repeat of106 already passing controls. Software fake catalogue/producer remain explicit, no actual model inference.',
        'Original owner/source/canonical membership/tool/runtime metadata guard structure unchanged. One unused TMP candidate, stable boot and original ROOT interpreter; exclusive reservation/publication and final source proof before metadata frame footer.',
        'Collector narrows core owners to four, removes unselected producer/decoder branches, retains original finite core reports and two fixed order observations. No symlink-current aliases, PCM or model bodies; original96/4MiB/32MiB bounds retained.',
        'Whole numerical guard600seconds/3072MiB, available floor256/launch1536, two-thread environment unchanged; four75-second final renders maximum. Runtime remains unmeasured.'],
    'unverified':['Fresh root runtime admission and actual eleven-case original qualification required.',
        'No corrected render pass, whole regression, natural-music calibration, Windows customer flow, CI, readiness or merge clearance.']}
for row in f['owned_files']+f['canonical_external_files']:check(row)
for row in refs:check(row)
out=H/'RENDER-ELEVEN-SOURCE-REVIEW.json'
with out.open('xb') as h:h.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
