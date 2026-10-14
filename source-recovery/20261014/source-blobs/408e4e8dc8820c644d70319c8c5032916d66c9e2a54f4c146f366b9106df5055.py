"""Freeze one complete-input canonical worker proposal; no target imports."""
from pathlib import Path
import ast
import hashlib
import json

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
OUT=ROOT/'development/pyin-canonical-full-worker-candidate'
def ref(path):
    raw=path.read_bytes()
    if path.suffix=='.py':ast.parse(raw);compile(raw,str(path),'exec')
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def write(name,value):
    path=OUT/name
    with path.open('x',encoding='utf-8',newline='\n') as stream:json.dump(value,stream,indent=2,sort_keys=True);stream.write('\n')
    return ref(path)
inputs=json.loads((OUT/'INPUTS.json').read_bytes())
assert inputs['allowance_seconds']==44.908077999250054
origin=json.loads((ROOT/'development/pyin-production-integration-candidate/SOURCE-ORIGIN.json').read_bytes())
production=origin['production_epochs']['integrated']['files'];tests=origin['permanent_test_epochs']['integrated']['files']
for name,row in {**production,**tests}.items():assert ref(ROOT/name)==row
manifest_ref=write('COMMAND-MANIFEST.json',{'schema':'pyin-canonical-full-command-proposal-v1',
    'status':'held_source_only_unexecuted','limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},
    'worker_absolute_allowance_seconds':44.908077999250054,'output_root':inputs['output_root'],
    'environment':{'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1'},
    'driver':'development/pyin-canonical-full-worker-candidate/run_worker_once.py',
    'input_reference':ref(OUT/'INPUTS.json'),'activation':False,'merge_clearance':False,
    'semantics':'The independent root operator supplies literal frozen bytes/hash; original driver absolute deadline starts before its own source checks and cold imports, then only remaining time reaches genuine canonical supervisor.'})
old=json.loads((ROOT/'development/pyin-canonical28-connection-selection/SOURCE-FREEZE.json').read_bytes())
external={r['path']:r for r in old['owned_files']+old['external_files']}
for name in [
    'development/pyin-canonical28-connection-selection/SOURCE-FREEZE.json',
    '.runtime/pyin-canonical28-actual/QUALIFIED.json','.runtime/pyin-canonical28-actual/result.json',
    '.runtime/pyin-canonical28-actual/stdout.txt','.runtime/pyin-canonical28-actual/stderr.txt','.runtime/pyin-canonical28-junit.xml',
    '.runtime/pyin-production-independent/CANONICAL-FULL-WORKER-SOURCE-REVIEW.json']:
    external[name]=ref(ROOT/name)
for name,row in external.items():assert ref(ROOT/name)==row
owned=[ref(p) for p in sorted(OUT.glob('*')) if p.is_file()]
assert len(owned)==5
freeze_ref=write('SOURCE-FREEZE.json',{'schema':'pyin-canonical-full-worker-source-freeze-v1','status':'held_source_only_unexecuted',
    'owned_files':owned,'external_files':[external[k] for k in sorted(external)],
    'owned_count':len(owned),'external_count':len(external),'total_count':len(owned)+len(external),
    'production_source_members':sorted(production),'permanent_test_members':sorted(tests),
    'activation':False,'merge_clearance':False,'original_allowance_seconds':44.908077999250054,
    'scope':'One genuine canonical whole-input performance run; no model accuracy, paired render, Windows, CI or merge acceptance'})
template=(ROOT/'.runtime/dispatch_pyin_canonical28_once.py').read_text()
prefix=template.split("read(ROOT / 'scripts/run_guarded_check.py'")[0]
prefix=prefix.replace('One-use canonical28 connection-control operator; no merge acceptance.',
    'One-use canonical full-input worker operator; no merge acceptance.')
