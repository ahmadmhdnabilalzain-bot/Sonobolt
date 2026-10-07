"""Independent REDs for reviewed publication, cleanup and tar-tail gaps.

Original acquisition tests and implementation remain frozen until cloud evidence.
No network, model package or tensor execution is involved.
"""
import gzip
import importlib.util
import io
from pathlib import Path
import sys

import pytest


FIXTURE_PATH = Path(__file__).with_name('test_acquire.py')
FIXTURE_SPEC = importlib.util.spec_from_file_location('spleeter_review_fixture', FIXTURE_PATH)
fixtures = importlib.util.module_from_spec(FIXTURE_SPEC)
sys.modules[FIXTURE_SPEC.name] = fixtures
FIXTURE_SPEC.loader.exec_module(fixtures)
subject = fixtures.subject


@pytest.mark.parametrize('role', ['checkpoint', 'license', 'manifest'])
def test_post_rename_change_cannot_publish_stale_success(tmp_path, monkeypatch, role):
    """The real atomic publication runs; mutate a retained authority afterward."""
    original = subject._publish
    observed = []
    paths = {'checkpoint': 'model.index', 'license': 'provenance/LICENSE.MIT',
             'manifest': 'install-manifest.json'}
    (tmp_path/'unrelated.txt').write_bytes(b'preserve-me')
    def publish_and_change(staging, destination):
        original(staging, destination)
        observed.append(destination)
        (destination/paths[role]).write_bytes(b'{}' if role == 'manifest' else b'changed after publication')
    monkeypatch.setattr(subject, '_publish', publish_and_change)
    data = fixtures.archive()
    with pytest.raises(ValueError, match='publication'):
        subject.install_archive(io.BytesIO(data), tmp_path/'installed', spec=fixtures.spec_for(data))
    assert observed == [tmp_path/'installed'], 'Valid archive never reached the actual publication seam'
    assert not (tmp_path/'installed').exists(), 'Rejected owned publication must not remain installed'
    fixtures.assert_clean(tmp_path)


def test_cleanup_failure_does_not_replace_original_transport_error(tmp_path, monkeypatch):
    observed = {'reads': 0, 'cleanup': 0}
    class Interrupted:
        def read(self, size):
            observed['reads'] += 1
            if observed['reads'] == 1:
                return b'partial'
            raise OSError('original transport interrupted')
    def failed_cleanup(*args, **kwargs):
        observed['cleanup'] += 1
        raise OSError('owned cleanup failed')
    monkeypatch.setattr(subject, '_cleanup', failed_cleanup)
    with pytest.raises(OSError, match='original transport interrupted') as caught:
        subject.install_archive(Interrupted(), tmp_path/'installed',
                                spec=subject.ArchiveSpec(50, '0'*64))
    assert observed == {'reads': 2, 'cleanup': 1}
    assert any('cleanup' in note for note in getattr(caught.value, '__notes__', [])), \
        'Retain the secondary cleanup failure as a diagnostic without replacing the primary error'
    assert not (tmp_path/'installed').exists()


@pytest.mark.parametrize('tail', ['unsafe-second-tar', 'duplicate-second-tar', 'nonzero-junk'])
def test_bytes_after_first_tar_end_cannot_escape_strict_inventory(tmp_path, tail):
    """A fully hashed gzip contains valid first tar plus hidden nonpadding bytes."""
    first = gzip.decompress(fixtures.archive())
    if tail == 'unsafe-second-tar':
        appended = gzip.decompress(fixtures.archive([('../escape', b'unsafe')]))
    elif tail == 'duplicate-second-tar':
        appended = gzip.decompress(fixtures.archive([('model.index', b'duplicate')]))
    else:
        appended = b'nonzero bytes after the complete tar end markers'
    data = gzip.compress(first+appended, mtime=0)
    (tmp_path/'unrelated.txt').write_bytes(b'preserve-me')
    with pytest.raises(ValueError, match='archive'):
        subject.install_archive(io.BytesIO(data), tmp_path/'installed', spec=fixtures.spec_for(data))
    fixtures.assert_clean(tmp_path)
    assert not (tmp_path.parent/'escape').exists()


def test_cleanup_preserves_unrelated_replacement_of_owned_staging(tmp_path):
    observed = {}
    class ReplacedStaging:
        def read(self, size):
            staging = next(tmp_path.glob('.spleeter-acquire-*'))
            original = tmp_path/'retained-original-staging'
            staging.rename(original)
            staging.mkdir()
            (staging/'unrelated.txt').write_bytes(b'not-owned-by-installer')
            observed.update(staging=staging, original=original)
            raise OSError('transport failed after staging replacement')
    with pytest.raises(OSError, match='transport failed after staging replacement') as caught:
        subject.install_archive(ReplacedStaging(), tmp_path/'installed',
                                spec=subject.ArchiveSpec(50, '0'*64))
    assert observed, 'The source never reached the owned-staging replacement seam'
    assert (observed['staging']/'unrelated.txt').read_bytes() == b'not-owned-by-installer'
    assert observed['original'].is_dir(), 'Do not discover and delete a renamed directory by guess'
    assert not (tmp_path/'installed').exists()
    assert any('cleanup' in note for note in getattr(caught.value, '__notes__', []))


def test_cleanup_refuses_new_link_in_existing_ancestor_chain(tmp_path):
    grandparent = tmp_path/'grandparent'
    parent = grandparent/'parent'
    parent.mkdir(parents=True)
    moved = tmp_path/'moved-grandparent'
    observed = {}
    class ReplacedAncestor:
        def read(self, size):
            stage_name = next(parent.glob('.spleeter-acquire-*')).name
            grandparent.rename(moved)
            grandparent.symlink_to(moved, target_is_directory=True)
            observed['stage_name'] = stage_name
            raise OSError('transport failed after ancestor replacement')
    with pytest.raises(OSError, match='transport failed after ancestor replacement') as caught:
        subject.install_archive(ReplacedAncestor(), parent/'installed',
                                spec=subject.ArchiveSpec(50, '0'*64))
    assert observed, 'The source never reached the ancestor replacement seam'
    assert grandparent.is_symlink()
    assert (moved/'parent'/observed['stage_name']).is_dir(), 'Linked ancestor must prevent recursive cleanup'
    assert not (moved/'parent'/'installed').exists()
    assert any('cleanup' in note for note in getattr(caught.value, '__notes__', []))


def test_dangling_destination_link_is_preserved_without_transport_read(tmp_path):
    destination = tmp_path/'installed'
    destination.symlink_to(tmp_path/'absent', target_is_directory=True)
    class NeverRead:
        def read(self, size):
            pytest.fail('An existing dangling destination must fail before transport is read')
    with pytest.raises(ValueError, match='destination'):
        subject.install_archive(NeverRead(), destination, spec=subject.ArchiveSpec(50, '0'*64))
    assert destination.is_symlink() and not (tmp_path/'absent').exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ['installed']
