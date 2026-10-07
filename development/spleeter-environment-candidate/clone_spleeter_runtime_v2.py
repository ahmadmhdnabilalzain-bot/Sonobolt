"""One guarded, original-manifest-bound v1 to v2 prefix copy; no installation.

Run this development file directly under the existing project resource guard.
The original v1 tree/manifest/provenance remain read-only. Partial v2 copies are
retained on failure for exact review; this script never recursively deletes.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'.runtime/spleeter-runtime-v1'
DESTINATION = ROOT/'.runtime/spleeter-runtime-v2'
OUTPUT = ROOT/'.runtime/spleeter-setup-v2'
MANIFEST = {'bytes': 3626548,
    'sha256': '6af75cad58fa41e6b2863a88b46ad91be8416f30889dbdbe4479a584d5325822'}
REPLACEMENTS = {
    'runtime_candidate.py': {
        'original_sha256': '93c556df592d17e94545c4cc33d346b7d7f68d3c8d202bd723c001527f5c5ac7',
        'source_sha256': 'd50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef'},
    'external_contract.py': {
        'original_sha256': '259743816ec572a58ff5357517d31eed03a660cc8c19c391d84f9f5a19e7f9b5',
        'source_sha256': 'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2'},
}
MAX_JSON = 16*1024**2
STARTED = time.monotonic()
DEADLINE = STARTED+480
OWNED_DIRECTORIES = {}


def budget():
    if time.monotonic() >= DEADLINE:
        raise TimeoutError('Original480second prefix-copy allowance expired.')


def physical(path, *, directory=False):
    budget()
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError('Clone path must already be absolute and physical: '+str(path))
    for parent in path.parents:
        details = parent.lstat()
        if stat.S_ISLNK(details.st_mode) or not stat.S_ISDIR(details.st_mode):
            raise ValueError('Clone ancestor is linked or not a directory.')
    details = path.lstat()
    if stat.S_ISLNK(details.st_mode) or not (
            stat.S_ISDIR(details.st_mode) if directory else stat.S_ISREG(details.st_mode)):
        raise ValueError('Clone member is not an unlinked regular file/directory.')
    return path


def stamp(details):
    return details.st_dev,details.st_ino,details.st_size,details.st_mtime_ns,details.st_ctime_ns


def identity(path, expected=None):
    path = physical(path)
    before = path.stat()
    digest,size = hashlib.sha256(),0
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Clone file changed before hashing.')
        for chunk in iter(lambda:stream.read(1024**2),b''):
            budget(); size += len(chunk)
            if size > before.st_size: raise ValueError('Clone file grew during hashing.')
            digest.update(chunk)
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Clone opened file changed during hashing.')
    if stamp(physical(path).stat()) != stamp(before) or size != before.st_size:
        raise ValueError('Clone original physical file changed during hashing.')
    result = {'path':str(path),'bytes':size,'sha256':digest.hexdigest()}
    if expected is not None and any(result[k] != expected[k] for k in ('bytes','sha256')):
        raise ValueError('Clone bytes differ from the original authority: '+str(path))
    return result


def canonical(value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    if len(raw)>MAX_JSON: raise ValueError('Clone receipt exceeds16MiB.')
    return raw


def relative(name):
    if (not isinstance(name,str) or not name or '\\' in name or ':' in name
            or any(part in {'','.', '..'} for part in name.split('/'))):
        raise ValueError('Original clone member is not a safe relative path.')
    return name


def tree(root):
    root=physical(root,directory=True)
    files,directories,inodes={}, {}, set()
    def failed(error): raise error
    for current,dirs,names in os.walk(root,followlinks=False,onerror=failed):
        directory=physical(Path(current),directory=True)
        details=directory.stat()
        directories[directory.relative_to(root).as_posix()] = (details.st_dev,details.st_ino)
        for name in dirs: physical(directory/name,directory=True)
        for name in names:
            path=physical(directory/name);details=path.stat()
            key=(details.st_dev,details.st_ino)
            if key in inodes: raise ValueError('Clone file inventory contains a physical hardlink alias.')
            inodes.add(key)
            files[path.relative_to(root).as_posix()] = stamp(details)
    return files,directories


def copy_file(source, destination, expected):
    source=physical(source)
    before=source.stat()
    if destination.parent.resolve(strict=True) != destination.parent:
        raise ValueError('Clone destination parent was redirected.')
    owned_parent(destination)
    if os.path.lexists(destination): raise FileExistsError('Clone file destination exists.')
    digest,size=hashlib.sha256(),0
    with source.open('rb') as original, destination.open('xb') as target:
        owner=os.fstat(target.fileno())
        if stamp(os.fstat(original.fileno())) != stamp(before):
            raise ValueError('Clone original changed before copy.')
        for chunk in iter(lambda:original.read(1024**2),b''):
            budget();size+=len(chunk)
            if size > before.st_size: raise ValueError('Clone source grew during copy.')
            digest.update(chunk);target.write(chunk)
        target.flush()
        if stamp(os.fstat(original.fileno())) != stamp(before):
            raise ValueError('Clone original changed during copy.')
    if (stamp(physical(source).stat()) != stamp(before) or size != expected['bytes']
            or digest.hexdigest()!=expected['sha256']):
        raise ValueError('Clone copy differs from the original sealed bytes.')
    copied=physical(destination).stat()
    owned_parent(destination)
    if (copied.st_dev,copied.st_ino)!=(owner.st_dev,owner.st_ino):
        raise ValueError('Exclusive clone output was replaced.')
    # Executable bits are retained for the copied CPython; no source mode changes.
    destination.chmod(stat.S_IMODE(before.st_mode))
    identity(destination,expected)
    return copied.st_dev,copied.st_ino


def remove_owned(path, owner, expected):
    owned_parent(path)
    details=physical(path).stat()
    if (details.st_dev,details.st_ino)!=owner:
        raise ValueError('Owned copied file was replaced; unlink refused.')
    identity(path,expected)
    details=physical(path).stat()
    if (details.st_dev,details.st_ino)!=owner:
        raise ValueError('Owned copied file changed before unlink; refused.')
    owned_parent(path)
    path.unlink()


def save_new(path,value):
    owned_parent(path)
    raw=canonical(value)
    with path.open('xb') as stream:
        owner=os.fstat(stream.fileno());stream.write(raw);stream.flush()
    result=identity(path,{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
    owned_parent(path)
    return result,(owner.st_dev,owner.st_ino)


def remember_directory(path):
    details=physical(path,directory=True).stat()
    OWNED_DIRECTORIES[path]=(details.st_dev,details.st_ino)


def owned_parent(path):
    parent=path.parent
    if parent not in OWNED_DIRECTORIES:
        raise ValueError('Clone writer parent is not an exclusively created owned directory.')
    while parent in OWNED_DIRECTORIES:
        details=physical(parent,directory=True).stat()
        if (details.st_dev,details.st_ino)!=OWNED_DIRECTORIES[parent]:
            raise ValueError('Owned clone writer ancestor was replaced.')
        parent=parent.parent


def main():
    if sys.argv[1:]!=['--run'] or sys.platform!='linux' or platform.machine()!='x86_64':
        raise ValueError('Explicit guarded --run on reviewed Linux x86_64 is required.')
    physical(ROOT/'.runtime',directory=True)
    if os.path.lexists(DESTINATION) or os.path.lexists(OUTPUT):
        raise FileExistsError('V2 prefix/setup already exists; no replacement or cleanup is allowed.')
    source_manifest=identity(SOURCE/'runtime-manifest.json',MANIFEST)
    with physical(SOURCE/'runtime-manifest.json').open('rb') as stream:
        raw=stream.read(MANIFEST['bytes']+1)
    if len(raw)!=MANIFEST['bytes'] or hashlib.sha256(raw).hexdigest()!=MANIFEST['sha256']:
        raise ValueError('Original parsed manifest buffer differs from its sealed identity.')
    identity(SOURCE/'runtime-manifest.json',source_manifest)
    def invalid(value): raise ValueError('Nonfinite original manifest: '+value)
    manifest=json.loads(raw.decode('utf-8'),parse_constant=invalid)
    files=manifest.get('files')
    if (not isinstance(files,dict) or len(files)!=19147 or manifest.get('inventory_complete') is not True
            or len(manifest.get('packages',{}))!=63):
        raise ValueError('Original full19147-file63-package v1 seal is required.')
    for name,row in files.items():
        relative(name)
        if (name=='runtime-manifest.json' or not isinstance(row,dict) or type(row.get('bytes')) is not int
                or row['bytes']<0 or not isinstance(row.get('sha256'),str) or len(row['sha256'])!=64
                or any(c not in '0123456789abcdef' for c in row['sha256'])):
            raise ValueError('Original full prefix identity is malformed.')
    originals=dict(files,**{'runtime-manifest.json':MANIFEST})
    source_tree,source_dirs=tree(SOURCE)
    if set(source_tree)!=set(originals): raise ValueError('V1 has missing or unknown prefix members.')
    helper_sources={}
    for name,pins in REPLACEMENTS.items():
        if files.get(name,{}).get('sha256')!=pins['original_sha256']:
            raise ValueError('V1 helper differs from its original released source.')
        path=ROOT/'development/spleeter-runtime-candidate'/name
        row=identity(path)
        if row['sha256']!=pins['source_sha256']:raise ValueError('Replacement helper differs from reviewed release.')
        helper_sources[name]=row
    script=identity(Path(__file__).resolve())
    # Every preflight completes before creating either destination.
    for name,row in originals.items():identity(SOURCE/name,row)
    if tree(SOURCE)!=(source_tree,source_dirs):raise ValueError('V1 changed during original preflight.')
    destination_owner=output_owner=None
    complete_receipt=None
    receipt_path=OUTPUT/'clone-receipt.json'
    try:
        DESTINATION.mkdir(mode=0o700)
        details=DESTINATION.stat();destination_owner=(details.st_dev,details.st_ino)
        remember_directory(DESTINATION)
        OUTPUT.mkdir(mode=0o700)
        details=OUTPUT.stat();output_owner=(details.st_dev,details.st_ino)
        remember_directory(OUTPUT)
        for name in sorted(source_dirs,key=lambda name:(name.count('/'),name)):
            if name!='.':
                path=DESTINATION/name
                owned_parent(path)
                path.mkdir(mode=0o700)
                remember_directory(path)
        owners={}
        for name,row in sorted(originals.items()):
            owners[name]=copy_file(SOURCE/name,DESTINATION/name,row)
        for name,row in originals.items():identity(DESTINATION/name,row)
        retained_owner=copy_file(SOURCE/'runtime-manifest.json',OUTPUT/'original-runtime-v1-manifest.json',MANIFEST)
        retained_manifest=identity(OUTPUT/'original-runtime-v1-manifest.json',MANIFEST)
        remove_owned(DESTINATION/'runtime-manifest.json',owners['runtime-manifest.json'],MANIFEST)
        expected=dict(files)
        for name,row in helper_sources.items():
            remove_owned(DESTINATION/name,owners[name],files[name])
            owners[name]=copy_file(Path(row['path']),DESTINATION/name,row)
            expected[name]={key:row[key] for key in ('bytes','sha256')}

        def audit():
            if (physical(DESTINATION,directory=True).stat().st_dev,DESTINATION.stat().st_ino)!=destination_owner:
                raise ValueError('Owned V2 prefix directory changed.')
            if (physical(OUTPUT,directory=True).stat().st_dev,OUTPUT.stat().st_ino)!=output_owner:
                raise ValueError('Owned V2 setup directory changed.')
            if tree(SOURCE)!=(source_tree,source_dirs):raise ValueError('Original V1 geometry/stamps changed.')
            for name,row in originals.items():identity(SOURCE/name,row)
            actual,directories=tree(DESTINATION)
            if set(actual)!=set(expected) or set(directories)!=set(source_dirs):
                raise ValueError('V2 contains unknown/missing files or directories.')
            for name,row in expected.items():
                details=physical(DESTINATION/name).stat()
                if (details.st_dev,details.st_ino)!=owners[name]:raise ValueError('Owned V2 clone member was replaced.')
                identity(DESTINATION/name,row)
            for row in [script,*helper_sources.values(),retained_manifest]:identity(row['path'],row)
            details=physical(OUTPUT/'original-runtime-v1-manifest.json').stat()
            if (details.st_dev,details.st_ino)!=retained_owner:raise ValueError('Retained original manifest was replaced.')
            budget()

        audit()
        receipt={'schema':'djai.spleeter-prefix-clone.v2','status':'copied_not_sealed_not_inference_verified',
            'source_prefix':str(SOURCE),'destination_prefix':str(DESTINATION),'output_setup':str(OUTPUT),
            'original_manifest':source_manifest,'retained_original_manifest':retained_manifest,
            'original_prefix_files':19147,'packages':63,'files':expected,'script':script,
            'helper_replacements':{name:{'original':files[name],'replacement':row} for name,row in helper_sources.items()},
            'original_v1_unchanged':True,'elapsed_seconds':time.monotonic()-STARTED,
            'logical_copied_bytes':sum(row['bytes'] for row in originals.values())+MANIFEST['bytes'],
            'limitations':['Copies only the original full prefix; reuses original provenance/wheelhouse without acquiring/installing.',
                'V2 requires new guarded inventory and sysconfig validation before execution.',
                'No numerical/model imports, inference or physical disk-savings claim.']}
        complete_receipt=save_new(receipt_path,receipt)
        audit();identity(receipt_path,complete_receipt[0]);budget()
        print(json.dumps({key:receipt[key] for key in ['schema','status','source_prefix','destination_prefix','elapsed_seconds']}))
    except BaseException as primary:
        if complete_receipt is not None:
            try:remove_owned(receipt_path,complete_receipt[1],complete_receipt[0])
            except BaseException as secondary:
                if hasattr(primary,'add_note'):primary.add_note('Owned complete-clone receipt retraction failed: '+str(secondary))
        # Retain partial copies. Never delete source, unknown files or directories.
        if output_owner is not None:
            try:
                details=physical(OUTPUT,directory=True).stat()
                if (details.st_dev,details.st_ino)!=output_owner:raise ValueError('V2 output directory ownership changed.')
                save_new(OUTPUT/'clone-failure.json',{'status':'failed_partial_v2_retained','error_type':type(primary).__name__,
                    'error':str(primary)[:2000],'destination_prefix':str(DESTINATION),'source_prefix':str(SOURCE)})
            except BaseException as secondary:
                if hasattr(primary,'add_note'):primary.add_note('Clone failure journal unavailable: '+str(secondary))
        raise


if __name__=='__main__':main()
