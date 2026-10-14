"""Root-only exact three setup installations; no production changes or tests."""
import argparse, hashlib, json, os, re, stat, sys
from pathlib import Path, PurePosixPath
MAX_LEAF = 16*1024**2
PLAN = {'path': '.runtime/queue-current-pyin-installation-preparation/INSTALLATION-MANIFEST.json', 'bytes': 4230, 'sha256': 'b28736c3b9798adede56e84297ec5b8943cd8c221d43637b31602a3fd13b38dc'}
OPERATOR = '.runtime/queue-current-pyin-installation-preparation/install_setup_once.py'
PREPARATION = '.runtime/queue-current-pyin-installation-preparation'
ATTEMPT = '6e93fa2cc5a44143bdb6ff86ac968da7'
TARGETS = ('development/pyin-production-integration-candidate/tests/conftest.py', 'development/pyin-production-integration-candidate/tests/test_pyin_implementation_closure.py', 'development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json')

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
    parser.add_argument('--fixture-installation-bytes',required=True,type=int)
    parser.add_argument('--fixture-installation-sha256',required=True)
    parser.add_argument('--install',required=True,action='store_true')
    args=parser.parse_args();root=args.root
    require(sys.version_info[:2]==(3,11),'Use reviewed Python3.11.')
    require(root.is_absolute() and root.resolve(strict=True)==root and Path.cwd().resolve(strict=True)==root,'Exact active cwd required.')
    self_path=Path(__file__).absolute();require(self_path==root/OPERATOR,'Operator path differs.')
    held={self_path:hold(self_path,(args.self_bytes,args.self_sha256))}
    def retain(row):
        row_shape(row);path=relative(root,row['path']);proof=hold(path,(row['bytes'],row['sha256']))
        if path in held:require(held[path]==proof,'Contradictory original authority.')
        else:held[path]=proof
        return path,proof
    _,proof=retain(PLAN);plan=decode(proof[0])
    require(plan['schema']=='queue-current-pyin-three-target-installation-manifest-v1' and plan['status']=='prospective_root_only_not_invoked' and plan['attempt']==ATTEMPT and [e['target'] for e in plan['entries']]==list(TARGETS),'Exact3 plan differs.')
    _,proof=retain(plan['source_freeze']);freeze=decode(proof[0])
    require(freeze['schema']=='queue-current-pyin-integrity-admission-source-freeze-v1' and freeze['row_count']==len(freeze['owned'])+len(freeze['external']),'Sourcefreeze differs.')
    for row in freeze['owned']+freeze['external']:retain(row)
    require([e['after'] for e in plan['entries']]==[e['target_after'] for e in freeze['target_replacements']],'Three proposed target associations differ.')
    _,proof=retain(plan['current_epoch']);epoch=decode(proof[0])
    require(epoch['counts']=={'source':116,'permanent_tests':126,'scripts':53,'pyproject':1} and len(epoch['rows'])==len({r['path'] for r in epoch['rows']})==296,'Whole current296 differs.')
    for row in epoch['rows']:retain(row)
    retain(plan['preserved_origin'])
    receipts={}
    for label,size,digest in [('queue',args.queue_installation_bytes,args.queue_installation_sha256),('fixture',args.fixture_installation_bytes,args.fixture_installation_sha256)]:
        row={'path':plan[label+'_receipt_path'],'bytes':size,'sha256':digest};_,proof=retain(row);value=decode(proof[0]);receipts[label]=(row,value)
        expected='queue-canonical-four-target-installation-receipt-v1' if label=='queue' else 'queue-integrity-one-fixture-installation-receipt-v1'
        require(value['schema']==expected,'Actual original installation schema differs.')
        require(value['source_members']==116 and value['permanent_python_files']==126 and value['tests_executed'] is False,'Original installation membership differs.')
        _,pp=retain(value['installation_manifest']);prior=decode(pp[0]);require(value['installed']==[e['after'] for e in prior['entries']],'Original installed body association differs.')
        owners=value['published_original_owners'];require(len(owners)==(4 if label=='queue' else 1) and {o['path'] for o in owners}=={str(root/e['target']) for e in prior['entries']},'Original installed owner set differs.')
        for owner in owners:
            original=held[Path(owner['path'])];require(owner['physical']==list(original[1]) and owner['parents']==[list(p) for p in original[2]],'Original published authority changed.')
        for backup in value['original_backups']:
            bp=Path(backup['path']);require(bp.parent==relative(root,row['path']).parent,'Backup path escaped original attempt.')
            _,oldproof=retain({'path':bp.relative_to(root).as_posix(),'bytes':backup['bytes'],'sha256':backup['sha256']})
            require(backup['physical']==list(oldproof[1]) and backup['parents']==[list(p) for p in oldproof[2]],'Original backup authority changed.')
    require(receipts['fixture'][1]['historical_four_target_installation']==receipts['queue'][0],'Fixture/queue receipt join differs.')
    materials=[];new_parents={}
    for index,e in enumerate(plan['entries']):
        target=relative(root,e['target']);_,body=retain(e['proposed_body'])
        require(e['after']['path']==e['target'] and identity(body[0])==(e['after']['bytes'],e['after']['sha256']),'Staged body differs.')
        if index<2:
            require(e['kind']=='existing' and e['before']['path']==e['target'],'Expected existing setup.')
            _,old=retain(e['before']);_,backup=retain(e['preserved_original']);require(old[0]==backup[0],'Preserved setup differs.')
        else:
            require(e['kind']=='new' and e['before'] is e['preserved_original'] is None,'Expected absent association.')
            new_parents[target]=ancestry(target);require(not os.path.lexists(target),'New association already exists.')
        materials.append((target,body[0],e))
    sources=epoch['production_members'];tests=epoch['permanent_test_members'];scripts=epoch['script_members']
    def membership(published):
        require(sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').rglob('*.py'))==sources and sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py'))==tests and sorted(p.relative_to(root).as_posix() for p in (root/'scripts').rglob('*.py'))==scripts,'Whole canonical membership changed.')
    def unpublished_absence(published):
        for p,parents in new_parents.items():
            require(ancestry(p)==parents,'Original absent-target ancestors changed.')
            if p not in published:require(not os.path.lexists(p),'Foreign new association collision.')
    membership({});reprove(held,{});unpublished_absence({})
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
        directory_proof(); reprove(held, {}); membership({}); unpublished_absence({})
        # Preserve both original setup targets and stage all three before any publication.
        for index,(target,body,entry) in enumerate(materials):
            directory_proof(); unpublished_absence({})
            if entry['kind'] == 'existing':
                backup_path = folder/(str(index).zfill(2)+'-original.txt')
                backups[backup_path] = owned_write(backup_path, held[target][0], ancestry(backup_path))
            parents = held[target][2] if entry['kind'] == 'existing' else new_parents[target]
            temporary = target.with_name(target.name+'.queue-epoch-'+ATTEMPT+'.tmp')
            require(not os.path.lexists(temporary), 'Staging collision; refuse replacement.')
            staged[target] = (temporary, owned_write(temporary,body,parents))
        require(len(backups) == 2 and len(staged) == 3, 'All backups/stages must precede publication.')
        directory_proof(); reprove(held, {}); reprove(backups, {}); membership({}); unpublished_absence({})
        for temporary,proof in staged.values():
            require(hold(temporary) == proof, 'Original stage changed before publication.')
        for target,body,entry in materials:
            directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
            membership(published); unpublished_absence(published)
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
        require(len(published) == 3, 'Incomplete three-target publication.')
        directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
        membership(published); unpublished_absence(published)
        # Only the one unused, still-original stage may be removed.
        for target,body,entry in materials:
            if entry['kind'] == 'new':
                temporary,proof = staged[target]
                require(hold(temporary) == proof, 'Original new-target stage changed before cleanup.')
                remove_owned(temporary,proof[1][:4],proof[2])
                require(not os.path.lexists(temporary), 'Owned stage cleanup failed or foreign stage appeared.')
        value={'schema':'queue-current-pyin-three-target-installation-receipt-v1','status':'strict_setup_installed_fresh_canonical28_pending','attempt':ATTEMPT,
               'source_freeze':plan['source_freeze'],'installation_manifest':PLAN,'current_epoch':plan['current_epoch'],
               'queue_installation':receipts['queue'][0],'fixture_installation':receipts['fixture'][0],
               'installed':[e['after'] for _,_,e in materials],
               'original_predecessor_owners':[{'identity':e['before'],'physical':held[p][1],'parents':held[p][2]} for p,_,e in materials if e['kind']=='existing'],
               'originally_absent_targets':[{'path':str(p),'parents':v} for p,v in new_parents.items()],
               'original_backups':[{'path':str(p),'bytes':len(v[0]),'sha256':hashlib.sha256(v[0]).hexdigest(),'physical':v[1],'parents':v[2]} for p,v in backups.items()],
               'published_original_owners':[{'path':str(p),'physical':v[1],'parents':v[2]} for p,v in published.items()],
               'source_members':116,'permanent_python_files':126,'tests_executed':False,'production_changed':False,'ci_execution':False,'merge_clearance':False}
        receipt_path = folder/'INSTALLED.json'
        receipt = (receipt_path,owned_write(receipt_path,encoded(value),ancestry(receipt_path)))
        directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
        membership(published); unpublished_absence(published)
        require(hold(receipt[0]) == receipt[1], 'Original receipt changed at final proof.')
        print(json.dumps({'installed':3,'existing':2,'new':1,'receipt':str(receipt[0]),
                          'receipt_bytes':len(receipt[1][0]),
                          'receipt_sha256':hashlib.sha256(receipt[1][0]).hexdigest(),
                          'tests_executed':False,'ci_execution':False,'merge_clearance':False}),flush=True)
        directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
        membership(published); unpublished_absence(published)
        require(hold(receipt[0]) == receipt[1], 'Original receipt changed after footer.')
    except BaseException:
        if receipt is not None:
            remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        for temporary,proof in staged.values():
            remove_owned(temporary,proof[1][:4],proof[2])
        # Keep literal backups, completed publications and foreign leaves for root recovery.
        raise


if __name__=='__main__':
    main()
