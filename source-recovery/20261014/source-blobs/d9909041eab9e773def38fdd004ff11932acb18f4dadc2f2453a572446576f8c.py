"""Root-only bounded parent pitch state fixture/current-origin install; source admission only."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
ROOT = Path('C:/Users/Opera/Projects/DJAI')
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
    require(sys.version_info[:2] == (3,11), 'Reviewed Python3.11 required.')
    require(Path.cwd() == ROOT and ROOT.resolve(strict=True) == ROOT, 'Exact root required.')
    self_path = Path(__file__).absolute()
    require(self_path == ROOT/'.runtime/technique-parent-pitch-state-installation-preparation/install_parent_pitch_state_local_once.py', 'Exact operator path required.')
    held = {self_path: hold(self_path, (args.self_bytes, args.self_sha256))}
    proposal_path = ROOT/'.runtime/technique-parent-pitch-state-preserving-successor/SOURCE-PROPOSAL.json'
    held[proposal_path] = hold(proposal_path, (45193, '85b647e9c4c05e4fc8f3ba287ac64c12e551857f7dd31055893b30e748caa776'))
    proposal = decode(held[proposal_path][0])
    require(proposal['status'] == 'inactive_source_only_not_installed'
            and proposal['source_counts'] == {'current_origin_rows':247,'permanent_python':126,'production':116}
            and [row['target'] for row in proposal['targets']] == [
                'development/technique-integration-candidate/test_parent_publication.py',
                'development/ci-selector-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json'],
            'Exact reviewed two-target private proposal required.')
    source_rows = proposal['current_before_files']
    require(len(source_rows) == 247 and len({r['path'] for r in source_rows}) == 247,
            'Exact original247 rows required.')
    inventory = {}
    for row in source_rows:
        row_shape(row)
        path = relative(ROOT,row['path'])
        inventory[path] = hold(path,(row['bytes'],row['sha256']))
    held.update(inventory)
    require(sum(p.is_relative_to(ROOT/'src/djai') for p in inventory) == 116
            and sum(p.is_relative_to(ROOT/'tests') for p in inventory) == 126,
            'Exact original116/126 inventory required.')
    materials = []
    for row in proposal['targets']:
        for name in ('before','after','body','original'):
            row_shape(row[name])
        require(row['before']['path'] == row['after']['path'] == row['target']
                and (row['before']['bytes'],row['before']['sha256']) ==
                    (row['original']['bytes'],row['original']['sha256'])
                and (row['after']['bytes'],row['after']['sha256']) ==
                    (row['body']['bytes'],row['body']['sha256']), 'Original target/payload join differs.')
        target = relative(ROOT,row['target'])
        original = relative(ROOT,row['original']['path'])
        payload = relative(ROOT,row['body']['path'])
        before = hold(target,(row['before']['bytes'],row['before']['sha256']))
        if target in held:
            require(before == held[target], 'Target recapture differs from first original247 owner.')
        held[original] = hold(original,(row['original']['bytes'],row['original']['sha256']))
        after = hold(payload,(row['body']['bytes'],row['body']['sha256']))
        require(before[0] == held[original][0], 'Original retained before buffer differs.')
        held[target] = before
        held[payload] = after
        materials.append((target,before,after))
    before_origin = decode(materials[1][1][0])
    after_origin = decode(materials[1][2][0])
    expected_before = {row['path']:{'bytes':row['bytes'],'sha256':row['sha256']} for row in source_rows}
    require(before_origin['files'] == expected_before, 'Original origin does not join all247 rows.')
    expected_after = dict(expected_before)
    fixture = proposal['targets'][0]
    expected_after[fixture['target']] = {'bytes':fixture['after']['bytes'],'sha256':fixture['after']['sha256']}
    require(after_origin['files'] == expected_after
            and {k:v for k,v in after_origin.items() if k != 'files'} ==
                {k:v for k,v in before_origin.items() if k != 'files'},
            'Only reviewed fixture triple may change in projected origin.')
    for directory,key,count in (('src/djai','production_members',116),('tests','permanent_test_members',126)):
        members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*.py'))
        require(members == before_origin[key] and len(members) == count, 'Complete original membership differs.')
    failure = relative(ROOT,proposal['actual_failure_metadata']['path'])
    held[failure] = hold(failure,(proposal['actual_failure_metadata']['bytes'],
                                proposal['actual_failure_metadata']['sha256']))
    reprove(held,{})
    base = ROOT/'.runtime/technique-parent-pitch-state-installation-preparation/attempt-aad5956b8e324f369a4348e39954f402'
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
            require(set((ROOT/directory).rglob('*.py')) == {path for path in inventory if path.is_relative_to(ROOT/directory)}, 'Canonical membership changed.')
        reprove(held, replacements)
    result = None
    result_proof = None
    try:
        for index, (target, before, after) in enumerate(materials):
            backup = base/('original-'+str(index)+'.txt')
            backup_proof = owned_write(backup, before[0], ancestry(backup))
            held[backup] = backup_proof
            stage = target.parent/('.djai-scoped-successor-aad5956b8e324f369a4348e39954f402-'+str(index)+'.tmp')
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
        receipt = {'status': 'installed_parent_pitch_state_and_current_origin_not_execution', 'entries': records,
            'original_backups_retained': True, 'original247_others_unchanged': True, 'canonical_source_test_membership_unchanged': True,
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
