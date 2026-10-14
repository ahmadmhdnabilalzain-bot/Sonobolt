"""Inactive metadata-only strict28 admission operator; no test/target imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
ROOT=Path('/workspaces/djai-engine')
TMP_ROOT=Path('/tmp/djai-discovery-pyin28-052eb446d4544c5d95280fcb2f0cb8e31')
ATTEMPT='052eb446d4544c5d95280fcb2f0cb8e31'
MAX_LEAF=16*1024**2
TARGET='development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'
PINS={'inputs/ADMISSION-PROJECTION.json': {'path': 'inputs/ADMISSION-PROJECTION.json', 'bytes': 1873, 'sha256': '47ca44ec83f13c9b0d2484d70d537c275cb5627b633f908c06126e83e3f41855'}, 'inputs/BEFORE-SOURCE.json': {'path': 'inputs/BEFORE-SOURCE.json', 'bytes': 65470, 'sha256': '9ab904a8177351e1c4db50248b8acaa73dc4dcf7f0c187cb47891e67fb4dee63'}, 'inputs/CLOUD-CURRENT-EPOCH.json': {'path': 'inputs/CLOUD-CURRENT-EPOCH.json', 'bytes': 48792, 'sha256': '41be87c0313f48178f4980dd41acf241b84c66cc316bc227912f6feb7e61057c'}, 'inputs/ORIGINAL-ASSOCIATION.json': {'path': 'inputs/ORIGINAL-ASSOCIATION.json', 'bytes': 132606, 'sha256': '3542479e67c2f701d85ac9b50ff2f30ada9bf44ee3b4bf8188eb021d79edbec0'}, 'inputs/ORIGINAL-CONTROL-MANIFEST.json': {'path': 'inputs/ORIGINAL-CONTROL-MANIFEST.json', 'bytes': 9346, 'sha256': 'fba06421e58dc10945b68a68fd1737933c41fb8861fb2c70e49ea5de706da27f'}, 'inputs/ORIGINAL-DISPATCHER.py.txt': {'path': 'inputs/ORIGINAL-DISPATCHER.py.txt', 'bytes': 9587, 'sha256': '6999317e354f2e95dc33780eecd4afe5f523f25556368958f719c8e34e19c826'}, 'inputs/ORIGINAL-QUALIFIED.json': {'path': 'inputs/ORIGINAL-QUALIFIED.json', 'bytes': 8936, 'sha256': '151e2154a094418264d35d1767af8572259883707430173d9823906810c58155'}, 'inputs/PROPOSED-ASSOCIATION.json': {'path': 'inputs/PROPOSED-ASSOCIATION.json', 'bytes': 132606, 'sha256': 'ee93fd8b1d4c7311e4d3e651bb2d6e919accce1795388a83820e3e492c4e537a'}, 'CONTROL-MANIFEST.json': {'path': 'CONTROL-MANIFEST.json', 'bytes': 12361, 'sha256': '3fe32b17ae24f421117164346a5a8dfe77a2d633b9298f33c69272c9fe76807d'}}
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



def load_inputs(self_name,self_bytes,self_sha256):
    require(sys.platform=='linux' and sys.version_info[:2]==(3,11),'Exact Linux Python3.11 required.')
    require(Path.cwd()==ROOT and ROOT.resolve(strict=True)==ROOT and TMP_ROOT.resolve(strict=True)==TMP_ROOT,'Exact roots/cwd required.')
    own=Path(__file__).absolute();require(own==TMP_ROOT/self_name,'Exact operator path required.')
    held={own:hold(own,(self_bytes,self_sha256))}
    for row in PINS.values():
        row_shape(row);path=relative(TMP_ROOT,row['path']);held[path]=hold(path,(row['bytes'],row['sha256']))
    manifest=decode(held[TMP_ROOT/'CONTROL-MANIFEST.json'][0])
    inventory=decode(held[TMP_ROOT/'inputs/BEFORE-SOURCE.json'][0])
    old=decode(held[TMP_ROOT/'inputs/ORIGINAL-ASSOCIATION.json'][0]);new=decode(held[TMP_ROOT/'inputs/PROPOSED-ASSOCIATION.json'][0])
    cloud=decode(held[TMP_ROOT/'inputs/CLOUD-CURRENT-EPOCH.json'][0])
    require(manifest['schema']=='discovery-current-strict-pyin28-launch-v1' and manifest['attempt']==ATTEMPT and manifest['metadata_root']==str(TMP_ROOT),'Exact reviewed manifest required.')
    require(manifest['mandatory_flag']=={'DJAI_PYIN_CANONICAL':'1'} and manifest['environment']['DJAI_PYIN_CANONICAL']=='1','Strict canonical flag is mandatory.')
    require(manifest['accepted_outcome']=={'passed':28,'failed':0,'errors':0,'skipped':0} and len(manifest['expected_cases'])==manifest['expected_count']==28,'No count/skip weakening.')
    require(manifest['limits']=={'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536,'process_tree_mib':3072},'Original resource caps required.')
    require(len(inventory['rows'])==inventory['row_count']==len({r['path'] for r in inventory['rows']}),'Unique current source inventory required.')
    expected=decode(encoded(old));entry=expected['production_epochs']['integrated']['files']['src/djai/automatic_analysis.py']
    entry.update(bytes=85159,sha256='2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114')
    require(expected==new,'Only reviewed integrated analysis row may change.')
    canonical={**new['production_epochs']['integrated']['files'],**new['permanent_test_epochs']['integrated']['files']}
    require(len(canonical)==242 and canonical=={r['path']:r for r in cloud['rows']},'Admission does not join actual full242 cloud epoch.')
    def membership():
        for directory,key,count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
            require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*.py'))==inventory[key] and len(inventory[key])==count,'Whole canonical/script membership changed.')
        for directory,key in [('development/pyin-production-integration-candidate/src/djai','private_source_members'),('development/pyin-production-integration-candidate/tests','private_test_members')]:
            require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).glob('*.py'))==inventory[key],'Whole selected private membership changed.')
    membership()
    return held,manifest,inventory,membership


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--self-bytes',required=True,type=int);parser.add_argument('--self-sha256',required=True)
    parser.add_argument('--serialized-no-jobs',required=True,action='store_true');args=parser.parse_args()
    held,m,inventory,membership=load_inputs('install_admission_same_size_once.py',args.self_bytes,args.self_sha256)
    require(args.serialized_no_jobs and m['admission_edit_mode']=='serialized_same_size_original_fd_not_atomic' and m['exact_existing_length']==132606 and m['workspace_stage_created'] is False,'Explicit serialized same-size operation required.')
    for row in inventory['rows']:
        row_shape(row);path=relative(ROOT,row['path']);held[path]=hold(path,(row['bytes'],row['sha256']))
    target=ROOT/TARGET;before=held[target];proposed=held[TMP_ROOT/'inputs/PROPOSED-ASSOCIATION.json']
    require(before[0]==held[TMP_ROOT/'inputs/ORIGINAL-ASSOCIATION.json'][0] and identity(before[0])==(m['admission_before']['bytes'],m['admission_before']['sha256']),'Original admission differs.')
    require(identity(proposed[0])==(m['admission_after']['bytes'],m['admission_after']['sha256']),'Proposed admission differs.')
    require(len(before[0])==len(proposed[0])==before[1][4]==m['admission_before']['bytes']==m['admission_after']['bytes']==132606,'Exact existing equal length required; no resize permitted.')
    reprove(held,{});membership()
    folder=TMP_ROOT/'admission-installation';parents=ancestry(folder);require(not os.path.lexists(folder),'One-use admission attempt exists.');folder.mkdir()
    owner=fields(folder.lstat())[:3];backup=None;receipt=None;published={};written_bytes=0;fd_opened=False
    def final():
        require(fields(folder.lstat())[:3]==owner and ancestry(folder)==parents,'Original admission directory changed.')
        reprove(held,published);membership()
        if backup is not None:require(hold(backup[0])==backup[1],'Original backup changed.')
    def fd_readback(stream,expected):
        observed=fields(os.fstat(stream.fileno()))
        require(observed[:5]==before[1][:5] and fields(target.lstat())==observed and ancestry(target)==before[2],'Original same-size FD/path owner or ancestors changed.')
        stream.seek(0);body=stream.read(132607)
        require(body==expected and len(body)==132606 and fields(os.fstat(stream.fileno()))==observed and fields(target.lstat())==observed and ancestry(target)==before[2],'Original FD full-body readback changed.')
        return observed
    try:
        final();path=folder/'ORIGINAL-ASSOCIATION.json';backup=(path,owned_write(path,before[0],ancestry(path)))
        final();require(hold(target)==before,'Original admission changed before opening writable FD.')
        # No O_CREAT, O_TRUNC, resize, replacement, restore, or workspace staging.
        descriptor=os.open(target,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);fd_opened=True
        try:
            stream=os.fdopen(descriptor,'r+b',buffering=0)
        except BaseException:
            os.close(descriptor)
            raise
        with stream:
            require(fd_readback(stream,before[0])==before[1],'Original writable FD differs from frozen before state.')
            final();require(fd_readback(stream,before[0])==before[1],'Original writable FD changed before first write.')
            expected=before[0]
            while written_bytes<132606:
                fd_readback(stream,expected)
                end=min(written_bytes+65536,132606);stream.seek(written_bytes)
                count=stream.write(memoryview(proposed[0])[written_bytes:end])
                require(type(count) is int and 0<count<=end-written_bytes,'Bounded same-size write made no valid progress.')
                written_bytes+=count
                expected=proposed[0][:written_bytes]+before[0][written_bytes:]
                fd_readback(stream,expected)
            stream.flush();os.fsync(stream.fileno())
            observed=fd_readback(stream,proposed[0]);installed=hold(target,identity(proposed[0]))
            require(installed[1]==observed and installed[1][:5]==before[1][:5] and installed[2]==before[2] and fields(os.fstat(stream.fileno()))==observed,'Completed edit lost original owner, size, or ancestors.')
        require(hold(target)==installed,'Edited admission changed at original FD close.')
        published[target]=installed;final()
        value={'schema':'discovery-pyin28-same-size-admission-installed-v1','status':'metadata_installed_strict28_pending','attempt':ATTEMPT,
               'edit_mode':'serialized_same_size_original_fd_not_atomic','serialized_no_jobs_asserted':True,'atomic':False,'workspace_stage_created':False,'length_unchanged':132606,'bytes_written':written_bytes,
               'manifest':PINS['CONTROL-MANIFEST.json'],'installed':m['admission_after'],
               'original':{'physical':before[1],'parents':before[2]},
               'backup':{'path':str(backup[0]),'physical':backup[1][1],'parents':backup[1][2],'bytes':len(before[0]),'sha256':identity(before[0])[1]},
               'published':{'path':str(target),'physical':installed[1],'parents':installed[2]},
               'full_source_rows':inventory['row_count'],'production':116,'permanent':126,'scripts':53,
               'tests_executed':False,'production_or_test_source_changed':False,'CI_acceptance':False,'merge_clearance':False}
        out=folder/'INSTALLED.json';receipt=(out,owned_write(out,encoded(value),ancestry(out)));final()
        require(hold(out)==receipt[1],'Original receipt changed.');print(json.dumps({'receipt':str(out),'bytes':len(receipt[1][0]),'sha256':identity(receipt[1][0])[1]}),flush=True)
        final();require(hold(out)==receipt[1],'Original receipt changed after footer.')
    except BaseException as error:
        if receipt is not None:remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        # Preserve target as found, including partial own edits or foreign replacement.
        # A best-effort TMP-only diagnostic never serves as a success receipt.
        try:
            require(fields(folder.lstat())[:3]==owner and ancestry(folder)==parents,'Failure directory authority changed.')
            failure={'status':'failed_no_success_receipt','attempt':ATTEMPT,'error_type':type(error).__name__,'edit_mode':'serialized_same_size_original_fd_not_atomic','fd_opened':fd_opened,'bytes_reported_written':written_bytes,'target_may_be_partially_edited':fd_opened,'automatic_restore_attempted':False,'workspace_stage_created':False,'tests_executed':False}
            failure_path=folder/'FAILED.json';owned_write(failure_path,encoded(failure),ancestry(failure_path))
        except BaseException:
            pass
        raise
if __name__=='__main__':main()
