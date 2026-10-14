"""Explicit mocked Git boundary; genuine full raw fixture bytes and physical files."""
import importlib.util
import os
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SHA = '3' * 40


@pytest.fixture
def subject():
    spec = importlib.util.spec_from_file_location('_literal_whitespace_subject', HERE / 'check_literal_whitespace.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def owned(tmp_path, subject):
    for name in subject.PATHS:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, path)
    return tmp_path


def diagnostic(subject, owned):
    name = subject.PATHS[0]
    raw = (owned / name).read_bytes()
    number, line = next((k, line) for k, line in enumerate(raw.split(b'\n'), 1) if line.endswith(b' '))
    return f'{name}:{number}: trailing whitespace.\n'.encode() + b'+' + line + b'\n'


def git_boundary(subject, owned, output=b'', code=0, error=b'', late=None):
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        assert kwargs['shell'] is False and kwargs['check'] is False and kwargs['timeout'] == 30
        if 'diff' in argv:
            assert argv[-2:] == [subject.BASELINE, SHA]
            assert '--check' in argv and '--no-ext-diff' in argv
            if late is not None:
                late()
            return SimpleNamespace(returncode=code, stdout=output, stderr=error)
        if 'rev-parse' in argv:
            data = (SHA + '\n').encode()
        elif 'cat-file' in argv:
            data = b'commit\n'
        elif 'merge-base' in argv:
            data = b''
        elif 'show' in argv:
            name = argv[-1].split(':', 1)[1]
            data = (owned / name).read_bytes()
        else:
            raise AssertionError(argv)
        return SimpleNamespace(returncode=0, stdout=data, stderr=b'')

    return run, calls


def test_exact_allowed_literal_preserves_raw_diagnostics(subject, owned):
    raw = diagnostic(subject, owned)
    run, calls = git_boundary(subject, owned, raw, 2)
    emitted = []
    assert subject.check(owned, SHA, run, lambda out, err: emitted.append((out, err))) == 1
    assert emitted == [(raw, b'')]
    assert sum('show' in args for args in calls) == 3


def test_empty_range_still_proves_all_three_originals(subject, owned):
    run, calls = git_boundary(subject, owned)
    assert subject.check(owned, SHA, run) == 0
    assert sum('show' in args for args in calls) == 3
    assert sum('rev-parse' in args for args in calls) == 2


def test_changed_literal_refuses_before_git(subject, owned):
    path = owned / subject.PATHS[0]
    raw = path.read_bytes()
    path.write_bytes(b'X' + raw[1:])
    run, calls = git_boundary(subject, owned)
    with pytest.raises(ValueError, match='literal fixture bytes changed'):
        subject.check(owned, SHA, run)
    assert calls == []


def test_unknown_source_warning_never_qualifies(subject, owned):
    raw = diagnostic(subject, owned).replace(subject.PATHS[0].encode(), b'src/djai/mix_job.py', 1)
    run, _ = git_boundary(subject, owned, raw, 2)
    with pytest.raises(ValueError, match='outside the exact three'):
        subject.check(owned, SHA, run)


def test_other_warning_kind_never_qualifies(subject, owned):
    raw = diagnostic(subject, owned).replace(b'trailing whitespace.', b'new blank line at EOF.')
    run, _ = git_boundary(subject, owned, raw, 2)
    with pytest.raises(ValueError, match='Unexpected whitespace warning kind'):
        subject.check(owned, SHA, run)


def test_malformed_diagnostics_refused(subject, owned):
    raw = diagnostic(subject, owned).split(b'\n', 1)[0] + b'\n'
    run, _ = git_boundary(subject, owned, raw, 2)
    with pytest.raises(ValueError, match='Malformed'):
        subject.check(owned, SHA, run)


def test_upstream_git_failure_preserves_raw_reason(subject, owned):
    run, _ = git_boundary(subject, owned, b'', 128, b'fatal: deliberate TEST upstream failure\n')
    emitted = []
    with pytest.raises(ValueError, match='stderr'):
        subject.check(owned, SHA, run, lambda out, err: emitted.append((out, err)))
    assert emitted == [(b'', b'fatal: deliberate TEST upstream failure\n')]


def test_late_literal_mutation_refuses_after_allowed_diagnostics(subject, owned):
    path = owned / subject.PATHS[0]
    raw = path.read_bytes()
    run, _ = git_boundary(subject, owned, diagnostic(subject, owned), 2,
                          late=lambda: path.write_bytes(b'X' + raw[1:]))
    with pytest.raises(ValueError, match='literal fixture bytes changed'):
        subject.check(owned, SHA, run)


def test_byte_identical_atomic_replacement_refuses(subject, owned):
    path = owned / subject.PATHS[0]
    replacement = path.with_name('foreign-replacement.xml')
    replacement.write_bytes(path.read_bytes())
    run, _ = git_boundary(subject, owned, diagnostic(subject, owned), 2,
                          late=lambda: os.replace(replacement, path))
    with pytest.raises(ValueError, match='changed during the complete check'):
        subject.check(owned, SHA, run)


def test_valid_header_with_forged_line_payload_refuses(subject, owned):
    raw = diagnostic(subject, owned)
    raw = raw.split(b'\n', 1)[0] + b'\n+forged unchanged-looking TEST line \n'
    run, _ = git_boundary(subject, owned, raw, 2)
    with pytest.raises(ValueError, match='does not quote its exact original'):
        subject.check(owned, SHA, run)
