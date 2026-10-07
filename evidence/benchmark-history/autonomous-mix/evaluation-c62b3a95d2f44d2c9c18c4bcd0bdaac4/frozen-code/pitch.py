"""Monophonic pitch candidates; never a polyphonic transcription or voice detector."""
import librosa
import numpy as np


def pitch_candidates(y, sr):
    result = {'status': 'unavailable', 'frames': [],
              'method': 'YIN in eight-second chunks, 2048-sample frames and 512-sample hops; 65-1000 Hz search; silence gate at -60 dBFS.',
              'score_kind': 'not_applicable',
              'limitations': ['YIN assumes a single pitched source. Mixtures, percussion and noise can produce false pitch.',
                             'Candidates are not melody, instrument identity, voicing, key or maqam labels.',
                             'Chunk edges lack preceding context. Octave errors and out-of-range pitches are possible.']}
    for start in range(0, len(y), 8 * sr):
        chunk = y[start:start + 8 * sr]
        if len(chunk) < 2048 or np.sqrt(np.mean(chunk ** 2)) < .001:
            continue
        f0 = librosa.yin(chunk, fmin=65, fmax=1000, sr=sr, frame_length=2048, hop_length=512)
        rms = librosa.feature.rms(y=chunk, frame_length=2048, hop_length=512)[0]
        for i in range(0, min(len(f0), len(rms)), 4):
            seconds = (start + i * 512) / sr
            if seconds >= len(y) / sr or rms[i] < .001 or not np.isfinite(f0[i]):
                continue
            result['frames'].append({'time_seconds': round(seconds, 6),
                                     'frequency_hz': round(float(f0[i]), 4),
                                     'cents_from_a440': round(float(1200 * np.log2(f0[i] / 440)), 3)})
    if result['frames']:
        result['status'] = 'candidates'
    return result
