"""Finite source/leaf authority for the private controller and worker transport."""
import hashlib
import json
import os
from pathlib import Path
import stat

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspaces/djai-engine')
FIXED_HERE = Path('/tmp/djai-variable-connected-schema-3a90fe6a84f44ec8aa47b90e2777c02b')
MAX_JSON = 16*1024**2


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def physical(path):
    path=Path(path)
    s=path.lstat()
    if (not path.is_absolute() or path.resolve()!=path or path.is_symlink()
            or not stat.S_ISREG(s.st_mode) or s.st_nlink!=1):
        raise ValueError('Transport authority must be an original single-link regular leaf.')
    parents=[]
    for p in path.parents:
        a=p.lstat()
        if not stat.S_ISDIR(a.st_mode) or p.resolve()!=p or p.is_symlink():
            raise ValueError('Transport ancestor is indirect.')
        parents.append((str(p),a.st_dev,a.st_ino,a.st_mode))
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))


def reference(path):
    path=Path(path);before=physical(path);h=hashlib.sha256()
    with path.open('rb') as f:
        fd=os.fstat(f.fileno())
        if (fd.st_dev,fd.st_ino,fd.st_mode,fd.st_nlink,fd.st_size,fd.st_mtime_ns)!=before[:6]:
            raise ValueError('Transport descriptor differs from original pathname.')
        for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
    if physical(path)!=before:raise ValueError('Original transport leaf changed while hashing.')
    return {'path':str(path),'bytes':before[4],'sha256':h.hexdigest(),'physical':before}


def prove(row):
    actual=reference(Path(row['path']))
    if any(actual[k]!=row[k] for k in ('path','bytes','sha256')):
        raise ValueError('Original transport bytes changed.')
    if 'physical' in row and encoded(actual['physical'])!=encoded(row['physical']):
        raise ValueError('Original transport physical authority changed.')
    return actual


def prove_automatic_dependency(row):
    """Bridge only the canonical native pitch record to private retention.

    The caller first verifies the complete canonical closure, including the
    installed two-file pitch membership. Its original seven fields and separate
    root-to-leaf ancestry remain untouched; only a new private proof is formed.
    """
    if type(row) is not dict:
        raise ValueError('Automatic transport dependency must be an exact object.')
    if row.get('role') != 'pitch_implementation':
        return prove(row)
    if (set(row) != {'path', 'bytes', 'sha256', 'role', 'physical', 'parents'}
            or type(row['path']) is not str or type(row['bytes']) is not int
            or not 0 < row['bytes'] <= 1024*1024
            or type(row['sha256']) is not str or len(row['sha256']) != 64
            or any(c not in '0123456789abcdef' for c in row['sha256'])
            or type(row['physical']) is not list or len(row['physical']) != 7
            or any(type(value) is not int for value in row['physical'])
            or row['physical'][4] != row['bytes']
            or type(row['parents']) is not list):
        raise ValueError('Malformed original native pitch transport authority.')
    path = Path(row['path'])
    if not path.is_absolute() or str(path) != row['path']:
        raise ValueError('Native pitch transport path is not canonical absolute syntax.')
    for parent in row['parents']:
        if (type(parent) is not list or len(parent) != 4 or type(parent[0]) is not str
                or any(type(value) is not int for value in parent[1:])):
            raise ValueError('Malformed original native pitch ancestry.')
    if [parent[0] for parent in row['parents']] != [str(p) for p in reversed(path.parents)]:
        raise ValueError('Original native pitch ancestry order or membership differs.')
    private = {'path': row['path'], 'bytes': row['bytes'], 'sha256': row['sha256'],
               'physical': tuple(row['physical']) +
                           (tuple(tuple(parent) for parent in reversed(row['parents'])),)}
    return prove(private)


def verify(rows):
    for row in rows:prove(row)


def read(row):
    original=prove(row)
    if original['bytes']>MAX_JSON:raise ValueError('Transport JSON exceeds16MiB.')
    with Path(row['path']).open('rb') as f:data=f.read(min(original['bytes']+1,MAX_JSON+1))
    if len(data)!=original['bytes'] or hashlib.sha256(data).hexdigest()!=original['sha256']:
        raise ValueError('Transport JSON changed while reading.')
    value=json.loads(data,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
    encoded(value);prove(original)
    return value,original


def publish(path,value):
    path=Path(path);data=encoded(value)
    if len(data)>MAX_JSON:raise ValueError('Transport JSON exceeds16MiB.')
    parents=tuple((str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents)
    owner=None
    try:
        with path.open('xb') as f:
            s=os.fstat(f.fileno());owner={'path':str(path),'identity':(s.st_dev,s.st_ino,s.st_mode,s.st_nlink),'parents':parents}
            f.write(data);f.flush();os.fsync(f.fileno())
        row=reference(path)
        if row['physical'][:4]!=owner['identity'] or row['physical'][-1]!=parents or row['sha256']!=hashlib.sha256(data).hexdigest():
            raise ValueError('Owned transport publication changed.')
        return row
    except BaseException:
        if owner is not None:remove_owned(owner)
        raise


def remove_owned(owner):
    """Retract only the original leaf under its original ancestor chain."""
    try:
        now=physical(Path(owner['path']))
        identity=tuple(owner.get('identity',owner.get('physical',())[:4]))
        parents=owner.get('parents',owner.get('physical',())[-1] if owner.get('physical') else ())
        if now[:4]==identity and encoded(now[-1])==encoded(parents):
            Path(owner['path']).unlink();return True
    except (OSError,ValueError):pass
    return False


def verify_origin():
    origin,original=read(reference(HERE/'SOURCE-ORIGIN.json'))
    for key,folder,count in [('production_source_members','src/djai',116),('permanent_test_members','tests',126)]:
        actual=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))
        if actual!=origin[key] or len(actual)!=count:
            raise ValueError('Original complete source/test membership changed.')
    if HERE != FIXED_HERE:
        raise ValueError('Private successor source root differs from its fixed admission.')
    private = sorted(p.relative_to(HERE).as_posix() for p in HERE.rglob('*.py'))
    if private != origin['private_python_members']:
        raise ValueError('Original complete private source membership changed.')
    owned = origin['private_owned_members']
    if (len(owned) != 24 or len(set(owned)) != 24
            or {row['candidate_path'] for row in origin['files'].values() if 'candidate_path' in row} != set(owned)):
        raise ValueError('Exact private source mapping differs.')
    proofs = [original]
    for row in origin['files'].values():
        if 'candidate_path' in row:
            name = row['candidate_path']
            if (name not in owned or Path(name).is_absolute() or '..' in Path(name).parts
                    or Path(name).as_posix() != name or '\\' in name):
                raise ValueError('Private source mapping escaped its declared relative leaf.')
            path = HERE / name
        else:
            path = ROOT / row['path']
        proofs.append(prove({**row, 'path': str(path)}))
    return proofs


def remove_connection_owners(owners):
    for key in ('output','manifest'):
        if owners.get(key):remove_owned(owners[key])
