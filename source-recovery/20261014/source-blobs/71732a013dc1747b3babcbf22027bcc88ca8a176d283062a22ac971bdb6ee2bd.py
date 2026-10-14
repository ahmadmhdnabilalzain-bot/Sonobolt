"""Nonauthor source and operator peer; stdlib only, no target execution."""
import ast
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import zipfile

R=Path('C:/Users/Opera/Projects/DJAI')
O=R/'.runtime/prepared-mix-connected-union-preparation'
H=R/'.runtime/prepared-mix-connected-union-independent'
OLD=R/'.runtime/automatic-learned-producer-union-preparation'

def ref(p):
    b=p.read_bytes()
    return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def check(row):
    assert ref(R/row['path'])==row,row

def load(p):return json.loads(p.read_bytes())
def functions(tree):return {n.name:n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
def constants(tree):
    result={}
    for n in tree.body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            try:result[n.targets[0].id]=ast.literal_eval(n.value)
            except ValueError:pass
    return result

p=load(O/'SOURCE-PROPOSAL.json')
assert ref(O/'SOURCE-PROPOSAL.json')['sha256']=='a4f87eed81e66904287bbd8a3eb0a1d0677b84091f3f48aec9759dd4c66dd60e'
refs=[ref(O/'SOURCE-PROPOSAL.json')]
for key in ('operator','previous_operator','source_archive','source_freeze','command_manifest','cwd_wrapper_reference'):
    check(p[key]);refs.append(p[key])
for row in p['component_proposals']:check(row);refs.append(row)
freeze=load(R/p['source_freeze']['path']);plan=load(R/p['command_manifest']['path'])
rows=freeze['owned_files']+freeze['canonical_external_files']
assert len(freeze['owned_files'])==158 and len(freeze['canonical_external_files'])==295
for row in rows:check(row)
prefix=p['source_freeze']['path'].rsplit('/',1)[0]+'/'
owned={row['path'][len(prefix):]:row for row in freeze['owned_files']}
assert all(row['path'].startswith(prefix) for row in freeze['owned_files'])
assert len(owned)==158
assert len([n for n in owned if n.startswith('src/djai/') and n.endswith('.py')])==142
assert len([n for n in owned if n.startswith('tests/') and n.endswith('.py')])==14
assert [len(freeze[k]) for k in ('production_members','permanent_test_members','script_members')]==[116,126,53]
operator_tree=ast.parse((O/'dispatch_once.py').read_bytes())
op=constants(operator_tree)
assert op['EXPECTED_BOOT']=='1c890479-4686-4cb8-974c-130a193a7898'
for name,key in [('FREEZE','source_freeze'),('MANIFEST','command_manifest'),('ARCHIVE','source_archive')]:
    assert op[name+'_BYTES']==p[key]['bytes'] and op[name+'_SHA']==p[key]['sha256']
with zipfile.ZipFile(R/p['source_archive']['path']) as z:
    assert z.namelist()==op['ZIP_NAMES'] and len(z.namelist())==160 and z.testzip() is None
    assert len(set(z.namelist()))==160
    for name in z.namelist():assert z.read(name)==(O/'packet'/name).read_bytes()
    assert set(z.namelist())==set(owned)|{'SOURCE-FREEZE.json','COMMAND-MANIFEST.json'}
for name in owned:
    if name.endswith('.py'):compile(ast.parse((O/'packet'/name).read_bytes()),name,'exec')
compile(operator_tree,str(O/'dispatch_once.py'),'exec')

oldfreeze=load(OLD/'packet/SOURCE-FREEZE.json')
changed=[]
for row in oldfreeze['owned_files']:
    check(row)
    name=row['path'].split('/packet/',1)[1]
    if (R/row['path']).read_bytes()!=(O/'packet'/name).read_bytes():changed.append(name)
assert sorted(changed)==['src/djai/jobs.py','src/djai/prepared_set/natural_program.py','src/djai/prepared_set/natural_render_contract.py']
assert len(set(owned)-{row['path'].split('/packet/',1)[1] for row in oldfreeze['owned_files']})==8
final_lineage = {}
for row in p['lineage']:
    check(row['after']); final_lineage[row['target']] = row
for row in final_lineage.values():
    assert (O/'packet'/row['target']).read_bytes()==(R/row['after']['path']).read_bytes()

before=ast.parse((OLD/'packet/src/djai/jobs.py').read_bytes())
after=ast.parse((O/'packet/src/djai/jobs.py').read_bytes())
bfn=functions(before);afn=functions(after)
assert bfn.keys()==afn.keys()
for name in bfn:
    if name!='run_worker':assert ast.dump(bfn[name])==ast.dump(afn[name])
    else:
        def expected(node):
            return next(n for n in ast.walk(node) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='expected' for t in n.targets))
        bm=expected(bfn[name]);am=expected(afn[name])
        assert ast.literal_eval(am.value)==ast.literal_eval(bm.value)|{'djai.pcm_normalize_worker':'normalized-pcm.json'}
        am.value=deepcopy(bm.value)
        assert ast.dump(bfn[name])==ast.dump(afn[name])
oldop=functions(ast.parse((OLD/'dispatch_once.py').read_bytes()));newop=functions(operator_tree)
assert p['ten_helpers_AST_exact']==['parents','read','physical','fields','hold','capture','prove','publish','encode','members']
for name in p['ten_helpers_AST_exact']:assert ast.dump(oldop[name])==ast.dump(newop[name])

