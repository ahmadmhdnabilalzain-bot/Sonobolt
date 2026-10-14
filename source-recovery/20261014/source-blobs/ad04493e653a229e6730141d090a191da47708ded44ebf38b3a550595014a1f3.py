"""One-use original-limit complete permanent-suite operator; no test selection waiver."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys

ROOT = Path('/workspaces/djai-engine')
FREEZE = {'bytes': 49683, 'path': 'development/pyin-installed-full-suite-selection/SOURCE-FREEZE.json', 'sha256': 'f6d8597ea161bc8efe74472b0b681bffed04198f9ae7044ca6f5d60a25a70154'}
MANIFEST = {'bytes': 14769, 'path': 'development/pyin-installed-full-suite-selection/CONTROL-MANIFEST.json', 'sha256': '3378d59b01a38d7d63b8621c97efe457ad055eb20399453c5d055e192d7d76c9'}
LIMITS = {'deadline_seconds':600,'process_tree_mib':3072,
          'available_floor_mib':256,'minimum_launch_mib':1536}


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-bytes',type=int,required=True)
    parser.add_argument('--self-sha256',required=True)
    args = parser.parse_args()
    assert sys.platform == 'linux' and Path.cwd() == ROOT
    held = {}
    def hold(row):
        assert set(row) == {'path','bytes','sha256'}
        rel = PurePosixPath(row['path'])
        assert not rel.is_absolute() and '..' not in rel.parts and '\\' not in row['path']
        assert rel.as_posix() == row['path']
        path = ROOT/row['path']
        identity,raw = read(path,row['bytes'],row['sha256'])
        if path in held:
            assert held[path] == (identity,raw,row)
        else:
            held[path] = (identity,raw,row)
        return raw
    own = Path(__file__).absolute()
    self_row = {'path':own.relative_to(ROOT).as_posix(),'bytes':args.self_bytes,'sha256':args.self_sha256}
    hold(self_row)
    freeze = json.loads(hold(FREEZE))
    assert freeze['schema'] == 'installed-permanent-full-suite-source-freeze-v1'
    assert freeze['status'] == 'held_source_only_unexecuted'
    rows = freeze['owned'] + freeze['external']
    assert len(rows) == 300 and len({r['path'] for r in rows}) == 300
    assert freeze['counts'] == {'owned':3,'external':297,'total':300,'source':116,'permanent_tests':125,'scripts':53}
    for row in rows:
        hold(row)
    manifest = json.loads(hold(MANIFEST))
    assert manifest['schema'] == 'installed-permanent-full-suite-selection-v1'
    assert manifest['status'] == 'prospective_source_only_pending_root_one_use_dispatch'
    assert manifest['limits'] == LIMITS and manifest['cwd'] == str(ROOT)
    assert manifest['selection_paths'] == ['tests'] and manifest['selection_exclusions'] == []
    assert manifest['install_actions'] == manifest['new_skip_or_xfail_markers'] == []
    assert manifest['activation'] is manifest['merge_clearance'] is False
    assert manifest['no_failure_as_success'] is True
    assert manifest['expected_collected_count'] is None
    assert (manifest['source_count'],manifest['permanent_file_count'],
            manifest['static_declared_test_functions'],manifest['static_declared_instances']) == (116,125,884,1620)
    static = json.loads(hold(manifest['static_declarations_reference']))
    assert static['schema'] == 'permanent-full-suite-static-declarations-v1'
    assert static['status'] == 'source_only_no_collection'
    assert len(static['families']) == static['function_count'] == 884
    assert sum(r['declared_instances'] for r in static['families']) == static['declared_instance_count'] == 1620
    assert static['test_members'] == manifest['permanent_test_members']
    assert all(row in rows for row in [manifest['guard_reference'],manifest['preflight_reference'],manifest['pyproject_reference']])
    paths = manifest['one_use_paths']
    attempt = 'a59a41ffe3ff4a84937a19f190d986b9'
    workspace = ROOT/'.runtime/verification-workspaces'/('installed-full-suite-'+attempt)
    junit = ROOT/'.runtime/cloud-reports'/('installed-full-suite-'+attempt+'.xml')
    reservation = Path(str(workspace)+'.dispatch.json')
    assert paths == {'attempt':attempt,'workspace':str(workspace),'basetemp':str(workspace/'pytest'),
                     'junit':str(junit),'reservation':str(reservation)}
    child = [str(ROOT/'.venv/bin/python'),'-B','-m','pytest','tests',
             '--basetemp='+str(workspace/'pytest'),'--junitxml='+str(junit)]
    expected = [str(ROOT/'.venv/bin/python'),'-B',str(ROOT/'scripts/run_guarded_check.py'),
                '--minimum-launch-mib','1536','--',*child]
    assert manifest['child_argv'] == child and manifest['parent_argv'] == expected
    assert manifest['environment'] == {'PYTHONPATH':str(ROOT/'src'),'PYTHONDONTWRITEBYTECODE':'1'}
    def members():
        return ([p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'src/djai').glob('*.py'))],
                [p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'tests').rglob('*.py'))],
                [p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'scripts').glob('*.py'))])
    expected_members = (manifest['current_source_members'],manifest['permanent_test_members'],manifest['script_members'])
    assert tuple(map(len,expected_members)) == (116,125,53)
    assert members() == expected_members
    workspace_parent = parents(workspace.parent)
    junit_parent = parents(junit.parent)
    assert not any(os.path.lexists(p) for p in (workspace,junit,reservation)), 'One-use path exists; no replay or deletion'
    environment = dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_','NUMBA_')):
            environment.pop(key)
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT'):
        environment.pop(key,None)
    environment.update(manifest['environment'])
    payload = (json.dumps({'status':'reserved_before_guard_dispatch','argv':expected,
        'freeze_reference':FREEZE,'manifest_reference':MANIFEST,'operator_reference':self_row,
        'static_declared_instances':1620,'actual_collected_count':None,
        'no_deselection':True,'no_failure_as_success':True,'activation':False,
        'merge_clearance':False},sort_keys=True)+'\n').encode()
    with reservation.open('xb') as stream:
        original = fields(os.fstat(stream.fileno()))
        assert stat.S_ISREG(original[2]) and original[3] == 1
        assert fields(reservation.lstat()) == original and parents(reservation.parent) == workspace_parent
        stream.write(payload);stream.flush();os.fsync(stream.fileno())
        written = fields(os.fstat(stream.fileno()))
        assert written[:4] == original[:4]
        workspace.mkdir()
        directory = parents(workspace)
        assert parents(workspace.parent) == workspace_parent
        assert parents(junit.parent) == junit_parent and not os.path.lexists(junit)
        assert not os.path.lexists(workspace/'pytest')
        print(json.dumps({'status':'prepared_one_use_complete_permanent_suite','argv':expected,
            'source_freeze':FREEZE,'static_declared_instances':1620,'historical_junit_count':1573,
            'actual_collected_count':None,'activation':False,'merge_clearance':False}),flush=True)
        assert members() == expected_members
        for path,(identity,raw,row) in held.items():
            assert physical(path) == identity
            current,current_raw = read(path,row['bytes'],row['sha256'])
            assert current == identity and current_raw == raw
        assert fields(os.fstat(stream.fileno())) == written and fields(reservation.lstat()) == written
        assert parents(reservation.parent) == workspace_parent
        identity,actual = read(reservation,len(payload),hashlib.sha256(payload).hexdigest())
        assert identity[0] == written and actual == payload
        assert parents(workspace) == directory and not os.path.lexists(workspace/'pytest')
        assert parents(junit.parent) == junit_parent and not os.path.lexists(junit)
        assert members() == expected_members
        assert fields(os.fstat(stream.fileno())) == written and fields(reservation.lstat()) == written
        os.execvpe(expected[0],expected,environment)


if __name__ == '__main__':
    main()
