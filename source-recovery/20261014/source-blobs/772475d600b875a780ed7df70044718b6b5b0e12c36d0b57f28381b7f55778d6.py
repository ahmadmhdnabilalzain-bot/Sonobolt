"""Root-only portable one-use exact two-existing-file integration; no imports/tests."""
import argparse
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'.runtime/EARNED-ADMISSION-INTEGRATION-PREPARE'
EXECUTION=ROOT/'.runtime/EARNED-ADMISSION-INTEGRATION-EXECUTION'
AUTO='src/djai/automatic_analysis.py'
TEST='tests/test_hdemucs_admission.py'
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
                         and 0<=s.st_size<=16*1024**2,'Bounded single-link original required.')
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),tuple(ancestors)


def read(path,expected=None,retain=True):
    original=physical(path)
    with path.open('rb') as f:
        s=os.fstat(f.fileno());require((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)==original[0][:-1],
            'Opened original differs; full pathname ctime checked before/after on Windows.')
        raw=f.read(16*1024**2+1)
    require(len(raw)==original[0][4] and physical(path)==original and (expected is None or pin(raw)==expected),'Original bytes/physical authority changed: '+str(path))
    if retain:require(RETAINED.setdefault(str(path),(pin(raw),original))==(pin(raw),original),'Retained input cannot be rebased.')
    return raw,original


def verify_retained(exclude=()):
    for name,(row,original) in tuple(RETAINED.items()):
        if name in exclude:continue
        read(Path(name),row);require(physical(Path(name))==original,'Original retained physical identity changed.')


def new(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    require(path.parent.resolve()==path.parent,'Exclusive archive parent is indirect.')
    with path.open('xb') as f:
        opened=os.fstat(f.fileno());f.write(raw);f.flush();os.fsync(f.fileno())
    _,after=read(path,pin(raw));require(after[0][:2]==(opened.st_dev,opened.st_ino),'Published archive leaf changed.')


def ref(row):
    name=row['path'];require(not Path(name).is_absolute() and '..' not in Path(name).parts,'Admission path escaped root.')
    return read(ROOT/name,{k:row[k] for k in ('bytes','sha256')})[0]


def membership(source,tests):
    require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))==source
            and sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==tests,
            'Original complete source/test membership changed.')


