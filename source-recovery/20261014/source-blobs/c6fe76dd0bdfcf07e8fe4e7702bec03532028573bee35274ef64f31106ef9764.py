"""Root-only bounded two-file successor install after original TEST9 qualification."""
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

CLOUD = False
SELF_PATH = '.runtime/selector-current247-installer-preparation/install_selector_local_admission_once.py'
ATTEMPT_ID = '6b5532ab317a4a67ad40c45d115cd8ca'
ATTEMPT_PATH = '.runtime/selector-current247-installer-preparation/attempt-6b5532ab317a4a67ad40c45d115cd8ca'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-bytes', type=int, required=True)
    parser.add_argument('--self-sha256', required=True)
    args = parser.parse_args()
    require(sys.version_info[:2] == (3, 11), 'Reviewed stdlib Python3.11 required.')
    require(Path.cwd() == ROOT and ROOT.resolve(strict=True) == ROOT, 'Exact root required.')
    self_path = Path(__file__).absolute()
    require(self_path == ROOT/SELF_PATH, 'Exact operator path required.')
    held = {self_path: hold(self_path, (args.self_bytes, args.self_sha256))}
    origin_path = ROOT/'.runtime/selector-current247-delegate-admission-successor/CURRENT-SOURCE-ORIGIN.json'
    held[origin_path] = hold(origin_path, (46500, 'dbdf102e96d048008cc51bb617d745968a026d37a279f1b343cecaf5a7344728'))
    value = decode(held[origin_path][0])
    folder = 'development/ci-selector-stems25-current-candidate/'
    required = ['development/technique-integration-candidate/harness.py',
        'development/technique-integration-candidate/test_parent_publication.py',
        'development/automatic-technique-selection-candidate/test_selection.py',
        folder+'test_public_selection.py', folder+'conftest.py']
    require(value['schema'] == 'final-current-contract-tracked-runtime-v1'
            and value['required_fixture_leaves'] == required
            and len(value['production_members']) == len(set(value['production_members'])) == 116
            and len(value['permanent_test_members']) == len(set(value['permanent_test_members'])) == 126
            and set(value['files']) == set(value['production_members']+value['permanent_test_members']+required)
            and len(value['files']) == 247, 'Exact whole247 epoch required.')
    require(value['files'][required[0]] == {'bytes':9203,
            'sha256':'1a03ce04e199fb3559efbf0c943bb237b87896488792a34a3f58c9e5a919d606'},
            'Reviewed pair-delegate harness must be installed first.')
    inventory = {}
    for directory, key in (('src/djai','production_members'),('tests','permanent_test_members')):
        members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*.py'))
        require(members == value[key], 'Original complete116/126 membership differs.')
    for spelling, row in value['files'].items():
        path = relative(ROOT, spelling)
        row_shape({'path':spelling, **row})
        expected = (row['bytes'],row['sha256'])
        if CLOUD and spelling == folder+'conftest.py':
            expected = (2586, '96db6632519200f8b45692f7cff87803c9faa3af7c8af1fb2c07efc9cd2275c9')
        inventory[path] = hold(path, expected)
    held.update(inventory)
    historical = ROOT/(folder+'SOURCE-ORIGIN.json')
    held[historical] = hold(historical, (45377, '485fe6bbc2ecae1b83b7e5d4e7680bd8a08fe2a1b1f36b48253cfb26feb8076b'))
    targets = []
    absent = {}
    if CLOUD:
        original_alias = ROOT/'.runtime/SELECTOR-CLOUD-OLD-CONFTEST.py'
        held[original_alias] = hold(original_alias, (2586,'96db6632519200f8b45692f7cff87803c9faa3af7c8af1fb2c07efc9cd2275c9'))
        old = inventory[ROOT/(folder+'conftest.py')]
        require(old[0] == held[original_alias][0], 'Retained literal cloud conftest differs.')
        payload = ROOT/'.runtime/selector-current247-cloud-admission/conftest.py.txt'
        held[payload] = hold(payload, (2680,'45ad616858cc56e4a08a31b09340f931a679513405935999a288536fa7a3ba1b'))
        require(identity(held[payload][0]) == (value['files'][folder+'conftest.py']['bytes'],
                value['files'][folder+'conftest.py']['sha256']), 'Exact projected conftest required.')
        targets.append((ROOT/(folder+'conftest.py'), old, held[payload]))
        new_target = ROOT/(folder+'CURRENT-SOURCE-ORIGIN.json')
        require(not os.path.lexists(new_target), 'New CURRENT origin must be absent.')
        absent[new_target] = ancestry(new_target)
        targets.append((new_target, None, held[origin_path]))
    else:
        target = ROOT/(folder+'CURRENT-SOURCE-ORIGIN.json')
        before = hold(target, (46500,'7e3239429060cb7910552565e571635a3b1267dd442eef59c38598621fb65997'))
        held[target] = before
        targets.append((target, before, held[origin_path]))
    base = ROOT/ATTEMPT_PATH
    require(not os.path.lexists(base), 'One-use installation exists.')
    parent_proof = ancestry(base)
    reprove(held,{})
    for path, parents in absent.items():
        require(not os.path.lexists(path) and ancestry(path) == parents, 'Original new-target absence changed before writes.')
    base.mkdir()
    require(ancestry(base) == parent_proof and base.resolve(strict=True) == base, 'Installation root changed.')
    item = base.lstat(); root_owner = (item.st_dev,item.st_ino,item.st_mode)
    replacements = {}; published_new = {}; records = []
    def final_proof():
        require((base.lstat().st_dev,base.lstat().st_ino,base.lstat().st_mode) == root_owner
                and ancestry(base) == parent_proof, 'Original installation root changed.')
        for directory,key in (('src/djai','production_members'),('tests','permanent_test_members')):
            require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*.py')) == value[key],
                    'Full original canonical membership changed.')
        for path, parents in absent.items():
            require(ancestry(path) == parents, 'Original absent-target ancestor changed.')
            if path in published_new:
                require(hold(path) == published_new[path], 'New original published owner changed.')
            else:
                require(not os.path.lexists(path), 'Foreign new-target appearance.')
        reprove(held,replacements)
    result = None; result_proof = None
    final_proof()
    try:
        for index,(target,before,after) in enumerate(targets):
            record = {'target':str(target),'before_state':'present' if before else 'absent',
                'after':{'bytes':len(after[0]),'sha256':identity(after[0])[1]}}
            if before is not None:
                backup = base/('original-'+str(index)+'.txt')
                bp = owned_write(backup,before[0],ancestry(backup));held[backup] = bp
                record.update(before={'bytes':len(before[0]),'sha256':identity(before[0])[1],
                    'owner':before[1],'parents':before[2]},backup=str(backup),backup_owner=bp[1])
            else:
                record['original_absence_parents'] = absent[target]
            stage = target.parent/('.selector-current247-'+ATTEMPT_ID+'-'+str(index)+'.tmp')
            sp = owned_write(stage,after[0],ancestry(stage));held[stage] = sp
            record.update(stage=str(stage),stage_owner=sp[1]);records.append(record)
        final_proof()
        for index,(target,before,after) in enumerate(targets):
            stage = Path(records[index]['stage']);proof = held[stage]
            final_proof()
            if before is None:
                # Exclusive creation, never rename over a previously absent target.
                installed = owned_write(target,proof[0],absent[target])
                published_new[target] = installed
                held[target] = installed
            else:
                stage.replace(target);del held[stage]
                installed = hold(target,identity(after[0]))
                require(installed[1][:6] == proof[1][:6] and installed[2] == before[2],
                        'Existing successor differs from original verified stage.')
                replacements[target] = installed
            records[index]['installed_owner'] = installed[1]
            records[index]['installed_parents'] = installed[2]
            final_proof()
        receipt = {'schema':'selector-current247-installation-v1','status':'installed_source_admission_only_no_tests',
            'host':'cloud' if CLOUD else 'local','entries':records,'origin_reference':{'path':str(origin_path),
                'bytes':46500,'sha256':identity(held[origin_path][0])[1]},'production_members':116,
            'permanent_python_members':126,'required_fixtures':5,'whole_rows_verified':247,
            'historical_SOURCE_ORIGIN_untouched':True,'all_backups_and_stages_before_publication':True,
            'publication_scope':'Original-owner serialized checks, no kernelCAS claim.',
            'activation':False,'merge_clearance':False}
        result = base/'INSTALLED.json';result_proof = owned_write(result,encoded(receipt),ancestry(result))
        held[result] = result_proof;final_proof()
        print(json.dumps({'receipt':str(result),'bytes':len(result_proof[0]),
            'sha256':identity(result_proof[0])[1],'status':receipt['status']}),flush=True)
        final_proof()
    except BaseException:
        if result is not None and result_proof is not None:
            remove_owned(result,result_proof[1][:4],result_proof[2])
        # Preserve original backups, all pending stages and any partial publication.
        raise

if __name__ == '__main__':
    main()
