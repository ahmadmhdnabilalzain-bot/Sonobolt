"""Root-only bounded two-file successor install after original TEST9 qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
MAX_LEAF = 16*1024**2

def require(condition, message):
    if not condition:
        raise ValueError(message)

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def identity(body):
    return len(body), hashlib.sha256(body).hexdigest()

def fields(item):
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns)

def ancestry(path):
    rows = []
    for parent in path.parents:
        item = parent.lstat()
        require(stat.S_ISDIR(item.st_mode) and not parent.is_symlink()
                and parent.resolve(strict=True) == parent, 'Indirect ancestor.')
        rows.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return tuple(rows)

def hold(path, expected=None):
    parents = ancestry(path)
    first = fields(path.lstat())
    require(path.is_absolute() and path.resolve(strict=True) == path
            and not path.is_symlink() and stat.S_ISREG(first[2]) and first[3] == 1
            and 0 <= first[4] <= MAX_LEAF, 'Original bounded single-link leaf required.')
    with path.open('rb') as stream:
        require(fields(os.fstat(stream.fileno()))[:6] == first[:6], 'Original FD differs.')
        body = stream.read(first[4]+1)
        require(fields(os.fstat(stream.fileno()))[:6] == first[:6], 'FD changed while reading.')
    require(len(body) == first[4] and fields(path.lstat()) == first
            and ancestry(path) == parents, 'Original leaf/ancestors changed while reading.')
    if expected is not None:
        require(identity(body) == expected, 'Original bytes differ from exact pin.')
    return body, first, parents

def relative(root, spelling):
    require(type(spelling) is str and spelling, 'Explicit relative spelling required.')
    path = PurePosixPath(spelling)
    require(not path.is_absolute() and '..' not in path.parts and '\\' not in spelling
            and ':' not in spelling and str(path) == spelling, 'Unsafe proposal path.')
    return root.joinpath(*path.parts)

def decode(body):
    value = json.loads(body, parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    encoded(value)
    return value

def row_shape(row):
    require(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}
            and type(row['bytes']) is int and 0 <= row['bytes'] <= MAX_LEAF
            and type(row['sha256']) is str and re.fullmatch('[0-9a-f]{64}', row['sha256']),
            'Malformed original byte identity.')

def reprove(held, replacements):
    for path, original in held.items():
        expected = replacements.get(path, original)
        require(hold(path) == expected, 'Original authority changed: '+str(path))

def owned_write(path, body, parents):
    require(ancestry(path) == parents, 'Owned writer ancestor changed.')
    owner = None
    try:
        with path.open('xb') as stream:
            initial = fields(os.fstat(stream.fileno()))
            owner = initial[:4]
            require(stat.S_ISREG(owner[2]) and owner[3] == 1
                    and fields(path.lstat()) == initial and ancestry(path) == parents,
                    'Original writer/path differ.')
            stream.write(body); stream.flush(); os.fsync(stream.fileno())
            written = fields(os.fstat(stream.fileno()))
            require(written[:4] == owner and fields(path.lstat()) == written
                    and ancestry(path) == parents, 'Original writer changed after flush.')
            proof = hold(path, identity(body))
            require(proof[1][:6] == written[:6] and proof[2] == parents
                    and fields(os.fstat(stream.fileno()))[:6] == written[:6],
                    'Readback adopted a different original writer.')
        require(hold(path) == proof, 'Original writer changed at close.')
        return proof
    except BaseException:
        if owner is not None:
            remove_owned(path, owner, parents)
        raise

def remove_owned(path, owner, parents):
    try:
        if fields(path.lstat())[:4] == owner and ancestry(path) == parents:
            path.unlink()
    except (OSError, ValueError):
        pass

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-bytes', type=int, required=True)
    parser.add_argument('--self-sha256', required=True)
    args = parser.parse_args()
    require(Path.cwd() == ROOT and ROOT.resolve(strict=True) == ROOT, 'Exact root required.')
    self_path = Path(__file__).absolute()
    require(self_path == ROOT/'.runtime/install_public_harness_local_successor_once.py', 'Exact operator path required.')
    held = {self_path: hold(self_path, (args.self_bytes, args.self_sha256))}
    specs = [
      ('scripts/verify_autonomous_mix.py', 28572, '7359bf5078aab815a89871d4a8b76d68bee6d30536b183eb16afcd400e308ac9',
       '.runtime/public-harness-scoped-payload/verify_autonomous_mix.py', 29209, '6a22100f053b57bd451bc4e2b3b8df5a31bbbb1678d8d637b7cd5e82bcdca152'),
      ('development/technique-integration-candidate/harness.py', 8521, '9fb4fa70ae10f01db6a2af6c2e1769414bb23277643cfcf3ebdcb9ca31182192',
       '.runtime/public-harness-scoped-payload/harness.py', 9187, '45acd5952e9b58131ab29b56fe6b3f9af9baec37cce7f4fb688fccecb36e7acd')]
    inventory = {}
    for directory in ('src/djai', 'tests'):
        for path in sorted((ROOT/directory).rglob('*.py')):
            inventory[path] = hold(path)
    require(sum(p.is_relative_to(ROOT/'src/djai') for p in inventory) == 116
            and sum(p.is_relative_to(ROOT/'tests') for p in inventory) == 126, 'Exact canonical 116/126 inventory required.')
    held.update(inventory)
    materials = []
    for target, size, digest, payload, newsize, newdigest in specs:
        target = relative(ROOT, target)
        payload = relative(ROOT, payload)
        before = hold(target, (size, digest))
        after = hold(payload, (newsize, newdigest))
        held[target] = before
        held[payload] = after
        materials.append((target, before, after))
    base = ROOT/'.runtime/public-harness-scoped-install-6ef4189785ea4ba5994eb1d01a6ce4a5'
    require(not os.path.lexists(base), 'One-use installation exists.')
    parent_proof = ancestry(base)
    base.mkdir()
    require(ancestry(base) == parent_proof and base.resolve(strict=True) == base, 'Installer root changed.')
    root_stat = base.lstat()
    root_owner = (root_stat.st_dev, root_stat.st_ino, root_stat.st_mode)
    replacements = {}
    records = []
    def final_proof():
        require((base.lstat().st_dev, base.lstat().st_ino, base.lstat().st_mode) == root_owner
                and ancestry(base) == parent_proof, 'Installation original directory changed.')
        for directory in ('src/djai', 'tests'):
            require(set((ROOT/directory).rglob('*.py')) == {path for path in inventory if path.parent == ROOT/directory}, 'Canonical membership changed.')
        reprove(held, replacements)
    result = None
    result_proof = None
    try:
        for index, (target, before, after) in enumerate(materials):
            backup = base/('original-'+str(index)+'.py')
            backup_proof = owned_write(backup, before[0], ancestry(backup))
            held[backup] = backup_proof
            stage = target.parent/('.djai-scoped-successor-6ef4189785ea4ba5994eb1d01a6ce4a5-'+str(index)+'.tmp')
            stage_proof = owned_write(stage, after[0], ancestry(stage))
            held[stage] = stage_proof
            records.append({'target': str(target), 'before': {'bytes': len(before[0]), 'sha256': identity(before[0])[1], 'owner': before[1], 'parents': before[2]},
                'after': {'bytes': len(after[0]), 'sha256': identity(after[0])[1]}, 'backup': str(backup), 'backup_owner': backup_proof[1],
                'stage': str(stage), 'stage_owner': stage_proof[1]})
        final_proof()
        for index, (target, before, after) in enumerate(materials):
            stage = Path(records[index]['stage'])
            proof = held[stage]
            final_proof()
            stage.replace(target)
            del held[stage]
            installed = hold(target, identity(after[0]))
            require(installed[1][:6] == proof[1][:6] and installed[2] == before[2], 'Installed leaf differs from owned stage.')
            replacements[target] = installed
            records[index]['installed_owner'] = installed[1]
            final_proof()
        receipt = {'status': 'installed_exact_two_source_successors_not_execution', 'entries': records,
            'original_backups_retained': True, 'canonical_source_test_membership_unchanged': True,
            'canonical_source_test_bytes_unchanged': True, 'activation': False, 'merge_clearance': False}
        result = base/'INSTALLED.json'
        result_proof = owned_write(result, encoded(receipt), ancestry(result))
        held[result] = result_proof
        final_proof()
        print(json.dumps({'receipt': str(result), 'bytes': len(result_proof[0]), 'sha256': identity(result_proof[0])[1], 'status': receipt['status']}))
        final_proof()
    except BaseException:
        if result is not None and result_proof is not None:
            remove_owned(result, result_proof[1][:4], result_proof[2])
        # Preserve backups and any published successor. Never restore or remove
        # a foreign leaf, and never label a partial installation complete.
        raise

if __name__ == '__main__':
    main()
