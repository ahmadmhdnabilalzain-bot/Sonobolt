"""Bounded, transposition-sensitive acoustic repetition evidence."""
import numpy as np


def repeated_passages(times, chroma, rms_db):
    result = {'status': 'unavailable', 'pairs': [],
              'method': 'One-second chroma means; eight-second aligned cosine similarity, excluding overlapping passages; at most 1200 bins and 20 pairs.',
              'score_kind': 'uncalibrated_heuristic',
              'limitations': ['Similar harmony does not establish chorus, verse or musical function.',
                             'Fixed-speed comparison can miss tempo changes and transposed repeats.',
                             'Constant or weakly varying passages are excluded; genuine repetitions can be missed.']}
    times, chroma, rms_db = np.asarray(times), np.asarray(chroma), np.asarray(rms_db)
    if not len(times):
        return result
    bins = min(1200, int(times[-1]))
    if bins < 16:
        return result
    values = np.zeros((bins, 12))
    active = np.zeros(bins, dtype=bool)
    for index in range(bins):
        selected = (times >= index) & (times < index + 1) & (rms_db > -60)
        if np.any(selected):
            values[index] = chroma[:, selected].mean(axis=1)
            active[index] = True
    values /= np.maximum(np.linalg.norm(values, axis=1, keepdims=True), 1e-12)
    candidates = []
    width = 8
    windows = np.lib.stride_tricks.sliding_window_view(values, width, axis=0).transpose(0, 2, 1)
    valid = np.lib.stride_tricks.sliding_window_view(active, width).all(axis=1)
    for first in range(bins - width + 1):
        a = values[first:first + width]
        if not active[first:first + width].all() or np.mean(np.std(a, axis=0)) < .035:
            continue
        scores = np.einsum('ijk,jk->i', windows, a) / width
        eligible = np.flatnonzero((scores >= .95) & valid & (np.arange(len(scores)) >= first + width))
        # Retain a bounded shortlist per anchor before global suppression.
        eligible = sorted(eligible, key=lambda index: scores[index], reverse=True)[:20]
        candidates.extend((float(scores[second]), first, int(second)) for second in eligible)
    # Suppress nearby duplicate windows along the same recurrence diagonal.
    for score, first, second in sorted(candidates, reverse=True):
        if any(abs(first-p['first_start_seconds']) < width and
               abs(second-p['second_start_seconds']) < width for p in result['pairs']):
            continue
        result['pairs'].append({'first_start_seconds': first, 'second_start_seconds': second,
                                'duration_seconds': width, 'similarity': round(score, 6)})
        if len(result['pairs']) == 20:
            break
    result['status'] = 'candidates' if result['pairs'] else 'unavailable'
    return result
