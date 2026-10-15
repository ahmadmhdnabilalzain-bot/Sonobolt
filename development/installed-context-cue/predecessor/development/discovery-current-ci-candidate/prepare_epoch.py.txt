"""Portable current-canonical discovery gate; literal historical replay only."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAX_FILE = 16 * 1024 * 1024
TEMPLATE_SHA256 = "239de9aad72d7f384415d845422747d17fcae37ea0c2040bc8363bfb090da199"
def require(value, message):
    if not value:
        raise ValueError(message)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def decode(raw):
    def invalid(value):
        raise ValueError('Nonfinite JSON constant: ' + value)
    return json.loads(raw, parse_constant=invalid)


def identity(row):
    require(isinstance(row, dict) and set(('path', 'bytes', 'sha256')) <= set(row),
            'Missing original identity fields.')
    require(isinstance(row['path'], str) and type(row['bytes']) is int
            and 0 <= row['bytes'] <= MAX_FILE
            and isinstance(row['sha256'], str)
            and re.fullmatch('[0-9a-f]{64}', row['sha256']), 'Invalid original identity.')
    return {key: row[key] for key in ('path', 'bytes', 'sha256')}


def unique_rows(rows):
    """Reject contradictory original declarations before opening any leaf."""
    found = {}
    for row in rows:
        key = identity(row)['path']
        if key in found:
            require(encoded(found[key]) == encoded(row), 'Contradictory original declarations: ' + key)
        else:
            found[key] = row
    return [found[key] for key in sorted(found)]


def relative(root, spelling):
    value = PurePosixPath(spelling)
    require(isinstance(spelling, str) and spelling == value.as_posix()
            and not value.is_absolute() and value.parts and '..' not in value.parts
            and '\\' not in spelling and ':' not in spelling, 'Unsafe relative authority path.')
    path = root.joinpath(*value.parts)
    require(path.is_absolute() and path.resolve() == path, 'Aliased authority path.')
    return path


def parents(path):
    rows = []
    for parent in path.parents:
        item = parent.lstat()
        require(stat.S_ISDIR(item.st_mode) and not parent.is_symlink()
                and not getattr(item, 'st_file_attributes', 0) & 0x400,
                'Linked authority ancestor.')
        rows.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return tuple(rows)


def physical(path):
    require(path.is_absolute() and path.resolve() == path, 'Aliased authority leaf.')
    item = path.lstat()
    require(stat.S_ISREG(item.st_mode) and item.st_nlink == 1
            and not path.is_symlink() and not getattr(item, 'st_file_attributes', 0) & 0x400,
            'Authority is not a single-link regular leaf.')
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns, parents(path))


def read_original(path, expected):
    expected = identity(expected)
    before = physical(path)
    require(before[4] == expected['bytes'] <= MAX_FILE, 'Original authority size differs.')
    with path.open('rb') as stream:
        first = os.fstat(stream.fileno())
        require((first.st_dev, first.st_ino, first.st_mode, first.st_nlink,
                 first.st_size, first.st_mtime_ns) == before[:6], 'Original descriptor differs.')
        raw = stream.read(expected['bytes'] + 1)
        final = os.fstat(stream.fileno())
        require((final.st_dev, final.st_ino, final.st_mode, final.st_nlink,
                 final.st_size, final.st_mtime_ns) == before[:6], 'Original descriptor changed.')
    require(len(raw) == expected['bytes'] and hashlib.sha256(raw).hexdigest() == expected['sha256']
            and physical(path) == before, 'Original bytes or physical authority changed.')
    return raw, {'path': str(path), 'bytes': expected['bytes'],
                 'sha256': expected['sha256'], 'physical': before}


def reprove(proofs):
    for row in unique_rows(proofs):
        _, now = read_original(Path(row['path']), row)
        require(encoded(now['physical']) == encoded(row['physical']), 'Original local epoch changed.')


def capture(path):
    """Capture the first bounded original body, before parsing newly emitted data."""
    before = physical(path)
    require(before[4] <= MAX_FILE, 'New metadata exceeds bounded original size.')
    with path.open('rb') as stream:
        item = os.fstat(stream.fileno())
        require((item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                 item.st_size, item.st_mtime_ns) == before[:6], 'Capture descriptor differs.')
        raw = stream.read(before[4] + 1)
    require(len(raw) == before[4] and physical(path) == before, 'Capture original changed.')
    return raw, {'path': str(path), 'bytes': len(raw),
                 'sha256': hashlib.sha256(raw).hexdigest(), 'physical': before}


def write_exclusive(path, raw):
    """Reserve and associate the original descriptor before write/readback."""
    require(len(raw) <= MAX_FILE, 'Publication exceeds its bounded size.')
    path.parent.mkdir(parents=True, exist_ok=True)
    ancestors = parents(path)
    owner = None
    try:
        with path.open('xb') as stream:
            item = os.fstat(stream.fileno())
            owner = (item.st_dev, item.st_ino, item.st_mode, item.st_nlink)
            require(owner[3] == 1 and stat.S_ISREG(owner[2]), 'Publication descriptor differs.')
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        row = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        _, proof = read_original(path, row)
        require(proof['physical'][:4] == owner and proof['physical'][-1] == ancestors,
                'Publication association changed.')
        return proof
    except BaseException:
        if owner is not None:
            try:
                now = physical(path)
                if now[:4] == owner and now[-1] == ancestors:
                    path.unlink()
            except (OSError, ValueError):
                pass
        raise


def replay(root, recipe):
    """Literal identity replay; no overwrite or historical physical-field edits."""
    rows = unique_rows(recipe)
    originals = []
    material = []
    for row in rows:
        source = relative(root, row['publication_path'])
        raw, proof = read_original(source, {**identity(row), 'path': str(source)})
        originals.append(proof)
        destination = relative(root, row['path'])
        require(row['path'].startswith('.runtime/'), 'Replay target is outside fixed metadata namespace.')
        material.append((destination, raw, row))
    reprove(originals)
    emitted = []
    for destination, raw, row in material:
        if os.path.lexists(destination):
            # An exact existing occurrence is captured as a fresh original local
            # proof; a changed old occurrence is refused, never overwritten.
            _, proof = read_original(destination, {**identity(row), 'path': str(destination)})
        else:
            proof = write_exclusive(destination, raw)
        emitted.append(proof)
    reprove(originals + emitted)
    return originals, emitted


def snapshot(root, rows):
    proofs = []
    for row in unique_rows(rows):
        path = relative(root, row['path'])
        _, proof = read_original(path, {**identity(row), 'path': str(path)})
        proofs.append(proof)
    return proofs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True, action='store_true')
    args = parser.parse_args()
    require(args.run and sys.version_info[:2] == (3, 11), 'Python3.11 and explicit gate run required.')
    require(Path.cwd().resolve(strict=True) == ROOT and ROOT.resolve(strict=True) == ROOT,
            'Exact checkout root required.')
    original_self, self_proof = capture(Path(__file__).resolve(strict=True))
    template_path = HERE/'CANONICAL-EPOCH-TEMPLATE.json'
    template_raw, template_proof = capture(template_path)
    require(hashlib.sha256(template_raw).hexdigest() == TEMPLATE_SHA256, 'Current canonical template changed.')
    template = decode(template_raw)
    require(template['schema'] == 'discovery-retention-current-canonical-epoch-v1'
            and template['status'] == 'retained_current_canonical_epoch'
            and len(template['rows']) == template['row_count'] == 259,
            'Exact current template required.')
    def membership():
        sources = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
        tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
        require(sources == template['production_source_members'] and len(sources) == 124
                and tests == template['permanent_test_members'] and len(tests) == 135,
                'Whole canonical124/135 membership differs.')
        require({r['path'] for r in template['rows']} == set(sources + tests)
                and len({r['path'] for r in template['rows']}) == 259,
                'Complete current canonical rows required.')
    membership()
    proofs = [self_proof, template_proof] + snapshot(ROOT, template['rows'])
    control = ROOT/'development/automatic-discovery-proof-reuse-canonical-controls'
    frozen_raw, frozen_proof = capture(control/'SOURCE-FREEZE.json')
    require(hashlib.sha256(frozen_raw).hexdigest() == '2f35c02d02a75007e23afb6716f0cae24be0c0569bb8db148ecc015665754d86',
            'Unchanged seven-row control freeze required.')
    freeze = decode(frozen_raw)
    require(len(freeze['owned_files']) + len(freeze['external_files']) == freeze['row_count'] == 7,
            'Historical control closure changed.')
    require(template['changed_rows'] == [freeze['canonical_subject_reference']], 'Current subject differs.')
    history = next(r for r in freeze['external_files'] if r['path'] == '.runtime/discovery-retention262-actual/QUALIFIED.json')
    recipe = [{**history, 'publication_path':
               'development/discovery-current-ci-candidate/literal_metadata/discovery-retention262-QUALIFIED.json'}]
    replay_original, replay_emitted = replay(ROOT, recipe)
    proofs += [frozen_proof] + replay_original + replay_emitted
    proofs += snapshot(ROOT, freeze['owned_files'] + freeze['external_files'])
    own_members = sorted(p.relative_to(control).as_posix() for p in control.rglob('*') if p.is_file())
    require(own_members == sorted([Path(r['path']).relative_to(control.relative_to(ROOT)).as_posix()
                                  for r in freeze['owned_files']] + ['SOURCE-FREEZE.json']),
            'Control package membership changed.')
    runtime = ROOT/'.runtime/discovery-current-ci'
    epoch = runtime/'CURRENT-EPOCH.json'
    require(not os.path.lexists(runtime), 'One-use current gate metadata namespace already exists.')
    runtime.parent.mkdir(parents=True, exist_ok=True)
    ancestor = parents(runtime)
    membership(); reprove(proofs)
    runtime.mkdir()
    owner = runtime.lstat()
    runtime_owner = (owner.st_dev, owner.st_ino, owner.st_mode)
    def final():
        now = runtime.lstat()
        require((now.st_dev, now.st_ino, now.st_mode) == runtime_owner
                and parents(runtime) == ancestor, 'Original gate metadata directory changed.')
        membership(); reprove(proofs)
        require(sorted(p.relative_to(control).as_posix() for p in control.rglob('*') if p.is_file()) == own_members,
                'Original control membership changed.')
    epoch_proof = write_exclusive(epoch, template_raw)
    proofs.append(epoch_proof)
    final()
    child = [sys.executable, '-B', '-m', 'pytest', '-q', '--import-mode=importlib', '--rootdir=.',
             '--junitxml=verification/discovery-retention-tests.xml',
             'development/automatic-discovery-proof-reuse-canonical-controls/test_discovery_proof_reuse.py']
    env = dict(os.environ)
    for name in list(env):
        if name.startswith(('PYTHON', 'PYTEST', 'DJAI_', 'NUMBA_')):
            env.pop(name)
    for name in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'LD_AUDIT'):
        env.pop(name, None)
    env.update(PYTHONPATH=str(ROOT/'src'), PYTHONDONTWRITEBYTECODE='1',
               OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2',
               DJAI_DISCOVERY_EPOCH_PATH=str(epoch), DJAI_DISCOVERY_EPOCH_BYTES=str(len(template_raw)),
               DJAI_DISCOVERY_EPOCH_SHA256=hashlib.sha256(template_raw).hexdigest())
    command = [sys.executable, '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', *child]
    final()
    completed = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL)
    final()
    return completed.returncode


if __name__ == '__main__':
    raise SystemExit(main())
