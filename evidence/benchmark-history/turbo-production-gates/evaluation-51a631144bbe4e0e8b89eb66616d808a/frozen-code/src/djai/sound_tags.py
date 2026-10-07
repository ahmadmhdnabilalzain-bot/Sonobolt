"""Independent sound evidence; uncalibrated scores are not asserted absences."""
import numpy as np
from .audio import decoded_stream
from .tag_model import Cnn6Inference


def content_candidate(vocal_score, instrument_score, rms_dbfs):
    if rms_dbfs < -70:
        return 'silence'
    if vocal_score >= .5 and instrument_score >= .5:
        return 'vocals_with_accompaniment'
    if vocal_score >= .7 and instrument_score < .1:
        return 'vocal_only'
    if instrument_score >= .7 and vocal_score < .1:
        return 'instrumental_only'
    return 'uncertain'


def sound_groups(model):
    # AudioSet is a graph: Choir occurs under both voice and musical instruments.
    # Vocal classes cannot independently establish instrumental accompaniment.
    voice_ids=set().union(*(model.descendants(root) for root in ['/m/09l8g','/m/01w250','/m/0y4f8']))
    all_instruments=model.descendants('/m/04szw')
    instrument_ids=all_instruments-voice_ids
    voice=[i for i,row in enumerate(model.labels) if row['mid'] in voice_ids]
    instruments=[i for i,row in enumerate(model.labels) if row['mid'] in instrument_ids]
    if not voice or not instruments:
        raise ValueError('Sound vocabulary does not cover required evidence groups.')
    return voice,instruments,sorted(all_instruments & voice_ids)


def analyze_sounds(path, duration, *, model_name='cnn6', window_seconds=2):
    if model_name not in {'cnn6','cnn14'} or window_seconds not in {2,10}:
        raise ValueError('Unsupported sound model or context window.')
    if model_name=='cnn14':
        from .tag_model_cnn14 import Cnn14Inference
        model=Cnn14Inference()
    else:
        model=Cnn6Inference()
    voice,instruments,excluded_vocal_ids = sound_groups(model)
    rows = []
    sr, frames, offset = 32000, int(window_seconds*32000), 0
    with decoded_stream(path, mono=True, sample_rate=sr) as stream:
        while True:
            raw = stream.read(frames*4)
            if not raw:
                break
            if len(raw)%4:
                raise ValueError('Incomplete sound analysis sample.')
            y = np.frombuffer(raw, dtype='<f4').copy()
            if not np.all(np.isfinite(y)):
                raise ValueError('Nonfinite sound analysis input.')
            start, end = offset/sr, min(duration, (offset+len(y))/sr)
            if end <= start:
                break
            level = float(20*np.log10(max(1e-8, np.sqrt(np.mean(y.astype(np.float64)**2)))))
            if level < -70:
                scores = np.zeros(527)
            else:
                scores = model(np.pad(y, (0, frames-len(y))))
            if scores.shape != (527,) or not np.all(np.isfinite(scores)) or np.any((scores<0)|(scores>1)):
                raise ValueError('Invalid sound-classifier output.')
            v, inst = float(max(scores[voice])), float(max(scores[instruments]))
            ranked = sorted(instruments, key=lambda i: float(scores[i]), reverse=True)[:8]
            rows.append({'start_seconds': start, 'end_seconds': end, 'rms_dbfs': level,
                         'vocal_score': v, 'instrument_score': inst,
                         'candidate_content_type': content_candidate(v, inst, level),
                         'instrument_candidates': [{'id': model.labels[i]['mid'], 'label': model.labels[i]['display_name'],
                                                   'score': float(scores[i])} for i in ranked],
                         'class_scores': [float(x) for x in scores]})
            offset += len(y)
    if abs(offset/sr-duration) > .1:
        raise ValueError('Sound evidence does not cover the canonical timeline.')
    proportions = {}
    for row in rows:
        key = row['candidate_content_type']
        proportions[key] = proportions.get(key, 0)+(row['end_seconds']-row['start_seconds'])/duration
    return {'status': 'estimated', 'method': f'PANNs {model_name}, original audio mono 32kHz, consecutive {window_seconds}-second windows.',
            'score_kind': 'uncalibrated_model', 'model': model.manifest, 'window_seconds': window_seconds,
            'intervals': rows, 'candidate_duration_proportions': proportions,
            'vocabulary': [{'id': r['mid'], 'label': r['display_name']} for r in model.labels],
            'instrument_vocabulary': [model.labels[i]['display_name'] for i in instruments],
            'decision_policy': {'version': 'development-2-disjoint-taxonomy',
                                'vocal_roots':['/m/09l8g','/m/01w250','/m/0y4f8'],
                                'instrument_root':'/m/04szw','excluded_vocal_instrument_ids':excluded_vocal_ids, 'presence': .5, 'single_source_presence': .7,
                                'low_evidence': .1, 'silence_dbfs': -70, 'calibrated': False},
            'limitations': ['All content labels and instrument names are candidates, not validated classifications.',
                           'Low score does not prove absence; voice-like instruments and faint vocals can confuse the model.',
                           f'{window_seconds}-second windows do not establish exact entrances, exits or word boundaries.',
                           'Vocabulary coverage is not measured accuracy; unsupported world instruments remain unknown.',
                           'No language, lyrics or singer identity is inferred.']}
