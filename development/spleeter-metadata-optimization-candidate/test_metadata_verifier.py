"""Ordered fresh metadata and real-byte gates on the genuine tiny installation.

The subject starts as exact 5d8 descriptor source. Only observation overhead may
change: no byte pass, observer boundary, initial schema or final snapshot drops.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil

import pytest


HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent/'spleeter-performance-optimization-candidate/test_descriptor_verifier.py'
assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == 'ac4dab7c382cffb76ad220742057bc9380adc30daa2bb30753bc8b70d8545807'
SPEC = importlib.util.spec_from_file_location('_frozen_descriptor_fixtures', FIXTURE)
frozen = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(frozen)


@pytest.fixture
def case(tmp_path):
    c = frozen.case.__wrapped__(tmp_path)
    path = c.code/'selection_verifier_candidate.py'
    shutil.copyfile(HERE/'selection_verifier_candidate.py', path)
    c.candidate = frozen.load('_fresh_metadata_candidate', path)
    return c


def context(c):
    return c.candidate.FrozenSelectionVerifier(c.selected, contract=c.contract)


def test_repeat_reuses_original_ancestor_keys_without_rebuilding_every_path_parent_chain(case, monkeypatch):
    verifier = context(case); original = Path.parents; seen = []
    def observe(path):
        seen.append(str(path)); return original.__get__(path, type(path))
    monkeypatch.setattr(Path, 'parents', property(observe))
    verifier.assert_frozen(case.selected)
    assert seen == [], 'Original immutable ancestor keys already exist; repeat must not derive every chain again.'


def test_exact_tree_walk_does_not_recreate_pathlib_recursive_glob_objects(case, monkeypatch):
    verifier = context(case); original = Path.rglob; seen = []
    def observe(path, pattern):
        seen.append((str(path), pattern)); return original(path, pattern)
    monkeypatch.setattr(Path, 'rglob', observe)
    verifier.assert_frozen(case.selected)
    assert seen == [], 'Fresh scandir membership should not recreate pathlib rglob results per boundary.'


def test_every_original_file_and_ancestor_is_freshly_observed_on_both_sides_of_all_bytes(case, monkeypatch):
    verifier = context(case)
    files = {Path(row['path']) for row in case.selected['local_assets']}
    files.update(case.code/name for name in ('selection_verifier_candidate.py','runtime_candidate.py','external_contract.py'))
    required = {str(path) for path in files}
    required.update(str(parent) for path in files for parent in path.parents)
    events = []; io = frozen.IOObserver(monkeypatch)
    io.after_read = lambda name, raw: events.append(('bytes', name, len(raw)))
    original_lstat, original_stat = os.lstat, os.stat
    def full_path(path, kwargs):
        path = Path(path)
        if not path.is_absolute() and kwargs.get('dir_fd') is not None:
            path = Path(os.readlink('/proc/self/fd/'+str(kwargs['dir_fd'])))/path
        return str(path)
    def lstat(path, *args, **kwargs):
        result = original_lstat(path, *args, **kwargs)
        events.append(('metadata', full_path(path, kwargs)))
        return result
    def stat(path, *args, **kwargs):
        result = original_stat(path, *args, **kwargs)
        if kwargs.get('follow_symlinks') is False:
            events.append(('metadata', full_path(path, kwargs)))
        return result
    monkeypatch.setattr(os, 'lstat', lstat); monkeypatch.setattr(os, 'stat', stat)
    verifier.assert_frozen(case.selected)
    positions = [i for i, event in enumerate(events) if event[0] == 'bytes']
    assert positions
    before = {row[1] for row in events[:min(positions)] if row[0] == 'metadata'}
    after = {row[1] for row in events[max(positions)+1:] if row[0] == 'metadata'}
    assert required <= before
    assert required <= after
    assert io.fds == {}


def test_all_original_bytes_still_stream_once_per_repeat(case, monkeypatch):
    frozen.add_runtime_file(case, 'multi-chunk.bin', b'full-byte-proof\0'*(90*1024))
    verifier = context(case); io = frozen.IOObserver(monkeypatch)
    for _ in range(2): verifier.assert_frozen(deepcopy(case.selected))
    for row in case.selected['local_assets']:
        assert io.opened[row['path']] == 2
        assert io.read_sizes[row['path']] == 2*row['bytes']
    assert io.fds == {}


def damage(c, kind):
    if kind == 'earlier-file': frozen.changed_same_size_mtime(c.model/'model.index')
    elif kind == 'external': frozen.changed_same_size_mtime(Path(c.assets[1]['path']))
    elif kind == 'helper': frozen.changed_same_size_mtime(c.code/'selection_verifier_candidate.py')
    elif kind == 'parent':
        moved = c.model.with_name('original-model-moved')
        c.model.rename(moved); c.model.symlink_to(moved, target_is_directory=True)
    elif kind == 'extra-model': (c.model/'late-member.py').write_bytes(b'new unapproved member')
    elif kind == 'extra-runtime': (c.runtime/'late-member.py').write_bytes(b'new unapproved member')
    elif kind == 'caller': c.selected['runtime']['device'] = 'cuda'
    else: raise AssertionError(kind)


@pytest.mark.parametrize('kind', ['earlier-file','external','helper','parent','caller','private-authority'])
def test_post_tree_observer_cannot_change_earlier_authority_before_final_snapshot(case, monkeypatch, kind):
    verifier = context(case); io = frozen.IOObserver(monkeypatch)
    state = {'all_bytes':False}
    last = case.selected['local_assets'][-1]['path']
    def read(name, raw):
        if name == last: state['all_bytes'] = True
    io.after_read = read
    original = os.scandir
    def scan(path):
        iterator = original(path)
        class ObservedScan:
            def __enter__(self): return self
            def __exit__(self, *args): self.close()
            def __iter__(self): return self
            def __next__(self): return next(iterator)
            def close(self):
                iterator.close()
                if str(path) == str(case.runtime) and state['all_bytes'] and not case.fired:
                    case.fired = True
                    if kind == 'private-authority': verifier._authority += b' '
                    else: damage(case, kind)
        return ObservedScan()
    monkeypatch.setattr(os, 'scandir', scan)
    with pytest.raises((ValueError, OSError)): verifier.assert_frozen(case.selected)
    assert case.fired, 'Failure must follow the actual post-byte tree enumeration observer.'
    assert io.fds == {}


@pytest.mark.parametrize('kind', ['earlier-file','parent','helper','extra-model','extra-runtime','caller'])
def test_last_full_byte_read_mutations_still_reach_fresh_post_checks(case, monkeypatch, kind):
    verifier = context(case); io = frozen.IOObserver(monkeypatch)
    last = case.selected['local_assets'][-1]['path']
    def read(name, raw):
        if name == last and raw and not case.fired:
            case.fired = True; damage(case, kind)
    io.after_read = read
    with pytest.raises((ValueError, OSError)): verifier.assert_frozen(case.selected)
    assert case.fired and io.fds == {}


@pytest.mark.parametrize('kind', ['linked-file','linked-directory','fifo'])
def test_new_unsupported_member_is_rejected_without_following_it(case, monkeypatch, kind):
    verifier = context(case)
    member = case.runtime/'unsupported-member'
    if kind == 'linked-file': member.symlink_to(case.model/'model.index')
    elif kind == 'linked-directory': member.symlink_to(case.model, target_is_directory=True)
    else: os.mkfifo(member)
    original = os.scandir; observed = []
    def scan(path): observed.append(str(path)); return original(path)
    monkeypatch.setattr(os, 'scandir', scan)
    with pytest.raises((ValueError, OSError)): verifier.assert_frozen(case.selected)
    assert str(member) not in observed


def test_original_file_membership_semantics_allow_unselected_empty_directory(case):
    verifier = context(case)
    (case.runtime/'empty-unselected-directory').mkdir()
    assert verifier.assert_frozen(case.selected) is None


def test_original_schema_still_runs_once_and_no_metadata_shortcut_accepts_a_forgery(case, monkeypatch):
    original = case.contract.installed_selection; calls = []
    def observed(*args, **kwargs): calls.append(1); return original(*args, **kwargs)
    monkeypatch.setattr(case.contract, 'installed_selection', observed)
    verifier = context(case)
    verifier.assert_frozen(case.selected); verifier.assert_frozen(case.selected)
    assert calls == [1]
    fake = deepcopy(case.selected); fake['local_assets'][0]['sha256'] = '0'*64
    with pytest.raises(ValueError):
        case.candidate.FrozenSelectionVerifier(fake, contract=case.contract)
