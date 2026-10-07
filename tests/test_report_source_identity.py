import json
from djai.cache import file_hash
from djai.engine import save_report


def test_changed_source_preserves_json_but_omits_playback(monkeypatch,tmp_path):
    monkeypatch.setattr('djai.engine.validate_report',lambda r:None)
    source=tmp_path/'source.wav';source.write_bytes(b'original source')
    report={'source':{'sha256':file_hash(source)},'warnings':[],'processing':{},'analysis':{}}
    source.write_bytes(b'changed source')
    folder=save_report(report,tmp_path/'outputs',source)
    saved=json.loads((folder/'analysis.json').read_text())
    assert saved['processing']['status']=='partial'
    assert saved['processing']['playback_source_status']=='changed_or_unavailable'
    assert '<audio id="player"' not in (folder/'report.html').read_text(encoding='utf-8')
    assert report['processing']['status']=='partial'


def test_matching_source_records_publication_check(monkeypatch,tmp_path):
    monkeypatch.setattr('djai.engine.validate_report',lambda r:None)
    source=tmp_path/'source.wav';source.write_bytes(b'original source')
    report={'source':{'sha256':file_hash(source)},'warnings':[],'processing':{},'analysis':{}}
    folder=save_report(report,tmp_path/'outputs',source)
    assert report['processing']['playback_source_status']=='hash_verified_at_report_creation'
    assert '<audio id="player"' in (folder/'report.html').read_text(encoding='utf-8')
