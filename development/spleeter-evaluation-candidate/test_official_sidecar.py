"""Exact observed publisher-sidecar compatibility RED; no model acquisition.

The 176-byte payload is data retained by the parent's hash-verified read-only
official archive inventory. Parser cases use tiny synthetic checkpoint members
and explicitly exercise a trusted post-verification flag. Installer wiring spies
are not evidence that a tiny fixture is the authentic 146MB publisher archive.
"""
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile

import pytest


FIXTURE_SPEC = importlib.util.spec_from_file_location('spleeter_sidecar_fixture',
                                                    Path(__file__).with_name('test_acquire.py'))
fixtures = importlib.util.module_from_spec(FIXTURE_SPEC)
sys.modules[FIXTURE_SPEC.name] = fixtures
FIXTURE_SPEC.loader.exec_module(fixtures)
subject = fixtures.subject

SIDECAR_NAME = './._checkpoint'
SIDECAR_SHA = '1fc5679ab90cd6e07975eed56c55571531149277999dc80158cc394ce7141bb2'
SIDECAR = bytes.fromhex(
    '00051607000200004d6163204f5320582020202020202020000200000009000000320000007e0000'
    '0002000000b000000000000000000000000000000000000000000000000000000000000000000000'
    '000000004154545200000000000000b0000000a00000001000000000000000000000000000000001'
    '000000a00000001000001a636f6d2e6170706c652e6c617374757365646461746523505300000000'
    '8c70b15d00000000e6b0e81400000000'
)
DISCARD = {'name': SIDECAR_NAME, 'bytes': 176, 'sha256': SIDECAR_SHA,
           'reason': 'verified_official_macos_metadata_sidecar'}


def parse(tmp_path, entries, *, trailing=b''):
    expanded = tmp_path/'input.tar'
    expanded.write_bytes(gzip.decompress(fixtures.archive(entries))+trailing)
    stage = tmp_path/'stage'; stage.mkdir()
    discarded = []
    files = subject._extract(expanded, stage, 512*1024,
                             official_archive_verified=True, discarded_members=discarded)
    return stage, files, discarded


def test_observed_publisher_sidecar_fixture_identity_is_exact():
    assert len(SIDECAR) == 176
    assert hashlib.sha256(SIDECAR).hexdigest() == SIDECAR_SHA


def test_verified_official_parser_discards_exact_sidecar_without_writing_it(tmp_path):
    stage, files, discarded = parse(tmp_path, [(SIDECAR_NAME, SIDECAR), *fixtures.FILES.items()])
    assert discarded == [DISCARD]
    assert set(files) == set(fixtures.FILES)
    assert {p.name for p in stage.iterdir()} == set(fixtures.FILES)
    for name, expected in fixtures.FILES.items():
        assert (stage/name).read_bytes() == expected
    assert not (stage/'._checkpoint').exists()


def test_generic_archive_still_rejects_even_the_exact_observed_sidecar(tmp_path):
    data = fixtures.archive([(SIDECAR_NAME, SIDECAR), *fixtures.FILES.items()])
    with pytest.raises(ValueError, match='archive'):
        subject.install_archive(io.BytesIO(data), tmp_path/'installed', spec=fixtures.spec_for(data))
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('name', ['._checkpoint', '././._checkpoint', '../._checkpoint'])
def test_verified_flag_does_not_allow_sidecar_name_aliases(tmp_path, name):
    with pytest.raises(ValueError):
        parse(tmp_path, [(name, SIDECAR), *fixtures.FILES.items()])


@pytest.mark.parametrize('kind', [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.DIRTYPE])
def test_verified_flag_does_not_allow_nonregular_sidecar(tmp_path, kind):
    info = tarfile.TarInfo(SIDECAR_NAME); info.type = kind; info.linkname = '../unrelated'
    (tmp_path/'unrelated').write_bytes(b'preserve unrelated target')
    with pytest.raises(ValueError):
        parse(tmp_path, [(info, b''), *fixtures.FILES.items()])
    assert (tmp_path/'unrelated').read_bytes() == b'preserve unrelated target'


