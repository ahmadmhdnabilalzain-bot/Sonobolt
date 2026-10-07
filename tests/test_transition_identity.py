import importlib
from pathlib import Path
import pytest
from djai.cache import file_hash

mod=importlib.import_module('djai.transition')


def test_changed_source_rejected_before_preparing_deck(tmp_path,monkeypatch):
    a=tmp_path/'a.wav';b=tmp_path/'b.wav';a.write_bytes(b'old');b.write_bytes(b'second')
    expected=[file_hash(a),file_hash(b)];a.write_bytes(b'new')
    monkeypatch.setattr(mod,'prepare_deck',lambda *a,**k:pytest.fail('Must not prepare changed source'))
    with pytest.raises(ValueError,match='identity changed'):
        mod.transition(a,b,tmp_path/'out',expected_source_sha256=expected)
    records=list((tmp_path/'out').glob('*/performance.json'))
    assert len(records)==1 and '"failed"' in records[0].read_text(encoding='utf-8')


def test_preparation_race_rejected_before_render(tmp_path,monkeypatch):
    a=tmp_path/'a.wav';b=tmp_path/'b.wav';a.write_bytes(b'first');b.write_bytes(b'second')
    expected=[file_hash(a),file_hash(b)]
    monkeypatch.setattr(mod,'prepare_deck',lambda *a,**k:{'source_sha256':'c'*64})
    monkeypatch.setattr(mod,'render_transition',lambda *a,**k:pytest.fail('Must not render mismatched decks'))
    with pytest.raises(ValueError,match='Prepared deck identity'):
        mod.transition(a,b,tmp_path/'out',expected_source_sha256=expected)


def test_unchanged_sources_reach_renderer_and_preserve_expected_hashes(tmp_path,monkeypatch):
    a=tmp_path/'a.wav';b=tmp_path/'b.wav';a.write_bytes(b'first');b.write_bytes(b'second')
    expected=[file_hash(a),file_hash(b)]
    monkeypatch.setattr(mod,'prepare_deck',lambda source,*a,**k:{'source_sha256':file_hash(source)})
    def render(a,b,destination,overlap):
        destination.write_bytes(b'render fixture');return {'duration_seconds':1}
    monkeypatch.setattr(mod,'render_transition',render)
    monkeypatch.setattr(mod,'loudness',lambda *a:{})
    result=mod.transition(a,b,tmp_path/'out',expected_source_sha256=expected)
    assert result['status']=='complete'
    assert result['expected_source_sha256']==expected
