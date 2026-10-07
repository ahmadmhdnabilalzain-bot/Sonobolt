"""Real JSON/temp/destination bytes; explicit Windows replacement contention.

The injected replacement errors model sharing/access contention, not an actual
Windows kernel. The native CI failure remains independent execution evidence.
"""
import errno
import importlib.util
import json
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location('djai._windows_atomic_candidate',
                                            Path(__file__).with_name('cache.py'))
subject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(subject)


def contention(code):
    error = PermissionError(errno.EACCES, 'explicit Windows replacement contention')
    error.winerror = code
    return error


def setup(tmp_path, monkeypatch, windows=True):
    destination = tmp_path/'result.json'
    original = b'{"old": true}\n'
    destination.write_bytes(original)
    calls, pauses = [], []
    replace = subject.os.replace
    monkeypatch.setattr(subject, '_WINDOWS_REPLACE', windows, raising=False)
    monkeypatch.setattr(subject, '_replace_sleep', pauses.append, raising=False)
    return destination, original, calls, pauses, replace


@pytest.mark.parametrize('code', [5, 32, 33])
def test_transient_windows_contention_preserves_atomic_publication(tmp_path, monkeypatch, code):
    path, original, calls, pauses, replace = setup(tmp_path, monkeypatch)
    def contested(source, target):
        calls.append(Path(source))
        assert path.read_bytes() == original
        assert json.loads(Path(source).read_text(encoding='utf-8')) == {'text': 'موسيقى', 'step': 2}
        if len(calls) < 3:
            raise contention(code)
        replace(source, target)
    monkeypatch.setattr(subject.os, 'replace', contested)
    subject.atomic_json(path, {'text': 'موسيقى', 'step': 2})
    assert len(calls) == 3 and len(set(calls)) == 1
    assert len(pauses) == 2 and 0 < sum(pauses) <= .2
    assert json.loads(path.read_text(encoding='utf-8')) == {'text': 'موسيقى', 'step': 2}
    assert set(tmp_path.iterdir()) == {path}


def test_persistent_windows_contention_fails_after_bounded_attempts(tmp_path, monkeypatch):
    path, original, calls, pauses, _ = setup(tmp_path, monkeypatch)
    errors = []
    def contested(source, target):
        calls.append(Path(source))
        error = contention(5); errors.append(error); raise error
    monkeypatch.setattr(subject.os, 'replace', contested)
    with pytest.raises(PermissionError) as caught:
        subject.atomic_json(path, {'new': True})
    assert 2 <= len(calls) <= 4 and len(set(calls)) == 1
    assert len(pauses) == len(calls)-1 and 0 < sum(pauses) <= .2
    assert caught.value is errors[-1]
    assert path.read_bytes() == original and set(tmp_path.iterdir()) == {path}


@pytest.mark.parametrize('windows,code', [(False, 5), (True, None), (True, 19)])
def test_other_permission_failures_do_not_retry_or_replace_original(tmp_path, monkeypatch, windows, code):
    path, original, calls, pauses, _ = setup(tmp_path, monkeypatch, windows)
    error = contention(code)
    def denied(source, target):
        calls.append(source); raise error
    monkeypatch.setattr(subject.os, 'replace', denied)
    with pytest.raises(PermissionError) as caught:
        subject.atomic_json(path, {'new': True})
    assert caught.value is error and len(calls) == 1 and pauses == []
    assert path.read_bytes() == original and set(tmp_path.iterdir()) == {path}


def test_non_permission_failure_preserves_original_without_retry(tmp_path, monkeypatch):
    path, original, calls, pauses, _ = setup(tmp_path, monkeypatch)
    error = OSError(errno.ENOSPC, 'explicit full filesystem')
    def full(source, target):
        calls.append(source); raise error
    monkeypatch.setattr(subject.os, 'replace', full)
    with pytest.raises(OSError) as caught:
        subject.atomic_json(path, {'new': True})
    assert caught.value is error and len(calls) == 1 and pauses == []
    assert path.read_bytes() == original and set(tmp_path.iterdir()) == {path}


def test_success_and_invalid_payload_keep_existing_atomic_contract(tmp_path, monkeypatch):
    path, original, _, pauses, _ = setup(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        subject.atomic_json(path, {'nonfinite': float('nan')})
    assert path.read_bytes() == original and set(tmp_path.iterdir()) == {path}
    subject.atomic_json(path, {'valid': 'أغنية'})
    assert json.loads(path.read_text(encoding='utf-8')) == {'valid': 'أغنية'}
    assert pauses == [] and set(tmp_path.iterdir()) == {path}
