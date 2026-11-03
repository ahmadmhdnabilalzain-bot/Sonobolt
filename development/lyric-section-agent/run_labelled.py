"""Reuse separate saved ASR clocks and attach source-bound lyric section labels."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / 'playlist24-engine'))
from labelled_match import match_labelled


def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path):
    return json.loads(Path(path).read_bytes())


def run(saved, core, reference, output):
    saved, core, reference, output = map(Path, (saved, core, reference, output))
    common = core / '_temp/core-inputs/common/NORMALIZATION-RESULT.json'
    norm = read(common)
    previous = saved / '_temp/saved-asr/_temp/entry-lyrics/analysis/common/NORMALIZATION-RESULT.json'
    assert identity(previous) == identity(common)
    frames = norm['common_frames']
    assert norm['sample_rate_hz'] == 44100 and norm['channels'] == 2
    source = norm['files']['source']
    original = dict(source['input_identity'], native_frames=source['native_geometry']['frames'],
                    sample_rate_hz=source['native_geometry']['sample_rate_hz'])
    vocal = dict(norm['files']['vocals']['output_identity'], frames=frames, sample_rate_hz=44100)
    files = [common, previous, reference]
    full = list((saved / '_temp/saved-asr/_temp/entry-lyrics/transcription').glob('*/lyrics.json'))
    assert len(full) == 1
    rescan_path = saved / '_temp/entry-coverage-rescan/COVERAGE-RESCAN-RESULT.json'
    rescan = read(rescan_path)
    assert rescan['status'] == 'coverage_rescan_alternatives_complete'
    assert rescan['original_full_ASR_unchanged'] is True and rescan['owned_clips_removed'] == 2
    assert rescan['original_source_identity'] == {k: vocal[k] for k in ('bytes', 'sha256')}
    assert rescan['source_native_frames'] == frames and rescan['sample_rate_hz'] == 44100
    assert rescan['full_raw_ASR_identity'] == identity(full[0])
    analyses = [dict(id='full', kind='full', raw_bytes=full[0].read_bytes(),
                     raw_identity=identity(full[0]), source_identity=rescan['original_source_identity'],
                     frames=frames, offset_frames=0)]
    files.extend([full[0], rescan_path])
    assert len(rescan['alternatives']) == 2
    for index, row in enumerate(rescan['alternatives'], 1):
        path = saved / ('_temp/entry-coverage-rescan/CLIP-%02d-ASR.json' % index)
        assert identity(path) == row['raw_result_identity'] and row['source_pcm_clip_exact'] is True
        count = row['source_end_frame_exclusive'] - row['source_offset_frames']
        assert 0 <= row['source_offset_frames'] < row['source_end_frame_exclusive'] <= frames
        analyses.append(dict(id='clip-%02d' % index, kind='clip', raw_bytes=path.read_bytes(),
                             raw_identity=identity(path), source_identity=row['clip_identity'],
                             frames=count, offset_frames=row['source_offset_frames']))
        files.append(path)
    metric_path = core / '_temp/core-metric/METRIC-ANALYSIS.json'
    metric = read(metric_path)
    assert metric['status'] == 'comparison_complete' and metric['all_observed_inputs_unchanged'] is True
    assert metric['source_identity'] == source['output_identity']
    assert metric['normalization_identity'] == identity(common)
    assert metric['original_source_identity'] == source['input_identity']
    assert metric['source_frames'] == frames and metric['sample_rate_hz'] == 44100
    files.append(metric_path)
    before = {str(p): identity(p) for p in files}
    result = match_labelled(read(reference), analyses, original_source=original, vocal_source=vocal)
    downbeats = metric['decoders']['dbn']['downbeat_frames']
    assert len(downbeats) > 2 and all(type(x) is int and 0 <= x < frames for x in downbeats)
    assert all(b > a for a, b in zip(downbeats, downbeats[1:]))
    projections = []
    for section in result['sections']:
        candidate = section.get('selected_candidate')
        if candidate is None:
            continue
        first = candidate['start_word_interval_frames'][0]
        bars = [(a, b) for a, b in zip(downbeats, downbeats[1:]) if a <= first < b]
        if len(bars) != 1:
            continue
        a, b = bars[0]
        projections.append(dict(section_id=section['section_id'], label=section['label'],
                                occurrence=section['occurrence'], containing_bar_frames=[a, b],
                                word_after_bar_start_frames=first-a, bar_phase_verified=False))
    result['DBN_containing_bar_estimates'] = projections
    result['saved_input_identities'] = before
    result['normalization_identity'] = identity(common)
    result['metric_analysis_identity'] = identity(metric_path)
    result['new_ASR_or_audio_analysis_requested'] = False
    assert before == {str(p): identity(p) for p in files}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf8', newline='\n') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps({'status': 'labelled_crossmatch_complete', 'output_identity': identity(output),
                      'renderer_activation': False, 'musical_acceptance': False}))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for name in ('saved', 'core', 'reference', 'output'):
        p.add_argument('--' + name, required=True)
    a = p.parse_args()
    run(a.saved, a.core, a.reference, a.output)
