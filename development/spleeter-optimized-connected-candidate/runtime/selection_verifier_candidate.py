"""One genuine baseline and full original-byte checks on every repeated audit.

Evaluation candidate only; no sealed-runtime integration. A verifier belongs to
one immutable original selection. File contents are never cached. Physical
stamps detect changes around a byte-reading phase, never replace byte proof.
"""
from collections import OrderedDict
import hashlib
import json
import os
from pathlib import Path
import stat
import sys


MAX_JSON_BYTES = 16*1024**2
MAX_DIRECTORY_HANDLES = 16
READ_BYTES = 1024**2
ORIGINAL_HELPERS = {
    'runtime_candidate.py': (21682,'d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef'),
    'external_contract.py': (5715,'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2'),
}


def _json(value):
    try:
        raw = json.dumps(value,sort_keys=True,ensure_ascii=False,
                         separators=(',',':'),allow_nan=False).encode('utf-8')
    except (ValueError,TypeError,UnicodeError) as error:
        raise ValueError('Expected a finite original selection.') from error
    if len(raw)>MAX_JSON_BYTES:
        raise ValueError('Original selection authority exceeds its fixed bound.')
    return raw


def _path(value):
    path = Path(value)
    if not path.is_absolute() or Path(os.path.abspath(path)) != path:
        raise ValueError('Original authority path must remain absolute and canonical.')
    return path


def _linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info,'st_file_attributes',0)&0x400)


def _snapshot(rows):
    """Inspect each distinct ancestor once; retain each original file stamp.

    All ancestors are checked, so no path-resolution shortcut can admit a link.
    The same snapshot is repeated after byte reads to catch a read observer's
    changes to earlier files/ancestors, including restored-size/mtime writes.
    Directory timestamps are omitted: unrelated sibling activity is not a
    selected dependency. Selected file membership is checked independently.
    """
    paths = [_path(row['path']) for row in rows]
    ancestors = sorted({parent for path in paths for parent in path.parents},key=str)
    directories = {}
    for path in ancestors:
        info = path.lstat()
        if _linked(info) or not stat.S_ISDIR(info.st_mode):
            raise ValueError('Original authority ancestor is linked or replaced.')
        directories[str(path)] = [info.st_dev,info.st_ino]
    files = []
    for path in paths:
        info = path.lstat()
        if _linked(info) or not stat.S_ISREG(info.st_mode):
            raise ValueError('Original authority is not an unlinked regular file.')
        files.append([info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns])
    return {'ancestors':directories,'files':files}


def _rows(selected, code):
    # Code is read first, before subsequent verifier calls. If it is also a
    # selected runtime asset, its one original byte read covers both roles.
    result,seen = [],{}
    for item in [*code,*selected['local_assets']]:
        row = {key:item[key] for key in ('path','bytes','sha256')}
        old = seen.get(row['path'])
        if old is not None and old != row:
            raise ValueError('Original source and asset authorities disagree.')
        if old is None:
            seen[row['path']] = row
            result.append(row)
    return result


def _trees(selected):
    result = {}
    for name in ('model_root','runtime_root'):
        root = _path(selected[name])
        result[str(root)] = sorted(_path(row['path']).relative_to(root).as_posix()
            for row in selected['local_assets'] if _path(row['path']).is_relative_to(root))
    return result


def _check_trees(expected):
    # Same file-membership/unsupported-member semantics as original _tree.
    for location,names in expected.items():
        root = _path(location)
        info = root.lstat()
        if _linked(info) or not stat.S_ISDIR(info.st_mode):
            raise ValueError('Original installation root is not physical.')
        found = set()
        for path in root.rglob('*'):
            info = path.lstat()
            if _linked(info):
                raise ValueError('Installation contains a linked member.')
            if stat.S_ISREG(info.st_mode):
                found.add(path.relative_to(root).as_posix())
            elif not stat.S_ISDIR(info.st_mode):
                raise ValueError('Installation contains an unsupported member.')
        if found != set(names):
            raise ValueError('Original installation file membership changed.')