prefix=prefix.replace("FREEZE = 'development/pyin-canonical28-connection-selection/SOURCE-FREEZE.json'",'FREEZE = '+repr(freeze_ref['path']))
prefix=prefix.replace('FREEZE_BYTES = 50807','FREEZE_BYTES = '+str(freeze_ref['bytes']))
prefix=prefix.replace("FREEZE_SHA = 'ab932983a54c8eb10da91df97c5ab8b1b97e87cbbd2012a7e802e262cb5cd341'",'FREEZE_SHA = '+repr(freeze_ref['sha256']))
prefix=prefix.replace("MANIFEST = ROOT / 'development/pyin-canonical28-connection-selection/CONTROL-MANIFEST.json'",'MANIFEST = ROOT / '+repr(manifest_ref['path']))
command=['/workspaces/djai-engine/.venv/bin/python','-B','scripts/run_guarded_check.py','--minimum-launch-mib','1536','--',
    '/workspaces/djai-engine/.venv/bin/python','-B','development/pyin-canonical-full-worker-candidate/run_worker_once.py',
    '--freeze-bytes',str(freeze_ref['bytes']),'--freeze-sha256',freeze_ref['sha256']]
tail="""
read(ROOT/'scripts/run_guarded_check.py',5768,'065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e',decode=False)
read(ROOT/'.runtime/preflight_frozen_source_owned.py',1378,'1ab217f5e8be78ff562e9b23b0195e6a827f1e9b38b6e1c90cde5802ecd6505d',decode=False)
subprocess.run([str(ROOT/'.venv/bin/python'),'-I','-B','.runtime/preflight_frozen_source_owned.py',str(ROOT),FREEZE,
    str(FREEZE_BYTES),FREEZE_SHA,__COUNT__],check=True)
manifest=read(MANIFEST,__MANIFEST_SIZE__,__MANIFEST_SHA__)
assert manifest['schema']=='pyin-canonical-full-command-proposal-v1' and manifest['status']=='held_source_only_unexecuted'
assert manifest['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['worker_absolute_allowance_seconds']==44.908077999250054
assert manifest['driver']=='development/pyin-canonical-full-worker-candidate/run_worker_once.py'
assert manifest['activation'] is False and manifest['merge_clearance'] is False
assert manifest['environment']=={'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1'}
output=Path(manifest['output_root'])
assert output==Path(__OUTPUT__)
parents(output.parent);assert not os.path.lexists(output),'One-use output exists; refuse replay'
expected=__COMMAND__
environment=dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST')) or key=='DJAI_PYIN_CANONICAL':environment.pop(key)
environment.update(manifest['environment'])
reservation=Path(str(output)+'.dispatch.json');ancestry=parents(reservation.parent)
payload=(json.dumps({'freeze':FREEZE_SHA,'argv':expected,'original_allowance':44.908077999250054,
    'activation':False,'merge_clearance':False},sort_keys=True)+'\\n').encode()
with reservation.open('xb') as stream:
    stream.write(payload);stream.flush();os.fsync(stream.fileno());first=os.fstat(stream.fileno())
    fields=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(first.st_mode) and first.st_nlink==1
    print(json.dumps({'scope':'one genuine canonical complete-input worker performance run','argv':expected,
        'original_allowance':44.908077999250054,'source_freeze':FREEZE_SHA,'activation':False,'merge_clearance':False}),flush=True)
    assert fields(reservation.lstat())==fields(first) and parents(reservation.parent)==ancestry
    assert read(reservation,len(payload),hashlib.sha256(payload).hexdigest(),decode=False)==payload
    assert fields(os.fstat(stream.fileno()))==fields(first) and fields(reservation.lstat())==fields(first)
    os.execvpe(expected[0],expected,environment)
"""
tail=tail.replace('__COUNT__',repr(str(len(owned)+len(external)))).replace('__MANIFEST_SIZE__',str(manifest_ref['bytes']))
tail=tail.replace('__MANIFEST_SHA__',repr(manifest_ref['sha256'])).replace('__OUTPUT__',repr(inputs['output_root'])).replace('__COMMAND__',repr(command))
raw=(prefix+tail).encode();ast.parse(raw);compile(raw,'canonicalfull-operator','exec')
operator=ROOT/'.runtime/dispatch_pyin_canonical_full_once.py'
with operator.open('xb') as stream:stream.write(raw)
print(json.dumps({'freeze':freeze_ref,'count':len(owned)+len(external),'manifest':manifest_ref,'operator':ref(operator),
    'output_root':inputs['output_root'],'scope':'source-written-only no target imports or numerical work'}))
