"""Single corrected-source11 packet; source-only, root alone may dispatch."""
import ast
import hashlib
import json
import re
from pathlib import Path
import zipfile
ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=Path(__file__).parent/'corrected-source-successor';PACKET=BASE/'packet'
OLD=ROOT/'.runtime/prepared-mix-connected-union-preparation'
FIX=ROOT/'.runtime/natural-compiled-transport-snapshot-successor'
ATTEMPT='71a6651bf5e341088e1a68462e28a8d3';REMOTE='/tmp/djai-prepared-render11-'+ATTEMPT
SELF='/tmp/dispatch_prepared_render11_'+ATTEMPT+'.py';ARCHIVE='/tmp/prepared-render11-source-'+ATTEMPT+'.zip'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(row):
    p=ROOT/row['path'];assert ref(p)==row;return p.read_bytes()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
original=json.loads((OLD/'packet/SOURCE-FREEZE.json').read_bytes())
files={r['path'].split('/packet/',1)[1]:read(r) for r in original['owned_files']}
assert len(files)==158
for r in original['canonical_external_files']:read(r)
proposal=json.loads((FIX/'SOURCE-PROPOSAL.json').read_bytes())
assert ref(FIX/'SOURCE-PROPOSAL.json')['sha256']=='ba82759bde5c384dbb2d931d966d0baf64184a562c1c8c150ded3b7fc371b34d'
for row in proposal['targets']:
    name=row['target']
    if row['before'] is not None:assert files[name]==read(row['before'])
    else:assert name not in files
    files[name]=read(row['after'])
for row in proposal['unchanged_original_source_and_controls']:read(row)
sources=sorted(n for n in files if n.startswith('src/djai/') and n.endswith('.py'))
tests=sorted(n for n in files if n.startswith('tests/') and n.endswith('.py'))
assert len(files)==159 and len(sources)==142 and len(tests)==15
for name,b in files.items():
    if name.endswith('.py'):ast.parse(b);compile(b,name,'exec')
    write(PACKET/name,b)
oldplan=json.loads((OLD/'packet/COMMAND-MANIFEST.json').read_bytes())
selected=['tests/test_natural_execution.py::test_software_calibrated_natural_execution_full_set_pcm','tests/test_natural_order_connected.py','tests/test_natural_compiled_transport.py']
expected=[r for r in oldplan['expected_cases'] if r['classname'] in ('tests.test_natural_execution','tests.test_natural_order_connected')]
assert len(expected)==4
tree=ast.parse(files['tests/test_natural_compiled_transport.py']);newcases=[]
for n in tree.body:
    if not isinstance(n,ast.FunctionDef) or not n.name.startswith('test_'):continue
    d=n.decorator_list[0];assert isinstance(d,ast.Call) and not d.keywords
    newcases += [{'classname':'tests.test_natural_compiled_transport','name':n.name+'['+v+']'} for v in ast.literal_eval(d.args[1])]
assert len(newcases)==7
assert ['tests/test_natural_compiled_transport.py::'+r['name'] for r in newcases]==proposal['prospective_control_ids']
expected+=newcases;assert len(expected)==11
freeze={**original,'owned_files':[ref(PACKET/n) for n in sorted(files)],'candidate_source_members':sources,'candidate_test_members':tests,
 'component_proposals':original['component_proposals']+[ref(FIX/'SOURCE-PROPOSAL.json')]}
write(PACKET/'SOURCE-FREEZE.json',enc(freeze))
plan={**oldplan,'schema':'prepared-mix-render-eleven-command-v1','attempt':ATTEMPT,'candidate_root':REMOTE,'expected_cases':expected,'expected_count':11,
 'maximum_create_mix_calls':4,'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),'source_peer_reference':None,
 'source_scope':{'canonical_source':116,'canonical_tests':126,'canonical_scripts':53,'candidate_python':142,'author_owned_rows':159,'author_external_rows':295,'author_archive_members':160},
 'component_proposals':freeze['component_proposals'],
 'scope':'Four unchanged previously failed controlled75-second renders plus seven reached compiled/transport/source/report/context bookkeeping controls. Corrected immutable compiled-to-transport handoff; no repeated106 passed controls, real models, natural calibration or production/customer acceptance.'}
