"""Root-only five private prepared-entry leaf installation; no target imports or execution."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile
ROOT = Path('/workspaces/djai-engine')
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
    require(self_path == ROOT/'.runtime/install_prepared_entry_proportional_presence_five_once.py', 'Exact operator path required.')
    held = {self_path: hold(self_path, (args.self_bytes, args.self_sha256))}
    archive_path = ROOT/'.runtime/prepared-entry-proportional-presence-source578.zip'
    proposal_path = ROOT/'.runtime/prepared-entry-proportional-presence-cloud-five-target-proposal.json'
    held[archive_path] = hold(archive_path, (2234815, 'f8e970495476aaa97220cd1891401270a0e45e21dc84ed92b978b3844f1d1ed1'))
    held[proposal_path] = hold(proposal_path, (3693, '42bec7d0fc1d72eedec7af6f075496a89a49c25db8bf275ed15fd09ab1143e74'))
    proposal = decode(held[proposal_path][0])
    freeze_row = {'path':'development/two-track-prepared-entry-adapter-candidate/SOURCE-PROPORTIONAL-PRESENCE-SUCCESSOR-FREEZE.json',
        'bytes':126772,'sha256':'b1c862f504b2050ea4acedcf6dded59141c8de4698565656208aea41d3108065'}
    require(proposal['schema'] == 'prepared-entry-proportional-presence-five-target-proposal-v1'
            and proposal['status'] == 'source_only_not_installed' and proposal['activation'] is False
            and proposal['source_freeze_reference'] == freeze_row, 'Exact five-target proposal required.')
    payloads = {}
    with zipfile.ZipFile(io.BytesIO(held[archive_path][0])) as bundle:
        infos = bundle.infolist()
        require(len(infos) == 579 and len({x.filename for x in infos}) == 579, 'Exact579 unique archive members required.')
        primary = bundle.getinfo(freeze_row['path'])
        require(primary.file_size == freeze_row['bytes'] and not primary.flag_bits & 1, 'Exact bounded primary required.')
        freeze_raw = bundle.read(primary)
        require(identity(freeze_raw) == (freeze_row['bytes'],freeze_row['sha256']), 'Original primary SHA differs.')
        freeze = decode(freeze_raw)
        rows = freeze['owned_files']+freeze['external_files']
        require(len(rows) == freeze['row_count'] == 578 and len(freeze['owned_files']) == 32
                and len(freeze['external_files']) == 546, 'Exact578 source closure required.')
        expected = rows+[freeze_row]
        require(len({x['path'] for x in expected}) == 579
                and bundle.namelist() == [x['path'] for x in expected], 'Original archive member order/names differ.')
        require(sum(x['bytes'] for x in expected) <= 64*1024**2, 'Expanded archive exceeds64MiB.')
        for row in expected:
            row_shape(row)
            relative(ROOT,row['path'])
            suffix = PurePosixPath(row['path']).suffix
            require(suffix in ('.json','.py','.txt','.md','.toml','.xml') or row['path'] in (
                'development/adjacent-set-ci-admission-candidate/Dockerfile',
                'development/adjacent-tempo-set-performance-candidate/actual-failed212/state.tmp'),
                'Archive permits literal source/metadata only.')
            info = bundle.getinfo(row['path'])
            require(not info.is_dir() and not info.flag_bits & 1 and info.file_size == row['bytes']
                    and not stat.S_ISLNK(info.external_attr >> 16), 'Unsafe/bounded archive row differs.')
            body = bundle.read(info)
            require(identity(body) == (row['bytes'],row['sha256']), 'Archive CRC/bytes/SHA differs.')
            payloads[row['path']] = body
    source_rows = {x['path']:x for x in rows}
    inventory = {}
    for directory in ('src/djai','tests'):
        for path in sorted((ROOT/directory).rglob('*.py')):
            spelling = path.relative_to(ROOT).as_posix()
            require(spelling in source_rows, 'Current canonical leaf absent from source578.')
            row = source_rows[spelling]
            inventory[path] = hold(path,(row['bytes'],row['sha256']))
    actual_sources = sorted(p.relative_to(ROOT).as_posix() for p in inventory if p.is_relative_to(ROOT/'src/djai'))
    actual_tests = sorted(p.relative_to(ROOT).as_posix() for p in inventory if p.is_relative_to(ROOT/'tests'))
    require(len(actual_sources) == 116 and actual_sources == freeze['production_source_members']
            and len(actual_tests) == 126 and actual_tests == freeze['permanent_test_members'],
            'Exact canonical116/126 byte and member inventory required.')
    held.update(inventory)
    prefix = 'development/two-track-prepared-entry-adapter-candidate/'
    targets = [prefix+name for name in ('test_prepared_entries.py','CONTROL-MANIFEST.json',
        'CURRENT-LIBRARY-PINS.json','CURRENT-SOURCE-ORIGIN.json','README.md')]
    require(len(proposal['targets']) == 5 and [x['target'] for x in proposal['targets']] == targets,
            'Only five literal private targets permitted.')
    materials = []
    for row in proposal['targets']:
        target = relative(ROOT,row['target'])
        require(type(row['before']) is dict and set(row['before']) == {'bytes','sha256'}, 'Exact before identity required.')
        row_shape({'path':row['target'],**row['before']});row_shape(row['after'])
        require(row['after']['path'] == row['target'] and source_rows[row['target']] == row['after'],
                'Target after row must equal original source578.')
        alias = relative(ROOT,row['old_original_literal_alias'])
        alias_row = source_rows[row['old_original_literal_alias']]
        require(alias.is_relative_to(ROOT/'.runtime/frozen-original-prepared-entry568-proportional-presence')
                and alias_row['bytes'] == row['before']['bytes'] and alias_row['sha256'] == row['before']['sha256'],
                'Original before bytes must match retained literal archive.')
        before = hold(target,(row['before']['bytes'],row['before']['sha256']))
        require(before[0] == payloads[row['old_original_literal_alias']], 'Retained original alias bytes differ.')
        held[target] = before
        materials.append((target,before,(payloads[row['target']],None,None)))
    base = ROOT/'.runtime/prepared-entry-proportional-presence-install-62a88573237d43ccbed4e52cd79d865e'
    require(not os.path.lexists(base), 'One-use installation exists.')
    parent_proof = ancestry(base)
    base.mkdir()
    require(ancestry(base) == parent_proof and base.resolve(strict=True) == base, 'Installer root changed.')
    root_stat = base.lstat()
    root_owner = (root_stat.st_dev,root_stat.st_ino,root_stat.st_mode)
    replacements = {}
    records = []
    def final_proof():
        require((base.lstat().st_dev,base.lstat().st_ino,base.lstat().st_mode) == root_owner
                and ancestry(base) == parent_proof, 'Installation original directory changed.')
        for directory in ('src/djai','tests'):
            require(set((ROOT/directory).rglob('*.py')) == {p for p in inventory if p.is_relative_to(ROOT/directory)},
                    'Canonical recursive membership changed.')
        reprove(held,replacements)
    result = None
    result_proof = None
    try:
        for index,(target,before,after) in enumerate(materials):
            backup = base/('original-'+str(index)+'.txt')
            backup_proof = owned_write(backup,before[0],ancestry(backup))
            held[backup] = backup_proof
            stage = target.parent/('.djai-prepared-presence-62a88573237d43ccbed4e52cd79d865e-'+str(index)+'.tmp')
            stage_proof = owned_write(stage,after[0],ancestry(stage))
            held[stage] = stage_proof
            records.append({'target':str(target),'before':{'bytes':len(before[0]),'sha256':identity(before[0])[1],
                'owner':before[1],'parents':before[2]},'after':{'bytes':len(after[0]),'sha256':identity(after[0])[1]},
                'backup':str(backup),'backup_owner':backup_proof[1],'stage':str(stage),'stage_owner':stage_proof[1]})
        # All five originals backed up and all five stages verified before any publication.
        final_proof()
        for index,(target,before,after) in enumerate(materials):
            stage = Path(records[index]['stage']);proof = held[stage]
            final_proof()
            stage.replace(target)
            del held[stage]
            installed = hold(target,identity(after[0]))
            require(installed[1][:6] == proof[1][:6] and installed[2] == before[2],
                    'Installed leaf differs from original owned stage.')
            replacements[target] = installed
            records[index]['installed_owner'] = installed[1]
            final_proof()
        receipt = {'schema':'prepared-entry-proportional-presence-five-installation-v1',
            'status':'installed_exact_five_private_successors_not_execution','entries':records,
            'archive_reference':{'path':str(archive_path),'bytes':len(held[archive_path][0]),'sha256':identity(held[archive_path][0])[1]},
            'proposal_reference':{'path':str(proposal_path),'bytes':len(held[proposal_path][0]),'sha256':identity(held[proposal_path][0])[1]},
            'source_freeze_reference':freeze_row,'archive_payloads_validated':579,
            'all_five_backups_and_stages_before_publication':True,'original_backups_retained':True,
            'canonical_source_test_membership_unchanged':True,'canonical_source_test_bytes_unchanged':True,
            'publication_scope':'Serialized original-owner prechecks; no kernel atomic compare-and-swap claim.',
            'missing_only_unpack_and_actual_TEST9_pending':True,'activation':False,'merge_clearance':False}
        result = base/'INSTALLED.json'
        result_proof = owned_write(result,encoded(receipt),ancestry(result))
        held[result] = result_proof
        final_proof()
        print(json.dumps({'receipt':str(result),'bytes':len(result_proof[0]),
            'sha256':identity(result_proof[0])[1],'status':receipt['status']}),flush=True)
        final_proof()
    except BaseException:
        if result is not None and result_proof is not None:
            remove_owned(result,result_proof[1][:4],result_proof[2])
        # Preserve original backups, pending stages and partial published successors.
        # Never restore/delete a foreign leaf or label partial installation complete.
        raise

if __name__ == '__main__':
    main()
