"""Frozen source union only; no target import, inference or cloud dispatch."""
import ast
import hashlib
import json
import re
from pathlib import Path
import zipfile
ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=Path(__file__).parent
PACKET=BASE/'packet'
OLD=ROOT/'.runtime/automatic-learned-producer-union-preparation'
NORM=ROOT/'.runtime/decoded-pcm-normalizer-preparation/callback-closure-successor'
ORDER=ROOT/'.runtime/customer-readiness-next-step/natural-automatic-order-preparation'
CONNECTED=ROOT/'.runtime/customer-readiness-next-step/natural-order-connected-control-preparation'
FIX=ROOT/'.runtime/customer-readiness-next-step/natural-original-proof-roundtrip-successor/ordering-composition'
ATTEMPT='9c848a203985436588c8700e8f371ed7'
BOOT='1c890479-4686-4cb8-974c-130a193a7898'
REMOTE='/tmp/djai-prepared-mix-connected-union-'+ATTEMPT
SELF='/tmp/dispatch_prepared_mix_connected_union_'+ATTEMPT+'.py'
ARCHIVE='/tmp/prepared-mix-connected-union-source-'+ATTEMPT+'.zip'
def ref(path):
    body=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def read(row):
    path=ROOT/row['path'];assert ref(path)==row,row['path'];return path.read_bytes()
def write(path,body):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(body)
def enc(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
original=json.loads((OLD/'packet/SOURCE-FREEZE.json').read_bytes())
assert len(original['owned_files'])==150 and len(original['canonical_external_files'])==295
files={}
for row in original['owned_files']:
    name=row['path'].split('/packet/',1)[1];assert name not in files;files[name]=read(row)
for row in original['canonical_external_files']:read(row)
assert ref(OLD/'SOURCE-PROPOSAL.json')['sha256']=='7b54187a2fd799290cb4c46b1f869c2469fe225dda9a3aa6006222e882faef30'
lineage=[]
for component in (NORM,ORDER,FIX):
    proposal=json.loads((component/'SOURCE-PROPOSAL.json').read_bytes())
    for row in proposal['targets']:
        target=row['target']
        if component==NORM:assert target not in files
        elif row['before'] is not None:assert files[target]==read(row['before'])
        else:assert target not in files
        files[target]=read(row['after']);lineage.append({'target':target,'after':row['after']})
order_test=ORDER/'tests/test_natural_order.py'
files['tests/test_natural_order.py']=order_test.read_bytes();lineage.append({'target':'tests/test_natural_order.py','after':ref(order_test)})
cp=json.loads((CONNECTED/'SOURCE-PROPOSAL.json').read_bytes())
for row in cp['owned_files']:read(row)
assert files['tests/test_natural_execution.py']==(CONNECTED/'test_natural_execution.py').read_bytes()
assert files['tests/controlled_sources.py']==(CONNECTED/'controlled_sources.py').read_bytes()
files['tests/test_natural_order_connected.py']=(CONNECTED/'test_natural_order_connected.py').read_bytes()
lineage.append({'target':'tests/test_natural_order_connected.py','after':ref(CONNECTED/'test_natural_order_connected.py')})
jobs_before=files['src/djai/jobs.py']
old="                'djai.rhythm_worker': 'rhythm-model.json'}"
new="                'djai.rhythm_worker': 'rhythm-model.json',\n                'djai.pcm_normalize_worker': 'normalized-pcm.json'}"
assert jobs_before.decode().count(old)==1
files['src/djai/jobs.py']=jobs_before.decode().replace(old,new).encode()
write(BASE/'preserved/jobs-before.py',jobs_before)
jobs_tree=ast.parse(jobs_before);after_tree=ast.parse(files['src/djai/jobs.py'])
def funcs(tree):return {n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
assert set(funcs(jobs_tree))==set(funcs(after_tree))
for name,node in funcs(jobs_tree).items():
    after=funcs(after_tree)[name]
    if name!='run_worker':assert ast.dump(node)==ast.dump(after)
    else:
        oldmap=next(n for n in ast.walk(node) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='expected' for t in n.targets))
        newmap=next(n for n in ast.walk(after) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='expected' for t in n.targets))
        assert ast.literal_eval(newmap.value)==ast.literal_eval(oldmap.value)|{'djai.pcm_normalize_worker':'normalized-pcm.json'}
        newmap.value=oldmap.value;assert ast.dump(node)==ast.dump(after)
