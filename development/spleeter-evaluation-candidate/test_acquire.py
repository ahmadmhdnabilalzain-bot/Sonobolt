"""Behavioral acquisition regressions; only tiny in-memory archives, no runtimes."""
import builtins
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile

import pytest


MODULE_PATH = Path(__file__).with_name('acquire_candidate.py')
MODULE_SPEC = importlib.util.spec_from_file_location('spleeter_acquire_candidate', MODULE_PATH)
subject = importlib.util.module_from_spec(MODULE_SPEC)
sys.modules[MODULE_SPEC.name] = subject
MODULE_SPEC.loader.exec_module(subject)

CHECKPOINT = b'model_checkpoint_path: "model"\nall_model_checkpoint_paths: "model"\n'
FILES = {'checkpoint': CHECKPOINT, 'model.index': b'index-fixture',
         'model.data-00000-of-00001': b'weights-fixture', 'model.meta': b'graph-fixture-not-executed'}


def archive(entries=None):
    """Produce an independent real tar/gzip container, not a fake parser."""
    target = io.BytesIO()
    with tarfile.open(fileobj=target, mode='w', format=tarfile.PAX_FORMAT) as output:
        for entry in entries if entries is not None else FILES.items():
            if isinstance(entry[0], tarfile.TarInfo):
                info, data = entry
            else:
                name, data = entry
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mode = 0o777  # Archive mode must not make installed data executable.
            output.addfile(info, io.BytesIO(data) if info.isreg() else None)
    return gzip.compress(target.getvalue(), mtime=0)


def spec_for(data, *, size=None, sha=None, expanded=512*1024):
    return subject.ArchiveSpec(len(data) if size is None else size,
                               hashlib.sha256(data).hexdigest() if sha is None else sha,
                               expanded)


def install(tmp_path, data=None, *, spec=None):
    data = archive() if data is None else data
    return subject.install_archive(io.BytesIO(data), tmp_path/'installed',
                                   spec=spec_for(data) if spec is None else spec)


def assert_clean(tmp_path):
    assert sorted(p.name for p in tmp_path.iterdir()) == ['unrelated.txt']
    assert (tmp_path/'unrelated.txt').read_bytes() == b'preserve-me'


@pytest.fixture
def clean_root(tmp_path):
    (tmp_path/'unrelated.txt').write_bytes(b'preserve-me')
    return tmp_path


def test_official_identity_and_hard_maximum_are_pinned():
    assert subject.OFFICIAL_URL == 'https://github.com/deezer/spleeter/releases/download/v1.4.0/4stems.tar.gz'
    assert subject.OFFICIAL_SPEC.archive_bytes == 146308147
    assert subject.OFFICIAL_SPEC.archive_sha256 == '3adb4a50ad4eb18c7c4d65fcf4cf2367a07d48408a5eb7d03cd20067429dfaa8'
    assert subject.OFFICIAL_SPEC.max_expanded_bytes == 512*1024*1024


def test_official_entry_uses_only_pinned_url_and_policy_and_closes_response(tmp_path, monkeypatch):
    response = io.BytesIO(b'test transport only')
    observed = {}
    def opener(url, *, timeout):
        observed['url'], observed['timeout'] = url, timeout
        return response
    def accepted(stream, destination, *, spec):
        assert stream is response and destination == tmp_path/'installed'
        assert spec == subject.OFFICIAL_SPEC
        observed['called'] = True
        return {'status': 'test-spy'}
    monkeypatch.setattr(subject, 'install_archive', accepted)
    result = subject.acquire_official(tmp_path/'installed', open_url=opener)
    assert result == {'status': 'test-spy'} and observed['called']
    assert observed['url'] == subject.OFFICIAL_URL and 0 < observed['timeout'] <= 60
    assert response.closed


