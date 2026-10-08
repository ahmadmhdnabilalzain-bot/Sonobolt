"""Exercise the real receipt fixture in an isolated Git-only checkout layout.

DJAI_STEM_PORTABILITY_ORIGINAL=1 selects the preserved original fixture for a
causal comparison. No receipt pin, producer path or admission code is altered.
Only actual published JSON metadata is copied; no audio/model assets are read.
"""
import importlib.util
import os
from pathlib import Path
import shutil

import pytest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PUBLISHED=Path('evidence/cloud/2026-10-07/post4fede')
name=('frozen-before-portability-test_stem_admission.py'
      if os.environ.get('DJAI_STEM_PORTABILITY_ORIGINAL')=='1' else 'test_stem_admission.py')
spec=importlib.util.spec_from_file_location('_stem_portability_real_fixture',HERE/name)
fixture_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture_module)


@pytest.fixture
def checkout(tmp_path,monkeypatch):
    root=tmp_path/'checkout'
    archive=root/PUBLISHED;archive.mkdir(parents=True)
    originals={}
    for role,pin in fixture_module.subject.RECEIPT_PINS.items():
        name='spleeter-stem-v3-first-'+role+'.json'
        original=ROOT/PUBLISHED/name
        raw=original.read_bytes()
        assert {'bytes':len(raw),'sha256':fixture_module.sha(raw)}==pin
        shutil.copyfile(original,archive/name)
        originals[role]=raw
    monkeypatch.setattr(fixture_module,'ROOT',root)
    return root,archive,originals


def read_actual_fixture(root,monkeypatch,reads):
    original_read=Path.read_bytes
    def observe(path):
        reads.append(path)
        # Old historical producer files must not accidentally satisfy this gate
        # when a cloud machine still retains its old authentic run directory.
        assert path.is_relative_to(root), 'Fixture attempted an original producer path outside the clean checkout.'
        return original_read(path)
    monkeypatch.setattr(Path,'read_bytes',observe)
    return fixture_module.payloads.__wrapped__()


def test_git_only_checkout_reads_all_exact_published_receipts(checkout,monkeypatch):
    root,archive,originals=checkout;reads=[]
    old_paths=dict(fixture_module.subject.RECEIPT_PATHS)
    assert not (root/'.runtime').exists()
    result=read_actual_fixture(root,monkeypatch,reads)
    assert result==originals
    assert fixture_module.pins(result)==fixture_module.subject.RECEIPT_PINS
    assert reads==[archive/('spleeter-stem-v3-first-'+role+'.json') for role in originals]
    assert fixture_module.subject.RECEIPT_PATHS==old_paths


def test_existing_valid_active_copy_precedes_conflicting_published_copy(checkout,monkeypatch):
    root,archive,originals=checkout;reads=[]
    name='spleeter-stem-v3-first-guard.json'
    active=root/'.runtime/cloud-reports'/name;active.parent.mkdir(parents=True)
    active.write_bytes(originals['guard'])
    (archive/name).write_bytes(originals['guard']+b' ')
    result=read_actual_fixture(root,monkeypatch,reads)
    assert result==originals
    assert reads[0]==active and archive/name not in reads
    assert reads[1:]==[archive/('spleeter-stem-v3-first-'+role+'.json') for role in originals if role!='guard']


def test_changed_active_copy_fails_without_falling_back_to_valid_archive(checkout,monkeypatch):
    root,archive,originals=checkout;reads=[]
    active=root/'.runtime/cloud-reports/spleeter-stem-v3-first-guard.json'
    active.parent.mkdir(parents=True);active.write_bytes(originals['guard']+b' ')
    with pytest.raises(AssertionError):
        read_actual_fixture(root,monkeypatch,reads)
    assert reads==[active]


def test_changed_published_copy_fails_original_hash_check(checkout,monkeypatch):
    root,archive,originals=checkout;reads=[]
    target=archive/'spleeter-stem-v3-first-guard.json'
    target.write_bytes(originals['guard']+b' ')
    with pytest.raises(AssertionError):
        read_actual_fixture(root,monkeypatch,reads)
    assert reads==[target], 'Failure must follow the actual published-buffer read, not an absent historical path.'
