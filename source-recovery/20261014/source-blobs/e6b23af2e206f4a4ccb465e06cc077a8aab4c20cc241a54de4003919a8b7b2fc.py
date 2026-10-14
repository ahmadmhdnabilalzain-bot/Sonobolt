"""Bounded real-source kick extraction and comparison with v3 beat placement."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_kick import extract_kick

root = Path('/tmp/djai-three-song-rightnow-v3-20261013')
previous = json.loads((root / 'remake-v3/RESULT.json').read_text())
separation = json.loads((root / 'analysis/right-now/separation/result.json').read_text())['report']
drums = next(row for row in separation['stems'] if row['name'] == 'drums')
path = Path(drums['path'])
assert hashlib.sha256(path.read_bytes()).hexdigest() == drums['sha256']
audio, rate = sf.read(path, dtype='float32', always_2d=True)
assert rate == 44100
first = round(previous['selected_four_bar_source']['start_seconds'] * rate)
last = round(previous['selected_four_bar_source']['end_seconds'] * rate)
component, report = extract_kick(audio, rate)
folder = root / 'kick-source-v4-refined'
folder.mkdir(exist_ok=False)
paths = []
for name, data in [('native-kick-focused.wav', component), ('four-bar-kick-focused.wav', component[first:last]),
                   ('four-bar-original-drums.wav', audio[first:last])]:
    p = folder / name
    sf.write(p, data, rate, subtype='FLOAT')
    paths.append({'path': str(p), 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
                  'frames': len(data), 'sample_rate_hz': rate, 'channels': 2})
report.update(source=drums, source_bytes=path.stat().st_size, phrase_start_frame=first, phrase_end_frame=last,
              components=paths, generated_audio_samples=False, production_ready=False)
phrase_events = [e for e in report['events'] if first <= e['frame'] < last]
report['phrase_events'] = [{**e, 'relative_frame': e['frame'] - first} for e in phrase_events]
v3_frames = [e['frame'] for e in previous['kick_audit']['pulses'] if e['basis'] == 'intro_template' and e['frame'] < last - first]
report['v3_first_half_kick_frames'] = v3_frames
report['minimum_distance_to_v3_grid_ms'] = [min(abs(e['frame'] - first - b) for b in v3_frames) / rate * 1000 for e in phrase_events]
assert phrase_events and float(np.max(np.abs(component[first:last]))) > .05
(folder / 'EXTRACTION.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'status': 'complete', 'source_kick_candidates': len(report['events']),
                  'phrase_event_offsets_seconds': [(e['frame'] - first) / rate for e in phrase_events],
                  'v3_grid_distance_ms': report['minimum_distance_to_v3_grid_ms'],
                  'phrase_peak': float(np.max(np.abs(component[first:last]))), 'generated_samples': False}))
