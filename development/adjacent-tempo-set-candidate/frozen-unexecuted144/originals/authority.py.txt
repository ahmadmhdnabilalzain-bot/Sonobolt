"""Finite source/leaf authority for the private controller and worker transport."""
import hashlib
import json
import os
from pathlib import Path
import stat

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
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


def remove_connection_owners(value):
    """Preserve the connection's original proof layout; never recapture owners."""
    wave=value.get('output');manifest=value.get('manifest')
    if wave:
        try:
            path=Path(wave['path']);s=path.lstat();parents=tuple((str(p),p.lstat().st_dev,p.lstat().st_ino) for p in path.parents)
            before=wave['physical']
            if ((s.st_dev,s.st_ino)==tuple(before[:2]) and s.st_nlink==before[5]
                    and encoded(parents)==encoded(before[6]) and path.resolve()==path and not path.is_symlink()
                    and all(p.resolve()==p and not p.is_symlink() for p in path.parents)):
                path.unlink()
        except (OSError,ValueError):pass
    if manifest:
        remove_owned({**manifest,'identity':tuple(manifest['identity'])+(manifest['nlink'],)})


def verify_origin():
    origin,original=read(reference(HERE/'SOURCE-ORIGIN.json'))
    source=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    if source!=origin['production_source_members'] or len(source)!=114:
        raise ValueError('Original full production membership differs.')
    rows=[original]
    for row in origin['files']:
        spelling=row['path']
        if Path(spelling).is_absolute() or '..' in Path(spelling).parts:
            raise ValueError('Source origin escaped repository.')
        rows.append(prove({**row,'path':str(ROOT/spelling)}))
    return rows