def test_official_entry_closes_response_on_installer_failure(tmp_path, monkeypatch):
    response = io.BytesIO(b'bad transport')
    def rejected(*args, **kwargs):
        raise ValueError('test installer rejection')
    monkeypatch.setattr(subject, 'install_archive', rejected)
    with pytest.raises(ValueError, match='test installer rejection'):
        subject.acquire_official(tmp_path/'installed', open_url=lambda *a, **k: response)
    assert response.closed


def test_valid_archive_preserves_bytes_binds_manifest_and_carries_notices(clean_root):
    data = archive()
    receipt = install(clean_root, data)
    destination = clean_root/'installed'
    assert receipt['status'] == 'installed'
    assert receipt['archive'] == {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    assert set(receipt['files']) == set(FILES)
    for name, expected in FILES.items():
        path = destination/name
        assert path.read_bytes() == expected
        assert receipt['files'][name] == {'bytes': len(expected), 'sha256': hashlib.sha256(expected).hexdigest()}
        assert path.stat().st_mode & 0o111 == 0
    assert json.loads((destination/'install-manifest.json').read_bytes()) == receipt
    assert set(receipt['provenance']) == {p.name for p in subject.PROVENANCE_ROOT.iterdir() if p.is_file()}
    assert {'LICENSE.MIT', 'NOTICE.md', 'publisher-checksum.json', 'publisher-record.json'} <= set(receipt['provenance'])
    for name, identity in receipt['provenance'].items():
        expected = (subject.PROVENANCE_ROOT/name).read_bytes()
        assert (destination/'provenance'/name).read_bytes() == expected
        assert identity == {'bytes': len(expected), 'sha256': hashlib.sha256(expected).hexdigest()}
    assert (clean_root/'unrelated.txt').read_bytes() == b'preserve-me'
    assert sorted(p.name for p in clean_root.iterdir()) == ['installed', 'unrelated.txt']


def test_meta_file_is_optional(clean_root):
    entries = [(name, data) for name, data in FILES.items() if name != 'model.meta']
    receipt = install(clean_root, archive(entries))
    assert set(receipt['files']) == {'checkpoint', 'model.index', 'model.data-00000-of-00001'}


def test_acquisition_never_imports_tensorflow_or_other_model_runtime(clean_root, monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        if name.split('.')[0] in {'tensorflow', 'torch', 'spleeter'}:
            pytest.fail('Acquisition imported model execution code')
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded)
    assert install(clean_root)['status'] == 'installed'


def test_transport_reads_are_bounded_and_consume_exact_archive(clean_root):
    data = archive()
    class Stream(io.BytesIO):
        def __init__(self):
            super().__init__(data)
            self.requests = []
        def read(self, size=-1):
            assert 0 < size <= 1024*1024
            self.requests.append(size)
            return super().read(min(size, 17))
    stream = Stream()
    receipt = subject.install_archive(stream, clean_root/'installed', spec=spec_for(data))
    assert stream.tell() == len(data) and len(stream.requests) > 2
    assert receipt['archive']['bytes'] == len(data)


@pytest.mark.parametrize('difference', [-1, 1])
def test_wrong_compressed_size_rejected_before_gzip_inspection(clean_root, monkeypatch, difference):
    data = b'not-a-gzip-file'
    def forbidden(*args, **kwargs):
        pytest.fail('Unverified compressed bytes reached gzip inspection')
    monkeypatch.setattr(gzip, 'GzipFile', forbidden)
    monkeypatch.setattr(gzip, 'decompress', forbidden)
    with pytest.raises(ValueError, match='size'):
        install(clean_root, data, spec=spec_for(data, size=len(data)+difference))
    assert_clean(clean_root)


def test_wrong_sha_rejected_before_gzip_inspection(clean_root, monkeypatch):
    data = b'not-a-gzip-file'
    def forbidden(*args, **kwargs):
        pytest.fail('Unverified compressed bytes reached gzip inspection')
    monkeypatch.setattr(gzip, 'GzipFile', forbidden)
    monkeypatch.setattr(gzip, 'decompress', forbidden)
    with pytest.raises(ValueError, match='SHA-256'):
        install(clean_root, data, spec=spec_for(data, sha='0'*64))
    assert_clean(clean_root)


def test_compressed_cap_stops_after_at_most_one_excess_byte(clean_root):
    class Endless:
        consumed = 0
        def read(self, size=-1):
            assert 0 < size <= 1024*1024
            self.consumed += size
            return b'x'*size
    stream = Endless()
    with pytest.raises(ValueError, match='size'):
        subject.install_archive(stream, clean_root/'installed', spec=subject.ArchiveSpec(31, '0'*64))
    assert stream.consumed <= 32
    assert_clean(clean_root)


def test_source_read_failure_cleans_only_owned_temporary_files(clean_root):
    class Broken:
        calls = 0
        def read(self, size):
            self.calls += 1
            if self.calls == 1:
                return b'partial'
            raise OSError('transport interrupted')
    with pytest.raises(OSError, match='transport interrupted'):
        subject.install_archive(Broken(), clean_root/'installed', spec=subject.ArchiveSpec(50, '0'*64))
    assert_clean(clean_root)


@pytest.mark.parametrize('name', ['../escape', '/escape', 'C:/escape', 'C:\\escape',
                                 'nested/model.index', './model.index', 'model.index:stream',
                                 'model.index.', 'model.py', '._checkpoint'])
def test_unapproved_member_paths_rejected_without_any_publication(clean_root, name):
    data = archive([*FILES.items(), (name, b'unexpected')])
    with pytest.raises(ValueError, match='member'):
        install(clean_root, data)
    assert_clean(clean_root)
    assert not (clean_root.parent/'escape').exists()


@pytest.mark.parametrize('kind', [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.DIRTYPE,
                                 tarfile.FIFOTYPE, tarfile.CHRTYPE])
def test_nonregular_members_rejected(clean_root, kind):
    special = tarfile.TarInfo('model.meta')
    special.type = kind
    special.linkname = '../unrelated.txt'
    data = archive([*((n, b) for n, b in FILES.items() if n != 'model.meta'), (special, b'')])
    with pytest.raises(ValueError, match='member'):
        install(clean_root, data)
    assert_clean(clean_root)


def test_duplicate_allowed_member_is_not_overwritten(clean_root):
    data = archive([*FILES.items(), ('model.index', b'replacement')])
    with pytest.raises(ValueError, match='duplicate'):
        install(clean_root, data)
    assert_clean(clean_root)


def test_pax_path_override_cannot_escape_allowlist(clean_root):
    info = tarfile.TarInfo('model.meta')
    info.size = 1
    info.pax_headers = {'path': '../escape'}
    data = archive([*((n, b) for n, b in FILES.items() if n != 'model.meta'), (info, b'x')])
    with pytest.raises(ValueError, match='member'):
        install(clean_root, data)
    assert_clean(clean_root)


@pytest.mark.parametrize('missing', ['checkpoint', 'model.index', 'model.data-00000-of-00001'])
def test_missing_required_checkpoint_member_rejected(clean_root, missing):
    data = archive([(n, b) for n, b in FILES.items() if n != missing])
    with pytest.raises(ValueError, match='required'):
        install(clean_root, data)
    assert_clean(clean_root)


@pytest.mark.parametrize('payload', [b'model_checkpoint_path: "../outside"\n',
                                    b'model_checkpoint_path: "/tmp/outside"\n',
                                    b'model_checkpoint_path: "model"\nall_model_checkpoint_paths: "other"\n',
                                    b'model_checkpoint_path: "model"\nmodel_checkpoint_path: "other"\n',
                                    b'not a checkpoint record\x00'])
def test_checkpoint_pointer_cannot_reference_any_other_model(clean_root, payload):
    data = archive([(n, payload if n == 'checkpoint' else b) for n, b in FILES.items()])
    with pytest.raises(ValueError, match='checkpoint'):
        install(clean_root, data)
    assert_clean(clean_root)


def test_total_gzip_expansion_cap_covers_padding_not_only_file_sizes(clean_root):
    expanded = gzip.decompress(archive()) + b'\0'*(64*1024)
    data = gzip.compress(expanded, mtime=0)
    with pytest.raises(ValueError, match='budget'):
        install(clean_root, data, spec=spec_for(data, expanded=16*1024))
    assert_clean(clean_root)


def test_second_gzip_member_counts_toward_same_expansion_budget(clean_root):
    data = archive() + gzip.compress(b'\0'*(64*1024), mtime=0)
    with pytest.raises(ValueError, match='budget'):
        install(clean_root, data, spec=spec_for(data, expanded=16*1024))
    assert_clean(clean_root)


@pytest.mark.parametrize('payload', [b'not-gzip', gzip.compress(b'not-tar', mtime=0)])
def test_invalid_compression_or_tar_is_clean_failure(clean_root, payload):
    with pytest.raises(ValueError, match='archive'):
        install(clean_root, payload)
    assert_clean(clean_root)


def test_invalid_spec_cannot_raise_fixed_decompression_budget(clean_root):
    data = archive()
    with pytest.raises(ValueError, match='budget'):
        install(clean_root, data, spec=spec_for(data, expanded=512*1024*1024+1))
    assert_clean(clean_root)


@pytest.mark.parametrize('kind', ['directory', 'file', 'symlink'])
def test_existing_destination_is_never_modified_or_followed(tmp_path, kind):
    destination = tmp_path/'installed'
    outside = tmp_path/'outside'
    outside.mkdir()
    (outside/'keep.txt').write_bytes(b'outside')
    if kind == 'directory':
        destination.mkdir()
        (destination/'keep.txt').write_bytes(b'inside')
    elif kind == 'file':
        destination.write_bytes(b'existing-file')
    else:
        destination.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match='destination'):
        install(tmp_path)
    assert (outside/'keep.txt').read_bytes() == b'outside'
    assert sorted(p.name for p in outside.iterdir()) == ['keep.txt']
    if kind == 'directory':
        assert (destination/'keep.txt').read_bytes() == b'inside'
        assert sorted(p.name for p in destination.iterdir()) == ['keep.txt']
    elif kind == 'file':
        assert destination.read_bytes() == b'existing-file'
    else:
        assert destination.is_symlink()
    assert sorted(p.name for p in tmp_path.iterdir()) == ['installed', 'outside']


