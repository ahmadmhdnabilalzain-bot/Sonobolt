"""One genuine baseline and full original-byte checks on every repeated audit.

Evaluation candidate only; no sealed-runtime integration. A verifier belongs to
one immutable original selection. File contents are never cached. Physical
stamps detect changes around a byte-reading phase, never replace byte proof.
"""
import json
import os
from pathlib import Path
import stat


MAX_JSON_BYTES = 16*1024**2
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


def _hash_original(contract,row):
    # An observer gets a separate expected dictionary; it cannot silently
    # rewrite the retained original row while supplying a different result.
    expected = {'bytes':row['bytes'],'sha256':row['sha256']}
    original = _json(expected)
    observed = contract._file(row['path'],expected)
    if _json(expected) != original or observed != row:
        raise ValueError('Original asset expectation changed during its byte read.')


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
            if _snapshot(rows) != authority['physical']:
                raise ValueError('An original physical asset/ancestor changed before byte verification.')
            _check_trees(authority['trees'])
            for row in rows:
                _hash_original(original_contract,row)
            _check_trees(authority['trees'])
            if (_snapshot(rows) != authority['physical']
                    or _json(selection) != original_selection
                    or self._selection != original_selection or self._authority != original_authority
                    or self._contract is not original_contract):
                raise ValueError('Original physical/tree/selection authority changed during byte verification.')
        except (OSError,KeyError,TypeError,AttributeError) as error:
            raise ValueError('Cannot verify the original selected dependencies: '+str(error)) from error
