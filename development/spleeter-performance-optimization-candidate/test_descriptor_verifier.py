"""Actual tiny-file baseline and public-repeat contracts; no numerical runtime.

The RED subject is an exact copy of the earned 964154 verifier. Observers wrap
real I/O and either retain its result or introduce one explicit filesystem fault.
They do not replace SHA, physical membership, schema or baseline verification.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import sys
from types import SimpleNamespace

import pytest


HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent/'spleeter-runtime-candidate'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixtures = load('_descriptor_external_fixtures', ORIGINAL/'test_external_assets.py')


@pytest.fixture
def case(tmp_path):
    model, runtime, _, assets = fixtures.installed(tmp_path)
    code = tmp_path/'private-code'; code.mkdir()
    for name in ('runtime_candidate.py', 'external_contract.py'):
        shutil.copyfile(ORIGINAL/name, code/name)
    shutil.copyfile(HERE/'selection_verifier_candidate.py', code/'selection_verifier_candidate.py')
    contract = load('_descriptor_original_contract', code/'runtime_candidate.py')
    candidate = load('_descriptor_candidate', code/'selection_verifier_candidate.py')
    return SimpleNamespace(model=model, runtime=runtime, assets=assets, code=code,
        contract=contract, candidate=candidate,
        selected=contract.installed_selection(model, runtime), fired=False)


def verifier(case):
    return case.candidate.FrozenSelectionVerifier(case.selected, contract=case.contract)


def target(case, role):
    return {'weights':case.model/'model.data-00000-of-00001',
        'runtime':case.runtime/'package-code.py',
        'external':Path(case.assets[1]['path']),
        'receipt':case.runtime/'runtime-manifest.json',
        'helper':case.code/'selection_verifier_candidate.py'}[role]


def changed_same_size_mtime(path):
    before = path.stat(); raw = path.read_bytes(); assert raw
    path.write_bytes(bytes([raw[0]^1])+raw[1:])
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))


def add_runtime_file(case, relative, raw):
    path = case.runtime/relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    receipt_path = case.runtime/'runtime-manifest.json'
    receipt = json.loads(receipt_path.read_bytes())
    receipt['files'][relative] = fixtures.fixture.identity(path)
    fixtures.fixture.write(receipt_path, receipt)
    case.selected = case.contract.installed_selection(case.model, case.runtime)


class IOObserver:
    """Observe actual legacy stream or new descriptor I/O, never fake its bytes."""
    def __init__(self, monkeypatch):
        self.original_path_open = Path.open
        self.original_open, self.original_read, self.original_close = os.open, os.read, os.close
        self.opened, self.read_sizes, self.leaf_handles = Counter(), Counter(), []
        self.fds, self.max_live, self.directory_opens = {}, 0, 0
        self.before_open = self.after_open = self.after_read = None
        self.busy = False
        def observed_path_open(path, *args, **kwargs):
            return self._path_open(path, *args, **kwargs)
        monkeypatch.setattr(Path, 'open', observed_path_open)
        monkeypatch.setattr(os, 'open', self._open)
        monkeypatch.setattr(os, 'read', self._read)
        monkeypatch.setattr(os, 'close', self._close)

    def callback(self, function, *args):
        if function is None or self.busy: return
        self.busy = True
        try: function(*args)
        finally: self.busy = False

    def record(self, path, fd, flags=None, relative=False):
        details = os.fstat(fd)
        if stat.S_ISREG(details.st_mode):
            self.opened[path] += 1
            self.leaf_handles.append((path, details.st_dev, details.st_ino, flags, relative))

    def _path_open(self, path, *args, **kwargs):
        mode = args[0] if args else kwargs.get('mode', 'r')
        if self.busy or mode != 'rb': return self.original_path_open(path, *args, **kwargs)
        name = str(Path(path))
        self.callback(self.before_open, name)
        stream = self.original_path_open(path, *args, **kwargs)
        self.record(name, stream.fileno())
        self.callback(self.after_open, name)
        observer = self
        class ObservedStream:
            def __enter__(self): return self
            def __exit__(self, *exc): return stream.__exit__(*exc)
            def __getattr__(self, key): return getattr(stream, key)
            def read(self, size=-1):
                raw = stream.read(size)
                observer.read_sizes[name] += len(raw)
                observer.callback(observer.after_read, name, raw)
                return raw
        return ObservedStream()

    def _open(self, path, flags, mode=0o777, *, dir_fd=None):
        if self.busy: return self.original_open(path, flags, mode, dir_fd=dir_fd)
        base = Path(os.readlink('/proc/self/fd/'+str(dir_fd))) if dir_fd is not None else Path.cwd()
        name = str(Path(path) if Path(path).is_absolute() else base/Path(path))
        self.callback(self.before_open, name)
        fd = self.original_open(path, flags, mode, dir_fd=dir_fd)
        self.fds[fd] = name
        self.max_live = max(self.max_live, len(self.fds))
        if stat.S_ISDIR(os.fstat(fd).st_mode): self.directory_opens += 1
        self.record(name, fd, flags, dir_fd is not None)
        self.callback(self.after_open, name)
        return fd

    def _read(self, fd, size):
        raw = self.original_read(fd, size)
        if not self.busy and fd in self.fds:
            name = self.fds[fd]
            self.read_sizes[name] += len(raw)
            self.callback(self.after_read, name, raw)
        return raw

    def _close(self, fd):
        try: return self.original_close(fd)
        finally: self.fds.pop(fd, None)


def test_equal_independent_selection_and_genuine_schema_baseline(case, monkeypatch):
    calls = []; original = case.contract.installed_selection
    def observed(*args, **kwargs):
        calls.append(1); return original(*args, **kwargs)
    monkeypatch.setattr(case.contract, 'installed_selection', observed)
    context = verifier(case)
    assert context.assert_frozen(deepcopy(case.selected)) is None
    assert context.assert_frozen(deepcopy(case.selected)) is None
    assert calls == [1]


def test_repeat_avoids_original_per_asset_whole_ancestry_reconstruction(case):
    context = verifier(case); calls = Counter()
    wanted = {case.contract._file.__code__:'file', case.contract._path.__code__:'path'}
    old = sys.getprofile()
    def observe(frame, event, arg):
        if event == 'call' and frame.f_code in wanted: calls[wanted[frame.f_code]] += 1
    sys.setprofile(observe)
    try: context.assert_frozen(case.selected)
    finally: sys.setprofile(old)
    assert calls == {}, 'A repeat must not reconstruct each original full pathname twice.'


def test_each_repeat_reads_all_original_bytes_once_and_never_uses_cached_content(case, monkeypatch):
    add_runtime_file(case, 'large.bin', b'bounded-original-byte-proof\0'*(90*1024))
    add_runtime_file(case, 'empty.bin', b'')
    context = verifier(case)
    observer = IOObserver(monkeypatch)
    for _ in range(2): assert context.assert_frozen(deepcopy(case.selected)) is None
    for row in case.selected['local_assets']:
        assert observer.opened[row['path']] == 2
        assert observer.read_sizes[row['path']] == 2*row['bytes']
    assert observer.fds == {}


def test_full_byte_reads_use_original_leaf_handles_and_no_follow_relative_opens(case, monkeypatch):
    context = verifier(case); observer = IOObserver(monkeypatch)
    context.assert_frozen(case.selected)
    wanted = {row['path'] for row in case.selected['local_assets']}
    leaves = [row for row in observer.leaf_handles if row[0] in wanted]
    assert {row[0] for row in leaves} == wanted
    assert all(flags is not None and flags & os.O_NOFOLLOW and relative
               for _, _, _, flags, relative in leaves)
    assert observer.directory_opens > 0
    assert observer.fds == {}


def test_wide_inventory_has_bounded_descriptors_and_closes_them_after_every_repeat(case, monkeypatch):
    receipt_path = case.runtime/'runtime-manifest.json'
    receipt = json.loads(receipt_path.read_bytes())
    for index in range(40):
        relative = f'wide/{index:02}/member.bin'; path = case.runtime/relative
        path.parent.mkdir(parents=True); path.write_bytes(bytes([index]))
        receipt['files'][relative] = fixtures.fixture.identity(path)
    fixtures.fixture.write(receipt_path, receipt)
    case.selected = case.contract.installed_selection(case.model, case.runtime)
    context = verifier(case); observer = IOObserver(monkeypatch)
    for _ in range(3):
        context.assert_frozen(case.selected)
        assert observer.fds == {}
    assert observer.directory_opens > 0
    assert 1 < observer.max_live <= 18, 'At most 16 retained directory handles plus two in flight.'


@pytest.mark.parametrize('role', ['weights', 'runtime', 'external', 'receipt', 'helper'])
def test_original_size_and_mtime_do_not_hide_changed_bytes(case, role):
    context = verifier(case); changed_same_size_mtime(target(case, role))
    with pytest.raises((ValueError, OSError)): context.assert_frozen(case.selected)


@pytest.mark.parametrize('damage', ['missing-asset', 'forged-hash', 'unknown-field'])
def test_initial_forgery_still_fails_genuine_original_baseline(case, damage):
    selected = deepcopy(case.selected)
    if damage == 'missing-asset': selected['local_assets'].pop()
    elif damage == 'forged-hash': selected['local_assets'][0]['sha256'] = '0'*64
    else: selected['trusted'] = True
    with pytest.raises((ValueError, OSError)):
        case.candidate.FrozenSelectionVerifier(selected, contract=case.contract)


@pytest.mark.parametrize('role', ['weights', 'runtime', 'external'])
def test_equal_bytes_in_replacement_inode_are_not_the_original_asset(case, role):
    context = verifier(case); path = target(case, role); before = path.stat()
    other = path.with_name(path.name+'.new'); other.write_bytes(path.read_bytes())
    os.replace(other, path)
    assert (before.st_dev, before.st_ino) != (path.stat().st_dev, path.stat().st_ino)
    with pytest.raises((ValueError, OSError)): context.assert_frozen(case.selected)


@pytest.mark.parametrize('root', ['model', 'runtime'])
def test_new_tree_member_is_not_approved_by_unchanged_expected_hashes(case, root):
    context = verifier(case); (getattr(case, root)/'unrecorded.py').write_bytes(b'new')
    with pytest.raises((ValueError, OSError)): context.assert_frozen(case.selected)


@pytest.mark.parametrize('damage', ['earlier-bytes', 'earlier-aba', 'new-member',
                                     'helper', 'caller', 'private-selection', 'private-authority'])
def test_read_observer_cannot_rebase_or_change_prior_authorities(case, monkeypatch, damage):
    context = verifier(case); observer = IOObserver(monkeypatch)
    last = case.selected['local_assets'][-1]['path']
    def mutate(name, raw):
        if name != last or not raw or case.fired: return
        case.fired = True
        if damage in {'earlier-bytes', 'earlier-aba'}:
            path = case.model/'model.index'; before = path.stat(); original = path.read_bytes()
            changed_same_size_mtime(path)
            if damage == 'earlier-aba':
                path.write_bytes(original); os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        elif damage == 'new-member': (case.model/'late.py').write_bytes(b'late tree member')
        elif damage == 'helper': changed_same_size_mtime(target(case, 'helper'))
        elif damage == 'caller': case.selected['runtime']['device'] = 'cuda'
        elif damage == 'private-selection': context._selection += b' '
        else: context._authority += b' '
    observer.after_read = mutate
    with pytest.raises((ValueError, OSError)): context.assert_frozen(case.selected)
    assert case.fired
    assert observer.fds == {}


@pytest.mark.parametrize('boundary', ['leaf', 'ancestor'])
def test_transient_alias_is_never_opened_even_if_path_is_restored_after_open(case, monkeypatch, boundary):
    context = verifier(case); path = target(case, 'runtime'); expected = path.stat()
    alternate = case.runtime.parent/'untrusted-alternate'; alternate.mkdir()
    (alternate/path.name).write_bytes(path.read_bytes())
    moved = (path if boundary == 'leaf' else case.runtime).with_name('temporarily-original')
    subject = path if boundary == 'leaf' else case.runtime
    replacement = alternate/path.name if boundary == 'leaf' else alternate
    observer = IOObserver(monkeypatch)
    def restore():
        if subject.is_symlink(): subject.unlink(); moved.rename(subject)
    def before(name):
        if name != str(path) or case.fired: return
        case.fired = True; subject.rename(moved)
        subject.symlink_to(replacement, target_is_directory=boundary == 'ancestor')
    observer.before_open = before
    observer.after_open = lambda name: restore() if name == str(path) else None
    try:
        try: context.assert_frozen(case.selected)
        except (ValueError, OSError): pass
    finally: restore()
    assert case.fired
    opened = [row for row in observer.leaf_handles if row[0] == str(path)]
    assert all((dev, ino) == (expected.st_dev, expected.st_ino) for _, dev, ino, _, _ in opened), \
        'A rejected final audit still must not have followed the transient alias.'
    assert observer.fds == {}


def test_replacement_after_open_cannot_make_original_handle_publish_success(case, monkeypatch):
    context = verifier(case); path = target(case, 'runtime'); observer = IOObserver(monkeypatch)
    def replace(name, raw):
        if name != str(path) or not raw or case.fired: return
        case.fired = True
        other = path.with_name(path.name+'.new'); other.write_bytes(path.read_bytes())
        os.replace(other, path)
    observer.after_read = replace
    with pytest.raises((ValueError, OSError)): context.assert_frozen(case.selected)
    assert case.fired and observer.fds == {}


@pytest.mark.parametrize('failure_at', ['directory-open', 'file-open', 'file-read'])
def test_open_and_read_failure_close_owned_descriptors_without_masking_primary(case, monkeypatch, failure_at):
    context = verifier(case); observer = IOObserver(monkeypatch)
    failure = RuntimeError('specific descriptor I/O fault')
    original_open, original_read = observer.original_open, observer.original_read
    def broken_open(path, flags, mode=0o777, *, dir_fd=None):
        matching = (failure_at == 'directory-open' and flags & os.O_DIRECTORY
                    and observer.directory_opens >= 2)
        matching |= (failure_at == 'file-open' and not flags & os.O_DIRECTORY)
        if matching: case.fired = True; raise failure
        return original_open(path, flags, mode, dir_fd=dir_fd)
    def broken_read(fd, size):
        if failure_at == 'file-read': case.fired = True; raise failure
        return original_read(fd, size)
    observer.original_open, observer.original_read = broken_open, broken_read
    with pytest.raises(RuntimeError) as captured: context.assert_frozen(case.selected)
    assert captured.value is failure
    assert case.fired and observer.fds == {}


def test_a_genuinely_rebuilt_other_selection_cannot_reuse_the_original_context(case, tmp_path):
    context = verifier(case); other = tmp_path/'different'; other.mkdir()
    model, runtime, _, _ = fixtures.installed(other)
    selected = case.contract.installed_selection(model, runtime)
    with pytest.raises((ValueError, OSError)): context.assert_frozen(selected)
    assert case.candidate.FrozenSelectionVerifier(selected, contract=case.contract).assert_frozen(selected) is None


def test_numerical_libraries_are_never_imported_by_baseline_or_repeat(case, monkeypatch):
    import builtins
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split('.')[0] not in {'numpy', 'scipy', 'tensorflow', 'spleeter', 'torch', 'jax'}
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded)
    context = verifier(case)
    assert context.assert_frozen(case.selected) is None