def test_symlink_parent_is_rejected_before_writing_to_its_target(tmp_path):
    outside = tmp_path/'outside'
    outside.mkdir()
    parent = tmp_path/'linked'
    parent.symlink_to(outside, target_is_directory=True)
    data = archive()
    with pytest.raises(ValueError, match='destination'):
        subject.install_archive(io.BytesIO(data), parent/'installed', spec=spec_for(data))
    assert list(outside.iterdir()) == [] and parent.is_symlink()


def test_missing_provenance_prevents_publication(clean_root, monkeypatch):
    monkeypatch.setattr(subject, 'PROVENANCE_ROOT', clean_root/'not-present')
    with pytest.raises(ValueError, match='provenance'):
        install(clean_root)
    assert_clean(clean_root)


def test_changed_original_license_fails_instead_of_self_certifying_new_hash(tmp_path, monkeypatch):
    copied = tmp_path/'copied-provenance'
    shutil.copytree(subject.PROVENANCE_ROOT, copied)
    (copied/'LICENSE.MIT').write_bytes(b'changed permission terms')
    monkeypatch.setattr(subject, 'PROVENANCE_ROOT', copied)
    data = archive()
    with pytest.raises(ValueError, match='provenance'):
        subject.install_archive(io.BytesIO(data), tmp_path/'installed', spec=spec_for(data))
    assert not (tmp_path/'installed').exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ['copied-provenance']
