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


def clone_runtime():
    """Copy exact original v2; replace three released helpers, add one verifier.

    All original-source checks precede writes. No installation or runtime/model
    import. Preserve v2 and retain partial v3 on failure; retract only an owned
    complete clone receipt. A clone is explicitly not a runtime seal.
    """
    raise NotImplementedError('Await genuine clone RED before implementation.')


def validate_clone_for_seal():
    """Bind saved clone to original v2, reviewed release and complete v3 tree.

    Returns the exact expected prefix file map for the existing guarded
    environment inventory API. Never returns/blesses a v3 manifest hash, never
    executes sysconfig/ldd/numerical code and never permits changed provenance.
    """
    raise NotImplementedError('Await genuine seal-preflight RED before implementation.')


def main():
    return clone_runtime()


if __name__ == '__main__':
    main()
