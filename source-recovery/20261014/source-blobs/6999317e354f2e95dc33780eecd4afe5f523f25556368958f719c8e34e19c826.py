"""Root-only one-use fresh canonical28 strict current-epoch selection."""
import argparse, hashlib, json, os, stat, sys
from pathlib import Path, PurePosixPath
ROOT=Path('/workspaces/djai-engine')
FREEZE={'path': '.runtime/queue-current-pyin-canonical28-preparation/SOURCE-FREEZE.json', 'bytes': 64904, 'sha256': '94a6817b4ae608dcf87c068af72d6dc4389d657ea2c57a338462f76aa27b15a1'}
MANIFEST={'path': '.runtime/queue-current-pyin-canonical28-preparation/CONTROL-MANIFEST.json', 'bytes': 9346, 'sha256': 'fba06421e58dc10945b68a68fd1737933c41fb8861fb2c70e49ea5de706da27f'}
PLAN={'path': '.runtime/queue-current-pyin-installation-preparation/INSTALLATION-MANIFEST.json', 'bytes': 4230, 'sha256': 'b28736c3b9798adede56e84297ec5b8943cd8c221d43637b31602a3fd13b38dc'}
INSTALLER={'path': '.runtime/queue-current-pyin-installation-preparation/install_setup_once.py', 'bytes': 17407, 'sha256': 'f8d1789ef19cdb8838c9540510a0b49c3a33b91c39f6319d5367188f6be61124'}
RECEIPT='.runtime/queue-current-pyin-installation-preparation/attempt-6e93fa2cc5a44143bdb6ff86ac968da7/INSTALLED.json'
SELF='.runtime/queue-current-pyin-canonical28-preparation/dispatch_once.py'
EXPECTED=['/workspaces/djai-engine/.venv/bin/python', '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest', '-q', 'development/pyin-production-integration-candidate/tests/test_exact_viterbi.py', 'development/pyin-production-integration-candidate/tests/test_pitch_connection.py', 'development/pyin-production-integration-candidate/tests/test_pyin_implementation_closure.py', '--import-mode=importlib', '--basetemp=/workspaces/djai-engine/.runtime/verification-workspaces/queue-pyin-canonical28-07001903e6944e008027c04aac856c9c', '--junitxml=/workspaces/djai-engine/.runtime/cloud-reports/queue-pyin-canonical28-07001903e6944e008027c04aac856c9c.xml']
ENVIRONMENT={'DJAI_PYIN_CANONICAL': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONPATH': '/workspaces/djai-engine/src'}
LIMITS={'available_floor_mib': 256, 'deadline_seconds': 600, 'minimum_launch_mib': 1536, 'process_tree_mib': 3072}
def parents(path):
    rows = []
    for node in [path, *path.parents]:
        s = node.lstat()
        assert stat.S_ISDIR(s.st_mode) and node.resolve(strict=True) == node
        rows.append((str(node),s.st_dev,s.st_ino,s.st_mode))
    return tuple(rows)

def fields(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,
            s.st_mtime_ns,s.st_ctime_ns)

def physical(path):
    return fields(path.lstat()),parents(path.parent)

def read(path, size, digest):
    assert type(size) is int and 0 <= size <= 16*1024*1024
    assert type(digest) is str and len(digest) == 64 and all(c in '0123456789abcdef' for c in digest)
    identity = physical(path)
    assert stat.S_ISREG(identity[0][2]) and identity[0][3] == 1
    assert path.resolve(strict=True) == path
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == identity[0]
        raw = stream.read(size+1)
        assert fields(os.fstat(stream.fileno())) == identity[0]
    assert physical(path) == identity
    assert (len(raw),hashlib.sha256(raw).hexdigest()) == (size,digest)
    return identity,raw

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--self-bytes',type=int,required=True)
    parser.add_argument('--self-sha256',required=True)
    parser.add_argument('--installation-bytes',type=int,required=True)
    parser.add_argument('--installation-sha256',required=True)
    args=parser.parse_args();assert sys.platform=='linux' and sys.version_info[:2]==(3,11) and Path.cwd()==ROOT
    held={}
    def hold(row):
        assert set(row)=={'path','bytes','sha256'};rel=PurePosixPath(row['path']);assert not rel.is_absolute() and '..' not in rel.parts and ':' not in row['path'] and '\\' not in row['path'] and rel.as_posix()==row['path']
        path=ROOT/row['path'];value=read(path,row['bytes'],row['sha256'])
        if path in held:assert held[path]==(*value,row)
        else:held[path]=(*value,row)
        return value[1]
    assert Path(__file__).absolute()==ROOT/SELF
    self_row={'path':SELF,'bytes':args.self_bytes,'sha256':args.self_sha256};hold(self_row)
    f=json.loads(hold(FREEZE));m=json.loads(hold(MANIFEST));plan=json.loads(hold(PLAN));hold(INSTALLER)
    assert f['schema']=='queue-current-pyin-canonical28-selection-freeze-v1' and f['status']=='prospective_after_strict3_installer'
    rows=f['owned']+f['external'];assert len(rows)==len({r['path']for r in rows})==f['row_count']
    for row in rows:hold(row)
    assert m['schema']=='queue-current-pyin-canonical28-command-v1' and m['status']=='held_source_only_unexecuted'
    assert m['parent_argv']==EXPECTED and m['environment']==ENVIRONMENT and m['limits']==LIMITS
    assert m['expected_count']==len(m['expected_cases'])==28 and len({(c['junit_classname'],c['name'])for c in m['expected_cases']})==28
    assert m['activation'] is m['merge_clearance'] is False and m['permanent_python_files']==126
    assert m['source_association_reference']==f['source_association_reference'] and m['current_epoch_reference']==f['current_epoch']
    assert m['installation_manifest_reference']==PLAN
    current=json.loads(hold(f['current_epoch']))
    assert current['counts']=={'source':116,'permanent_tests':126,'scripts':53,'pyproject':1}
    association=json.loads(hold(m['source_association_reference']));assert association['schema']=='queue-current-pyin-canonical-admission-v1'
    assert association['production_epochs']['integrated']['members']==current['production_members'] and association['permanent_test_epochs']['integrated']['members']==current['permanent_test_members']
    for row in current['rows']:hold(row)
    receipt_ref={'path':RECEIPT,'bytes':args.installation_bytes,'sha256':args.installation_sha256};receipt=json.loads(hold(receipt_ref))
    assert receipt['schema']=='queue-current-pyin-three-target-installation-receipt-v1' and receipt['status']=='strict_setup_installed_fresh_canonical28_pending'
    assert receipt['installation_manifest']==PLAN and receipt['source_freeze']==plan['source_freeze'] and receipt['current_epoch']==f['current_epoch']
    assert receipt['installed']==[e['after']for e in plan['entries']]==f['target_overrides']
    assert receipt['tests_executed'] is receipt['production_changed'] is receipt['merge_clearance'] is False
    owners=receipt['published_original_owners'];assert len(owners)==3 and {o['path']for o in owners}=={str(ROOT/e['target'])for e in plan['entries']}
    for owner in owners:
        original=held[Path(owner['path'])][0];assert owner['physical']==list(original[0]) and owner['parents']==[list(p)for p in original[1]]
    backups=receipt['original_backups'];assert len(backups)==2
    for i,b in enumerate(backups):
        p=Path(b['path']);assert p==(ROOT/RECEIPT).parent/(str(i).zfill(2)+'-original.txt');e=plan['entries'][i]['before'];assert(b['bytes'],b['sha256'])==(e['bytes'],e['sha256'])
        hold({'path':p.relative_to(ROOT).as_posix(),'bytes':b['bytes'],'sha256':b['sha256']});original=held[p][0];assert b['physical']==list(original[0]) and b['parents']==[list(v)for v in original[1]]
    def members():return tuple(sorted(p.relative_to(ROOT).as_posix()for p in (ROOT/folder).rglob('*.py'))for folder in ('src/djai','tests','scripts'))
    expected_members=(current['production_members'],current['permanent_test_members'],current['script_members']);assert members()==expected_members
    basetemp=Path(m['basetemp']);junit=Path(m['junit']);reservation=Path(str(junit)+'.dispatch.json')
    assert all(p.is_absolute() and p.is_relative_to(ROOT/'.runtime')for p in (basetemp,junit,reservation));tp=parents(basetemp.parent);jp=parents(junit.parent)
    assert not any(os.path.lexists(p)for p in (basetemp,junit,reservation))
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_','NUMBA_')):environment.pop(key)
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT'):environment.pop(key,None)
    environment.update(ENVIRONMENT)
    payload=(json.dumps({'status':'reserved_before_guard_dispatch','argv':EXPECTED,'freeze':FREEZE,'manifest':MANIFEST,'installation':receipt_ref,'expected_count':28,'activation':False},sort_keys=True)+'\n').encode()
    with reservation.open('xb')as stream:
        original=fields(os.fstat(stream.fileno()));assert stat.S_ISREG(original[2])and original[3]==1 and fields(reservation.lstat())==original and parents(reservation.parent)==jp
        stream.write(payload);stream.flush();os.fsync(stream.fileno());written=fields(os.fstat(stream.fileno()));assert written[:4]==original[:4]
        print(json.dumps({'argv':EXPECTED,'expected_count':28,'source_freeze':FREEZE,'failure_is_green':False,'activation':False}),flush=True)
        for path,(identity,raw,row)in held.items():
            assert physical(path)==identity;now,body=read(path,row['bytes'],row['sha256']);assert now==identity and body==raw
        assert fields(os.fstat(stream.fileno()))==written and fields(reservation.lstat())==written
        ri,rr=read(reservation,len(payload),hashlib.sha256(payload).hexdigest());assert ri[0]==written and rr==payload
        assert parents(basetemp.parent)==tp and parents(junit.parent)==jp and not os.path.lexists(basetemp)and not os.path.lexists(junit)and members()==expected_members
        assert fields(os.fstat(stream.fileno()))==written and fields(reservation.lstat())==written
        os.execvpe(EXPECTED[0],EXPECTED,environment)

if __name__=='__main__':main()
