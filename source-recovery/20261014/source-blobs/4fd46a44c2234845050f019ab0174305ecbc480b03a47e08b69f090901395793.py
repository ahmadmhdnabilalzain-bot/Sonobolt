"""Source-only packet author; never imports a project module or invokes a job."""
import ast
import hashlib
import json
from pathlib import Path
import uuid
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT/'.runtime/jamalt-discovery-prerequisite-recovery/fresh-controls'
PACKET = HERE/'packet'
REMOTE = '/tmp/djai-fresh-controls-'+uuid.uuid4().hex
ATTEMPTS = {name: uuid.uuid4().hex for name in ('discovery10','pyin28')}
def encoded(x): return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f: f.write(raw)
def ref(path, spelling=None):
    b=path.read_bytes()
    return {'path':spelling or path.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def tree(raw): return ast.parse(raw.decode())
def cases(raw): return {n.name:ast.dump(n,include_attributes=False) for n in tree(raw).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')}

inventory=ROOT/'.runtime/JAMALT-DISCOVERY-PREREQUISITE-INVENTORY.json'
assert ref(inventory)['sha256']=='52839a8ce88c5ce5e7626128a1edfba0d5bf19d1e193633a5684855ea64e15e0'
i=json.loads(inventory.read_bytes())['canonical242']
assert i['all_current_rows_and_membership_match'] and not i['changes_between_two_reads']
epochrows=i['epoch_rows']; assert len(epochrows)==242
membership={'src/djai':i['production_after']['members'],'tests':i['permanent_tests_after']['members']}
assert len(membership['src/djai'])==116 and len(membership['tests'])==126
subject=next(r for r in epochrows if r['path']=='src/djai/automatic_analysis.py')
assert subject['bytes']==85159 and subject['sha256']=='2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'
old=ROOT/'.runtime/discovery-retention-tmp-installation-successor/packet'
oldtest=old/'controls/test_discovery_proof_reuse.py'
raw=oldtest.read_bytes().replace(b'63c74c9931c14472b6014290c90b6e79',ATTEMPTS['discovery10'].encode())
discoveryroot='/tmp/djai-discovery-retention-'+ATTEMPTS['discovery10']
assert cases(raw)==cases(oldtest.read_bytes()) and len(cases(raw))==10
put(PACKET/'discovery/controls/test_discovery_proof_reuse.py',raw)
oldfreeze=json.loads((old/'controls/SOURCE-FREEZE.json').read_bytes())
for row in oldfreeze['external_files']:
    if row['path'].startswith('inputs/'):
        b=(old/row['path']).read_bytes(); assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256'])
        put(PACKET/'discovery'/row['path'],b)
original=oldfreeze['external_files'][0]
assert ref(ROOT/original['path'])==original
put(PACKET/'discovery/controls/README.md',b'Fresh fixed-TMP fixture routing only. All ten case ASTs and all non-fixture helper/class ASTs are exact reviewed prior controls. No source reinstall; no earlier qualification is relabelled. Fresh complete canonical242 epoch required before and after every case.\n')
old28=ROOT/'.runtime/discovery-current-pyin28-preparation/same-size-successor/packet/CONTROL-MANIFEST.json'
old28plan=json.loads(old28.read_bytes())
old10plan=json.loads((old/'controls/CONTROL-MANIFEST.json').read_bytes())
python='/workspaces/djai-engine/.venv/bin/python'
guard=ref(ROOT/'.runtime/run_guarded_check_tmp.py')
association=ref(ROOT/'development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json')
assert association['bytes']==132606 and association['sha256']=='ee93fd8b1d4c7311e4d3e651bb2d6e919accce1795388a83820e3e492c4e537a'
a=json.loads((ROOT/association['path']).read_bytes())
rootrows={r['path']:r for r in epochrows}
for row in [original,guard,association,ref(ROOT/'pyproject.toml'),ref(ROOT/'development/pyin-production-integration-candidate/pyproject.toml'),a['historical_private_origin'],*a['files'].values()]:
    assert ref(ROOT/row['path'])==row
    if row['path'] in rootrows: assert rootrows[row['path']]==row
    rootrows[row['path']]=row
plans={}
for selection in ('discovery10','pyin28'):
    attempt=ATTEMPTS[selection]
    runroot=discoveryroot if selection=='discovery10' else '/tmp/djai-fresh-pyin28-'+attempt
    selected=[discoveryroot+'/controls/test_discovery_proof_reuse.py'] if selection=='discovery10' else list(dict.fromkeys(x['path'] for x in old28plan['expected_cases']))
    child=[python,'-B','-m','pytest','-q','-vv',*selected,'--import-mode=importlib','-p','no:cacheprovider','--basetemp='+runroot+'/pytest-workspace','--junitxml='+runroot+'/tests.xml']
    if selection=='discovery10': child.append('--rootdir='+discoveryroot+'/controls')
    expected=old10plan['expected_cases'] if selection=='discovery10' else [{'classname':x['junit_classname'],'name':x['name']} for x in old28plan['expected_cases']]
    if selection=='discovery10': expected=[dict(x,classname='test_discovery_proof_reuse') for x in expected]
    env={'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2','PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','PYTHONPATH':'/workspaces/djai-engine/src','TMPDIR':'/tmp/djai-guarded-temp'}
    if selection=='pyin28': env['DJAI_PYIN_CANONICAL']='1'
    plans[selection]={'attempt':attempt,'run_root':runroot,'child_argv':child,'guard_argv':[python,'-B','/workspaces/djai-engine/'+guard['path'],'--minimum-launch-mib','1536','--',*child],'environment':env,'expected_cases':expected,'expected_count':len(expected),'canonical_mode_required':True,'no_filters_or_skip_concessions':True}
put(PACKET/'discovery/controls/CONTROL-MANIFEST.json',encoded(plans['discovery10']))
freeze=dict(oldfreeze,metadata_root=discoveryroot)
freeze['owned_files']=[ref(PACKET/'discovery'/r['path'],r['path']) for r in oldfreeze['owned_files']]
put(PACKET/'discovery/controls/SOURCE-FREEZE.json',encoded(freeze))
payloadrows=[ref(p,p.relative_to(PACKET).as_posix()) for p in sorted((PACKET/'discovery').rglob('*')) if p.is_file()]
plan={'schema':'fresh-canonical-controls-launch-v1','status':'source_only_not_executed','metadata_root':REMOTE,'inventory_reference':ref(inventory),'membership':membership,'canonical_epoch_rows':epochrows,'root_rows':sorted(rootrows.values(),key=lambda r:r['path']),'payload_rows':payloadrows,'selections':plans,'limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},'old_receipts_are_historical_only':True,'no_jobs_assertion_required':True,'original_test_reference':ref(oldtest),'original_strict_manifest_reference':ref(old28),'original_case_asts_exact':True}
put(PACKET/'COMMAND-MANIFEST.json',encoded(plan))
helperpath=ROOT/'.runtime/jamalt-discovery-prerequisite-recovery/fresh-fullmirror/prepare_and_run_once.py'
source=helperpath.read_text(encoding='utf8')
helpernames=('parents','read','physical','fields','hold','capture','prove','publish','encode','members')
helpers='\n\n'.join(ast.get_source_segment(source,n) for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name in helpernames)
main=(HERE/'operator_main.template.txt').read_text(encoding='utf8')
header='"""Root-only fresh controls. No project imports or source installation."""\nimport argparse, hashlib, json, os, stat, subprocess, sys\nfrom pathlib import Path\nROOT=Path("/workspaces/djai-engine")\nHERE=Path('+repr(REMOTE)+')\nMANIFEST_BYTES='+str(ref(PACKET/'COMMAND-MANIFEST.json')['bytes'])+'\nMANIFEST_SHA='+repr(ref(PACKET/'COMMAND-MANIFEST.json')['sha256'])+'\n'
operator=(header+'\n'+helpers+'\n\n'+main).encode()
ast.parse(operator.decode()); compile(operator.decode(),'prepare_and_run_once.py','exec')
put(PACKET/'prepare_and_run_once.py',operator)
assert all(ast.dump(n,include_attributes=False)==ast.dump(next(x for x in ast.parse(source).body if isinstance(x,ast.FunctionDef) and x.name==n.name),include_attributes=False) for n in ast.parse(operator.decode()).body if isinstance(n,ast.FunctionDef) and n.name in helpernames)
allrows=[ref(p,p.relative_to(PACKET).as_posix()) for p in sorted(PACKET.rglob('*')) if p.is_file()]
put(HERE/'SOURCE-PROPOSAL.json',encoded({'schema':'fresh-canonical-software-gates-source-proposal-v1','status':'source_only_not_executed','remote_metadata_root':REMOTE,'row_count':len(allrows),'files':allrows,'limits':plan['limits'],'commands':{k:[python,'-B',REMOTE+'/prepare_and_run_once.py','--selection',k,'--no-jobs-asserted','--operator-bytes',str(len(operator)),'--operator-sha256',hashlib.sha256(operator).hexdigest()] for k in plans},'test_changes':'Discovery fixture replaces only old fixed UUID. All10 complete cases exact. Strict28 installed fixtures and all28 complete cases unchanged. Explicit discovery rootdir fixes bare historical classname. No old installation/epoch receipt reused.','original_helper_reference':ref(helperpath),'exact_helper_names':helpernames,'parent_dispatch_only':True,'product_activation':False,'runtime_outputs':'All fresh metadata/epoch/guard parents/JUnit/workspace TMP only; original guard uses its unchanged /tmp/djai-guarded-verification output root. No prior paths recreated.'}))
with zipfile.ZipFile(HERE/'SOURCE-PACKET.zip','x',zipfile.ZIP_DEFLATED) as z:
    for row in allrows: z.writestr(row['path'],(PACKET/row['path']).read_bytes())
with zipfile.ZipFile(HERE/'SOURCE-PACKET.zip') as z:
    assert z.testzip() is None and z.namelist()==[r['path'] for r in allrows]
    for row in allrows: assert (len(z.read(row['path'])),hashlib.sha256(z.read(row['path'])).hexdigest())==(row['bytes'],row['sha256'])
print(json.dumps({'proposal':ref(HERE/'SOURCE-PROPOSAL.json'),'manifest':ref(PACKET/'COMMAND-MANIFEST.json'),'operator':ref(PACKET/'prepare_and_run_once.py'),'zip':ref(HERE/'SOURCE-PACKET.zip'),'commands':plans},indent=2))