@pytest.mark.parametrize('payload', [SIDECAR[:-1], SIDECAR+b'\x00', bytes([SIDECAR[0] ^ 1])+SIDECAR[1:]])
def test_verified_flag_does_not_allow_wrong_sidecar_size_or_digest(tmp_path, payload):
    with pytest.raises(ValueError):
        parse(tmp_path, [(SIDECAR_NAME, payload), *fixtures.FILES.items()])


@pytest.mark.parametrize('duplicate', ['sidecar', 'model'])
def test_verified_official_parser_rejects_duplicate_members(tmp_path, duplicate):
    repeated = (SIDECAR_NAME, SIDECAR) if duplicate == 'sidecar' else ('model.index', fixtures.FILES['model.index'])
    with pytest.raises(ValueError):
        parse(tmp_path, [(SIDECAR_NAME, SIDECAR), *fixtures.FILES.items(), repeated])


def test_verified_official_parser_keeps_model_paths_strictly_flat(tmp_path):
    entries = [(SIDECAR_NAME, SIDECAR), *[(('./'+name if name == 'model.index' else name), data)
               for name, data in fixtures.FILES.items()]]
    with pytest.raises(ValueError):
        parse(tmp_path, entries)


@pytest.mark.parametrize('trailing', [b'hidden nonzero tail',
                                    gzip.decompress(fixtures.archive([(SIDECAR_NAME, SIDECAR)]))])
def test_official_sidecar_exception_does_not_bypass_strict_tar_tail(tmp_path, trailing):
    with pytest.raises(ValueError):
        parse(tmp_path, [(SIDECAR_NAME, SIDECAR), *fixtures.FILES.items()], trailing=trailing)


@pytest.mark.parametrize('official', [False, True])
def test_installer_passes_verification_authority_and_preserves_discard_audit(tmp_path, monkeypatch, official):
    """Trusted transport spy tests ordering/wiring, never authentic acquisition."""
    data = fixtures.archive()
    events = []
    original_receive, original_extract = subject._receive, subject._extract
    selected_spec = subject.OFFICIAL_SPEC if official else fixtures.spec_for(data)
    def receive(stream, path, spec):
        assert spec == selected_spec
        if official:
            path.write_bytes(data)  # Explicit transport-boundary stub for this wiring case only.
        else:
            original_receive(stream, path, spec)
        events.append('completed-verification-boundary')
    def extract(expanded, stage, limit, *, official_archive_verified=None, discarded_members=None):
        assert events == ['completed-verification-boundary']
        assert official_archive_verified is official
        assert isinstance(discarded_members, list) and not discarded_members
        events.append('extract')
        files = original_extract(expanded, stage, limit)
        if official:
            discarded_members.append(dict(DISCARD))  # Parser's true-byte behavior is tested above.
        return files
    monkeypatch.setattr(subject, '_receive', receive)
    monkeypatch.setattr(subject, '_extract', extract)
    receipt = subject.install_archive(io.BytesIO(data), tmp_path/'installed', spec=selected_spec)
    assert events == ['completed-verification-boundary', 'extract']
    assert receipt['official_archive_verified'] is official
    assert receipt['discarded_members'] == ([DISCARD] if official else [])
    assert json.loads((tmp_path/'installed/install-manifest.json').read_bytes()) == receipt
    assert '._checkpoint' not in receipt['files'] and SIDECAR_NAME not in receipt['files']


def test_failed_official_verification_never_reaches_compatible_parser(tmp_path, monkeypatch):
    def rejected(*args, **kwargs):
        raise ValueError('exact compressed verifier rejection')
    def forbidden(*args, **kwargs):
        pytest.fail('An unverified archive reached the sidecar compatibility parser')
    monkeypatch.setattr(subject, '_receive', rejected)
    monkeypatch.setattr(subject, '_extract', forbidden)
    with pytest.raises(ValueError, match='exact compressed verifier rejection'):
        subject.install_archive(io.BytesIO(b'unverified'), tmp_path/'installed', spec=subject.OFFICIAL_SPEC)
    assert list(tmp_path.iterdir()) == []
