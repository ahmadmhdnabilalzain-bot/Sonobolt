"""Root-only finite metadata builder after reviewed stems25 integration; never tests/imports."""
import argparse
import ast
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT=Path(__file__).resolve().parents[1]
PREP=ROOT/'.runtime/earned-epoch-ci-successor-preparation'
AUTO='src/djai/automatic_analysis.py'
TEST='tests/test_hdemucs_admission.py'
FAMILIES={
 'selector':('ci-selector-final-current-contract-candidate','ci-selector-stems25-current-candidate',
   'SOURCE-FREEZE.json',(48204,'5b633e21f83a048b5b35382f2892d0af7eca70579abc6286de7a93a36ead9e5f'),
   ['conftest.py','test_public_selection.py']),
 'arabic':('ci-arabic-stems-final-current-fixtures-candidate','ci-arabic-stems25-current-candidate',
   'SOURCE-FREEZE.json',(31340,'0c4ae3cd09918439e2c3bf72ae9adfb55eb0d29526a4bbe6681f4b95d31b2762'),
   ['conftest.py','current_fixture_policy.py','test_bridge.py','test_comparison_driver.py','test_pair.py']),
 'connected':('ci-connected-pytest-root-successor','ci-connected-stems25-current-candidate',
   'SOURCE-FREEZE.json',(55236,'ab2ef3349161cd630f383a7b1d31d9d7b71fc366255caf444750b1a845548130'),
   ['current_admission_plugin.py','current_fixture_admission.py','publisher-reference-harness.py',
    'transition-diagnostic-harness.py','publisher-reference-SOURCE-PINS.json','transition-diagnostic-SOURCE-PINS.json',
    'originals/publisher-reference-SOURCE-PINS.json','originals/transition-diagnostic-SOURCE-PINS.json',
    'SELECTED-SCOPE.txt','test_fixture_containment.py']),
}
RETAINED={}


def require(ok,message):
    if not ok:raise ValueError(message)


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def physical(path):
    require(path.is_absolute() and path.resolve()==path,'Original absolute physical path required.')
    ancestors=[]
    for p in path.parents:
        s=p.lstat();require(stat.S_ISDIR(s.st_mode) and not getattr(s,'st_file_attributes',0)&1024,'Indirect ancestor.')
        ancestors.append((str(p),s.st_dev,s.st_ino,s.st_mode))
    s=path.lstat();require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not getattr(s,'st_file_attributes',0)&1024
                         and 0<=s.st_size<=16*1024**2,'Bounded single-link file required.')
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),tuple(ancestors)


def read(path,expected=None):
    before=physical(path)
    with path.open('rb') as f:
        s=os.fstat(f.fileno());require((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)==before[0][:-1],
            'Opened original identity differs; pathname ctime retained on both platforms.')
        raw=f.read(16*1024**2+1)
    require(len(raw)==before[0][4] and physical(path)==before and (expected is None or pin(raw)==expected),'Original bytes changed: '+str(path))
    require(RETAINED.setdefault(str(path),(pin(raw),before))==(pin(raw),before),'Original authority cannot be rebased.')
    return raw


def verify_retained():
    for name,(expected,before) in tuple(RETAINED.items()):
        read(Path(name),expected);require(physical(Path(name))==before,'Original physical authority changed.')


