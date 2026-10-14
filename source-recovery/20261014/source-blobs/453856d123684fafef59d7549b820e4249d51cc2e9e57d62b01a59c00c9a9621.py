"""Root-only one-use source/metadata installation; no target imports or tests."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat

PROPOSAL = 'development/turbo-current-adjacent-executable-successor/SOURCE-PROPOSAL.json'
PROPOSAL_BYTES = 124644
PROPOSAL_SHA = '55dc47e0c51c2d91782aad361ceffa5d237eab1d862f83dfab6813a2264ad42a'
PLAN = 'development/turbo-current-adjacent-executable-successor/INSTALLATION-MANIFEST.json'
PLAN_BYTES = 19076
PLAN_SHA = '991aa14f8054acc28d9a041724d554fa71b90723d0a36d00e5c11b1a422581cf'
ATTEMPT = '6b6bc1b342b34364b87a82187cbd4040'
TARGETS = (
    'development/adjacent-tempo-set-performance-candidate/CURRENT-SOURCE-ORIGIN.json',
    'development/adjacent-tempo-set-performance-candidate/reuse.py',
    'development/adjacent-tempo-set-performance-subprocess-candidate/controller.py',
    'development/adjacent-tempo-set-performance-subprocess-candidate/CURRENT-LIBRARY-PINS.json',
    'development/adjacent-tempo-set-performance-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json',
    'development/adjacent-tempo-set-twenty-subprocess-candidate/CURRENT-PREREQUISITE.json',
    'development/adjacent-tempo-set-twenty-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json',
    'development/pyin-production-ci-candidate/CONTROL-SOURCE-ORIGIN.json',
    'development/pyin-production-ci-candidate/CURRENT-SOURCE-ASSOCIATION.json',
    'development/pyin-production-ci-candidate/discover_and_qualify.py',
    'development/pyin-production-ci-candidate/POLICY.json',
    'development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json',
    'development/pyin-production-ci-candidate/verify.yml',
    'development/pyin-production-integration-candidate/SOURCE-ORIGIN.json',
)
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
    require(root.is_absolute() and root.resolve(strict=True) == root
            and Path.cwd().resolve(strict=True) == root, 'Use exact active repository cwd.')
    self_path = Path(__file__).absolute()
    require(self_path == root/'.runtime/turbo-current-adjacent-operator-preparation/install_current_adjacent_once.py',
            'Operator path changed.')
    held = {self_path: hold(self_path, (args.self_bytes, args.self_sha256))}
    def retain(row):
        row_shape(row); path = relative(root, row['path'])
        proof = hold(path, (row['bytes'], row['sha256']))
        if path in held:
            require(held[path] == proof, 'Contradictory original authority.')
        else:
            held[path] = proof
        return path, proof
    _, proposal_proof = retain({'path': PROPOSAL, 'bytes': PROPOSAL_BYTES, 'sha256': PROPOSAL_SHA})
    _, plan_proof = retain({'path': PLAN, 'bytes': PLAN_BYTES, 'sha256': PLAN_SHA})
    proposal = decode(proposal_proof[0]); plan = decode(plan_proof[0])
    require(proposal['schema'] == 'turbo-current-adjacent-executable-source-proposal-v1'
            and proposal['status'] == 'held_source_only_projected_canonical_epoch'
            and len(proposal['owned_files']) == 33 and len(proposal['external_files']) == 562
            and proposal['canonical_source_count'] == 116 and proposal['permanent_test_count'] == 125,
            'Exact reviewed proposal shape differs.')
    rows = proposal['owned_files']+proposal['external_files']
    require(len({r['path'] for r in rows}) == 595, 'Proposal duplicates originals.')
    for row in rows:
        retain(row)
    require(plan['schema'] == 'turbo-current-adjacent-executable-installation-manifest-v1'
            and plan['status'] == 'prospective_root_only_no_installation'
            and len(plan['entries']) == 14
            and [e['target'] for e in plan['entries']] == list(TARGETS),
            'Exact fourteen-target allowlist differs.')
    materials = []
    for entry in plan['entries']:
        target, original = retain(entry['before'])
        require(entry['before']['path'] == entry['target'] == entry['after']['path'], 'Target binding differs.')
        _, backup = retain(entry['preserved_original'])
        _, proposed = retain(entry['proposed_body'])
        row_shape(entry['after'])
        require(backup[0] == original[0] and identity(proposed[0]) ==
                (entry['after']['bytes'], entry['after']['sha256']), 'Body/original association differs.')
        require(target.relative_to(root).as_posix() in TARGETS
                and not target.is_relative_to(root/'.github') and not target.is_relative_to(root/'src')
                and not target.is_relative_to(root/'tests'), 'Forbidden installation target.')
        materials.append((target, proposed[0], entry))
    # Require the fixed Turbo epoch and every projected canonical row before any write.
    epoch = plan['required_projected_canonical_epoch']
    require(epoch['production_count'] == 116 and epoch['permanent_test_count'] == 125
            and len(epoch['four_turbo_bodies']) == 4
            and sorted(row['path'] for row in epoch['four_turbo_bodies']) == [
                'src/djai/turbo_int8_model.py', 'src/djai/turbo_lyric_model.py',
                'tests/test_turbo_int8_model.py', 'tests/test_turbo_lyric_model.py'],
            'Exact fixed Turbo epoch differs.')
    for row in epoch['four_turbo_bodies']:
        retain(row)
    manifest_target = root/'development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json'
    current_manifest = decode(next(body for target, body, _ in materials if target == manifest_target))
    for row in current_manifest['code_files'] + current_manifest['test_files']:
        if row['path'].startswith(('src/djai/', 'tests/')):
            retain(row)
    sources = current_manifest['production_members']; tests = current_manifest['permanent_test_members']
    def membership():
        require(sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').glob('*.py')) == sources
                and len(sources) == 116 and
                sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py')) == tests
                and len(tests) == 125, 'Whole canonical source/test epoch changed.')
    membership()
    require(set(sources+tests) <= {p.relative_to(root).as_posix() for p in held}, 'Missing whole epoch proofs.')
    reprove(held, {})
    folder = root/'.runtime/turbo-current-adjacent-operator-preparation'/('attempt-'+ATTEMPT)
    folder_parents = ancestry(folder)
    require(not os.path.lexists(folder), 'One-use installation attempt already exists.')
    folder.mkdir()
    folder_owner = (folder.lstat().st_dev, folder.lstat().st_ino, folder.lstat().st_mode)
    def directory_proof():
        s = folder.lstat()
        require((s.st_dev,s.st_ino,s.st_mode) == folder_owner and stat.S_ISDIR(s.st_mode)
                and folder.resolve(strict=True) == folder and ancestry(folder) == folder_parents,
                'Original installation directory changed.')
    staged = {}; backups = {}; published = {}; receipt = None
    try:
        directory_proof(); reprove(held, {}); membership()
        # Preserve every predecessor before changing any target; then stage all replacements.
        for index, (target, body, entry) in enumerate(materials):
            directory_proof()
            backup_path = folder/(str(index).zfill(2)+'-original.txt')
            backups[backup_path] = owned_write(backup_path, held[target][0], ancestry(backup_path))
            temporary = target.with_name(target.name+'.current-epoch-'+ATTEMPT+'.tmp')
            require(not os.path.lexists(temporary), 'Staging collision; refuse replacement.')
            staged[target] = (temporary, owned_write(temporary, body, held[target][2]))
        directory_proof(); reprove(held, {}); reprove(backups, {}); membership()
        for target, body, entry in materials:
            directory_proof(); reprove(held, published); reprove(backups, {}); membership()
            temporary, staging = staged[target]
            require(hold(temporary) == staging and ancestry(target) == held[target][2], 'Staging/original parent changed.')
            require(hold(target) == held[target], 'Concurrent predecessor changed; refuse replacement.')
            os.replace(temporary, target)
            result = hold(target, identity(body))
            # Rename may alter ctime; all other original staged fields must match.
            require(result[1][:6] == staging[1][:6] and result[2] == staging[2], 'Publication lost original stage owner.')
            published[target] = result
        directory_proof(); reprove(held, published); reprove(backups, {}); membership()
        value = {'schema':'turbo-current-adjacent-executable-installation-receipt-v1',
                 'status':'source_installed_fresh_runtime_and_CI_evidence_pending', 'attempt':ATTEMPT,
                 'source_proposal':{'path':PROPOSAL,'bytes':PROPOSAL_BYTES,'sha256':PROPOSAL_SHA},
                 'installed':[e['after'] for _,_,e in materials],
                 'original_predecessor_owners':[{'identity':e['before'],
                                                  'physical':held[t][1],'parents':held[t][2]}
                                                 for t,_,e in materials],
                 'original_backups':[{'path':str(p),'bytes':len(v[0]),'sha256':hashlib.sha256(v[0]).hexdigest(),
                                     'physical':v[1],'parents':v[2]} for p,v in backups.items()],
                 'published_original_owners':[{'path':str(p),'physical':v[1],'parents':v[2]} for p,v in published.items()],
                 'source_members':116,'permanent_python_files':125,'tests_executed':False,
                 'ci_execution':False,'workflow_installed':False,'merge_clearance':False}
        receipt_path = folder/'INSTALLED.json'
        receipt = (receipt_path, owned_write(receipt_path, encoded(value), ancestry(receipt_path)))
        directory_proof(); reprove(held, published); reprove(backups, {}); membership()
        require(hold(receipt[0]) == receipt[1], 'Original receipt changed at final proof.')
        print(json.dumps({'installed':14,'receipt':str(receipt[0]),'receipt_bytes':len(receipt[1][0]),
                          'receipt_sha256':hashlib.sha256(receipt[1][0]).hexdigest(),
                          'tests_executed':False,'ci_execution':False,'merge_clearance':False}), flush=True)
        directory_proof(); reprove(held, published); reprove(backups, {}); membership()
        require(hold(receipt[0]) == receipt[1], 'Original receipt changed after footer.')
    except BaseException:
        if receipt is not None:
            remove_owned(receipt[0], receipt[1][1][:4], receipt[1][2])
        for temporary, proof in staged.values():
            remove_owned(temporary, proof[1][:4], proof[2])
        # Completed replacements and literal backups remain for root recovery;
        # never roll back over a concurrently supplied foreign target.
        raise


if __name__ == '__main__':
    main()
