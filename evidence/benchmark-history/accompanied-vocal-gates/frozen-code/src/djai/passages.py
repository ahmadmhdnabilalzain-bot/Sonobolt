"""Dimension-specific evidence for two particular regions; no artistic score."""
import math
from .passage_activity import summarize_activity


def _region(report, start, end):
    duration = report['source']['duration_seconds']
    if not all(math.isfinite(v) for v in (start, end)) or not 0 <= start < end <= duration:
        raise ValueError('Passage must be finite and contained in its source.')
    analysis = report['analysis']
    frames = [f for f in analysis['timbre']['frames'] if start <= f['time_seconds'] < end]
    voices = [r['vocal_score'] for r in analysis.get('sound_evidence', {}).get('intervals', [])
              if r['start_seconds'] < end and r['end_seconds'] > start]
    chords = [r['label'] for r in analysis.get('harmony', {}).get('intervals', [])
              if r['start_seconds'] < end and r['end_seconds'] > start and r['label']]
    beats = [t for t in analysis['rhythm']['beats_seconds'] if start <= t <= end]
    intervals = [b-a for a,b in zip(beats, beats[1:])]
    import numpy as np
    median = float(np.median(intervals)) if len(intervals) >= 3 else None
    return {'source_sha256': report['source']['sha256'], 'start_seconds': start, 'end_seconds': end,
            'median_beat_interval_seconds': median,
            'beat_interval_relative_mad': float(np.median(np.abs(np.asarray(intervals)-median))/median) if median else None,
            'mean_low_band_ratio': sum(f['low_band_ratio'] for f in frames)/len(frames) if frames else None,
            'mean_rms_dbfs': sum(f['rms_dbfs'] for f in frames)/len(frames) if frames else None,
            'maximum_vocal_score': max(voices) if voices else None,
            'harmonic_labels': sorted(set(chords)),
            'source_activity': summarize_activity(report,start,end)}


def compare_passages(first, second, *, first_start, first_end, second_start, second_end):
    a, b = _region(first, first_start, first_end), _region(second, second_start, second_end)
    ratio = b['median_beat_interval_seconds']/a['median_beat_interval_seconds'] if a['median_beat_interval_seconds'] and b['median_beat_interval_seconds'] else None
    both_voice = None if a['maximum_vocal_score'] is None or b['maximum_vocal_score'] is None else min(a['maximum_vocal_score'], b['maximum_vocal_score'])
    return {'status': 'provisional', 'first': a, 'second': b,
            'second_tempo_multiplier_to_match_first': ratio,
            'both_have_vocal_evidence_score': both_voice,
            'shared_harmonic_candidates': sorted(set(a['harmonic_labels']) & set(b['harmonic_labels'])),
            'second_minus_first_level_db': b['mean_rms_dbfs']-a['mean_rms_dbfs'] if a['mean_rms_dbfs'] is not None and b['mean_rms_dbfs'] is not None else None,
            'limitations': ['Tempo uses median detected beat intervals; metrical-level errors and drift remain possible.',
                           'Vocal evidence is uncalibrated and does not determine whether phrases clash.',
                           'Shared chord candidates do not establish harmonic compatibility; absent candidates do not establish conflict.',
                           'No combined suitability or artistic-quality score is asserted.']}
