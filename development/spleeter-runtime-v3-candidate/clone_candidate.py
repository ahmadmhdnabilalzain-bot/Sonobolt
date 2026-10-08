"""RED scaffold for exact v2→v3 clone and authentic seal preflight.

Only reviewed standard-library v2 ownership/copy primitives are reused. New
entrypoints remain unimplemented until the parent observes actual RED.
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
SOURCE = ROOT/'.runtime/spleeter-runtime-v2'
DESTINATION = ROOT/'.runtime/spleeter-runtime-v3'
OUTPUT = ROOT/'.runtime/spleeter-setup-v3'
MANIFEST = {'bytes':3626548,'sha256':'daebf3f9cfc8579ceeba38e01994f38bc38a6165f022e8a2e5786fd600e8a975'}
SOURCE_FILES_COUNT = 19147
PACKAGE_COUNT = 63
V3_MANIFEST_PIN = None  # Unknown until an actual successful v3 inventory.
HELPER_SOURCE = ROOT/'development/spleeter-performance-integration-candidate/runtime'
REPLACEMENTS = {
 'isolated_backend.py': {'original_sha256':'43b7ab1a989bd076b27df6187f47182bd6de4a43263ee932946f15c859ab08fd','bytes':17245,'sha256':'25a1033f34fba1ade3ed14fd80987100467c425d50b965bbdf562f5b2c81e1be'},
 'isolated_entry.py': {'original_sha256':'aad8284b7bbfe1722f8f9ee54e6773c72122034da0138d96d35b00edee02536c','bytes':5950,'sha256':'aef51eb19ab657608836e4191741d51e701a42681f8887fccb4b85fcf8d82c90'},
 'isolated_worker.py': {'original_sha256':'a4fedccc3814cd4cd70c823c22a5135daae95383c8b46a1a3eaed524da403596','bytes':29434,'sha256':'8e12e3dad4c1d171cdf7b2c258d5af233470aed4fca3dc1faa2221e1c860ddf4'},
}
ADDITIONS = {'selection_verifier_candidate.py':{'bytes':8266,'sha256':'964154a842eba4847bc0a08027fd8b0db89db839b9fde40b48d5b0083164eaff'}}
UNCHANGED = {
 'runtime_candidate.py': 'd50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef',
 'external_contract.py': 'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2',
 'isolated_main.py': '5829559f455854d6e3686e7a4707979090afee907d957ac4853dc3548443b660',
 '4stems.json': '4d8d79ae8eb14524c4b05b348ce07971149286d702c00a83257ed40cfd55a663',
}
MAX_JSON = 16*1024**2
STARTED = time.monotonic()
DEADLINE = STARTED+480
OWNED_DIRECTORIES = {}
OWNED_PUBLICATIONS = {}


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
        owner=os.fstat(stream.fileno())
        # Capture exclusive creation before write/flush/hash can raise. The
        # coordinator can then retract only this inode even if a publication
        # observer raises before the returned owner tuple reaches it.
        OWNED_PUBLICATIONS[path] = (owner.st_dev,owner.st_ino)
        stream.write(raw);stream.flush()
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


def _retract_created_publication(path, owner):
    """Short ownership cleanup remains available after the copy deadline.

    Partial writes have no completed content hash. Exclusive creation plus
    original parent/file inode checks authorizes only this coordinator's file.
    No content read, new job allowance, unknown-file adoption or recursive delete.
    """
    if path.parent not in OWNED_DIRECTORIES:
        raise ValueError('Publication parent is not an originally owned directory.')
    for parent in path.parents:
        details=parent.lstat()
        if stat.S_ISLNK(details.st_mode) or not stat.S_ISDIR(details.st_mode):
            raise ValueError('Publication ancestor changed; retraction refused.')
        wanted=OWNED_DIRECTORIES.get(parent)
        if wanted is not None and (details.st_dev,details.st_ino)!=wanted:
            raise ValueError('Owned publication ancestor was replaced.')
    for _ in range(2):
        details=path.lstat()
        if (stat.S_ISLNK(details.st_mode) or not stat.S_ISREG(details.st_mode)
                or (details.st_dev,details.st_ino)!=owner):
            raise ValueError('Created publication file was replaced; retraction refused.')
    path.unlink()


def _read_bound(path, expected):
    original = identity(path, expected)
    if original['bytes'] > MAX_JSON:
        raise ValueError('Original clone JSON exceeds16MiB.')
    with physical(path).open('rb') as stream:
        raw = stream.read(original['bytes']+1)
    if (len(raw) != original['bytes']
            or hashlib.sha256(raw).hexdigest() != original['sha256']):
        raise ValueError('Parsed clone buffer differs from its original authority.')
    identity(path, original)
    def invalid(value): raise ValueError('Nonfinite clone JSON: '+value)
    return json.loads(raw.decode('utf-8'),parse_constant=invalid),original


def _original():
    """Preflight original sealed bytes, source membership and fixed releases."""
    try:
        if sys.platform!='linux' or platform.machine()!='x86_64':
            raise ValueError('Reviewed Linux x86_64 clone is required.')
        physical(ROOT/'.runtime',directory=True)
        manifest,manifest_identity = _read_bound(SOURCE/'runtime-manifest.json',MANIFEST)
        files = manifest.get('files')
        if (not isinstance(files,dict) or len(files)!=SOURCE_FILES_COUNT
                or manifest.get('inventory_complete') is not True
                or not isinstance(manifest.get('packages'),dict)
                or len(manifest['packages'])!=PACKAGE_COUNT):
            raise ValueError('Original complete prefix/package counts differ from the fixed seal.')
        def valid_row(row):
            return (isinstance(row,dict) and type(row.get('bytes')) is int and row['bytes']>=0
                and isinstance(row.get('sha256'),str) and len(row['sha256'])==64
                and all(c in '0123456789abcdef' for c in row['sha256']))
        for name,row in files.items():
            relative(name)
            if name=='runtime-manifest.json' or not valid_row(row):
                raise ValueError('Invalid original prefix file authority.')
        for name,digest in UNCHANGED.items():
            if files.get(name,{}).get('sha256') != digest:
                raise ValueError('An unchanged reviewed helper/configuration was substituted.')
        originals = dict(files,**{'runtime-manifest.json':dict(MANIFEST)})
        source_files,source_dirs = tree(SOURCE)
        if set(source_files)!=set(originals):
            raise ValueError('Original v2 has missing or unknown prefix members.')
        external = manifest.get('external_assets')
        if not isinstance(external,list) or not external or len(external)>100000:
            raise ValueError('Original explicit external assets are required.')
        external_paths = set()
        for row in external:
            if not valid_row(row) or row.get('role') not in {'base-interpreter','stdlib','native-library'}:
                raise ValueError('Invalid original external asset authority.')
            path=physical(Path(row['path']))
            if path.is_relative_to(SOURCE) or str(path) in external_paths:
                raise ValueError('External asset must be distinct and outside the source prefix.')
            external_paths.add(str(path))
            identity(path,row)
        if {row['role'] for row in external}!={'base-interpreter','stdlib','native-library'}:
            raise ValueError('Original external asset roles are incomplete.')
        helpers = {}
        for name,pin in REPLACEMENTS.items():
            if files.get(name,{}).get('sha256') != pin['original_sha256']:
                raise ValueError('Replacement source differs from the reviewed original v2 helper.')
            helpers[name]=identity(HELPER_SOURCE/name,pin)
        for name,pin in ADDITIONS.items():
            if name in files:
                raise ValueError('New verifier addition was already in the original prefix.')
            helpers[name]=identity(HELPER_SOURCE/name,pin)
        expected = dict(files)
        for name,row in helpers.items():
            expected[name]={key:row[key] for key in ('bytes','sha256')}
        for name,row in originals.items():identity(SOURCE/name,row)
        if tree(SOURCE)!=(source_files,source_dirs):
            raise ValueError('Original v2 changed during preflight.')
        release_buffer = canonical({'replacements':REPLACEMENTS,'additions':ADDITIONS,'unchanged':UNCHANGED})
        authority = {'manifest':manifest_identity,'originals':originals,'expected':expected,
            'external':external,'helpers':helpers,'source_files':source_files,'source_dirs':source_dirs,
            'script':identity(Path(__file__).resolve()),
            'release_json':release_buffer.decode(),
            'paths':{'source':str(SOURCE),'destination':str(DESTINATION),'output':str(OUTPUT),'helpers':str(HELPER_SOURCE)},
            'counts':[SOURCE_FILES_COUNT,PACKAGE_COUNT]}
        # Private immutable bytes keep copy/publication observers separate from
        # the expected manifest/release dictionaries used in later audits.
        return canonical(authority)
    except (OSError,KeyError,TypeError,AttributeError,UnicodeError) as error:
        raise ValueError('Cannot preflight the original v2 clone authority: '+str(error)) from error


def _audit_original(authority_buffer):
    authority=json.loads(authority_buffer)
    if (authority['paths'] != {'source':str(SOURCE),'destination':str(DESTINATION),'output':str(OUTPUT),'helpers':str(HELPER_SOURCE)}
            or authority['counts'] != [SOURCE_FILES_COUNT,PACKAGE_COUNT]
            or canonical({'replacements':REPLACEMENTS,'additions':ADDITIONS,'unchanged':UNCHANGED}).decode()!=authority['release_json']):
        raise ValueError('Original fixed clone paths/release expectations changed.')
    current_files,current_dirs=tree(SOURCE)
    expected_files={name:tuple(row) for name,row in authority['source_files'].items()}
    expected_dirs={name:tuple(row) for name,row in authority['source_dirs'].items()}
    if (current_files,current_dirs)!=(expected_files,expected_dirs):
        raise ValueError('Original v2 physical membership/stamps changed.')
    for name,row in authority['originals'].items():identity(SOURCE/name,row)
    for row in [*authority['external'],*authority['helpers'].values(),authority['script']]:
        identity(Path(row['path']),row)
    if tree(SOURCE)!=(expected_files,expected_dirs):
        raise ValueError('Original v2 changed during the final authority reads.')
    budget()


def _audit_destination(authority_buffer, *, owners=None):
    authority=json.loads(authority_buffer)
    actual,directories=tree(DESTINATION)
    if set(actual)!=set(authority['expected']) or set(directories)!=set(authority['source_dirs']):
        raise ValueError('V3 has unknown/missing files or directories.')
    for name,row in authority['expected'].items():
        if owners is not None:
            details=physical(DESTINATION/name).stat()
            if (details.st_dev,details.st_ino)!=owners[name]:
                raise ValueError('Owned copied v3 file was replaced.')
        identity(DESTINATION/name,row)
    after,after_dirs=tree(DESTINATION)
    if after!=actual or after_dirs!=directories:
        raise ValueError('V3 physical tree changed during byte reads.')


def clone_runtime():
    """Exclusive exact v2 copy with three replacements and one new verifier."""
    if sys.argv[1:]!=['--run']:
        raise ValueError('Use explicit guarded --run for the original v3 clone.')
    if os.path.lexists(DESTINATION) or os.path.lexists(OUTPUT):
        raise FileExistsError('V3 prefix/setup exists; adoption or replacement is forbidden.')
    authority_buffer=_original()
    authority=json.loads(authority_buffer)
    destination_owner=output_owner=None
    complete=None
    receipt_path=OUTPUT/'clone-receipt.json'
    try:
        DESTINATION.mkdir(mode=0o700);remember_directory(DESTINATION)
        details=DESTINATION.stat();destination_owner=(details.st_dev,details.st_ino)
        OUTPUT.mkdir(mode=0o700);remember_directory(OUTPUT)
        details=OUTPUT.stat();output_owner=(details.st_dev,details.st_ino)
        for name in sorted(authority['source_dirs'],key=lambda value:(value.count('/'),value)):
            if name!='.':
                path=DESTINATION/name;owned_parent(path);path.mkdir(mode=0o700);remember_directory(path)
        owners={}
        for name in sorted(authority['originals']):
            row=dict(authority['originals'][name])
            owners[name]=copy_file(SOURCE/name,DESTINATION/name,row)
        retained_path=OUTPUT/'original-runtime-v2-manifest.json'
        retained_owner=copy_file(SOURCE/'runtime-manifest.json',retained_path,
                                  dict(authority['originals']['runtime-manifest.json']))
        retained=identity(retained_path,authority['manifest'])
        remove_owned(DESTINATION/'runtime-manifest.json',owners['runtime-manifest.json'],authority['manifest'])
        for name in REPLACEMENTS:
            remove_owned(DESTINATION/name,owners[name],dict(authority['originals'][name]))
        for name in [*REPLACEMENTS,*ADDITIONS]:
            row=dict(authority['helpers'][name])
            owners[name]=copy_file(Path(row['path']),DESTINATION/name,row)

        def audit():
            for path,owner in [(DESTINATION,destination_owner),(OUTPUT,output_owner)]:
                details=physical(path,directory=True).stat()
                if (details.st_dev,details.st_ino)!=owner:
                    raise ValueError('Owned v3 directory was replaced.')
            _audit_original(authority_buffer)
            _audit_destination(authority_buffer,owners=owners)
            identity(retained_path,retained)
            details=physical(retained_path).stat()
            if (details.st_dev,details.st_ino)!=retained_owner:
                raise ValueError('Owned retained original manifest was replaced.')

        audit()
        receipt={'schema':'djai.spleeter-prefix-clone.v3','status':'copied_not_sealed_not_inference_verified',
            'source_prefix':str(SOURCE),'destination_prefix':str(DESTINATION),'output_setup':str(OUTPUT),
            'original_manifest':authority['manifest'],'retained_original_manifest':retained,
            'original_prefix_files':SOURCE_FILES_COUNT,'packages':PACKAGE_COUNT,
            'files':authority['expected'],'script':authority['script'],
            'helper_replacements':{name:{'original':authority['originals'][name],'replacement':authority['helpers'][name]} for name in REPLACEMENTS},
            'helper_additions':{name:authority['helpers'][name] for name in ADDITIONS},
            'original_v2_unchanged':True,'elapsed_seconds':time.monotonic()-STARTED,
            'limitations':['Exact runtime prefix copy only; no install, model import, inference or v3 seal.',
                'Original63 packages, native members, wheel provenance and external asset bytes retained.',
                'Current verifier repetition cost does not establish full PJS completion within600s.']}
        intended=canonical(receipt)
        complete=save_new(receipt_path,receipt)
        audit()
        identity(receipt_path,{'bytes':len(intended),'sha256':hashlib.sha256(intended).hexdigest()})
        if canonical(receipt)!=intended:
            raise ValueError('Clone writer rebased the intended complete receipt.')
        budget()
        return json.loads(intended)
    except BaseException as primary:
        created_owner=OWNED_PUBLICATIONS.get(receipt_path)
        if created_owner is not None:
            try:
                _retract_created_publication(receipt_path,created_owner)
            except BaseException as error:
                if hasattr(primary,'add_note'):primary.add_note('Owned v3 complete receipt retraction failed: '+str(error))
        if output_owner is not None:
            try:
                details=physical(OUTPUT,directory=True).stat()
                if (details.st_dev,details.st_ino)!=output_owner:
                    raise ValueError('Original owned setup directory changed.')
                save_new(OUTPUT/'clone-failure.json',{'status':'failed_partial_v3_retained',
                    'error_type':type(primary).__name__,'error':str(primary)[:2000],
                    'source_prefix':str(SOURCE),'destination_prefix':str(DESTINATION)})
            except BaseException as error:
                if hasattr(primary,'add_note'):primary.add_note('V3 failure journal unavailable: '+str(error))
        raise


def validate_clone_for_seal():
    """Derive exact clone map anew; do not publish or infer a runtime seal."""
    try:
        if os.path.lexists(DESTINATION/'runtime-manifest.json'):
            raise FileExistsError('Existing v3 manifest cannot be adopted as a new seal.')
        authority_buffer=_original()
        authority=json.loads(authority_buffer)
        physical(OUTPUT,directory=True)
        retained_path=OUTPUT/'original-runtime-v2-manifest.json'
        retained=identity(retained_path,authority['manifest'])
        receipt_path=OUTPUT/'clone-receipt.json'
        receipt_identity=identity(receipt_path)
        receipt,_=_read_bound(receipt_path,receipt_identity)
        replacement={name:{'original':authority['originals'][name],'replacement':authority['helpers'][name]} for name in REPLACEMENTS}
        additions={name:authority['helpers'][name] for name in ADDITIONS}
        if (receipt.get('schema')!='djai.spleeter-prefix-clone.v3'
                or receipt.get('status')!='copied_not_sealed_not_inference_verified'
                or receipt.get('source_prefix')!=str(SOURCE)
                or receipt.get('destination_prefix')!=str(DESTINATION)
                or receipt.get('output_setup')!=str(OUTPUT)
                or receipt.get('original_manifest')!=authority['manifest']
                or receipt.get('retained_original_manifest')!=retained
                or receipt.get('original_prefix_files')!=SOURCE_FILES_COUNT
                or receipt.get('packages')!=PACKAGE_COUNT
                or receipt.get('original_v2_unchanged') is not True
                or receipt.get('script')!=authority['script']
                or receipt.get('helper_replacements')!=replacement
                or receipt.get('helper_additions')!=additions
                or receipt.get('files')!=authority['expected']):
            raise ValueError('Saved v3 clone differs from original seal and reviewed changes.')
        _audit_destination(authority_buffer)
        _audit_original(authority_buffer)
        identity(retained_path,retained);identity(receipt_path,receipt_identity)
        budget()
        return json.loads(authority_buffer)['expected']
    except (OSError,KeyError,TypeError,AttributeError,UnicodeError) as error:
        if isinstance(error,FileExistsError):raise
        raise ValueError('Cannot validate the exact clone for a new v3 seal: '+str(error)) from error


def main():
    receipt=clone_runtime()
    print(canonical({key:receipt[key] for key in ['schema','status','source_prefix','destination_prefix','elapsed_seconds']}).decode(),flush=True)
    return 0


if __name__ == '__main__':
    main()
