"""Read saved JSON only. No target imports, audio or model execution."""
from pathlib import Path
import hashlib
import json
import statistics

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
BASE = ROOT / '.runtime/three-song-second-chorus-demo/evidence-snapshot1/analysis/rebound'
rows = {}
reports = {}
for stage in ('separation', 'beat', 'structure'):
    path = BASE / stage / 'result.json'
    body = path.read_bytes()
    value = json.loads(body)
    assert value['status'] == 'complete' and value['stage'] == stage
    reports[stage] = value
    rows[stage] = {'path': str(path.relative_to(ROOT)), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
assert reports['separation']['source'] == reports['beat']['source'] == reports['structure']['source']
separation = reports['separation']['report']
beat = reports['beat']['report']
structure = reports['structure']['report']
assert beat['source_sha256'] == separation['canonical_sha256']
assert structure['source_sha256'] == separation['source_sha256']
assert reports['beat']['beat_input']['frames'] == separation['canonical_frames']
assert reports['beat']['canonical_probe']['frames'] == separation['canonical_frames']
assert structure['separation_path'] == reports['separation']['worker_report']['path']
rhythm = beat['rhythm']
beats, downs = rhythm['beats_seconds'], rhythm['downbeats_seconds']
assert all(a < b for a,b in zip(beats, beats[1:]))
bar_indices = []
for down in downs:
    matches = [i for i, position in enumerate(beats) if abs(position-down) <= .001]
    assert len(matches) == 1
    bar_indices.append(matches[0])
summary = {'status': 'SAVED_JSON_ONLY_CURRENT_REBOUND', 'rows': rows,
           'source': reports['separation']['source'],
           'canonical_frames': separation['canonical_frames'], 'canonical_duration_seconds': separation['canonical_frames']/44100,
           'actual_model': separation['model']['name'],
           'beat_estimate': {'bpm': rhythm['bpm'], 'alternatives_bpm': rhythm['alternatives_bpm'],
                             'beat_count': len(beats), 'downbeat_count': len(downs),
                             'first_beat_seconds': beats[0], 'first_downbeat_seconds': downs[0],
                             'first_downbeat_beat_index': bar_indices[0],
                             'bar_beat_count_inventory': sorted(set(b-a for a,b in zip(bar_indices,bar_indices[1:])))},
           'structure_selection': reports['structure']['structure_selection']['model'],
           'semantic_segments': structure['segments'],
           'source_and_canonical_joins_match': True,
           'unverified': ['Actual waveform beat/meter/phase truth', 'Chorus ordinal truth', 'Stem vocal leakage',
                          'Active lyrics stage is not read as complete', 'Full engine and CI/merge readiness']}
summary['irregular_predicted_bar_intervals'] = [
    {'start_seconds': beats[a], 'end_seconds': beats[b], 'first_beat_index': a, 'last_beat_index': b, 'beat_count': b-a}
    for a,b in zip(bar_indices,bar_indices[1:]) if b-a != 4]
valid_windows = []
for position,index in enumerate(bar_indices):
    if position+8 < len(bar_indices) and all(bar_indices[position+j] == index+4*j for j in range(9)):
        spans = [beats[j+1]-beats[j] for j in range(index,index+32)]
        valid_windows.append({'start_seconds': beats[index], 'end_seconds': beats[index+32],
                              'first_beat_index': index,
                              'interval_cv': statistics.pstdev(spans)/statistics.mean(spans),
                              'span_bpm': 32*60/(beats[index+32]-beats[index])})
summary['actual_predicted_eight_bar_windows'] = valid_windows
summary['second_chorus_next_predicted_bars'] = [
    {'time_seconds': beats[index], 'beat_index': index}
    for index in bar_indices if 105 <= beats[index] <= 125]
out = ROOT / '.runtime/three-song-second-chorus-demo/analysis_driver/review/REBOUND-SAVED-ANALYSIS-V2.json'
out.write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
original_summary = dict(summary)
for key in ('irregular_predicted_bar_intervals', 'actual_predicted_eight_bar_windows', 'second_chorus_next_predicted_bars'):
    original_summary.pop(key)
original_bytes = (json.dumps(original_summary, indent=2)+'\n').replace('\n','\r\n').encode('utf-8')
assert hashlib.sha256(original_bytes).hexdigest() == '23ec260a05da3c896827864ca6bf1788abc26573d2a11db5053342ec5baf2557'
(out.parent/'REBOUND-SAVED-ANALYSIS.json').write_bytes(original_bytes)
print(json.dumps({'receipt': str(out), 'bytes': out.stat().st_size, 'sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
                  'beat': summary['beat_estimate'], 'irregular_bars': summary['irregular_predicted_bar_intervals'],
                  'eight_bar_window_count': len(valid_windows), 'first_windows': valid_windows[:3],
                  'chorus_exit_bars': summary['second_chorus_next_predicted_bars']}))
