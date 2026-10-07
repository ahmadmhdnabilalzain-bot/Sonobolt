"""Streaming publisher/manifest verification only; no ML imports or network."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT/'src/djai/turbo_int8_model.py'
REGISTRY_SHA = '03e9f216410ff7c97f755be3fa6316291f3076ca88e7d976ba629e32af432d5f'


def physical(path, directory=False):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError('Transfer path is not canonical.')
    for item in [path,*path.parents]:
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400:
            raise ValueError('Linked/reparse transfer path.')
    info = path.stat()
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise ValueError('Transfer member has an unsupported physical type.')
    return path


def stamp(info):
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)


def identity(path, publisher=None):
    path = physical(path); before = path.stat()
    sha = hashlib.sha256(); blob = hashlib.sha1(f'blob {before.st_size}\0'.encode())
    count = 0
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Transfer member changed before reading.')
        for block in iter(lambda:stream.read(1024**2),b''):
            count += len(block)
            if count > before.st_size: raise ValueError('Transfer member grew during reading.')
            sha.update(block); blob.update(block)
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Transfer member changed during reading.')
    if count != before.st_size or stamp(physical(path).stat()) != stamp(before):
        raise ValueError('Transfer member changed after reading.')
    if publisher is not None:
        size,digest,kind = publisher
        if count != size or (blob.hexdigest() if kind == 'git' else sha.hexdigest()) != digest:
            raise ValueError('Original publisher identity differs: '+path.name)
    return {'path':str(path),'bytes':count,'sha256':sha.hexdigest()}


def main():
    if sys.argv[1:] != ['--verify']:
        raise ValueError('Explicit --verify is required; this program does not install or transfer.')
    registry_identity = identity(REGISTRY)
    if registry_identity['sha256'] != REGISTRY_SHA:
        raise ValueError('Original published registry bytes differ.')
    tree = ast.parse(REGISTRY.read_bytes())
    constants = {}
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            name = node.targets[0].id
            if name in {'REPOSITORY','REVISION','ASSETS'}:
                constants[name] = ast.literal_eval(node.value)
    folder = physical(ROOT/'models/whisper-large-v3-turbo-int8',directory=True)
    assets = constants['ASSETS']
    if {p.name for p in folder.iterdir()} != set(assets)|{'manifest.json'}:
        raise ValueError('Unexpected or missing model transfer member.')
    manifest_path = physical(folder/'manifest.json')
    if manifest_path.stat().st_size > 1024**2: raise ValueError('Oversized transfer manifest.')
    raw = manifest_path.read_bytes(); manifest = json.loads(raw)
    manifest_identity = identity(manifest_path)
    if manifest_identity['sha256'] != hashlib.sha256(raw).hexdigest():
        raise ValueError('Parsed transfer manifest differs from its physical buffer.')
    if (manifest.get('repository') != constants['REPOSITORY']
            or manifest.get('revision') != constants['REVISION']
            or manifest.get('license') != 'MIT' or set(manifest.get('assets',{})) != set(assets)):
        raise ValueError('Manifest edition, license or asset inventory differs.')
    rows = []
    for name,publisher in assets.items():
        row = identity(folder/name,publisher)
        expected = manifest['assets'][name]
        if (row['bytes'] != expected.get('bytes') or row['sha256'] != expected.get('sha256')
                or expected.get('publisher_identity') != publisher[1]
                or expected.get('publisher_identity_kind') != publisher[2]):
            raise ValueError('Publisher-verified bytes differ from manifest: '+name)
        rows.append(row)
    if identity(REGISTRY) != registry_identity or identity(manifest_path) != manifest_identity:
        raise ValueError('Original registry or manifest changed during verification.')
    result = {'status':'publisher_and_manifest_bytes_verified_not_inference',
              'registry':registry_identity,'manifest':manifest_identity,'assets':rows,
              'asset_bytes':sum(row['bytes'] for row in rows),
              'limitations':'File byte identities only; runtime loading and language quality remain unverified.'}
    out = ROOT/'.runtime'/('turbo-transfer-verified-'+uuid.uuid4().hex+'.json')
    with out.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
    print(str(out))


if __name__ == '__main__': main()
