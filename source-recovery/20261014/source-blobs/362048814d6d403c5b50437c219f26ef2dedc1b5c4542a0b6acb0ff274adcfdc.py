"""Narrow explicit-module binding successor; four unchanged failed renders."""
import ast
import hashlib
import json
import re
from pathlib import Path
import zipfile
ROOT=Path('C:/Users/Opera/Projects/DJAI');BASE=Path(__file__).parent/'module-binding-four-successor';PACKET=BASE/'packet'
OLD=Path(__file__).parent/'corrected-source-successor';FIX=ROOT/'.runtime/natural-render-module-binding-successor'
ATTEMPT='1236fdd6279745889e5d7a56ab7e64f7';REMOTE='/tmp/djai-prepared-render4-'+ATTEMPT
SELF='/tmp/dispatch_prepared_render4_'+ATTEMPT+'.py';ARCHIVE='/tmp/prepared-render4-source-'+ATTEMPT+'.zip'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(r):
    p=ROOT/r['path'];assert ref(p)==r;return p.read_bytes()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
freeze0=json.loads((OLD/'packet/SOURCE-FREEZE.json').read_bytes());files={r['path'].split('/packet/',1)[1]:read(r) for r in freeze0['owned_files']}
assert len(files)==159
for r in freeze0['canonical_external_files']:read(r)
fix=json.loads((FIX/'SOURCE-PROPOSAL.json').read_bytes());assert ref(FIX/'SOURCE-PROPOSAL.json')['sha256']=='fd309c777efc109cf445ccbe81b4af9cad849b20257b947919d855d20f853638'
assert files[fix['target']]==read(fix['before'])==read(fix['retained_original']);files[fix['target']]=read(fix['after'])
for r in fix['unchanged_controls']:read(r)
source=sorted(n for n in files if n.startswith('src/djai/') and n.endswith('.py'));tests=sorted(n for n in files if n.startswith('tests/') and n.endswith('.py'))
assert len(source)==142 and len(tests)==15
for n,b in files.items():
    if n.endswith('.py'):ast.parse(b);compile(b,n,'exec')
    write(PACKET/n,b)
oldplan=json.loads((OLD/'packet/COMMAND-MANIFEST.json').read_bytes());expected=[r for r in oldplan['expected_cases'] if r['classname']!='tests.test_natural_compiled_transport'];assert len(expected)==4
assert [r['classname'].replace('.','/')+'.py::'+r['name'] for r in expected]==fix['next_runtime_cases']
selected=['tests/test_natural_execution.py::test_software_calibrated_natural_execution_full_set_pcm','tests/test_natural_order_connected.py']
freeze={**freeze0,'owned_files':[ref(PACKET/n) for n in sorted(files)],'component_proposals':freeze0['component_proposals']+[ref(FIX/'SOURCE-PROPOSAL.json')]};write(PACKET/'SOURCE-FREEZE.json',enc(freeze))
plan={**oldplan,'schema':'prepared-mix-render-four-command-v1','attempt':ATTEMPT,'candidate_root':REMOTE,'expected_cases':expected,'expected_count':4,
 'source_freeze_reference':ref(PACKET/'SOURCE-FREEZE.json'),'component_proposals':freeze['component_proposals'],
 'scope':'Four unchanged controlled75-second render cases, with only explicit renderer submodule import repair. Prior106+7 passing controls retained separately and not rerun. No real models, natural calibration, customer-positive or production acceptance.'}
child=['/workspaces/djai-engine/.venv/bin/python','-B','-m','pytest','-q','-vv','-c',REMOTE+'/pytest.ini','--rootdir='+REMOTE,*[REMOTE+'/'+s for s in selected],
 '--import-mode=prepend','-p','no:cacheprovider','--basetemp='+REMOTE+'/pytest-temp','--junitxml='+REMOTE+'/tests.xml']
plan['child_argv']=child;plan['guard_argv']=['/workspaces/djai-engine/.venv/bin/python','-I','-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py','--minimum-launch-mib','1536','--wait-headroom-seconds','0','--',*child]
plan['environment']={k:v.replace(oldplan['candidate_root'],REMOTE) for k,v in oldplan['environment'].items()};write(PACKET/'COMMAND-MANIFEST.json',enc(plan))
payload={**files,'SOURCE-FREEZE.json':(PACKET/'SOURCE-FREEZE.json').read_bytes(),'COMMAND-MANIFEST.json':(PACKET/'COMMAND-MANIFEST.json').read_bytes()};names=sorted(payload);assert len(names)==161
archive=BASE/'SOURCE161.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for n in names:
        info=zipfile.ZipInfo(n,(2026,10,13,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,payload[n])
with zipfile.ZipFile(archive) as z:assert z.namelist()==names and z.testzip() is None and all(z.read(n)==payload[n] for n in names)
operator=(OLD/'dispatch_once.py').read_text();original=operator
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
replace('One corrected render11 guard; root alone invokes; no natural calibration claim.','Four corrected render cases; root alone invokes; no natural calibration claim.')
operator=operator.replace('prepared-mix-render-eleven','prepared-mix-render-four').replace('PREPARED_MIX_RENDER_ELEVEN','PREPARED_MIX_RENDER_FOUR')
replace('len(EXPECTED_CASES)==11','len(EXPECTED_CASES)==4')
replace("str(HERE/'tests/test_natural_order_connected.py'),str(HERE/'tests/test_natural_compiled_transport.py'),","str(HERE/'tests/test_natural_order_connected.py'),")
replace(repr(oldplan['scope']),repr(plan['scope']))
helpers=lambda t:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(t).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert helpers(operator)==helpers(original) and len(helpers(operator))==10
compile(operator,'dispatch_once.py','exec');write(BASE/'dispatch_once.py',operator.encode())
oldproposal=json.loads((OLD/'SOURCE-PROPOSAL.json').read_bytes())
scope={**oldproposal,'schema':'explicit-renderer-module-four-source-successor-v1','status':'inactive_source_requires_nonauthor_peer_and_actual_four_guard',
 'source_archive':ref(archive),'source_freeze':ref(PACKET/'SOURCE-FREEZE.json'),'command_manifest':ref(PACKET/'COMMAND-MANIFEST.json'),'operator':ref(BASE/'dispatch_once.py'),
 'predecessor':ref(OLD/'SOURCE-PROPOSAL.json'),'module_binding_fix':ref(FIX/'SOURCE-PROPOSAL.json'),'semantic_fix':oldproposal['semantic_fix'],
 'expected_cases':expected,'static_expected_case_count':4,'scope':plan['scope'],'source_delta':'Only explicit importlib renderer-module binding changes; every existing natural_execution function/class AST unchanged; no new tests.','collector_delta':'Exact original core4 report/order collector unchanged; four failed cases only selected.',
 'transport':{'operator_remote':SELF,'archive_remote':ARCHIVE,'candidate_root':REMOTE}}
op=scope['operator'];scope['root_invocation_cwd_independent']=['/workspaces/djai-engine/.venv/bin/python','-I','-B',scope['cwd_wrapper_remote'],'/workspaces/djai-engine/.venv/bin/python','-I','-B',SELF,'--no-jobs-asserted','--archive',ARCHIVE,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']]
write(BASE/'SOURCE-PROPOSAL.json',enc(scope));print(json.dumps({n:ref(p) for n,p in {'proposal':BASE/'SOURCE-PROPOSAL.json','operator':BASE/'dispatch_once.py','archive':archive,'freeze':PACKET/'SOURCE-FREEZE.json','manifest':PACKET/'COMMAND-MANIFEST.json'}.items()},indent=2))
