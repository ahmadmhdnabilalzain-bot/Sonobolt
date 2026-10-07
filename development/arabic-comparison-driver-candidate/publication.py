"""Exact publication helper bodies copied from the verified existing evaluator."""
import hashlib
import json
import os
from pathlib import Path
import stat

def save(path, value):
    staging = path.with_name(path.name+'.tmp')
    staging.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    staging.replace(path)


def _physical(path):
    path = Path(os.path.abspath(path))
    if path.resolve() != path:
        raise ValueError('Evaluation authority path is aliased.')
    for item in (path, *path.parents):
        details = item.lstat()
        if stat.S_ISLNK(details.st_mode) or getattr(details, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Evaluation authority path is linked.')
        if item == path and not stat.S_ISREG(details.st_mode):
            raise ValueError('Evaluation authority must be a regular file.')
        if item != path and not stat.S_ISDIR(details.st_mode):
            raise ValueError('Evaluation authority ancestor is not a directory.')
    return path


def _stamp(details):
    return (details.st_dev, details.st_ino, details.st_size,
            details.st_mtime_ns, details.st_ctime_ns)


def _identity(path, expected_sha256=None, expected_bytes=None):
    """Read exact original bytes without a callback or an unbounded buffer."""
    path = _physical(path)
    before = path.stat()
    if expected_bytes is not None and before.st_size != expected_bytes:
        raise ValueError('Evaluation authority byte count changed: '+str(path))
    digest, size = hashlib.sha256(), 0
    with path.open('rb') as stream:
        if _stamp(os.fstat(stream.fileno())) != _stamp(before):
            raise ValueError('Evaluation authority changed before its read.')
        for block in iter(lambda: stream.read(1024**2), b''):
            size += len(block)
            if size > before.st_size:
                raise ValueError('Evaluation authority grew during its bounded read.')
            digest.update(block)
        if _stamp(os.fstat(stream.fileno())) != _stamp(before):
            raise ValueError('Evaluation authority changed during its read.')
    if size != before.st_size or _stamp(_physical(path).stat()) != _stamp(before):
        raise ValueError('Evaluation authority physical identity changed.')
    observed = digest.hexdigest()
    if expected_sha256 is not None and observed != expected_sha256:
        raise ValueError('Evaluation authority SHA-256 changed: '+str(path))
    return {'path':str(path), 'bytes':size, 'sha256':observed}


def _read_bound_json(path, expected_sha256=None, expected_bytes=None):
    """Bind the parsed buffer itself to the original retained artifact hash."""
    path = _physical(path)
    limit = 16*1024**2
    if path.stat().st_size > limit:
        raise ValueError('Evaluation JSON exceeds its fixed read budget.')
    with path.open('rb') as stream:
        raw = stream.read(limit+1)
    if len(raw) > limit or (expected_bytes is not None and len(raw) != expected_bytes):
        raise ValueError('Evaluation JSON byte count differs.')
    observed = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and observed != expected_sha256:
        raise ValueError('Parsed evaluation JSON differs from the retained artifact identity.')
    def invalid(value):
        raise ValueError('Nonfinite evaluation JSON: '+value)
    value = json.loads(raw.decode('utf-8'), parse_constant=invalid)
    if not isinstance(value, dict):
        raise ValueError('Evaluation receipt must be a finite JSON object.')
    identity = _identity(path, observed, len(raw))
    return value, identity


def _save_bound(path, value):
    """Audit the actual writer against intended bytes, not a fresh identity."""
    raw = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False).encode('utf-8')
    expected = hashlib.sha256(raw).hexdigest()
    save(path, value)
    saved, identity = _read_bound_json(path, expected, len(raw))
    if saved != value:
        raise ValueError('Published evaluation document differs from the intended result.')
    return identity
