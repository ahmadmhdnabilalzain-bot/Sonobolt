"""Finite stdlib replay controls; no project, model, renderer or Docker imports."""
import hashlib
import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


@pytest.fixture
def subject():
    path = HERE/'prepare_ci.py'
    spec = importlib.util.spec_from_file_location('adjacent_ci_explicit_test_only', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pin(path, body):
    return {'path': path, 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def recipe(tmp_path, body):
    source = tmp_path/'published/receipt.json'
    source.parent.mkdir()
    source.write_bytes(body)
    return [{**pin('.runtime/guard/result.json', body), 'publication_path': 'published/receipt.json'}]


def test_literal_historical_physical_fields_are_replayed_without_rebasing(subject, tmp_path):
    body = b'{"physical":[991,887,"historical-Linux-only"],"status":"complete"}\n'
    rows = recipe(tmp_path, body)
    originals, emitted = subject.replay(tmp_path.resolve(), rows)
    assert (tmp_path/'.runtime/guard/result.json').read_bytes() == body
    assert (tmp_path/'published/receipt.json').read_bytes() == body
    assert emitted[0]['physical'][0:2] != (991, 887)
    subject.reprove(originals + emitted)


def test_changed_existing_alias_is_refused_and_never_overwritten(subject, tmp_path):
    rows = recipe(tmp_path, b'original')
    target = tmp_path/'.runtime/guard/result.json'
    target.parent.mkdir(parents=True)
    target.write_bytes(b'changed!')
    with pytest.raises(ValueError, match='Original bytes'):
        subject.replay(tmp_path.resolve(), rows)
    assert target.read_bytes() == b'changed!'


def test_original_row_contradiction_rejected_before_leaf_open(subject, tmp_path, monkeypatch):
    row = {**pin('.runtime/a.json', b'a'), 'publication_path': 'published/a.json', 'physical': [1, 2]}
    def forbidden(*args):
        raise AssertionError('must reject before any filesystem authority read')
    monkeypatch.setattr(subject, 'read_original', forbidden)
    with pytest.raises(ValueError, match='Contradictory original declarations'):
        subject.replay(tmp_path.resolve(), [row, {**row, 'physical': [1, 3]}])


@pytest.mark.parametrize('path', ['../outside', '/absolute', 'a/../b', 'a\\b'])
def test_replay_path_escape_refused(subject, tmp_path, path):
    with pytest.raises(ValueError):
        subject.relative(tmp_path.resolve(), path)


def test_existing_exact_alias_keeps_original_identity_and_late_change_refuses(subject, tmp_path):
    rows = recipe(tmp_path, b'original')
    _, first = subject.replay(tmp_path.resolve(), rows)
    _, second = subject.replay(tmp_path.resolve(), rows)
    assert first == second
    target = tmp_path/'.runtime/guard/result.json'
    target.write_bytes(b'mutation')
    with pytest.raises(ValueError, match='Original bytes'):
        subject.reprove(first)


def test_publication_readback_failure_preserves_independent_replacement(subject, tmp_path, monkeypatch):
    target = tmp_path/'owned.json'
    real_fsync = subject.os.fsync
    replaced = []
    def replace_after_write(descriptor):
        real_fsync(descriptor)
        replacement = tmp_path/'foreign.json'
        replacement.write_bytes(b'foreign')
        replacement.replace(target)
        replaced.append(True)
    monkeypatch.setattr(subject.os, 'fsync', replace_after_write)
    with pytest.raises(ValueError):
        subject.write_exclusive(target, b'owned')
    assert replaced == [True]
    assert target.read_bytes() == b'foreign'


def test_publication_collision_preserves_foreign_leaf(subject, tmp_path):
    target = tmp_path/'occupied.json'
    target.write_bytes(b'foreign')
    with pytest.raises(FileExistsError):
        subject.write_exclusive(target, b'new')
    assert target.read_bytes() == b'foreign'
