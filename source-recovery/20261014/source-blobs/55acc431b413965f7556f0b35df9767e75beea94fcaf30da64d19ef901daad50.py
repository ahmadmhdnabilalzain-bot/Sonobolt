"""Guarded read-only source-stem energy measurements for the revised handoff."""
import json
from pathlib import Path
import sys
import time
import numpy as np
import soundfile as sf

root = Path('/tmp/djai-three-song-rightnow-20261013')
sys.path[:0] = [str(root / 'src'), str(root / 'operator')]
from export_intro import admit_retained
from djai.prepared_set import intro_contract as C
from resolve_second_chorus import SavedInputs
result = json.loads((root / 'intro-output/RESULT.json').read_text())
held = admit_retained(C, result['retained_dependencies'])
empty = SavedInputs()
empty.proofs = {p['reference']['path']: p for p in result['empty_saved_dependencies']}
empty.verify()
sep = json.loads((root / 'analysis/right-now/separation/result.json').read_text())['report']
lineage = json.loads((root / 'intro-output/lineage.json').read_text())
beats = lineage['beat_frames']
bars = lineage['bar_beat_indices']
stems = {row['name']: row for row in sep['stems']}

def low_rms(audio):
    spectrum = np.fft.rfft(audio, axis=0)
    freq = np.fft.rfftfreq(len(audio), 1 / 44100)
    spectrum[(freq < 25) | (freq > 180)] = 0
    filtered = np.fft.irfft(spectrum, n=len(audio), axis=0)
    return float(np.sqrt(np.mean(filtered ** 2)))

rows = []
with sf.SoundFile(stems['drums']['path']) as drums, sf.SoundFile(stems['bass']['path']) as bass:
    for start in bars[:25]:
        if start + 4 >= len(beats):
            break
        lo, hi = beats[start], beats[start + 4]
        drums.seek(lo); bass.seek(lo)
        d = drums.read(hi - lo, always_2d=True, dtype='float64')
        b = bass.read(hi - lo, always_2d=True, dtype='float64')
        rows.append({'beat_index': start, 'start_seconds': lo / 44100, 'end_seconds': hi / 44100,
                     'drum_rms': float(np.sqrt(np.mean(d * d))), 'kick_band_rms': low_rms(d),
                     'bass_rms': float(np.sqrt(np.mean(b * b)))})
    donor = result['copied_window']
    drums.seek(donor['source_start_frame'])
    data = drums.read(donor['source_end_frame'] - donor['source_start_frame'], always_2d=True, dtype='float64')
    donor_energy = {'drum_rms': float(np.sqrt(np.mean(data * data))), 'kick_band_rms': low_rms(data)}
C._verify(held); empty.verify()
report = {'status': 'complete', 'original_bar_energy': rows, 'donor_energy': donor_energy,
          'first_beats_seconds': [b / 44100 for b in beats[:65]], 'bar_beat_indices': bars[:25],
          'method': 'real separated-stem RMS; FFT25-180Hz kick-band energy, not calibrated musical energy'}
path = root / 'OPENING-ENERGY-V2.json'
with path.open('x') as f:
    json.dump(report, f, indent=2); f.write('\n')
print(json.dumps(report, indent=2))
