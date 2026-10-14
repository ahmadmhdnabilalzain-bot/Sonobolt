"""Root-only finite fixture/CI source installation; no tests or target imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys

PROPOSAL = 'development/ci-current116-fixture-admission-repair-successor/SOURCE-PROPOSAL.json'
PROPOSAL_BYTES = 73508
PROPOSAL_SHA = 'a251a358d44fc7cc786d3aba8a73a0888b14b74e9a494e2b9d0bd4f567d24d53'
PLAN = '.runtime/ci-current116-fixture-repair-installation-preparation/INSTALLATION-MANIFEST.json'
PLAN_BYTES = 22446
PLAN_SHA = '47c9f72fc053705c8c5fc0fc25a59cf5c6a1a67ad6c9a77b698459db3da69775'
ATTEMPT = 'a2e9ffc8e2dc43a7a3528a4ea455f02f'
TARGETS = ('development/ci-arabic-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/ci-arabic-stems25-current-candidate/conftest.py', 'development/ci-connected-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/ci-connected-stems25-current-candidate/current_admission_plugin.py', 'development/ci-connected-stems25-current-candidate/current_fixture_admission.py', 'development/ci-connected-stems25-current-candidate/publisher-reference-CURRENT-SOURCE-PINS.json', 'development/ci-connected-stems25-current-candidate/transition-diagnostic-CURRENT-SOURCE-PINS.json', 'development/ci-selector-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/ci-selector-stems25-current-candidate/conftest.py', 'development/pyin-production-ci-candidate/qualify.py', 'development/pyin-production-ci-candidate/CONTROL-SOURCE-ORIGIN.json', 'development/pyin-production-ci-candidate/POLICY.json', 'development/pyin-production-ci-candidate/discover_and_qualify.py')
PROPOSAL_BASE = 'development/ci-current116-fixture-admission-repair-successor'
PREPARATION = '.runtime/ci-current116-fixture-repair-installation-preparation'
OPERATOR = '.runtime/ci-current116-fixture-repair-installation-preparation/install_fixture_admissions_once.py'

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
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--self-bytes', required=True, type=int)
    parser.add_argument('--self-sha256', required=True)
    parser.add_argument('--install', required=True, action='store_true')
    args = parser.parse_args()
    root = args.root
    require(sys.version_info[:2] == (3, 11), 'Use the reviewed installed Python 3.11 runtime.')
    require(root.is_absolute() and root.resolve(strict=True) == root
            and Path.cwd().resolve(strict=True) == root, 'Use exact active repository cwd.')
    self_path = Path(__file__).absolute()
    require(self_path == root/OPERATOR, 'Operator path changed.')
    held = {self_path: hold(self_path, (args.self_bytes, args.self_sha256))}
    def retain(row):
        row_shape(row); path = relative(root, row['path'])
        proof = hold(path, (row['bytes'], row['sha256']))
        if path in held:
            require(held[path] == proof, 'Contradictory original authority.')
        else:
            held[path] = proof
        return path, proof
    _, proposal_proof = retain({'path':PROPOSAL,'bytes':PROPOSAL_BYTES,'sha256':PROPOSAL_SHA})
    _, plan_proof = retain({'path':PLAN,'bytes':PLAN_BYTES,'sha256':PLAN_SHA})
    proposal = decode(proposal_proof[0]); plan = decode(plan_proof[0])
    require(proposal['schema'] == 'ci-current116-fixture-repair-complete-source-proposal-v1'
            and proposal['status'] == 'source_only_pending_independent_review_not_installed_not_executed'
            and len(proposal['files']) == proposal['owned_count'] == 30
            and len(proposal['external_files']) == proposal['external_count'] == 344,
            'Exact reviewed 374-row proposal shape differs.')
    rows = [{'path':PROPOSAL_BASE+'/'+name, **row} for name,row in proposal['files'].items()]
    rows += [{'path':name, **row} for name,row in proposal['external_files'].items()]
    require(len({r['path'] for r in rows}) == 374, 'Proposal duplicates original identities.')
    for row in rows:
        retain(row)
    require(plan['schema'] == 'ci-current116-fixture-installation-manifest-v1'
            and plan['status'] == 'prospective_root_only_not_invoked'
            and plan['attempt'] == ATTEMPT and len(plan['entries']) == 13
            and [e['target'] for e in plan['entries']] == list(TARGETS)
            and plan['source_proposal_reference'] == {'path':PROPOSAL,'bytes':PROPOSAL_BYTES,'sha256':PROPOSAL_SHA},
            'Exact thirteen-target installation plan differs.')
    materials = []; new_parents = {}
    existing = 0; new = 0
    for entry in plan['entries']:
        require(set(entry) == {'target','kind','before','after','preserved_original','proposed_body'},
                'Installation entry shape differs.')
        target = relative(root, entry['target'])
        row_shape(entry['after'])
        require(entry['after']['path'] == entry['target']
                and target.relative_to(root).as_posix() in TARGETS
                and not target.is_relative_to(root/'.github')
                and not target.is_relative_to(root/'src') and not target.is_relative_to(root/'tests'),
                'Forbidden installation target.')
        proposed_path, proposed = retain(entry['proposed_body'])
        require(proposed_path == root/PROPOSAL_BASE/'proposed'/entry['target']
                and identity(proposed[0]) == (entry['after']['bytes'],entry['after']['sha256']),
                'Exact staged body association differs.')
        if entry['kind'] == 'existing':
            existing += 1
            original_path, original = retain(entry['before'])
            backup_path, backup = retain(entry['preserved_original'])
            require(original_path == target and entry['before']['path'] == entry['target']
                    and backup_path == root/PROPOSAL_BASE/'originals'/entry['target']
                    and backup[0] == original[0], 'Preserved predecessor association differs.')
        else:
            require(entry['kind'] == 'new' and entry['before'] is None
                    and entry['preserved_original'] is None, 'New target cannot claim a predecessor.')
            new += 1
            new_parents[target] = ancestry(target)
            require(not os.path.lexists(target), 'New CURRENT metadata already exists.')
        materials.append((target, proposed[0], entry))
    require(existing == 8 and new == 5, 'Require exactly eight existing and five absent targets.')
    sources = proposal['production_members']; tests = proposal['permanent_test_members']
    require(plan['production_members'] == sources and plan['permanent_test_members'] == tests,
            'Plan source/test membership differs.')
    def membership():
        require(sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').rglob('*.py')) == sources
                and len(sources) == 116 and
                sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py')) == tests
                and len(tests) == 125, 'Whole canonical source/test epoch changed.')
    def unpublished_absence(published):
        for path, parents in new_parents.items():
            require(ancestry(path) == parents, 'New target original ancestors changed.')
            if path not in published:
                require(not os.path.lexists(path), 'Foreign new-target collision; refuse publication.')
    membership()
    require(set(sources+tests) <= {p.relative_to(root).as_posix() for p in held}, 'Missing whole epoch proofs.')
    reprove(held, {}); unpublished_absence({})
    folder = root/PREPARATION/('attempt-'+ATTEMPT)
    folder_parents = ancestry(folder)
    require(not os.path.lexists(folder), 'One-use installation attempt already exists.')
    folder.mkdir()
    folder_owner = (folder.lstat().st_dev,folder.lstat().st_ino,folder.lstat().st_mode)
    def directory_proof():
        s = folder.lstat()
        require((s.st_dev,s.st_ino,s.st_mode) == folder_owner and stat.S_ISDIR(s.st_mode)
                and folder.resolve(strict=True) == folder and ancestry(folder) == folder_parents,
                'Original installation directory changed.')
    staged = {}; backups = {}; published = {}; receipt = None
    try:
        directory_proof(); reprove(held, {}); membership(); unpublished_absence({})
        # Preserve all eight original targets and stage all thirteen before any publication.
        for index,(target,body,entry) in enumerate(materials):
            directory_proof(); unpublished_absence({})
            if entry['kind'] == 'existing':
                backup_path = folder/(str(index).zfill(2)+'-original.txt')
                backups[backup_path] = owned_write(backup_path, held[target][0], ancestry(backup_path))
            parents = held[target][2] if entry['kind'] == 'existing' else new_parents[target]
            temporary = target.with_name(target.name+'.fixture-epoch-'+ATTEMPT+'.tmp')
            require(not os.path.lexists(temporary), 'Staging collision; refuse replacement.')
            staged[target] = (temporary, owned_write(temporary,body,parents))
        require(len(backups) == 8 and len(staged) == 13, 'All backups/stages must precede publication.')
        directory_proof(); reprove(held, {}); reprove(backups, {}); membership(); unpublished_absence({})
        for temporary,proof in staged.values():
            require(hold(temporary) == proof, 'Original stage changed before publication.')
        for target,body,entry in materials:
            directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
            membership(); unpublished_absence(published)
            temporary, staging = staged[target]
            require(hold(temporary) == staging, 'Original stage changed.')
            if entry['kind'] == 'existing':
                require(ancestry(target) == held[target][2] and hold(target) == held[target],
                        'Concurrent predecessor changed; refuse replacement.')
                # Serialized writer proof; no kernel compare-and-swap claim.
                os.replace(temporary,target)
                result = hold(target,identity(body))
                require(result[1][:6] == staging[1][:6] and result[2] == staging[2],
                        'Publication lost original stage owner.')
            else:
                require(ancestry(target) == new_parents[target] and not os.path.lexists(target),
                        'New target collided before exclusive publication.')
                result = owned_write(target,staging[0],new_parents[target])
                require(hold(temporary) == staging, 'Stage changed during new-target publication.')
            published[target] = result
        require(len(published) == 13, 'Incomplete thirteen-target publication.')
        directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
        membership(); unpublished_absence(published)
        # Only the five unused, still-original stages may be removed.
        for target,body,entry in materials:
            if entry['kind'] == 'new':
                temporary,proof = staged[target]
                require(hold(temporary) == proof, 'Original new-target stage changed before cleanup.')
                remove_owned(temporary,proof[1][:4],proof[2])
                require(not os.path.lexists(temporary), 'Owned stage cleanup failed or foreign stage appeared.')
        value = {'schema':'ci-current116-fixture-installation-receipt-v1',
                 'status':'source_installed_fresh_exact_SHA_CI_pending','attempt':ATTEMPT,
                 'source_proposal':{'path':PROPOSAL,'bytes':PROPOSAL_BYTES,'sha256':PROPOSAL_SHA},
                 'installation_manifest':{'path':PLAN,'bytes':PLAN_BYTES,'sha256':PLAN_SHA},
                 'installed':[entry['after'] for _,_,entry in materials],
                 'original_predecessor_owners':[{'identity':entry['before'],
                                                'physical':held[target][1],'parents':held[target][2]}
                                               for target,_,entry in materials if entry['kind']=='existing'],
                 'originally_absent_targets':[{'path':str(p),'parents':v} for p,v in new_parents.items()],
                 'original_backups':[{'path':str(p),'bytes':len(v[0]),'sha256':hashlib.sha256(v[0]).hexdigest(),
                                     'physical':v[1],'parents':v[2]} for p,v in backups.items()],
                 'published_original_owners':[{'path':str(p),'physical':v[1],'parents':v[2]} for p,v in published.items()],
                 'source_members':116,'permanent_python_files':125,'tests_executed':False,
                 'ci_execution':False,'workflow_installed':False,'merge_clearance':False}
        receipt_path = folder/'INSTALLED.json'
        receipt = (receipt_path,owned_write(receipt_path,encoded(value),ancestry(receipt_path)))
        directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
        membership(); unpublished_absence(published)
        require(hold(receipt[0]) == receipt[1], 'Original receipt changed at final proof.')
        print(json.dumps({'installed':13,'existing':8,'new':5,'receipt':str(receipt[0]),
                          'receipt_bytes':len(receipt[1][0]),
                          'receipt_sha256':hashlib.sha256(receipt[1][0]).hexdigest(),
                          'tests_executed':False,'ci_execution':False,'merge_clearance':False}),flush=True)
        directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
        membership(); unpublished_absence(published)
        require(hold(receipt[0]) == receipt[1], 'Original receipt changed after footer.')
    except BaseException:
        if receipt is not None:
            remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        for temporary,proof in staged.values():
            remove_owned(temporary,proof[1][:4],proof[2])
        # Keep literal backups, completed publications and foreign leaves for root recovery.
        raise


if __name__ == '__main__':
    main()