def _snapshot_original_paths(rows, ancestors):
    """Fresh metadata at original paths, without rebuilding their topology.

    The genuine baseline already validated and retained these canonical path
    strings. Only that immutable index is reused; every observation is a new
    no-follow stat. File contents still require the subsequent full byte pass.
    """
    directories = {}
    for path in ancestors:
        info = os.lstat(path)
        if _linked(info) or not stat.S_ISDIR(info.st_mode):
            raise ValueError('Original authority ancestor is linked or replaced.')
        directories[path] = [info.st_dev, info.st_ino]
    files = []
    for row in rows:
        info = os.lstat(row['path'])
        if _linked(info) or not stat.S_ISREG(info.st_mode):
            raise ValueError('Original authority is not an unlinked regular file.')
        files.append([info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns])
    return {'ancestors':directories, 'files':files}


def _check_trees_scandir(expected):
    """Complete original file membership with fresh no-follow member metadata."""
    for location, names in expected.items():
        pending = [(location, '')]
        found = set()
        while pending:
            current, prefix = pending.pop()
            info = os.lstat(current)
            if _linked(info) or not stat.S_ISDIR(info.st_mode):
                raise ValueError('Original installation directory is not physical.')
            with os.scandir(current) as entries:
                for entry in entries:
                    # Do not substitute DirEntry's cached type/stat for this
                    # boundary's fresh observation of the actual member.
                    info = os.lstat(entry.path)
                    if _linked(info):
                        raise ValueError('Installation contains a linked member.')
                    name = prefix+entry.name
                    if stat.S_ISREG(info.st_mode):
                        found.add(name)
                    elif stat.S_ISDIR(info.st_mode):
                        pending.append((entry.path, name+'/'))
                    else:
                        raise ValueError('Installation contains an unsupported member.')
        if found != set(names):
            raise ValueError('Original installation file membership changed.')


def _hash_original(contract,row):
    # An observer gets a separate expected dictionary; it cannot silently
    # rewrite the retained original row while supplying a different result.
    expected = {'bytes':row['bytes'],'sha256':row['sha256']}
    original = _json(expected)
    observed = contract._file(row['path'],expected)
    if _json(expected) != original or observed != row:
        raise ValueError('Original asset expectation changed during its byte read.')


def _descriptor_hashes(rows, physical):
    """Read every original byte through original, bounded physical handles.

    This is Linux-only. Directory handles live for one audit and cache no file
    contents. The surrounding original snapshots and exact trees remain in the
    caller; descriptor-relative opens cannot follow a replaced parent pathname.
    """
    if sys.platform != 'linux' or any(not hasattr(os, name) for name in
            ('O_DIRECTORY', 'O_NOFOLLOW', 'O_CLOEXEC', 'O_NONBLOCK')):
        raise ValueError('The reviewed Linux descriptor primitives are required.')
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    directories, owned = OrderedDict(), set()
    primary = None

    def close(fd):
        try:
            os.close(fd)
        finally:
            # Linux close releases the descriptor even when reporting a late
            # error. Do not retry a descriptor number potentially reused by an
            # observer. Any close error still makes this audit fail.
            owned.discard(fd)

    def check_directory(fd, path):
        details = os.fstat(fd)
        if (not stat.S_ISDIR(details.st_mode)
                or [details.st_dev, details.st_ino] != physical['ancestors'][str(path)]):
            raise ValueError('Opened directory differs from the original physical ancestor.')

    def directory(path):
        key = str(path)
        if key in directories:
            fd = directories.pop(key)
            directories[key] = fd
            check_directory(fd, path)
            return fd
        if path == path.parent:
            fd = os.open(key, directory_flags)
        else:
            parent = directory(path.parent)
            fd = os.open(path.name, directory_flags, dir_fd=parent)
        owned.add(fd)
        check_directory(fd, path)
        if len(directories) == MAX_DIRECTORY_HANDLES:
            _, old = directories.popitem(last=False)
            close(old)
        directories[key] = fd
        return fd

    def check_leaf(details, expected):
        actual = [details.st_dev, details.st_ino, details.st_size,
                  details.st_mtime_ns, details.st_ctime_ns]
        if _linked(details) or not stat.S_ISREG(details.st_mode) or actual != expected:
            raise ValueError('Opened leaf differs from the original physical file.')

    try:
        for row, expected in zip(rows, physical['files'], strict=True):
            path = _path(row['path'])
            parent = directory(path.parent)
            fd = os.open(path.name, file_flags, dir_fd=parent)
            owned.add(fd)
            leaf_complete = False
            try:
                check_leaf(os.fstat(fd), expected)
                check_leaf(os.stat(path.name, dir_fd=parent, follow_symlinks=False), expected)
                digest, size = hashlib.sha256(), 0
                while True:
                    # The extra byte distinguishes exact EOF from a growing
                    # file without ever allocating an unbounded read buffer.
                    chunk = os.read(fd, min(READ_BYTES, row['bytes']-size+1))
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > row['bytes']:
                        raise ValueError('Original file grew beyond its frozen byte count.')
                    digest.update(chunk)
                check_leaf(os.fstat(fd), expected)
                check_directory(parent, path.parent)
                check_leaf(os.stat(path.name, dir_fd=parent, follow_symlinks=False), expected)
                if size != row['bytes'] or digest.hexdigest() != row['sha256']:
                    raise ValueError('Original file bytes differ from the frozen SHA-256.')
                leaf_complete = True
            finally:
                # Defer close to the common cleanup when a read is already
                # failing, so a secondary close failure cannot mask it.
                if leaf_complete:
                    close(fd)
    except BaseException as error:
        primary = error
        raise
    finally:
        failures = []
        for fd in tuple(owned):
            try:
                close(fd)
            except BaseException as error:
                failures.append(error)
        if failures:
            if primary is not None:
                if hasattr(primary, 'add_note'):
                    for error in failures:
                        primary.add_note('Owned descriptor cleanup failed: '+str(error))
            else:
                raise failures[0]


