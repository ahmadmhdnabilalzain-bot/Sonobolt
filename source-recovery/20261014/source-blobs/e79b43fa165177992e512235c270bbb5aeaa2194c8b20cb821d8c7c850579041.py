"""Exact21 copy into one existing isolated review worktree; never canonical ROOT."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

SOURCE = Path('C:/Users/Opera/Projects/DJAI')
TARGET = Path('C:/Users/Opera/Projects/DJAI-prepared-production-review')
HERE = SOURCE/'.runtime/canonical128-isolated-installation-preparation'
ATTEMPT = HERE/'attempt-0b8dcc86c83148ffb749ae54dba2d355'
held = {}
owned = {}
created_owners = {}


def fields(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def ancestry(path):
    result = []
    for parent in path.parents:
        s = parent.lstat()
        assert stat.S_ISDIR(s.st_mode) and not parent.is_symlink() and not getattr(s, 'st_file_attributes', 0) & 1024
        result.append((str(parent), s.st_dev, s.st_ino, s.st_mode))
    return tuple(result)


def capture(path, expected=None):
    p = Path(path)
    s = p.lstat(); before = fields(s); parents = ancestry(p)
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not p.is_symlink()
    assert not getattr(s, 'st_file_attributes', 0) & 1024 and s.st_size <= 4*1024**2
    with p.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == before
        raw = stream.read(4*1024**2+1)
        assert fields(os.fstat(stream.fileno())) == before
    assert fields(p.lstat()) == before and ancestry(p) == parents and len(raw) == before[4]
    row = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if expected is not None:
        assert row == {k: expected[k] for k in row}, str(p)
    return (before, parents, raw)


def prove(items):
    for path, proof in items.items():
        assert capture(path) == proof, str(path)


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def publish(path, raw):
    parents = ancestry(path)
    with path.open('xb') as stream:
        original = fields(os.fstat(stream.fileno()))
        assert fields(path.lstat()) == original and ancestry(path) == parents
        created_owners[path] = (original[:4], parents)
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        after = fields(os.fstat(stream.fileno()))
        assert after[:4] == original[:4] and after[4] == len(raw)
        assert fields(path.lstat()) == after and ancestry(path) == parents
    proof = capture(path)
    assert proof[0] == after and proof[2] == raw
    owned[path] = proof
    return proof


def git(*argv):
    value = subprocess.run(['git', *argv], cwd=TARGET, check=False, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=30)
    assert value.returncode == 0 and len(value.stdout) <= 4*1024**2
    return value.stdout


def members(root, base):
    return sorted(p.relative_to(root).as_posix() for p in (root/base).rglob('*.py'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--operator-sha256', required=True)
    parser.add_argument('--install-isolated-review', required=True, action='store_true')
    args = parser.parse_args()
    assert args.install_isolated_review and SOURCE.resolve() != TARGET.resolve()
    me = Path(__file__).resolve(); assert me == (HERE/'install_once.py').resolve()
    self_proof = capture(me); assert hashlib.sha256(self_proof[2]).hexdigest() == args.operator_sha256
    held[me] = self_proof
    mp = HERE/'MANIFEST.json'; proof = capture(mp)
    assert hashlib.sha256(proof[2]).hexdigest() == args.manifest_sha256
    held[mp] = proof; manifest = json.loads(proof[2])
    assert manifest['schema'] == 'canonical128-isolated-review-installation-v1'
    assert Path(manifest['source_root']).resolve() == SOURCE.resolve()
    assert Path(manifest['target_root']).resolve() == TARGET.resolve()
    assert git('rev-parse', '--show-toplevel').decode().strip().replace('\\','/') == TARGET.as_posix()
    assert git('rev-parse', 'HEAD').decode().strip() == manifest['head']
    assert git('branch', '--show-current').decode().strip() == manifest['branch']
    assert git('status', '--porcelain=v1', '-z', '--untracked-files=all') == b''
    assert git('diff', '--cached', '--name-only', '-z') == b''
    before_rows = manifest['before_rows']; after_rows = manifest['after_rows']; rows = manifest['targets']
    assert len(before_rows) == 295 and len(after_rows) == 308
    assert len(rows) == manifest['target_count'] == len({r['target'] for r in rows}) == 21
    target_names = {r['target'] for r in rows}
    payload = {}; originals = {}
    for key in ('plan_reference','source_review_reference','fullsuite_actual_reference','before_epoch_reference'):
        row = manifest[key]; p = SOURCE/row['path']; held[p] = capture(p,row)
    for row in before_rows:
        held[TARGET/row['path']] = capture(TARGET/row['path'],row)
    for base, count in [('src/djai',116),('tests',126),('scripts',53)]:
        expected = sorted(r['path'] for r in before_rows if r['path'].startswith(base+'/'))
        assert len(expected) == count and members(TARGET,base) == expected
    for row in rows:
        name = row['target']; assert not Path(name).is_absolute() and '..' not in Path(name).parts
        source = SOURCE/row['after']['path']; held[source] = capture(source,row['after']); payload[name] = held[source][2]
        p = TARGET/name
        if row['before'] is None:
            assert not os.path.lexists(p)
        else:
            originals[p] = capture(p,row['before']); held[p] = originals[p]
    assert len(originals) == 8
    assert not os.path.lexists(TARGET/'src/djai/prepared_set') and not os.path.lexists(ATTEMPT)
    prove(held)
    ATTEMPT.mkdir(); attempt_owner = ancestry(ATTEMPT/'placeholder')
    for i,(path,proof) in enumerate(originals.items()):
        publish(ATTEMPT/f'original-{i:02d}.bin',proof[2])
    new_package = TARGET/'src/djai/prepared_set'; new_package.mkdir(exist_ok=False)
    package_owner = ancestry(new_package/'placeholder')
    stages = {}
    for i,row in enumerate(rows):
        path = TARGET/row['target']; stage = path.parent/f'.djai-stage-0b8dcc86-{i:02d}'
        stages[path] = (stage,publish(stage,payload[row['target']]))
    publish(ATTEMPT/'PREPARED.json',encode({'status':'prepared_no_targets_replaced','targets':rows,
        'originals':[{'path':str(p),'physical':v[0],'parents':v[1]} for p,v in originals.items()]}))
    installed = {}
    complete = ATTEMPT/'INSTALLED.json'
    try:
        prove(held); prove(owned)
        for i,row in enumerate(rows):
            path = TARGET/row['target']; stage, stage_proof = stages[path]
            if row['before'] is None:
                assert not os.path.lexists(path)
            else:
                assert capture(path) == originals[path]
            assert capture(stage) == stage_proof
            assert ancestry(new_package/'placeholder') == package_owner
            os.replace(stage,path)
            del owned[stage]
            result = capture(path,row['after'])
            assert result[0][:6] == stage_proof[0][:6] and result[1] == stage_proof[1]
            installed[path] = result
            held.pop(path,None)
            publish(ATTEMPT/f'installed-{i:02d}.json',encode({'path':str(path),'physical':result[0],
                'parents':result[1],'bytes':len(result[2]),'sha256':hashlib.sha256(result[2]).hexdigest()}))
        def files_final():
            assert ancestry(ATTEMPT/'placeholder') == attempt_owner
            assert ancestry(new_package/'placeholder') == package_owner
            prove(held); prove(installed); prove(owned)
            for row in after_rows:
                capture(TARGET/row['path'],row)
            for base,key in [('src/djai','production_members'),('tests','permanent_test_members'),('scripts','script_members')]:
                assert members(TARGET,base) == manifest[key]
        def final():
            files_final()
            assert git('rev-parse','HEAD').decode().strip() == manifest['head']
            assert git('diff','--cached','--name-only','-z') == b''
            status = git('status','--porcelain=v1','-z','--untracked-files=all').decode().split('\0')
            assert {line[3:] for line in status if line} == target_names
            files_final()
        final()
        publish(complete,encode({'schema':'canonical128-isolated-review-installed-v1','status':'installed_review_only',
            'target_root':str(TARGET),'head_unchanged':manifest['head'],'source_epoch':{'production':128,'tests':127,'scripts':53},
            'targets': [{'path':str(p),'bytes':len(v[2]),'sha256':hashlib.sha256(v[2]).hexdigest(),
                         'physical':v[0],'parents':v[1]} for p,v in installed.items()],
            'canonical_activation':False,'CI_pass':False,'natural_positive_acceptance':False}))
        final(); print(str(complete),flush=True); final()
    except BaseException as primary:
        try:
            if complete in created_owners and os.path.lexists(complete):
                first, parents = created_owners[complete]
                if fields(complete.lstat())[:4] == first and ancestry(complete) == parents:
                    complete.unlink(); owned.pop(complete,None)
        except BaseException as secondary:
            primary.add_note('Owned success receipt removal failed: '+repr(secondary))
        # Installed targets and original backups remain for explicit owner-bound recovery.
        raise


if __name__ == '__main__':
    main()