def minimal_ast(old_auto,new_auto,old_test,new_test):
    original=ast.parse(old_auto);candidate=ast.parse(new_auto);count=0
    for n in ast.walk(candidate):
        if (isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='Branch' and n.args
            and isinstance(n.args[0],ast.Constant) and n.args[0].value=='stems'):
            values=[k for k in n.keywords if k.arg=='minimum_startup_seconds']
            require(len(values)==1 and isinstance(values[0].value,ast.Constant) and values[0].value.value==25.,'Earned stems25 constant required.')
            values[0].value.value=10.;count+=1
    require(count==1 and ast.dump(original,include_attributes=False)==ast.dump(candidate,include_attributes=False),
            'Only declared stems10->25 source AST change permitted.')
    original=ast.parse(old_test);candidate=ast.parse(new_test);constants=renames=0
    for n in candidate.body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='STEM_MINIMUM_POLICY_SECONDS' for t in n.targets):
            require(isinstance(n.value,ast.Constant) and n.value.value==25.,'Matching permanent25 constant required.')
            n.value.value=10.;constants+=1
        if isinstance(n,ast.FunctionDef) and n.name.startswith('test_stem_declares_conservative_'):
            require('ten' not in n.name,'Honest declaration function name required.')
            n.name='test_stem_declares_conservative_ten_second_admission_policy';renames+=1
    require(constants==renames==1 and ast.dump(original,include_attributes=False)==ast.dump(candidate,include_attributes=False),
            'All ten permanent case bodies/decorators remain original.')
    compile(ast.parse(new_auto),AUTO,'exec');compile(ast.parse(new_test),TEST,'exec')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--integrate-root-owned',action='store_true');ap.add_argument('--admission-sha256',required=True)
    args=ap.parse_args();require(args.integrate_root_owned and sys.dont_write_bytecode and Path.cwd().resolve()==ROOT,'Explicit root -B integration from exact repository required.')
    require(Path(__file__).resolve()==HERE/'integrate_once.py' and not EXECUTION.exists(),'Integration already reserved or helper origin differs; never replay.')
    own,own_identity=read(Path(__file__).resolve())
    raw,_=read(HERE/'ADMISSION.json');require(pin(raw)['sha256']==args.admission_sha256,'Reviewed admission pin differs.')
    admission=json.loads(raw);require(admission['schema']=='earned-stems25-two-existing-file-integration-admission-v1'
        and admission['status']=='root_reviewed_earned_gate_pending_exact_integration','Exact root-reviewed admission required.')
    capture_raw=ref(admission['original_capture']);capture=json.loads(capture_raw);rows=capture['files']
    source=sorted(n for n in rows if n.startswith('src/djai/') and n.endswith('.py'))
    tests=sorted(n for n in rows if n.startswith('tests/') and n.endswith('.py'))
    require(len(source)==114 and len(tests)==125 and len(rows)==244 and capture['source_python_count']==114
            and capture['test_python_count']==125,'Original literal244/current114/125 capture required.')
    membership(source,tests)
    originals={}
    for name,row in rows.items():
        require(not Path(name).is_absolute() and '..' not in Path(name).parts,'Capture path escaped root.')
        original,_=read(ROOT/name,row)
        if name in source or name in tests:originals[name]=original
    replacement=ref(admission['candidate_auto']);permanent=ref(admission['prospective_permanent_test'])
    require(rows[AUTO]==admission['original_auto'] and rows[TEST]==admission['original_permanent_test'],'Original two pinned leaves differ.')
    minimal_ast(originals[AUTO],replacement,originals[TEST],permanent)
    qualification=json.loads(ref(admission['actual_green_qualification']))
    require(qualification['schema']=='qualified-earned-hdemucs-admission-green-v1'
            and qualification['status']=='actual_unchanged_three_cases_passed_staged_candidate_only'
            and qualification['guard_id']=='fa768643480e4ee0b92b5b04d41cc9cf'
            and qualification['counts']=={'tests':3,'passed':3,'failures':0,'errors':0,'skipped':0}
            and qualification['source_association']['candidate_floor25_source_reference']==admission['candidate_auto'], 'Qualified staged GREEN3 differs.')
    buffers={n:ref(row) for n,row in admission['green_raw'].items()}
    require(qualification['literal_receipts']==admission['green_raw'],'Qualification/raw association differs.')
    guard=json.loads(buffers['result.json']);xml=ET.fromstring(buffers['tests.xml']);cases=list(xml.iter('testcase'))
    require(guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
            and guard['command']==qualification['command']
            and guard['stdout_sha256']==pin(buffers['stdout.txt'])['sha256'] and guard['stderr_sha256']==pin(buffers['stderr.txt'])['sha256']
            and len(cases)==3 and not any(list(c) for c in cases),'Actual guard/stdout/XML causal gate differs.')
    prefix='/workspaces/djai-engine/'
    require(guard['source_hashes_at_launch']=={prefix+n:rows[n]['sha256'] for n in source},'Actual GREEN original source114 does not match captured old epoch.')
    calibration=json.loads(ref(admission['qualified_calibration']));margin=json.loads(ref(admission['declared_margin']))
    value=calibration['measurement']['parent_separate_call_seconds']
    require(calibration['status']=='qualified_completed_fresh_worker_measurement'
            and calibration['terminal']['status']=='complete' and calibration['terminal']['returncode']==0
            and calibration['terminal']['source_inventory_unchanged'] is True
            and isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value) and value>0
            and margin['status']=='declared_before_observing_calibration_terminal_measurements'
            and margin['failed_or_censored_elapsed_is_a_completed_runtime'] is False
            and math.ceil(max(10.,value)*margin['margin_multiplier']/margin['round_up_quantum_seconds'])*margin['round_up_quantum_seconds']==25.
            and calibration['margin_policy_evaluation']['derived_candidate_floor_seconds']==25.,'Qualified completed calibration/predeclared margin differs.')
    ref(admission['source_green_freeze']);ref(admission['root_source_review']);ref(admission['test_adaptation'])
    verify_retained();membership(source,tests)
    # Fresh directory and durable reservation precede every canonical write.
    EXECUTION.mkdir()
    new(EXECUTION/'RESERVATION.json',encode({'status':'reserved_one_use_two_existing_file_integration','host_os':os.name,
        'admission':pin(raw),'helper':pin(own),'targets':[AUTO,TEST],'numerical_execution':False}))
    for name,original in sorted(originals.items()):new(EXECUTION/'originals'/name,original)
    new(EXECUTION/'originals/SOURCE-CAPTURE.json',capture_raw)
    for name,original in originals.items():read(EXECUTION/'originals'/name,pin(original))
    verify_retained();membership(source,tests)
    changed={AUTO:replacement,TEST:permanent};after={}
    for name,payload in changed.items():
        path=ROOT/name;original_identity=RETAINED[str(path)][1]
        require(physical(path)==original_identity,'Pinned existing target changed immediately before opening.')
        with path.open('r+b') as f:
            s=os.fstat(f.fileno());require((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)==original_identity[0][:-1], 'Opened target no longer original.')
            require(f.read(16*1024**2+1)==originals[name],'Existing target bytes changed before exact replacement.')
            f.seek(0);f.write(payload);f.truncate();f.flush();os.fsync(f.fileno())
        _,identity=read(path,pin(payload),retain=False)
        require(identity[0][:4]==original_identity[0][:4] and identity[1]==original_identity[1],'Exact target inode/directory ownership changed.')
        after[name]=identity
    exclude=tuple(str(ROOT/n) for n in changed)
    verify_retained(exclude);membership(source,tests)
    for name,original in originals.items():
        read(EXECUTION/'originals'/name,pin(original))
        if name not in changed:read(ROOT/name,pin(original))
    for name,payload in changed.items():require(read(ROOT/name,pin(payload),retain=False)[1]==after[name],'Integrated target changed after proof.')
    result={'schema':'earned-stems25-exact-integration-v1','status':'integrated_pending_fresh_software_and_public_gates',
        'files':{n:pin(b) for n,b in changed.items()},'preserved_sources':114,'preserved_test_modules':125,
        'unchanged_source_modules':113,'unchanged_permanent_test_modules':124,'membership_unchanged':True,
        'original_full_tree':{n:pin(b) for n,b in originals.items()},'admission':pin(raw),
        'scope':'Only two exact existing buffers changed. Full original239 archived; fresh full/effects/public/CI still required. No model or software execution.'}
    new(EXECUTION/'INTEGRATION.json',encode(result))
    verify_retained(exclude);membership(source,tests)
    for name,payload in changed.items():require(read(ROOT/name,pin(payload),retain=False)[1]==after[name],'Final integrated target physical proof differs.')
    require(read(Path(__file__).resolve(),pin(own))[1]==own_identity,'Original integration helper changed.')
    print(json.dumps({'status':result['status'],'changed_existing_files':2,'archived_original_files':239,'unchanged_sources':113,
        'unchanged_permanent_tests':124,'result':pin(read(EXECUTION/'INTEGRATION.json')[0]),'numerical_execution':False},sort_keys=True))


if __name__=='__main__':main()
