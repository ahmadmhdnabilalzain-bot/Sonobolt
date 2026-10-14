"""Inspect original opening evidence without deciding a musical downbeat."""
import json
import hashlib
from pathlib import Path
import zipfile
import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from scipy.signal import find_peaks

root = Path('/tmp/djai-three-song-rightnow-v3-20261013')
lineage = json.loads((root / 'intro-output/lineage.json').read_text())
sep = json.loads((root / 'analysis/right-now/separation/result.json').read_text())['report']
refs = {'original': lineage['canonical_source_reference']}
refs.update({r['name']: r for r in sep['stems']})
folder = root / 'opening-evidence-v6'
folder.mkdir(exist_ok=False)
report = {'rate': 44100, 'sources': {}, 'predicted_beats_seconds': [f / 44100 for f in lineage['beat_frames'][:24]],
          'predicted_bars_seconds': [lineage['beat_frames'][b] / 44100 for b in lineage['bar_beat_indices'][:8]],
          'limits': 'Energy/onsets are measurements; predicted downbeats are not established musical truth.'}
for name, reference in refs.items():
    with sf.SoundFile(reference['path']) as reader:
        audio = reader.read(8 * 44100, dtype='float32', always_2d=True)
    path = folder / (name + '-opening.wav')
    sf.write(path, audio, 44100, subtype='FLOAT')
    energy = uniform_filter1d(np.mean(audio.astype('float64') ** 2, axis=1), 441)
    rise = np.maximum(0, energy - np.roll(energy, 220)); rise[:220] = 0
    peaks, values = find_peaks(rise, prominence=max(float(np.max(rise)) * .05, 1e-6), distance=2205)
    intervals = [{'start_seconds': i / 44100, 'rms': float(np.sqrt(np.mean(audio[i:i + 4410] ** 2)))}
                 for i in range(0, min(len(audio), 2 * 44100), 4410)]
    report['sources'][name] = {'source': reference, 'reference_path': str(path),
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'early_100ms_rms': intervals,
        'rising_energy_events_seconds': [round(p / 44100, 5) for p in peaks],
        'rising_energy_prominences': values['prominences'].tolist()}
(folder / 'OPENING.json').write_text(json.dumps(report, indent=2) + '\n')
archive = root / 'OPENING-EVIDENCE-V6.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for p in folder.iterdir():
        z.write(p, p.name)
print(json.dumps({'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                  'events': {n: r['rising_energy_events_seconds'][:14] for n, r in report['sources'].items()},
                  'early_rms': {n: r['early_100ms_rms'][:8] for n, r in report['sources'].items()}}))