def new(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    require(path.parent.resolve()==path.parent,'Indirect output parent.')
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    require(read(path,pin(raw))==raw,'Exclusive output readback differs.')


def validate_minimal_delta(auto,test):
    old_auto=ast.parse(read(PREP/'original-automatic_analysis.py.txt'))
    current=ast.parse(auto);changes=0
    for node in ast.walk(current):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='Branch' and node.args:
            if isinstance(node.args[0],ast.Constant) and node.args[0].value=='stems':
                fields=[k for k in node.keywords if k.arg=='minimum_startup_seconds']
                require(len(fields)==1 and isinstance(fields[0].value,ast.Constant) and fields[0].value.value==25.,'Only earned stems25 is admitted.')
                fields[0].value.value=10.;changes+=1
    require(changes==1 and ast.dump(current,include_attributes=False)==ast.dump(old_auto,include_attributes=False),
            'Production delta must be exactly stems minimum10->25; comments do not enter AST.')
    old_test=ast.parse(read(PREP/'original-test_hdemucs_admission.py.txt'));current_test=ast.parse(test);constants=0;renames=0
    for node in current_test.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='STEM_MINIMUM_POLICY_SECONDS' for t in node.targets):
            require(isinstance(node.value,ast.Constant) and node.value.value==25.,'Permanent test must assert actual25 policy.')
            node.value.value=10.;constants+=1
        if isinstance(node,ast.FunctionDef) and node.name.startswith('test_stem_declares_conservative_'):
            require('ten' not in node.name,'Permanent declaration name must honestly describe the current policy.')
            node.name='test_stem_declares_conservative_ten_second_admission_policy';renames+=1
    require(constants==renames==1 and ast.dump(current_test,include_attributes=False)==ast.dump(old_test,include_attributes=False),
            'Only permanent constant and honest declaration function name may change; all ten cases stay exact.')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--build',action='store_true')
    for name in ('preparation-sha256','capture','capture-sha256','auto-bytes','auto-sha256','test-bytes','test-sha256'):
        ap.add_argument('--'+name,required=True,type=int if name.endswith('bytes') else str)
    args=ap.parse_args();require(args.build and sys.dont_write_bytecode and Path.cwd().resolve()==ROOT,'Explicit root -B build required.')
    preparation_raw=read(PREP/'SOURCE-FREEZE.json');require(pin(preparation_raw)['sha256']==args.preparation_sha256,'Reviewed preparation pin differs.')
    preparation=json.loads(preparation_raw)
    for name,row in preparation['files'].items():read(ROOT/name,row)
    auto_pin={'bytes':args.auto_bytes,'sha256':args.auto_sha256};test_pin={'bytes':args.test_bytes,'sha256':args.test_sha256}
    auto=read(ROOT/AUTO,auto_pin);test=read(ROOT/TEST,test_pin);validate_minimal_delta(auto,test)
    capture_path=Path(args.capture);capture_path=capture_path if capture_path.is_absolute() else ROOT/capture_path
    require(capture_path.is_relative_to(ROOT/'.runtime'),'Fresh literal capture must be explicit root-owned metadata.')
    capture_raw=read(capture_path);require(pin(capture_raw)['sha256']==args.capture_sha256,'Fresh source capture hash differs.')
    capture=json.loads(capture_raw);rows=capture['files']
    source=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    require(len(source)==114 and len(tests)==125 and capture['source_python_count']==114 and capture['test_python_count']==125
            and sorted(n for n in rows if n.startswith('src/djai/') and n.endswith('.py'))==source
            and sorted(n for n in rows if n.startswith('tests/') and n.endswith('.py'))==tests,'Fresh full114/125 capture required.')
    for name,row in rows.items():
        require(not Path(name).is_absolute() and '..' not in Path(name).parts,'Capture path escaped root.')
        read(ROOT/name,row)
    require(rows[AUTO]==auto_pin and rows[TEST]==test_pin,'Root-reviewed integrated source/test pins differ.')
    prepared={};history={}
    for role,(old_name,new_name,freeze_name,freeze_pin,payload_names) in FAMILIES.items():
        old=ROOT/'development'/old_name;destination=ROOT/'development'/new_name
        require(not destination.exists(),'Successor already exists; no replay or overwrite.')
        frozen_raw=read(old/freeze_name,dict(zip(('bytes','sha256'),freeze_pin)));frozen=json.loads(frozen_raw)
        owned=frozen.get('owned',frozen.get('files'));external=frozen.get('external',frozen.get('external_files'))
        for name,row in owned.items():read(old/name,row)
        for name,row in external.items():read(ROOT/name,auto_pin if name==AUTO else test_pin if name==TEST else row)
        origin_raw=read(old/'SOURCE-ORIGIN.json');origin=json.loads(origin_raw)
        oldprefix='development/'+old_name+'/';newprefix='development/'+new_name+'/'
        payload={name:read(old/name) for name in payload_names}
        if role=='arabic':
            before=payload['current_fixture_policy.py'].decode();needle="matches[0].minimum_startup_seconds != 10."
            require(before.count(needle)==1,'Original cheap-worker declaration changed.')
            payload['current_fixture_policy.py']=before.replace(needle,"matches[0].minimum_startup_seconds != (10. if name == 'sound_candidates' else 25.)").replace('10-second floor is retained','sound10/stems25 floors are retained').encode()
            before=payload['conftest.py'].decode();needle="    if actual != data['production_members']:\n"
            require(before.count(needle)==1,'Original Arabic source membership hook changed.')
            payload['conftest.py']=before.replace(needle,"    tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))\n    if tests != data['permanent_test_members'] or len(tests) != 125:\n        raise ValueError('Current permanent125 membership changed.')\n"+needle).encode()
        if role=='connected':
            for family in ('transition-diagnostic','publisher-reference'):
                name=family+'-SOURCE-PINS.json';mapping=json.loads(payload[name]);require(len(mapping['files'])==21,'Original narrow fixture manifest membership differs.')
                require(mapping['files'][AUTO]!=auto_pin,'A successor may not re-label an already updated epoch.')
                mapping['files'][AUTO]=auto_pin
                for leaf,row in mapping['files'].items():read(ROOT/leaf,row)
                payload[name]=encode(mapping)
        runtime={}
        for name,row in origin['files'].items():
            mapped=name.replace(oldprefix,newprefix,1) if name.startswith(oldprefix) else name
            require(not mapped.startswith('.runtime/') and not mapped.startswith('.github/'),'Runtime may not require raw receipts or workflow history.')
            if mapped.startswith(newprefix):
                leaf=mapped[len(newprefix):];require(leaf in payload,'Undeclared successor runtime leaf.');runtime[mapped]=pin(payload[leaf])
            else:runtime[mapped]=auto_pin if mapped==AUTO else test_pin if mapped==TEST else row
        runtime.update({n:rows[n] for n in [*source,*tests]})
        runtime.update({newprefix+n:pin(b) for n,b in payload.items()})
        new_origin={k:deepcopy(origin[k]) for k in ('schema','selected_nodeids','selected_test_files') if k in origin}
        new_origin.update({'files':runtime,'production_members':source,'permanent_test_members':tests,
            'status':'fresh_integrated_source_admitted_software128_not_executed' if role=='connected' else 'fresh_stems25_source_admitted_fixture_not_executed',
            'scope':'Tracked current114/permanent125/explicit fixture leaves only. No prior receipt or workflow is runtime-required. New gate not executed.'})
        if role=='selector':new_origin['required_fixture_leaves']=[n.replace(oldprefix,newprefix,1) if n.startswith(oldprefix) else n for n in origin['required_fixture_leaves']]
        if role=='connected':require(len(new_origin['selected_nodeids'])==128 and len(new_origin['selected_test_files'])==17,'Connected collection must remain exact128/17.')
        payload['SOURCE-ORIGIN.json']=encode(new_origin)
        payload['predecessor/SOURCE-FREEZE.json']=frozen_raw;payload['predecessor/SOURCE-ORIGIN.json']=origin_raw
        if role=='arabic':payload['predecessor/current_fixture_policy.py.txt']=read(old/'current_fixture_policy.py')
        payload['EPOCH-ADMISSION.json']=encode({'status':'metadata_only_no_new_fixture_execution','only_production_delta':AUTO,
            'source_modules':114,'permanent_modules':125,'expected_base_cases':1573,'expected_ordinary_cases':1464,
            'new_auto':auto_pin,'new_permanent_test':test_pin,'predecessor_freeze':{'path':oldprefix+freeze_name,**pin(frozen_raw)},
            'literal_source_capture':{'path':capture_path.relative_to(ROOT).as_posix(),**pin(capture_raw)},
            'case_counts_unchanged':True,'runtime_ignored_receipts_required':False})
        for name,raw in payload.items():
            if name.endswith('.py'):compile(ast.parse(raw),name,'exec')
        prepared[destination]=(payload,runtime,role);history[role]=pin(frozen_raw)
    verify_retained()
    reservation=PREP/'BUILD-RESERVATION.json';new(reservation,encode({'status':'reserved_one_use_successor_build','capture':pin(capture_raw),'predecessors':history}))
    for destination,(payload,runtime,role) in prepared.items():
        destination.mkdir()
        for name,raw in payload.items():new(destination/name,raw)
        external={n:r for n,r in runtime.items() if not n.startswith(destination.relative_to(ROOT).as_posix()+'/')}
        new(destination/'SOURCE-FREEZE.json',encode({'schema':'stems25-current-fixture-source-freeze-v1','status':'source_admitted_no_new_gate_execution',
            'files':{n:pin(b) for n,b in payload.items()},'external_files':external,'role':role,
            'case_counts_unchanged':True,'production_count':114,'permanent_test_count':125,'scope':'Historical predecessor literals separate; runtime full current sources only.'}))
    verify_retained()
    print(json.dumps({'status':'fresh_ci_successor_metadata_built_NO_tests','families':[str(p.relative_to(ROOT)) for p in prepared],
        'sources':114,'permanent_tests':125,'base_cases_unchanged':1573,'ordinary_cases_unchanged':1464,'connected_cases_unchanged':128},sort_keys=True))


if __name__=='__main__':main()