class FrozenSelectionVerifier:
    __slots__ = ('_contract','_selection','_authority')

    def __init__(self, selection, *, contract):
        try:
            original = _json(selection)
            selected = json.loads(original)
            code = []
            for path in (Path(__file__),Path(contract.__file__),Path(contract._EXTERNAL.__file__)):
                wanted = ORIGINAL_HELPERS.get(path.name)
                expected = None if wanted is None else {'bytes':wanted[0],'sha256':wanted[1]}
                row = contract._file(path,expected)
                if wanted is not None and (row['bytes'],row['sha256']) != wanted:
                    raise ValueError('Baseline helper differs from the reviewed original verifier.')
                code.append(row)
            rows = _rows(selected,code)
            physical = _snapshot(rows)
            trees = _trees(selected)
            # The only full schema reconstruction in this object's lifecycle.
            # This remains the genuine original verifier, not a cached receipt.
            contract.assert_frozen(selection)
            if _json(selection) != original:
                raise ValueError('Caller rebased selection during the genuine baseline check.')
            for row in code:
                _hash_original(contract,row)
            _check_trees(trees)
            if _snapshot(rows) != physical or _json(selection) != original:
                raise ValueError('Original baseline physical/code/selection authority changed.')
            self._contract = contract
            self._selection = original
            self._authority = _json({'code':code,'physical':physical,'trees':trees})
        except (OSError,KeyError,TypeError,AttributeError) as error:
            raise ValueError('Cannot establish the original selection baseline: '+str(error)) from error

    def assert_frozen(self, selection):
        """Hash all original assets once, with original identities on both sides."""
        try:
            original_selection,original_authority = self._selection,self._authority
            original_contract = self._contract
            if _json(selection) != original_selection:
                raise ValueError('A changed selection requires its own genuine baseline.')
            selected = json.loads(original_selection)
            authority = json.loads(original_authority)
            rows = _rows(selected,authority['code'])
            if _snapshot_original_paths(rows,authority['physical']['ancestors']) != authority['physical']:
                raise ValueError('An original physical asset/ancestor changed before byte verification.')
            _check_trees_scandir(authority['trees'])
            _descriptor_hashes(rows,authority['physical'])
            _check_trees_scandir(authority['trees'])
            if (_snapshot_original_paths(rows,authority['physical']['ancestors']) != authority['physical']
                    or _json(selection) != original_selection
                    or self._selection != original_selection or self._authority != original_authority
                    or self._contract is not original_contract):
                raise ValueError('Original physical/tree/selection authority changed during byte verification.')
        except (OSError,KeyError,TypeError,AttributeError) as error:
            raise ValueError('Cannot verify the original selected dependencies: '+str(error)) from error
