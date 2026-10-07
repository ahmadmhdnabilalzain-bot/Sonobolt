import numpy as np
import soundfile as sf
from djai.quality import loudness


def test_loudness_gain_relation_and_true_peak(tmp_path):
    sr = 48000
    t = np.arange(sr * 4) / sr
    rows = []
    for index, amplitude in enumerate([.1, .2]):
        path = tmp_path / f'tone{index}.wav'
        sf.write(path, amplitude * np.sin(2*np.pi*1000*t), sr, subtype='FLOAT')
        rows.append(loudness(path, 4))
    assert abs(rows[1]['integrated_lufs'] - rows[0]['integrated_lufs'] - 6.02) < .15
    assert abs(rows[1]['true_peak_dbfs'] - 20*np.log10(.2)) < .2
    assert rows[1]['loudness_range_lu'] < .2


def test_silence_is_unknown_loudness(tmp_path):
    path = tmp_path / 'silence.wav'
    sf.write(path, np.zeros(48000), 48000)
    result = loudness(path, 1)
    assert result['status'] == 'unavailable'
    assert result['integrated_lufs'] is None
    assert result['true_peak_dbfs'] is None