sources=sorted(n for n in files if n.startswith('src/djai/') and n.endswith('.py'))
tests=sorted(n for n in files if n.startswith('tests/') and n.endswith('.py'))
assert len(files)==158 and len(sources)==142 and len(tests)==14
for name,body in files.items():
    if name.endswith('.py'):ast.parse(body);compile(body,name,'exec')
    write(PACKET/name,body)
heldplan=json.loads((OLD/'packet/COMMAND-MANIFEST.json').read_bytes())
selected=['tests/test_automatic_analysis.py','tests/test_analysis_obligation_queue.py','tests/test_learned_rhythm_bridge.py',
 'tests/test_natural_learned_observation.py','tests/test_natural_learned_producer.py',
 'tests/test_natural_execution.py::test_software_calibrated_natural_execution_full_set_pcm',
 'tests/test_natural_original_proofs.py','tests/test_pcm_normalize.py','tests/test_decoded_source.py',
 'tests/test_natural_order.py','tests/test_natural_order_connected.py']
expected=[]
for selector in selected:
    name,*function=selector.split('::')
    for node in ast.parse(files[name]).body:
        if not isinstance(node,ast.FunctionDef) or not node.name.startswith('test_') or (function and node.name!=function[0]):continue
        decorators=[d for d in node.decorator_list if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr=='parametrize']
        assert len(decorators)<=1
        suffixes=['']
        if decorators:
            d=decorators[0];assert not d.keywords
            argnames=ast.literal_eval(d.args[0]).split(',');values=ast.literal_eval(d.args[1])
            suffixes=[]
            for index,value in enumerate(values):
                row=value if len(argnames)>1 else (value,)
                assert len(row)==len(argnames)
                ids=[str(v) if isinstance(v,(str,int,float,bool)) or v is None else a+str(index) for a,v in zip(argnames,row)]
                suffixes.append('['+'-'.join(ids)+']')
        expected.extend({'classname':name[:-3].replace('/','.'),'name':node.name+s} for s in suffixes)
assert expected[:69]==heldplan['expected_cases']
assert len(expected)==110 and len({tuple(r.values()) for r in expected})==110
components=[ref(c/'SOURCE-PROPOSAL.json') for c in (OLD,NORM,ORDER,FIX,CONNECTED)]
freeze={**original,'owned_files':[ref(PACKET/n) for n in sorted(files)],'candidate_source_members':sources,'candidate_test_members':tests,'component_proposals':components}
write(PACKET/'SOURCE-FREEZE.json',enc(freeze))
plan={**heldplan,'schema':'prepared-mix-connected-110-command-v1','attempt':ATTEMPT,'candidate_root':REMOTE,'expected_cases':expected,'expected_count':110,
 'boot_id_required':BOOT,'maximum_final_renders':4,'maximum_create_mix_calls':5,'maximum_optional_model_calls':0,
 'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),'source_peer_reference':None,'author_archive_reference':None,
 'source_scope':{'canonical_source':116,'canonical_tests':126,'canonical_scripts':53,'candidate_python':142,'author_owned_rows':158,'author_external_rows':295,'author_archive_members':159},
 'scope':'Controlled software union: unchanged69 learned queue/producer cases, corrected three5/6/7-bar75-second renders, twelve physical-proof persistence controls, nineteen decoder/wrapper controls, six order controls and one shuffled75-second render. No real models, natural calibration, customer-positive or production acceptance.',
 'component_proposals':components,'duration_seconds':75,'sources_per_create_mix':None,
 'metadata_bounds':{'members':96,'leaf_bytes':4194304,'total_bytes':33554432,'media_or_models':False}}
child=['/workspaces/djai-engine/.venv/bin/python','-B','-m','pytest','-q','-vv','-c',REMOTE+'/pytest.ini','--rootdir='+REMOTE,
 *[REMOTE+'/'+s for s in selected],'--import-mode=prepend','-p','no:cacheprovider','--basetemp='+REMOTE+'/pytest-temp','--junitxml='+REMOTE+'/tests.xml']
