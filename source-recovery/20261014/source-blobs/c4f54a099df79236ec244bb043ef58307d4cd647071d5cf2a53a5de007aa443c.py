"""Bounded observational append markers on one original inherited descriptor."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

MAX_BYTES = 65536
_ORIGINAL_AUTHORITY_TEXT = os.environ['DJAI_PYIN_FULL_MARKER_AUTHORITY']

def parents(path):
    rows = []
    for p in [path, *path.parents]:
        s = p.lstat()
        if not stat.S_ISDIR(s.st_mode) or p.resolve(strict=True) != p:
            raise ValueError('Marker ancestor changed or is aliased.')
        rows.append([str(p), s.st_dev, s.st_ino, s.st_mode])
    return rows

def owner_fields(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink]

def mark(stage, **fields):
    if not isinstance(stage, str) or len(stage) > 100:
        raise ValueError('Invalid diagnostic marker.')
    if os.environ.get('DJAI_PYIN_FULL_MARKER_AUTHORITY') != _ORIGINAL_AUTHORITY_TEXT:
        raise ValueError('Original marker/interpreter expectations changed.')
    authority = json.loads(_ORIGINAL_AUTHORITY_TEXT)
    fd = authority['fd']; path = Path(authority['path'])
    def prove():
        leaf = path.lstat(); descriptor = os.fstat(fd)
        if (not stat.S_ISREG(leaf.st_mode) or leaf.st_nlink != 1
                or owner_fields(leaf) != authority['owner']
                or owner_fields(descriptor) != authority['owner']
                or path.resolve(strict=True) != path
                or parents(path.parent) != authority['parents']):
            raise ValueError('Original diagnostic marker descriptor/ancestry changed.')
        return descriptor.st_size
    row = {'stage': stage, 'monotonic': time.monotonic(), 'pid': os.getpid(),
           'observational_only': True, **fields}
    body = (json.dumps(row, sort_keys=True, allow_nan=False) + '\n').encode()
    if len(body) > 1024 or prove() + len(body) > MAX_BYTES:
        raise ValueError('Diagnostic marker budget exhausted.')
    if os.write(fd, body) != len(body):
        raise OSError('Incomplete diagnostic marker write.')
    prove()

def descriptor():
    return int(json.loads(os.environ['DJAI_PYIN_FULL_MARKER_AUTHORITY'])['fd'])


def reprove_interpreter():
    if os.environ.get('DJAI_PYIN_FULL_MARKER_AUTHORITY') != _ORIGINAL_AUTHORITY_TEXT:
        raise ValueError('Original interpreter authority changed; no rebaseline.')
    authority=json.loads(_ORIGINAL_AUTHORITY_TEXT)['interpreter']
    for row in authority['aliases']:
        p=Path(row['path']); s=p.lstat()
        fields=[s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
        if (not stat.S_ISLNK(s.st_mode) or fields!=row['physical']
                or os.readlink(p)!=row['target'] or parents(p.parent)!=row['parents']):
            raise ValueError('Original invoked interpreter alias changed.')
    if str(Path(authority['invoked_path']).resolve(strict=True)) != authority['resolved_path']:
        raise ValueError('Original interpreter alias resolves to another target.')
    row=authority['leaf'];p=Path(row['identity']['path']);s=p.lstat()
    fields=lambda item:[item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns]
    if (fields(s)!=row['physical'] or not stat.S_ISREG(s.st_mode)
            or parents(p.parent)!=row['parents']):raise ValueError('Original interpreter target changed.')
    with p.open('rb') as stream:
        if fields(os.fstat(stream.fileno()))!=row['physical']:raise ValueError('Interpreter descriptor changed.')
        body=stream.read(row['identity']['bytes']+1)
        if fields(os.fstat(stream.fileno()))!=row['physical']:raise ValueError('Interpreter descriptor changed during read.')
    if (len(body)!=row['identity']['bytes'] or hashlib.sha256(body).hexdigest()!=row['identity']['sha256']
            or fields(p.lstat())!=row['physical'] or parents(p.parent)!=row['parents']):
        raise ValueError('Original interpreter target proof failed.')


def reprove_librosa_sources():
    if os.environ.get('DJAI_PYIN_FULL_MARKER_AUTHORITY') != _ORIGINAL_AUTHORITY_TEXT:
        raise ValueError('Original diagnostic runtime authority changed.')
    for row in json.loads(_ORIGINAL_AUTHORITY_TEXT)['installed_librosa_sources']:
        p = Path(row['identity']['path']); original = row['physical']
        def fields(item):
            return [item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns]
        if (fields(p.lstat()) != original or p.resolve(strict=True) != p
                or not stat.S_ISREG(p.lstat().st_mode) or parents(p.parent) != row['parents']):
            raise ValueError('Original installed librosa source epoch changed.')
        with p.open('rb') as stream:
            if fields(os.fstat(stream.fileno())) != original: raise ValueError('Librosa descriptor changed.')
            body = stream.read(row['identity']['bytes']+1)
            if fields(os.fstat(stream.fileno())) != original: raise ValueError('Librosa descriptor changed during read.')
        if (len(body) != row['identity']['bytes'] or hashlib.sha256(body).hexdigest() != row['identity']['sha256']
                or fields(p.lstat()) != original or parents(p.parent) != row['parents']):
            raise ValueError('Original installed librosa source proof failed.')