child=['/workspaces/djai-engine/.venv/bin/python','-B','-m','pytest','-q','-vv','-c',REMOTE+'/pytest.ini','--rootdir='+REMOTE,
 *[REMOTE+'/'+s for s in selected],'--import-mode=prepend','-p','no:cacheprovider','--basetemp='+REMOTE+'/pytest-temp','--junitxml='+REMOTE+'/tests.xml']
plan['child_argv']=child;plan['guard_argv']=['/workspaces/djai-engine/.venv/bin/python','-I','-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py','--minimum-launch-mib','1536','--wait-headroom-seconds','0','--',*child]
plan['environment']={k:v.replace(oldplan['candidate_root'],REMOTE) for k,v in oldplan['environment'].items()}
write(PACKET/'COMMAND-MANIFEST.json',enc(plan))
payload={**files,'SOURCE-FREEZE.json':(PACKET/'SOURCE-FREEZE.json').read_bytes(),'COMMAND-MANIFEST.json':(PACKET/'COMMAND-MANIFEST.json').read_bytes()}
names=sorted(payload);archive=BASE/'SOURCE161.zip';assert len(names)==161
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for n in names:
        info=zipfile.ZipInfo(n,(2026,10,13,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,payload[n])
with zipfile.ZipFile(archive) as z:assert z.namelist()==names and z.testzip() is None and all(z.read(n)==payload[n] for n in names)
operator=(OLD/'dispatch_once.py').read_text();oldoperator=operator
def constant(n,v):
    global operator
    value='Path('+repr(v)+')' if n in ('HERE','SELF','ARCHIVE') else repr(v)
    operator,count=re.subn('^'+n+'=.*$',lambda m:n+'='+value,operator,count=1,flags=re.M);assert count==1
def replace(a,b):
    global operator
    assert operator.count(a)==1,(a,operator.count(a));operator=operator.replace(a,b)
for n,v in {'HERE':REMOTE,'SELF':SELF,'ARCHIVE':ARCHIVE,'ATTEMPT':ATTEMPT,'LOCAL_PACKET_PREFIX':PACKET.relative_to(ROOT).as_posix()+'/', 'ZIP_NAMES':names,'EXPECTED_CASES':expected}.items():constant(n,v)
for prefix,p in [('FREEZE',PACKET/'SOURCE-FREEZE.json'),('MANIFEST',PACKET/'COMMAND-MANIFEST.json'),('ARCHIVE',archive)]:
    r=ref(p);constant(prefix+'_BYTES',r['bytes']);constant(prefix+'_SHA',r['sha256'])
replace('One fresh connected110 guard; root alone invokes; no natural calibration claim.','One corrected render11 guard; root alone invokes; no natural calibration claim.')
operator=operator.replace('prepared-mix-connected-110','prepared-mix-render-eleven').replace('PREPARED_MIX_CONNECTED_110','PREPARED_MIX_RENDER_ELEVEN')
for a,b in [('len(ZIP_NAMES)==160 and len(set(ZIP_NAMES))==160','len(ZIP_NAMES)==161 and len(set(ZIP_NAMES))==161'),("len(freeze['owned_files'])==158","len(freeze['owned_files'])==159"),("len({r['path'] for r in rows})==160","len({r['path'] for r in rows})==161"),('len(EXPECTED_CASES)==110','len(EXPECTED_CASES)==11'),("plan['maximum_final_renders']==4 and plan['maximum_create_mix_calls']==5","plan['maximum_final_renders']==4 and plan['maximum_create_mix_calls']==4"),('len(candidate_sources)==142 and len(candidate_tests)==14','len(candidate_sources)==142 and len(candidate_tests)==15'),("'candidate_rows':158","'candidate_rows':159"),('assert len(core_paths)<=5','assert len(core_paths)<=4'),(repr(oldplan['scope']),repr(plan['scope']))]:replace(a,b)
oldselectors=json.loads((OLD/'SOURCE-PROPOSAL.json').read_bytes())['selected_tests']
replace(','.join('str(HERE/'+repr(s)+')' for s in oldselectors)+',',','.join('str(HERE/'+repr(s)+')' for s in selected)+',')
begin=operator.index('        # The genuine producer control emits these ten fixed software metadata')
end=operator.index("        for leaf in ('RESERVATION.json','RUNTIME.json','DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):",begin)
operator=operator[:begin]+operator[end:]
functions=lambda txt:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(txt).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert functions(operator)==functions(oldoperator) and len(functions(operator))==10
compile(operator,'dispatch_once.py','exec');write(BASE/'dispatch_once.py',operator.encode())
scope={'schema':'corrected-compiled-transport-render-eleven-source-proposal-v1','status':'inactive_requires_source_peers_and_actual_guard',
 'source_archive':ref(archive),'source_freeze':ref(PACKET/'SOURCE-FREEZE.json'),'command_manifest':ref(PACKET/'COMMAND-MANIFEST.json'),'operator':ref(BASE/'dispatch_once.py'),
 'predecessor':ref(OLD/'SOURCE-PROPOSAL.json'),'semantic_fix':ref(FIX/'SOURCE-PROPOSAL.json'),'expected_cases':expected,'static_expected_case_count':11,
 'candidate_source_count':142,'candidate_test_files':15,'owned_rows':159,'canonical_external_rows':295,'maximum_final_renders':4,'maximum_optional_model_calls':0,'maximum_create_mix_calls':4,
 'limits':plan['limits'],'cpu_threads':2,'metadata_bounds':plan['metadata_bounds'],'ten_helpers_AST_exact':True,
 'source_delta':'Only exact reviewed compiled transport snapshot source and its seven reached controls; all prior158 rows exact except __init__.py.',
 'collector_delta':'Coremax5→4; remove unselected producer and decoder collector branches, retain original core reports and two fixed order leaves. Existing96/4MiB/32MiB bounds unchanged.',
 'scope':plan['scope'],'transport':{'operator_remote':SELF,'archive_remote':ARCHIVE,'candidate_root':REMOTE},
 'boot_id_required':plan['boot_id_required'],'boot_admission':'Last root observation; fresh no-jobs/boot/source/runtime ownership verification required before invocation.',
 'cwd_wrapper_reference':{'path':'.runtime/discovery-current-pyin28-preparation/same-size-successor/root_cwd_wrapper.py','bytes':152,'sha256':'b2fcd728660e596e24e2023e4a889443b1a888a4d9237b8390d3c35fb576244b'},
 'cwd_wrapper_remote':'/tmp/djai-union-cwd-wrapper-20261013.py','not_done':['No target imports, numerical or cloud actions.','No activation, CI, full-regression acceptance, natural calibration, readiness or merge clearance.']}
op=scope['operator'];scope['root_invocation_cwd_independent']=['/workspaces/djai-engine/.venv/bin/python','-I','-B',scope['cwd_wrapper_remote'],'/workspaces/djai-engine/.venv/bin/python','-I','-B',SELF,'--no-jobs-asserted','--archive',ARCHIVE,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']]
write(BASE/'SOURCE-PROPOSAL.json',enc(scope))
print(json.dumps({n:ref(p) for n,p in {'proposal':BASE/'SOURCE-PROPOSAL.json','operator':BASE/'dispatch_once.py','archive':archive,'freeze':PACKET/'SOURCE-FREEZE.json','manifest':PACKET/'COMMAND-MANIFEST.json'}.items()},indent=2))