cases=[]
for selected in p['selected_tests']:
    filename,_,specific=selected.partition('::')
    tree=ast.parse((O/'packet'/filename).read_bytes())
    for node in tree.body:
        if not isinstance(node,ast.FunctionDef) or not node.name.startswith('test_') or (specific and node.name!=specific):continue
        params=[d for d in node.decorator_list if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr=='parametrize']
        assert len(params)<=1
        ids=['']
        if params:
            d=params[0];assert not d.keywords
            names=[v.strip() for v in ast.literal_eval(d.args[0]).split(',')]
            vals=ast.literal_eval(d.args[1]);ids=[]
            for i,value in enumerate(vals):
                valsrow=(value,) if len(names)==1 else value
                assert len(valsrow)==len(names)
                ids.append('['+'-'.join(str(v) if type(v) in (str,int,float,bool,type(None)) else name+str(i) for name,v in zip(names,valsrow))+']')
        cases.extend({'classname':filename[:-3].replace('/','.'),'name':node.name+i} for i in ids)
assert cases==p['expected_cases']==plan['expected_cases']==op['EXPECTED_CASES']
assert len(cases)==110 and len({tuple(row.values()) for row in cases})==110
assert cases[:69]==load(OLD/'packet/COMMAND-MANIFEST.json')['expected_cases']
assert Counter(row['classname'] for row in cases)==Counter({'tests.test_automatic_analysis':38,'tests.test_analysis_obligation_queue':10,
    'tests.test_learned_rhythm_bridge':14,'tests.test_natural_learned_observation':6,'tests.test_natural_learned_producer':1,
    'tests.test_natural_execution':3,'tests.test_natural_original_proofs':12,'tests.test_pcm_normalize':11,
    'tests.test_decoded_source':8,'tests.test_natural_order':6,'tests.test_natural_order_connected':1})
assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert plan['maximum_final_renders']==4 and plan['maximum_create_mix_calls']==5 and plan['maximum_optional_model_calls']==0
assert plan['metadata_bounds']=={'members':96,'leaf_bytes':4194304,'total_bytes':33554432,'media_or_models':False}
assert plan['canonical_activation'] is False and plan['natural_calibration_or_acceptance'] is False
assert plan['guard_argv'][:10]==['/workspaces/djai-engine/.venv/bin/python','-I','-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py','--minimum-launch-mib','1536','--wait-headroom-seconds','0','--',plan['child_argv'][0]]
assert plan['guard_argv'][9:]==plan['child_argv']
assert '--import-mode=prepend' in plan['child_argv'] and '-p' in plan['child_argv'] and 'no:cacheprovider' in plan['child_argv']
assert p['root_invocation_cwd_independent'][:7]==['/workspaces/djai-engine/.venv/bin/python','-I','-B',p['cwd_wrapper_remote'],'/workspaces/djai-engine/.venv/bin/python','-I','-B']

receipt={'schema':'prepared-mix-connected110-independent-source-review-v1','reviewer':'decoder_review','status':'CLEAR_SOURCE_ONLY',
    'actual_target_execution':False,'references':refs,
    'checks':{'owned_rows':158,'canonical_external_rows':295,'all_453_original_recorded_bodies_exact':'PASS',
        'recursive_production':142,'test_files':14,'archive_members':160,'archive_literal_order_and_CRC_and_all_bodies':'PASS',
        'all_156_python_bodies_plus_operator_AST_and_in_memory_compile':'PASS','case_AST_derivation_110_exact_order_unique':'PASS',
        'unchanged_69_cases_and_147_original_owned_bodies':'PASS','intended_replacement_files':changed,
        'lineage_component_bodies_exact':'PASS','jobs_single_new_worker_and_every_original_function_AST_preserved':'PASS',
        'ten_original_operator_helpers_AST_preserved':'PASS'},
    'source_assessment':['Dependency fix reuses lossless original-proof normalization in compiler including final proof union; strict original tuple verifier remains unchanged. Original three failed renderer controls retain every original assertion.',
        'Exact nineteen decoder/wrapper, six ordering and one shuffled-render source controls included from independently read held successors. Decoder whitelist adds one exact module/result pair.',
        'One TMP candidate with exclusive reservation; exact fixed boot, ROOT interpreter, guard/source/tool/runtime metadata retained pre/post; canonical source membership preserved. No real model or calibration inference in selected controls.',
        'Guard remains600seconds/3072MiB with two-thread environment and zero wait. Four75-second renders maximum plus one technical create_mix; combined runtime is unmeasured.',
        'Collector uses original direct unique five core owners, excludes symlink current aliases, and bounds directory depth/count. Five finite core bundles, ten producer JSON leaves, six direct decoder JSONs and two fixed order observations are optional metadata only. No waveform or model bodies.',
        'Collector96member/4MiBleaf/32MiBexpanded and ZIP bounds; final source/owner proof precedes begin and footer; failed publication retracts only same original completion owner. Runtime/package metadata is retained without a full third-party-code closure claim.'],
    'unverified':['No actual collection or numerical tests executed by this reviewer. Root must perform fresh runtime admission before dispatch.',
        'No normalized PCM adoption into natural producer or decoded-to-analysis phase verification. Whole product source integration, native Windows workflow, regression and exact-head CI remain pending.',
        'Software fixtures do not establish natural calibration, customer quality, engine readiness or merge clearance.']}
for row in rows:check(row)
for row in refs:check(row)
out=H/'SOURCE-REVIEW.json'
with out.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(out),sort_keys=True))
