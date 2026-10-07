import json

import numpy as np
import soundfile as sf

from djai.engine import analyze, save_report


def test_silent_file_end_to_end_and_no_overwrite(tmp_path):
    path = tmp_path / 'silence.wav'
    sf.write(path, np.zeros(22050 * 2), 22050)
    report = analyze(path)
    assert report['analysis']['rhythm']['status'] == 'unavailable'
    assert report['analysis']['rhythm']['bpm'] is None
    assert report['analysis']['rhythm']['beats_seconds'] == []
    assert report['processing']['network_used'] is False
    assert any(item['name'] == 'Vocals, language and instruments' and item['status'] == 'unavailable'
               for item in report['capabilities'])
    first = save_report(report, tmp_path / 'outputs', path)
    second = save_report(report, tmp_path / 'outputs', path)
    assert first != second
    for folder in (first, second):
        data = json.loads((folder / 'analysis.json').read_text(encoding='utf-8'))
        assert data['source']['duration_seconds'] == 2
        assert (folder / 'report.html').stat().st_size > 1000
