"""Fixed source-only admission; never imports or launches the public driver."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def physical(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Source authority requires an absolute physical path.')
    directories = []
    for parent in reversed(path.parents):
        value = parent.lstat()
        if (not stat.S_ISDIR(value.st_mode) or stat.S_ISLNK(value.st_mode)
                or getattr(value,'st_file_attributes',0)&0x400):
            raise ValueError('Source ancestor is aliased.')
        directories.append((str(parent),value.st_dev,value.st_ino))
    value = path.lstat()
    if (not stat.S_ISREG(value.st_mode) or value.st_nlink != 1
            or getattr(value,'st_file_attributes',0)&0x400 or not 0 <= value.st_size <= 2*1024**3):
        raise ValueError('Source must be a bounded single-link regular file.')
    return (value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,value.st_ctime_ns),tuple(directories)


def digest(path):
    original = physical(path); sha = hashlib.sha256(); size = 0
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        # Windows fstat ctime can differ; retain full pathname ctime before/after.
        if (opened.st_dev,opened.st_ino,opened.st_size,opened.st_mtime_ns) != original[0][:4]:
            raise ValueError('Opened source authority differs.')
        while True:
            block = stream.read(min(1024**2,original[0][2]-size+1))
            if not block: break
            size += len(block)
            if size > original[0][2]: raise ValueError('Frozen source grew.')
            sha.update(block)
    if size != original[0][2] or physical(path) != original:
        raise ValueError('Frozen source changed during byte proof.')
    return {'bytes':size,'sha256':sha.hexdigest()},original


def bounded(path, cap=2*1024**2):
    row, stamp = digest(path)
    if not 0 < row['bytes'] <= cap:
        raise ValueError('Small source metadata cap exceeded.')
    with path.open('rb') as stream:
        raw = stream.read(row['bytes']+1)
    if (len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']
            or physical(path) != stamp):
        raise ValueError('Original bounded metadata changed.')
    return json.loads(raw), raw, row, stamp


def payload(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()


def publish(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)
    expected = {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    observed, stamp = digest(path)
    if observed != expected:
        raise ValueError('Exclusive intended publication differs.')
    return expected, stamp


def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--current-pins', required=True)
    parser.add_argument('--sha256', required=True)
    args=parser.parse_args()
    if not sys.dont_write_bytecode:
        raise ValueError('Use -B; builder imports only stdlib and performs metadata/source proofs.')
    capture=Path(args.current_pins)
    if not capture.is_absolute(): capture=ROOT/capture
    if capture.resolve()!=capture or not capture.is_relative_to(ROOT):
        raise ValueError('Actual capture must be an original physical file within this repository.')
    if len(args.sha256)!=64 or any(x not in '0123456789abcdef' for x in args.sha256):
        raise ValueError('Require the root-supplied exact lowercase capture SHA256.')
    for name in ('PRODUCTION-PINS.json','SOURCE-ORIGIN.json','BUILD-RESULT.json','CURRENT-FREEZE.json'):
        try: (HERE/name).lstat()
        except FileNotFoundError: pass
        else: raise ValueError('One-use outputs already exist; no overwrite or replay.')
    specification, _, specification_ref, specification_stamp=bounded(HERE/'EXPECTED-INTEGRATION.json')
    old=ROOT/'development/public-twenty-selector-production-candidate'
    retained={str(HERE/'EXPECTED-INTEGRATION.json'):(specification_ref,specification_stamp)}
    def retain(path, expected=None):
        observed, stamp=digest(path)
        if expected is not None and observed!=expected:
            raise ValueError('Original full bytes differ: '+str(path))
        if retained.setdefault(str(path),(observed,stamp))!=(observed,stamp):
            raise ValueError('Original authority cannot be rebased.')
        return observed
    for name, expected in specification['old_family_files'].items():retain(old/name,expected)
    baseline_value, _, _, _=bounded(old/'PRODUCTION-PINS.json')
    baseline=baseline_value['files']
    actual, raw, capture_ref, stamp=bounded(capture)
    if capture_ref['sha256']!=args.sha256:
        raise ValueError('Actual integrated capture differs from root supplied identity.')
    retained[str(capture)]=(capture_ref,stamp)
    sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    if (len(sources)!=114 or len(tests)!=125 or actual.get('source_python_count')!=114
            or actual.get('test_python_count')!=125):
        raise ValueError('Actual integrated114/125 source/test membership required.')
    rows=actual['files']
    if (not isinstance(rows,dict) or not set(sources+tests)<=set(rows)
            or set(n for n in rows if n.startswith('src/djai/') and n.endswith('.py'))!=set(sources)
            or set(n for n in rows if n.startswith('tests/') and n.endswith('.py'))!=set(tests)):
        raise ValueError('Actual capture lacks complete or exact current source/test membership.')
    changed=specification['permitted_current_changes']
    for name in sources+tests+['tests/fixtures/paired-word/set_planner.py.txt',
                              'tests/fixtures/paired-word/word_execution.py.txt',
                              'pyproject.toml','scripts/run_guarded_check.py']:
        if rows.get(name)!=changed.get(name,baseline[name]):
            raise ValueError('Unexpected change beyond earned automatic/test pair: '+name)
    for name,row in rows.items():
        rel=Path(name)
        if rel.is_absolute() or '..' in rel.parts:
            raise ValueError('Capture row escaped explicit repository scope.')
        if set(row)!={'bytes','sha256'}:
            raise ValueError('Capture byte pin row has unexpected schema.')
        retain(ROOT/rel,row)
    for p in HERE.iterdir():
        if p.is_file(): retain(p)
    origin={'schema':'earned-admission-public20-origin-v1',
        'status':'fresh_actual_integrated_source_only_not_numerical_authorization',
        'integration_capture':{'path':capture.relative_to(ROOT).as_posix(),**capture_ref},
        'current_source_count':114,'current_test_count':125,
        'sole_changes_from_prior_failed_family':changed,
        'old_family':'development/public-twenty-selector-production-candidate',
        'old_failure_scope':'Historical public20 failed optional HDEMUCS time budget during analysis; preserve its259 epoch and records.',
        'staged_admission_three_case_reference':specification['candidate_qualification_reference'],
        'public_exercise':'Exact original f601 twenty14-second sources/order/hashes;120.456seconds/5312110frames; no regeneration.',
        'environment':{'PYTHONPATH':'src','PYTHONDONTWRITEBYTECODE':'1'},
        'extra_environment_not_authorized':['HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','DJAI_TECHNIQUES_REAL'],
        'fresh_integrated_gates_and_public_replay':'Not inferred from capture; root owns actual gates/admission.',
        'physical_scope':'Capture physical observations remain literal metadata; checker proves current-host originals independently.'}
    def reproof():
        for name,(expected,original) in retained.items():
            observed,after=digest(Path(name))
            if observed!=expected or after!=original:
                raise ValueError('Original authority changed during builder: '+name)
        if sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))!=sources:
            raise ValueError('Original114 source membership changed.')
        if sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))!=tests:
            raise ValueError('Original125 test membership changed.')
    reproof()
    for name, data in [('PRODUCTION-PINS.json',raw),('SOURCE-ORIGIN.json',payload(origin))]:
        expected, original=publish(HERE/name,data);retained[str(HERE/name)]=(expected,original)
    build={'schema':'one-use-public20-source-build-v1','status':'source_prepared_no_numerical_claim',
           'actual_capture':origin['integration_capture'],'current_source_count':114,
           'current_test_count':125,'allowed_changed_files':sorted(changed),
           'unchanged_driver_protocol_checker':True,'root_owns_execution':True}
    expected,original=publish(HERE/'BUILD-RESULT.json',payload(build));retained[str(HERE/'BUILD-RESULT.json')]=(expected,original)
    own={p.name:digest(p)[0] for p in sorted(HERE.iterdir()) if p.is_file()}
    external=dict(rows)
    external[capture.relative_to(ROOT).as_posix()]=capture_ref
    for name,row in specification['old_family_files'].items():
        external[(old/name).relative_to(ROOT).as_posix()]=row
    q=specification['candidate_qualification_reference'];external[q['path']]={k:q[k] for k in ('bytes','sha256')}
    retain(ROOT/q['path'],external[q['path']])
    reproof()
    freeze={'schema':'public-twenty-word-source-freeze-v1','status':'prepared_NOT_admitted_for_numerical_execution',
        'files':own,'external_files':external,'production_source_members':sources,
        'production_test_members':tests,'total_declared_members':len(own)+len(external),
        'scope':'Actual current earned-admission114/125; original twenty customer protocol. No inferred integrated or public PASS.'}
    expected,original=publish(HERE/'CURRENT-FREEZE.json',payload(freeze));retained[str(HERE/'CURRENT-FREEZE.json')]=(expected,original)
    reproof()
    print(json.dumps({'status':'metadata_successor_prepared_NOT_numerical_authorization',
        'freeze':expected,'checked_source_count':114,'checked_test_count':125,
        'total_declared_members':freeze['total_declared_members']},sort_keys=True))


if __name__=='__main__':
    main()
