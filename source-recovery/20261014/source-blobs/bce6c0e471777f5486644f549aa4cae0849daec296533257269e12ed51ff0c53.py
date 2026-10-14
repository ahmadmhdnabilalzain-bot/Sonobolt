"""Root-only single controlled-fixture installation; no tests or target imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys

PLAN = {'path': '.runtime/natural-analysis-queue-preparation/integrity-fixture-installation-preparation/INSTALLATION-MANIFEST.json', 'bytes': 3143, 'sha256': 'f6c4174315c01fff186734c0d88552ef308d73e14d656fbb7865ff665317044b'}
OPERATOR = '.runtime/natural-analysis-queue-preparation/integrity-fixture-installation-preparation/install_fixture_once.py'
PREPARATION = '.runtime/natural-analysis-queue-preparation/integrity-fixture-installation-preparation'
ATTEMPT = '4a79c16d5a8341c194b728aba5d3dd62'
TARGETS = ('tests/test_mix_job_integrity.py',)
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
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--self-bytes',required=True,type=int)
    parser.add_argument('--self-sha256',required=True)
    parser.add_argument('--queue-installation-bytes',required=True,type=int)
    parser.add_argument('--queue-installation-sha256',required=True)
    parser.add_argument('--failed-guard-path',required=True)
    parser.add_argument('--install',required=True,action='store_true')
    args=parser.parse_args();root=args.root
    require(sys.version_info[:2]==(3,11),'Use reviewed Python3.11.')
    require(root.is_absolute() and root.resolve(strict=True)==root and Path.cwd().resolve(strict=True)==root,'Use exact active cwd.')
    self_path=Path(__file__).absolute();require(self_path==root/OPERATOR,'Operator path changed.')
    held={self_path:hold(self_path,(args.self_bytes,args.self_sha256))}
    def retain(row):
        row_shape(row);path=relative(root,row['path']);proof=hold(path,(row['bytes'],row['sha256']))
        if path in held:require(held[path]==proof,'Contradictory original authority.')
        else:held[path]=proof
        return path,proof
    _,proof=retain(PLAN);plan=decode(proof[0])
    require(plan['schema']=='queue-integrity-one-fixture-installation-manifest-v1'
            and plan['status']=='prospective_root_only_not_invoked' and plan['attempt']==ATTEMPT
            and [e['target'] for e in plan['entries']]==list(TARGETS),'One-target plan differs.')
    _,proof=retain(plan['source_proposal_reference']);proposal=decode(proof[0])
    retain(plan['source_review_reference'])
    require(proposal['schema']=='natural-analysis-queue-integrity-fixture-source-proposal-v1'
            and proposal['status']=='held_source_only_uninstalled','Reviewed fixture proposal differs.')
    _,proof=retain(plan['before_epoch_reference']);baseline=decode(proof[0])
    _,proof=retain(plan['after_epoch_reference']);after=decode(proof[0])
    require(baseline['counts']==after['counts']==plan['counts']
            and len(baseline['rows'])==len(after['rows'])==296,'Exact296 epoch differs.')
    require(len({x['path'] for x in baseline['rows']})==296
            and len({x['path'] for x in after['rows']})==296,'Duplicate epoch rows.')
    for row in baseline['rows']:retain(row)
    entry=plan['entries'][0];target=relative(root,entry['target'])
    require(entry['kind']=='existing' and entry['before']==proposal['target_before']
            and entry['after']==proposal['target_after'] and entry['preserved_original']==proposal['original']
            and entry['proposed_body']==proposal['proposed'],'Exact fixture association differs.')
    _,original=retain(entry['before']);backup_path,backup=retain(entry['preserved_original'])
    _,proposed=retain(entry['proposed_body'])
    require(original[0]==backup[0] and identity(proposed[0])==(entry['after']['bytes'],entry['after']['sha256']),
            'Original/staged fixture bytes differ.')
    changed=[x['path'] for x,y in zip(baseline['rows'],after['rows']) if x!=y]
    require(changed==list(TARGETS) and after['changed_canonical_rows']==[entry['after']],
            'After epoch changes anything beyond the sole fixture.')
    for key in ('production_members','permanent_test_members','script_members'):
        require(baseline[key]==after[key],'Membership changed in fixture-only repair.')
    failed_path=relative(root,args.failed_guard_path)
    failed_ref={'path':args.failed_guard_path,**plan['failed_guard_pin']}
    _,proof=retain(failed_ref);failed=decode(proof[0])
    require(failed['status']=='failed' and failed['returncode']==1
            and Path(failed['output_directory']).name=='guarded-'+plan['failed_guard_id'],
            'Preserved original failed guard differs.')
    _,proof=retain(plan['queue_installation_manifest_reference']);queue_plan=decode(proof[0])
    queue_ref={'path':plan['queue_installation_receipt_path'],'bytes':args.queue_installation_bytes,'sha256':args.queue_installation_sha256}
    _,proof=retain(queue_ref);queue=decode(proof[0])
    require(queue['schema']=='queue-canonical-four-target-installation-receipt-v1'
            and queue['status']=='canonical_sources_installed_fresh_controls_and_natural_pilot_pending'
            and queue['installation_manifest']==plan['queue_installation_manifest_reference']
            and queue['installed']==[e['after'] for e in queue_plan['entries']], 'Original four-target installation association differs.')
    require(len(queue['published_original_owners'])==4,'Original four-target owner set differs.')
    require({v['path'] for v in queue['published_original_owners']}=={str(root/e['target']) for e in queue_plan['entries']},'Original four target paths differ.')
    for owner in queue['published_original_owners']:
        original=held[Path(owner['path'])]
        require(owner['physical']==list(original[1]) and owner['parents']==[list(x) for x in original[2]],'Original four-target owner changed.')
    materials=[(target,proposed[0],entry)]
    sources=baseline['production_members'];tests=baseline['permanent_test_members'];scripts=baseline['script_members']
    require((len(sources),len(tests),len(scripts))==(116,126,53),'Whole membership count differs.')
    def membership(published):
        require(sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').rglob('*.py'))==sources
                and sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py'))==tests
                and sorted(p.relative_to(root).as_posix() for p in (root/'scripts').rglob('*.py'))==scripts,'Whole membership changed.')
    membership({});reprove(held,{})
    folder=root/PREPARATION/('attempt-'+ATTEMPT);folder_parents=ancestry(folder)
    require(not os.path.lexists(folder),'One-use attempt already exists.');folder.mkdir()
    folder_owner=(folder.lstat().st_dev,folder.lstat().st_ino,folder.lstat().st_mode)
    def directory_proof():
        s=folder.lstat()
        require((s.st_dev,s.st_ino,s.st_mode)==folder_owner and stat.S_ISDIR(s.st_mode)
                and folder.resolve(strict=True)==folder and ancestry(folder)==folder_parents,'Original attempt directory changed.')
    staged={};backups={};published={};receipt=None
    try:
        directory_proof();reprove(held,{});membership({})
        backup_path=folder/'00-original.txt';backups[backup_path]=owned_write(backup_path,held[target][0],ancestry(backup_path))
        temporary=target.with_name(target.name+'.queue-fixture-'+ATTEMPT+'.tmp')
        require(not os.path.lexists(temporary),'Staging collision.')
        staged[target]=(temporary,owned_write(temporary,proposed[0],held[target][2]))
        require(len(backups)==len(staged)==1,'Backup and stage must precede publication.')
        directory_proof();reprove(held,{});reprove(backups,{});membership({})
        temporary,staging=staged[target];require(hold(temporary)==staging,'Original stage changed.')
        require(ancestry(target)==held[target][2] and hold(target)==held[target],'Original predecessor changed.')
        # Serialized writer proof, not a kernel compare-and-swap claim.
        os.replace(temporary,target);result=hold(target,identity(proposed[0]))
        require(result[1][:6]==staging[1][:6] and result[2]==staging[2],'Publication lost original stage owner.')
        published[target]=result
        directory_proof();reprove(held,published);reprove(published,{});reprove(backups,{});membership(published)
        value={'schema':'queue-integrity-one-fixture-installation-receipt-v1','status':'fixture_installed_fresh_fullsuite_pending',
            'attempt':ATTEMPT,'installation_manifest':PLAN,'source_proposal':plan['source_proposal_reference'],
            'before_epoch':plan['before_epoch_reference'],'after_epoch':plan['after_epoch_reference'],
            'historical_four_target_installation':queue_ref,'preserved_failed_guard':failed_ref,
            'installed':[entry['after']],
            'original_predecessor_owners':[{'identity':entry['before'],'physical':held[target][1],'parents':held[target][2]}],
            'original_backups':[{'path':str(p),'bytes':len(v[0]),'sha256':hashlib.sha256(v[0]).hexdigest(),'physical':v[1],'parents':v[2]} for p,v in backups.items()],
            'published_original_owners':[{'path':str(p),'physical':v[1],'parents':v[2]} for p,v in published.items()],
            'source_members':116,'permanent_python_files_before':126,'permanent_python_files':126,
            'production_changed':False,'tests_executed':False,'ci_execution':False,'merge_clearance':False}
        receipt_path=folder/'INSTALLED.json';receipt=(receipt_path,owned_write(receipt_path,encoded(value),ancestry(receipt_path)))
        directory_proof();reprove(held,published);reprove(published,{});reprove(backups,{});membership(published)
        require(hold(receipt[0])==receipt[1],'Original receipt changed.')
        print(json.dumps({'installed':1,'receipt':str(receipt[0]),'receipt_bytes':len(receipt[1][0]),
            'receipt_sha256':hashlib.sha256(receipt[1][0]).hexdigest(),'tests_executed':False,'production_changed':False}),flush=True)
        directory_proof();reprove(held,published);reprove(published,{});reprove(backups,{});membership(published)
        require(hold(receipt[0])==receipt[1],'Original receipt changed after footer.')
    except BaseException:
        if receipt is not None:remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        for temporary,proof in staged.values():remove_owned(temporary,proof[1][:4],proof[2])
        # Preserve original backups, completed publication and every foreign leaf.
        raise

if __name__=='__main__':
    main()
