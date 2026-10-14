"""Seal one private software-control proposal, with no target imports or DSP."""
from pathlib import Path
import ast
import hashlib
import json
import subprocess
import sys
import uuid

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
FOLDER=ROOT/'development/pyin-production-integration-candidate'
CLOUD='/workspaces/djai-engine'

def ref(path):
    raw=path.read_bytes()
    if path.suffix=='.py':ast.parse(raw);compile(raw,str(path),'exec')
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def write(name,value):
    path=FOLDER/name
    with path.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')
    return ref(path)

assert not (FOLDER/'SOURCE-FREEZE.json').exists()
tests=['test_exact_viterbi.py','test_pitch_connection.py','test_pyin_implementation_closure.py']
cases=[]
for filename,count in zip(tests,[12,8,8]):
    path=FOLDER/'tests'/filename
    tree=ast.parse(path.read_bytes())
    functions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
    assert len(functions)==count
    for n in functions:
        assert not n.decorator_list
        cases.append({'path':path.relative_to(ROOT).as_posix(),'name':n.name,
                      'junit_classname':path.relative_to(ROOT).as_posix()[:-3].replace('/','.')})
assert len(cases)==28
nonce=uuid.uuid4().hex
basetemp=CLOUD+'/.runtime/temp/pyin-private28-'+nonce
junit=CLOUD+'/.runtime/cloud-reports/pyin-private28-'+nonce+'.xml'
command=['.venv/bin/python','-B','scripts/run_guarded_check.py','--minimum-launch-mib','1536','--',
         '.venv/bin/python','-B','-m','pytest','-q',*[str((FOLDER/'tests'/f).relative_to(ROOT)).replace('\\','/') for f in tests],
         '--import-mode=importlib','--basetemp='+basetemp,'--junitxml='+junit]
manifest=write('CONTROL-MANIFEST.json',{
    'schema':'pyin-production-private28-command-proposal-v1','status':'held_source_only_unexecuted',
    'expected_count':28,'expected_cases':cases,'command':command,'basetemp':basetemp,'junit':junit,
    'limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},
    'environment':{'PYTHONPATH':CLOUD+'/src','PYTHONDONTWRITEBYTECODE':'1'},
    'unset_environment':['DJAI_PYIN_CANONICAL'],
    'activation':False,'merge_clearance':False,
    'scope':'12 strict algorithm parity,8 pitch connection,8 constructed ownership controls; private isolated package and one tiny real OS worker; no natural accuracy or mix-quality credit'})
method=write('METHOD.json',{
    'schema':'pyin-production-private28-method-v1','status':'held_source_only_unexecuted',
    'command_manifest':manifest,'test_counts':[12,8,8],
    'baseline_production_count':114,'prospective_integrated_count':116,'permanent_python_tests':125,
    'mode':'DJAI_PYIN_CANONICAL unset; original canonical package remains unchanged',
    'whole_epoch':'Exactly one whole production+test epoch before imports; original byte, FD, leaf and ancestor ownership reproof and private membership at finality',
    'supported_runtime':{'python':'CPython3.11 Linux x86_64','librosa':'0.11.0','numpy':'2.2.6','scipy':'1.15.3','numba':'0.68.0','llvmlite':'0.50.0'},
    'historical_controls':ref(ROOT/'.runtime/pyin-view12-actual/QUALIFIED.json'),
    'historical_fullinput_performance':ref(ROOT/'.runtime/pyin-full176-actual/QUALIFIED.json'),
    'boundaries':'Natural fixed-pair and retained97.612-frame waveform failures remain unresolved; passing this selection gives software-control evidence only',
    'no_local_target_imports':True,'activation':False,'merge_clearance':False})
subprocess.run([sys.executable,'-I','-B',str(ROOT/'.runtime/prepare_pyin_integration_origin_metadata.py')],check=True)
origin=json.loads((FOLDER/'SOURCE-ORIGIN.json').read_bytes())
owned=[ref(p) for p in sorted(FOLDER.rglob('*')) if p.is_file() and p.name!='SOURCE-FREEZE.json']
external={}
def add(path):
    row=ref(ROOT/path);assert row['path'] not in external;external[row['path']]=row
for name in origin['production_epochs']['baseline']['members']+origin['permanent_test_epochs']['baseline']['members']:add(name)
history=[
    'scripts/run_guarded_check.py','.runtime/preflight_frozen_source_owned.py',
    '.runtime/transfer_frozen_source_and_xml_packet_owned.py',
    '.runtime/observed-librosa011-sequence.py','.runtime/observed-librosa011-pitch.py',
    '.runtime/pyin-view12-actual/QUALIFIED.json','.runtime/pyin-view12-actual/result.json',
    '.runtime/pyin-view12-actual/stdout.txt','.runtime/pyin-view12-actual/stderr.txt','.runtime/pyin-view12-junit.xml',
    'development/pyin-exact-viterbi-view-controls-successor/SOURCE-FREEZE.json',
    'development/pyin-exact-viterbi-view-controls-successor/test_exact_viterbi.py',
    'development/pyin-exact-full-worker-candidate/SOURCE-FREEZE.json',
    'development/pyin-exact-full-worker-candidate/pyin_full_runtime/exact_viterbi.py',
    '.runtime/pyin-full176-actual/QUALIFIED.json','.runtime/pyin-full176-actual/result.json',
    '.runtime/pyin-full176-actual/stdout.txt','.runtime/pyin-full176-actual/stderr.txt',
    '.runtime/pyin-full176-actual/job-288aeef0e40e4d8fbdff4acabf85c3f5/job-status.json',
    '.runtime/pyin-full176-actual/job-288aeef0e40e4d8fbdff4acabf85c3f5/job.json',
    '.runtime/pyin-full176-actual/job-288aeef0e40e4d8fbdff4acabf85c3f5/pitch.json',
    '.runtime/pyin-production-audio-source-peer/REVIEW.json',
    '.runtime/pyin-production-independent/AUDIO-ARCHITECTURE-A1-F3-REVIEW.json',
    '.runtime/pyin-production-integration-independent/FIXTURE-F1-F2-F3-REVIEW.json',
    '.runtime/pyin-production-integration-independent/A1-F3-SOURCE-REVIEW.json']
for name in history:add(name)
freeze=write('SOURCE-FREEZE.json',{'schema':'pyin-production-private28-source-freeze-v1',
    'status':'held_source_only_unexecuted','owned_files':owned,'external_files':[external[k] for k in sorted(external)],
    'owned_count':len(owned),'external_count':len(external),'total_count':len(owned)+len(external),
    'command_manifest':manifest,'method':method,'expected_count':28,
    'activation':False,'merge_clearance':False,
    'scope':'One private28 software-control proposal on original114 canonical+125 permanent tests;116 is prospective only'})
print(json.dumps({'freeze':freeze,'count':len(owned)+len(external),'owned':len(owned),'external':len(external),
                  'manifest':manifest,'method':method,'junit':junit,'basetemp':basetemp,'no_target_imports':True}))
