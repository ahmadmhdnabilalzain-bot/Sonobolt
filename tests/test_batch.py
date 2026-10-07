import json
from djai.batch import analyze_folder


def test_batch_retains_failure_and_continues(tmp_path, monkeypatch):
    source = tmp_path / 'input'
    source.mkdir()
    (source / 'a.wav').write_bytes(b'bad')
    (source / 'b.wav').write_bytes(b'ok')
    import djai.batch as batch
    def fake_analyze(path, **kwargs):
        if path.name == 'a.wav':
            raise ValueError('Invalid recording')
        return {'processing': {'cache_hit': True}}
    monkeypatch.setattr(batch, 'analyze', fake_analyze)
    monkeypatch.setattr(batch, 'save_report', lambda *a: tmp_path / 'result')
    result = analyze_folder(source, tmp_path / 'output')
    assert result['status'] == 'complete_with_errors'
    assert [r['status'] for r in result['items']] == ['failed', 'complete']
    assert json.loads((tmp_path / 'output/batch-progress.json').read_text()) == result