plan['child_argv']=child
plan['guard_argv']=['/workspaces/djai-engine/.venv/bin/python','-I','-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py','--minimum-launch-mib','1536','--wait-headroom-seconds','0','--',*child]
plan['environment']={k:v.replace(heldplan['candidate_root'],REMOTE) for k,v in heldplan['environment'].items()}
write(PACKET/'COMMAND-MANIFEST.json',enc(plan))
payload={**files,'SOURCE-FREEZE.json':(PACKET/'SOURCE-FREEZE.json').read_bytes(),'COMMAND-MANIFEST.json':(PACKET/'COMMAND-MANIFEST.json').read_bytes()}
names=sorted(payload);assert len(names)==160
archive=BASE/'SOURCE160.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name in names:
        info=zipfile.ZipInfo(name,(2026,10,13,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
        z.writestr(info,payload[name])
with zipfile.ZipFile(archive) as z:
    assert z.namelist()==names and z.testzip() is None
    assert all(z.read(n)==payload[n] for n in names)
operator=(OLD/'dispatch_once.py').read_text()
oldoperator=operator
def replace(before,after,count=1):
    global operator
    assert operator.count(before)==count,(before,operator.count(before));operator=operator.replace(before,after)
def constant(name,value):
    global operator
    val='Path('+repr(value)+')' if name in ('HERE','SELF','ARCHIVE') else repr(value)
    operator,count=re.subn('^'+name+'=.*$',lambda m:name+'='+val,operator,count=1,flags=re.M);assert count==1
for name,value in {'HERE':REMOTE,'SELF':SELF,'ARCHIVE':ARCHIVE,'ATTEMPT':ATTEMPT,'EXPECTED_BOOT':BOOT,'LOCAL_PACKET_PREFIX':PACKET.relative_to(ROOT).as_posix()+'/', 'ZIP_NAMES':names,'EXPECTED_CASES':expected}.items():constant(name,value)
for prefix,path in [('FREEZE',PACKET/'SOURCE-FREEZE.json'),('MANIFEST',PACKET/'COMMAND-MANIFEST.json'),('ARCHIVE',archive)]:
    r=ref(path);constant(prefix+'_BYTES',r['bytes']);constant(prefix+'_SHA',r['sha256'])
replace('One fresh learned producer69 guard; root alone invokes; no model calibration claim.','One fresh connected110 guard; root alone invokes; no natural calibration claim.')
operator=operator.replace('learned-producer-sixty-nine','prepared-mix-connected-110').replace('LEARNED_PRODUCER_SIXTY_NINE','PREPARED_MIX_CONNECTED_110')
replace('len(ZIP_NAMES)==152 and len(set(ZIP_NAMES))==152','len(ZIP_NAMES)==160 and len(set(ZIP_NAMES))==160')
replace("len(freeze['owned_files'])==150","len(freeze['owned_files'])==158")
replace("len({r['path'] for r in rows})==152","len({r['path'] for r in rows})==160")
replace('len(EXPECTED_CASES)==69','len(EXPECTED_CASES)==110')
replace("plan['maximum_final_renders']==0 and plan['maximum_create_mix_calls']==1","plan['maximum_final_renders']==4 and plan['maximum_create_mix_calls']==5")
replace('len(candidate_sources)==139 and len(candidate_tests)==9','len(candidate_sources)==142 and len(candidate_tests)==14')
oldselected=heldplan['child_argv'][10:-7]
needle=','.join('str(HERE/'+repr(s)+')' for s in selected[:5])+','
replace(needle,','.join('str(HERE/'+repr(s)+')' for s in selected)+',')
replace("'candidate_rows':150","'candidate_rows':158")
replace("'candidate_source_count':139","'candidate_source_count':142")
replace('assert len(core_paths)<=1','assert len(core_paths)<=5')
replace('len(metadata)<63','len(metadata)<95')
replace('assert len(metadata)<=64','assert len(metadata)<=96')
replace(repr(heldplan['scope']),repr(plan['scope']))
needle="            for leaf in ('planning.json',):optional(folder/leaf,prefix+leaf)"
replace(needle,needle+"\n            for leaf in ('ORDER-CONNECTED-RESULT.json','ORDER-CONNECTED-PCM-OBSERVATION.json'):\n                optional(folder/leaf,prefix+leaf)")
needle="        for leaf in ('RESERVATION.json','RUNTIME.json','DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):"
extra="""        # Six direct decoder positives publish one fixed JSON each. Original
        # failing decoder controls publish no acceptance leaf. No PCM retained.
        decoder_cases=[]
        if os.path.lexists(basetemp):
            for path in basetemp.iterdir():
                if path.name.startswith('test_full_source_decoder_pres') and not path.is_symlink():
                    assert path.is_dir();parents(path);decoder_cases.append(path)
        assert len(decoder_cases)<=6
        for i,case in enumerate(sorted(decoder_cases)):
            optional(case/'worker'/'normalized-pcm.json','decoder/'+str(i)+'/normalized-pcm.json')
"""
replace(needle,extra+needle)
beforef=funcs(ast.parse(oldoperator));afterf=funcs(ast.parse(operator))
helpers=[n for n in beforef if n!='main'];assert len(helpers)==10
assert all(ast.dump(beforef[n])==ast.dump(afterf[n]) for n in helpers)
compile(operator,'dispatch_once.py','exec')
write(BASE/'dispatch_once.py',operator.encode())
wrapper=ROOT/'.runtime/discovery-current-pyin28-preparation/same-size-successor/root_cwd_wrapper.py'
assert ref(wrapper)['bytes']==152 and ref(wrapper)['sha256']=='b2fcd728660e596e24e2023e4a889443b1a888a4d9237b8390d3c35fb576244b'
scope={'schema':'finite-prepared-mix-connected110-source-proposal-v1','status':'inactive_source_only_requires_union_peers_and_fresh_runtime_admission','source_archive':ref(archive),'source_freeze':ref(PACKET/'SOURCE-FREEZE.json'),'command_manifest':ref(PACKET/'COMMAND-MANIFEST.json'),'operator':ref(BASE/'dispatch_once.py'),'previous_operator':ref(OLD/'dispatch_once.py'),'component_proposals':components,'lineage':lineage,'selected_tests':selected,'static_expected_case_count':110,'expected_cases':expected,'candidate_source_count':142,'candidate_test_files':14,'owned_rows':158,'canonical_external_rows':295,'maximum_final_renders':4,'maximum_create_mix_calls':5,'maximum_learned_model_calls':0,'controlled_residual_calls':2,'limits':plan['limits'],'scope':plan['scope'],'ten_helpers_AST_exact':helpers,'jobs_whitelist_change':{'before':ref(BASE/'preserved/jobs-before.py'),'after':ref(PACKET/'src/djai/jobs.py'),'delta':{'djai.pcm_normalize_worker':'normalized-pcm.json'},'all_other_AST_exact':True},'metadata_bounds':plan['metadata_bounds'],'collector_delta':'Core job limit1→5; original finite report bundles, two fixed order observation leaves per core, six fixed direct decoder JSON leaves, original ten producer JSON leaves. Metadata-only limit64→96, leaf4MiB/expanded32MiB unchanged; no media/models.','boot_id_required':BOOT,'boot_admission':'New root-observed boot; fresh exact-root/owners/runtime/no-jobs preflight still required before dispatch.','transport':{'operator_remote':SELF,'archive_remote':ARCHIVE,'candidate_root':REMOTE},'cwd_wrapper_reference':ref(wrapper),'cwd_wrapper_remote':'/tmp/djai-union-cwd-wrapper-20261013.py','not_included':['Real music/calibration/model inference','Normalized PCM adoption into natural producer or original-to-analysis phase qualification','Canonical installation/CI activation/merge clearance','Unchanged passed first17 pulse/refusal controls are retained as source but not rerun.'],'budget':'Four controlled75-second final renders plus metadata/decoder/queue controls under unchanged600second/3072MiB/twoCPU guard; combined runtime unmeasured, no grant reset.'}
op=scope['operator'];scope['root_invocation_cwd_independent']=['/workspaces/djai-engine/.venv/bin/python','-I','-B',scope['cwd_wrapper_remote'],'/workspaces/djai-engine/.venv/bin/python','-I','-B',SELF,'--no-jobs-asserted','--archive',ARCHIVE,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']]
write(BASE/'SOURCE-PROPOSAL.json',enc(scope))
print(json.dumps({name:ref(path) for name,path in {'proposal':BASE/'SOURCE-PROPOSAL.json','operator':BASE/'dispatch_once.py','archive':archive,'freeze':PACKET/'SOURCE-FREEZE.json','manifest':PACKET/'COMMAND-MANIFEST.json'}.items()},indent=2))
