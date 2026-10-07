"""Transparent restricted-vocabulary harmonic candidates, not key recognition."""
import numpy as np

NAMES = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')


def harmonic_candidates(times, chroma, rms_db):
    result = {'status': 'unavailable', 'intervals': [],
              'method': 'Two-second normalized chroma means compared with 24 equal-weight major/minor triad templates; retain three alternatives and raw cosine scores.',
              'score_kind': 'uncalibrated_heuristic',
              'limitations': ['Restricted Western major/minor vocabulary; no key, inversion, extended chord or maqam inference.',
                             'Overtones and melodic notes can resemble unsupported chords. Scores are not probabilities.',
                             'Fixed windows can straddle harmonic changes. Low score means unknown, not no harmony.']}
    templates, labels = [], []
    for root, name in enumerate(NAMES):
        for quality, third in [('major', 4), ('minor', 3)]:
            vector = np.zeros(12)
            vector[[(root + offset) % 12 for offset in (0, third, 7)]] = 1 / np.sqrt(3)
            templates.append(vector)
            labels.append(f'{name} {quality}')
    templates = np.asarray(templates)
    times = np.asarray(times)
    if not len(times):
        return result
    for start in np.arange(0, times[-1], 2):
        selected = (times >= start) & (times < start + 2) & (rms_db > -60)
        if not np.any(selected):
            continue
        vector = chroma[:, selected].mean(axis=1)
        norm = np.linalg.norm(vector)
        if norm < 1e-9:
            continue
        scores = templates @ (vector / norm)
        best = np.argsort(scores)[-3:][::-1]
        # A strong match alone is insufficient when templates tie.
        accepted = scores[best[0]] >= .8 and scores[best[0]] - scores[best[1]] >= .08
        result['intervals'].append({'start_seconds': float(start),
                                   'end_seconds': float(min(start + 2, times[-1])),
                                   'status': 'candidate' if accepted else 'uncertain',
                                   'label': labels[best[0]] if accepted else None,
                                   'alternatives': [{'label': labels[i], 'similarity': round(float(scores[i]), 6)} for i in best]})
    if result['intervals']:
        result['status'] = 'candidates'
    return result
