"""Root-only exact14 cloud metadata installation; original source568 remains literal."""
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
PLAN = '.runtime/prepared-entry568-cloud-installation-preparation/INSTALLATION-MANIFEST.json'
PLAN_BYTES = 25833
PLAN_SHA = '93dcf924f7755a1e64fe683b3575c4b4b6fdf753fd49e03357e518ceb016bfca'
INVENTORY = '.runtime/prepared-entry568-cloud-inventory.json'
INVENTORY_BYTES = 583865
INVENTORY_SHA = '6021741793a91bbafdeecd06c401ce902ea955dcfea835b2e1d5ae97afb6270f'
ARCHIVE = '.runtime/prepared-entry-reuse-bass-source568.zip'
ARCHIVE_BYTES = 2181384
ARCHIVE_SHA = '5a89fd82de18b4188a8887713827e0ad1dc0931b40643ef20747f6d7fe3c6abd'
FREEZE = 'development/two-track-prepared-entry-adapter-candidate/SOURCE-REUSE-BASS-SUCCESSOR-FREEZE.json'
FREEZE_BYTES = 122560
FREEZE_SHA = '93378f28bccf4ca0520dbc6de76f22808d43935ab816c91c68a2df1d9c2c857e'
MAX_LEAF = 16*1024**2
ATTEMPT = 'e2c7c5f0fcf64aa7a36c18ece7a6e8db'
TARGETS = ('development/adjacent-tempo-set-performance-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/adjacent-tempo-set-performance-candidate/reuse.py', 'development/adjacent-tempo-set-performance-candidate/test_set_connection.py', 'development/adjacent-tempo-set-performance-subprocess-candidate/CURRENT-LIBRARY-PINS.json', 'development/adjacent-tempo-set-performance-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/adjacent-tempo-set-performance-subprocess-candidate/authority.py', 'development/adjacent-tempo-set-performance-subprocess-candidate/test_set_subprocess.py', 'development/adjacent-tempo-set-twenty-subprocess-candidate/CURRENT-PREREQUISITE.json', 'development/adjacent-tempo-set-twenty-subprocess-candidate/CURRENT-SOURCE-ORIGIN.json', 'development/adjacent-tempo-set-twenty-subprocess-candidate/test_twenty_subprocess.py', 'development/pyin-production-ci-candidate/CONTROL-SOURCE-ORIGIN.json', 'development/pyin-production-ci-candidate/CURRENT-SOURCE-ASSOCIATION.json', 'development/pyin-production-ci-candidate/prepare_current_ci.py', 'development/technique-integration-candidate/test_parent_publication.py')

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
    parser.add_argument('--install',required=True,action='store_true')
    args=parser.parse_args();root=args.root
    require(root==ROOT and root.resolve(strict=True)==root and Path.cwd()==root,
            'Exact cloud root and cwd required.')
    self_path=Path(__file__).absolute()
    require(self_path==root/'.runtime/prepared-entry568-cloud-installation-preparation/install_once.py',
            'Original operator path differs.')
    held={self_path:hold(self_path,(args.self_bytes,args.self_sha256))}
    def retain(row):
        row_shape(row);path=relative(root,row['path']);proof=hold(path,(row['bytes'],row['sha256']))
        if path in held:require(held[path]==proof,'Conflicting original authority.')
        else:held[path]=proof
        return path,proof
    _,plan_proof=retain({'path':PLAN,'bytes':PLAN_BYTES,'sha256':PLAN_SHA})
    _,inventory_proof=retain({'path':INVENTORY,'bytes':INVENTORY_BYTES,'sha256':INVENTORY_SHA})
    archive_path,archive_proof=retain({'path':ARCHIVE,'bytes':ARCHIVE_BYTES,'sha256':ARCHIVE_SHA})
    plan=decode(plan_proof[0]);inventory=decode(inventory_proof[0])
    require(plan['schema']=='prepared-entry568-fourteen-cloud-installation-plan-v1'
            and plan['status']=='prospective_source_only_root_installation_required'
            and plan['attempt_id']==ATTEMPT and len(plan['entries'])==14
            and tuple(e['target'] for e in plan['entries'])==TARGETS,
            'Exact reviewed14 plan differs.')
    require(inventory['schema']=='prepared-entry568-readonly-cloud-inventory-v1'
            and inventory['status']=='observed_readonly_inventory_not_installed'
            and inventory['counts']==plan['counts']=={'same':509,'missing':46,'mismatch':14}
            and inventory['expected_rows']==569 and inventory['mutations'] is False,
            'Original inventory association differs.')
    require(plan['inventory_reference']=={'path':INVENTORY,'bytes':INVENTORY_BYTES,'sha256':INVENTORY_SHA}
            and inventory['archive_reference']==plan['archive_reference']=={
                'path':str(archive_path),'bytes':ARCHIVE_BYTES,'sha256':ARCHIVE_SHA}
            and inventory['source_freeze_reference']==plan['source_freeze_reference']=={
                'path':FREEZE,'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
            'Plan/inventory/archive/freeze pins differ.')
    expected=[];bodies={}
    with zipfile.ZipFile(io.BytesIO(archive_proof[0])) as bundle:
        require(bundle.getinfo(FREEZE).file_size==FREEZE_BYTES,'Bounded original freeze required.')
        freeze_raw=bundle.read(FREEZE)
        require(identity(freeze_raw)==(FREEZE_BYTES,FREEZE_SHA),'Frozen568 source differs.')
        freeze=decode(freeze_raw)
        require(freeze['row_count']==568 and len(freeze['owned_files'])==30
                and len(freeze['external_files'])==538,'Exact source568 closure required.')
        expected=freeze['owned_files']+freeze['external_files']+[
            {'path':FREEZE,'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA}]
        require(len(expected)==len({r['path'] for r in expected})==569
                and bundle.namelist()==[r['path'] for r in expected]
                and len(bundle.infolist())==569 and sum(r['bytes'] for r in expected)<=64*1024**2,
                'Exact569 source archive membership/order required.')
        for row in expected:
            row_shape(row);relative(root,row['path'])
            info=bundle.getinfo(row['path']);require(info.file_size==row['bytes'],'Original archive size differs.')
            body=bundle.read(info)
            require(identity(body)==(row['bytes'],row['sha256']),'Original archive CRC/payload differs.')
            if row['path'] in TARGETS:bodies[row['path']]=body
    observations=inventory['rows']
    require(len(observations)==569 and [r['expected'] for r in observations]==expected,
            'Inventory does not describe this exact archive.')
    mismatch=[r for r in observations if r['classification']=='mismatch']
    require(tuple(r['expected']['path'] for r in mismatch)==TARGETS,'Inventory14 allowlist differs.')
    def parent_rows(proof):
        return [{'path':p,'dev':dev,'ino':ino,'mode':mode,'direct_directory':True}
                for p,dev,ino,mode in proof[2]]
    require(encoded(archive_proof[1])==encoded(inventory['archive_current_owner']['owner'])
            and parent_rows(archive_proof)==inventory['archive_current_owner']['parents'],
            'Original source archive physical authority changed after inventory.')
    missing=[];materials=[];entries={e['target']:e for e in plan['entries']}
    for observation in observations:
        row=observation['expected'];target=relative(root,row['path']);old=observation['current_observation']
        kind=observation['classification']
        if kind=='missing':
            require(old['exists'] is False and not os.path.lexists(target),'Original missing leaf now exists.')
            missing.append((target,old['parents']));continue
        require(kind in ('same','mismatch') and old['exists'] is True
                and old['direct_regular_single_link'] is True,'Inventory contains an unsafe existing leaf.')
        before={'path':row['path'],'bytes':old['owner'][4],'sha256':observation['observed_sha256']}
        _,proof=retain(before)
        require(encoded(proof[1])==encoded(old['owner']) and parent_rows(proof)==old['parents'],
                'Original cloud physical authority differs from the observed inventory.')
        if kind=='same':require(before==row,'Same inventory row differs from expected bytes.')
        else:
            entry=entries[row['path']]
            require(observation['reason']=='existing_bytes_differ_HOLD'
                    and entry['before']==before and entry['after']==row
                    and entry['original_cloud_owner']==old['owner']
                    and entry['original_cloud_parents']==old['parents'],
                    'Reviewed14 predecessor/after association differs.')
            require(row['path'].startswith('development/') and target.relative_to(root).as_posix() in TARGETS
                    and not target.is_relative_to(root/'src') and not target.is_relative_to(root/'tests')
                    and not target.is_relative_to(root/'.github') and not target.is_relative_to(root/'scripts'),
                    'Forbidden canonical/production/workflow installation.')
            materials.append((target,bodies[row['path']],entry))
    require(len(materials)==14 and len(missing)==46,'Exact14 install and46 missing set required.')
    def missing_proof():
        for path,parents in missing:
            require(not os.path.lexists(path),'Original missing leaf changed; do not adopt it.')
            for row in parents:
                node=Path(row['path'])
                if row.get('missing') is True:require(not os.path.lexists(node),'Original missing ancestor changed.')
                else:
                    s=node.lstat()
                    require(row['direct_directory'] is True and stat.S_ISDIR(s.st_mode)
                            and node.resolve(strict=True)==node and not node.is_symlink()
                            and (s.st_dev,s.st_ino,s.st_mode)==(row['dev'],row['ino'],row['mode']),
                            'Original missing leaf ancestor changed.')
    source_members=freeze['production_source_members'];test_members=freeze['permanent_test_members']
    def membership():
        require(len(source_members)==116 and len(test_members)==126
                and sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').rglob('*.py'))==source_members
                and sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py'))==test_members,
                'Whole current canonical116/126 membership differs.')
    require(set(source_members+test_members)<={p.relative_to(root).as_posix() for p in held},
            'Whole canonical epoch must already exist and be held; canonical creation is forbidden.')
    membership();missing_proof();reprove(held,{})
    folder=root/'.runtime/prepared-entry568-cloud-installation-preparation'/('attempt-'+ATTEMPT)
    folder_parents=ancestry(folder);require(not os.path.lexists(folder),'One-use attempt exists.')
    folder.mkdir();s=folder.lstat();folder_owner=(s.st_dev,s.st_ino,s.st_mode)
    def directory_proof():
        s=folder.lstat()
        require((s.st_dev,s.st_ino,s.st_mode)==folder_owner and stat.S_ISDIR(s.st_mode)
                and folder.resolve(strict=True)==folder and ancestry(folder)==folder_parents,
                'Original installation directory changed.')
    staged={};backups={};published={};receipt=None
    try:
        directory_proof();reprove(held,{});membership();missing_proof()
        # Every old cloud body is preserved and every replacement staged before any target publication.
        for index,(target,body,entry) in enumerate(materials):
            directory_proof()
            backup=folder/(str(index).zfill(2)+'-original.txt')
            backups[backup]=owned_write(backup,held[target][0],ancestry(backup))
            temporary=target.with_name(target.name+'.prepared-entry568-'+ATTEMPT+'.tmp')
            require(not os.path.lexists(temporary),'Foreign stage collision.')
            staged[target]=(temporary,owned_write(temporary,body,held[target][2]))
        directory_proof();reprove(held,{});reprove(backups,{});membership();missing_proof()
        for target,body,entry in materials:
            directory_proof();reprove(held,published);reprove(backups,{});membership();missing_proof()
            temporary,stage=staged[target]
            require(hold(temporary)==stage and ancestry(target)==held[target][2]
                    and hold(target)==held[target],'Original stage/target authority changed.')
            os.replace(temporary,target)
            proof=hold(target,identity(body))
            require(proof[1][:6]==stage[1][:6] and proof[2]==stage[2],
                    'Published owner differs from original staged inode; rename ctime may change.')
            published[target]=proof
        directory_proof();reprove(held,published);reprove(backups,{});membership();missing_proof()
        value={'schema':'prepared-entry568-fourteen-cloud-installation-receipt-v1',
               'status':'exact14_installed_missing46_unpack_and_controls_pending','attempt':ATTEMPT,
               'plan_reference':{'path':PLAN,'bytes':PLAN_BYTES,'sha256':PLAN_SHA},
               'inventory_reference':{'path':INVENTORY,'bytes':INVENTORY_BYTES,'sha256':INVENTORY_SHA},
               'archive_reference':plan['archive_reference'],'source_freeze_reference':plan['source_freeze_reference'],
               'installed':[e['after'] for _,_,e in materials],
               'original_predecessor_owners':[{'identity':e['before'],'physical':held[t][1],'parents':held[t][2]}
                                               for t,_,e in materials],
               'original_backups':[{'path':str(p),'bytes':len(v[0]),'sha256':hashlib.sha256(v[0]).hexdigest(),
                                    'physical':v[1],'parents':v[2]} for p,v in backups.items()],
               'published_original_owners':[{'path':str(p),'physical':v[1],'parents':v[2]}
                                            for p,v in published.items()],
               'whole_source_count':116,'whole_test_count':126,'missing46_still_absent':True,
               'canonical_production_mutations':False,'kernel_compare_and_swap_claimed':False,
               'tests_executed':False,'production_activation':False,'merge_clearance':False}
        receipt_path=folder/'INSTALLED.json'
        receipt=(receipt_path,owned_write(receipt_path,encoded(value),ancestry(receipt_path)))
        directory_proof();reprove(held,published);reprove(backups,{});membership();missing_proof()
        require(hold(receipt[0])==receipt[1],'Original receipt changed at terminal proof.')
        print(json.dumps({'installed':14,'missing46_unpack_pending':True,'receipt':str(receipt[0]),
                          'receipt_bytes':len(receipt[1][0]),'receipt_sha256':identity(receipt[1][0])[1],
                          'tests_executed':False,'production_activation':False,'merge_clearance':False}),flush=True)
        directory_proof();reprove(held,published);reprove(backups,{});membership();missing_proof()
        require(hold(receipt[0])==receipt[1],'Original receipt changed after footer.')
    except BaseException:
        if receipt is not None:remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        for temporary,proof in staged.values():remove_owned(temporary,proof[1][:4],proof[2])
        # Preserve all original backups and completed replacements. Never rollback over foreign targets.
        raise


if __name__=='__main__':main()
