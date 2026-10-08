"""Short, guarded experimental inference; not the production vocal gate."""
import json
from pathlib import Path
import sys
import time

import numpy as np
import soundfile as sf

from .audio import decode_file, native_decoded_timeline
from .cache import atomic_json, file_hash, fingerprint
from .veracity_model import installed_veracity_model, load_veracity_state


def smooth_author_scores(scores):
    """56-frame upper median: replicate 28 left and 27 right, rank 29."""
    values = np.asarray(scores)
    if values.ndim != 1 or not 1 <= len(values) <= 2101 or not np.isfinite(values).all() or np.any((values < 0) | (values > 1)):
        raise ValueError('Invalid bounded voice scores.')
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(values, (28, 27), mode='edge'), 56)
    return np.partition(windows, 28, axis=1)[:, 28]


def work(job):
    source, destination = Path(job['source']), Path(job['destination'])
    if file_hash(source) != job['source_sha256']:
        raise ValueError('Voice-probe source changed.')
    source_clock = native_decoded_timeline(source, expected_sha256=job['source_sha256'])
    if not .025 <= source_clock['source_timeline']['duration_seconds'] <= 30:
        raise ValueError('Voice probe requires 0.025–30 seconds.')
    timings = {}
    started = time.monotonic()
    canonical = destination / 'canonical.wav'
    decode_file(source, canonical, sample_rate=22050, channels=1)
    timings['decode_seconds'] = time.monotonic() - started
    info = sf.info(canonical)
    if info.samplerate != 22050 or info.channels != 1 or info.subtype != 'FLOAT' or not 513 <= info.frames <= 661500:
        raise ValueError('Invalid voice-probe canonical format/length.')
    if abs(info.frames / 22050 - source_clock['source_timeline']['duration_seconds']) > .02:
        raise ValueError('Voice-probe decoded duration mismatch.')
    canonical_hash = file_hash(canonical)
    waveform, _ = sf.read(canonical, dtype='float32', always_2d=False)
    if len(waveform) != info.frames or not np.isfinite(waveform).all() or np.any(np.abs(waveform) > 1e6):
        raise ValueError('Invalid voice-probe samples.')
    from .veracity_network import build_network, predict_logits
    started = time.monotonic()
    state, manifest = load_veracity_state()
    model = build_network()
    model.load_tensor_state(state)
    model.eval()
    timings['restricted_load_seconds'] = time.monotonic() - started
    started = time.monotonic()
    import torch
    logits = np.asarray(predict_logits(model, waveform, batch_size=16))
    scores = torch.sigmoid(torch.from_numpy(logits)).numpy()
    if len(scores) != 1 + info.frames // 315:
        raise ValueError('Unexpected voice score timeline.')
    smoothed = smooth_author_scores(scores)
    timings['inference_seconds'] = time.monotonic() - started
    if file_hash(source) != job['source_sha256'] or file_hash(canonical) != canonical_hash or installed_veracity_model() != manifest:
        raise ValueError('Voice probe input/model changed during inference.')
    result = {
        'status': 'complete', 'source_sha256': job['source_sha256'],
        'source_duration_seconds': source_clock['source_duration_seconds'],
        'source_timeline': source_clock['source_timeline'],
        'canonical': {'path': str(canonical), 'sha256': canonical_hash, 'frames': info.frames,
                      'sample_rate_hz': 22050, 'channels': 1, 'duration_seconds': info.frames / 22050},
        'model': manifest, 'timings': timings,
        'state_tensor_count': len(state), 'state_scalar_count': sum(t.numel() for t in state.values()),
        'configuration': {'output_chunk_frames': 16, 'sample_rate_hz': 22050, 'hop_samples': 315,
                          'spectrogram_border_frames': 57, 'threshold': .51, 'comparison': 'strictly_greater',
                          'smoothing': '56-frame upper median; replicate 28 left/27 right; rank 29'},
        'frame_centers_seconds': [i / 70 for i in range(len(scores))],
        'raw_logits': logits.tolist(), 'raw_scores': scores.tolist(), 'author_smoothed_scores': smoothed.tolist(),
        'zero_spectrum_context_frames': [115 - (min(len(scores), i + 58) - max(0, i - 57)) for i in range(len(scores))],
        'context_definition': 'Count of padded magnitude-spectrum frames in each 115-frame receptive context; STFT boundary reflection is a separate operation.',
        'raw_max': float(scores.max()), 'smoothed_max': float(smoothed.max()),
        'author_threshold_pass_frames': int(np.count_nonzero(smoothed > .51)),
        'implementation_fingerprint': fingerprint({'experiment': 'veracity-resource-v1', 'model': manifest}),
        'limitations': [
            'Resource/compatibility probe only; no independent voice-accuracy or frame-timing reference scored.',
            'Model scores and author threshold are not local calibration or verified voice absence.',
            'FFmpeg canonical resampling is recorded; parity with legacy librosa/resampy kaiser_best is not established.',
            'Prepared 16 kHz inputs retain that bandwidth limit after conversion to 22.05 kHz.',
            'Frame centers are k/70 and can reach the right endpoint; they are not sample-exact voice boundaries.',
        ],
    }
    atomic_json(destination / 'veracity-probe.json', result)
    return result


if __name__ == '__main__':
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination']) / 'worker-error.json', {'type': type(error).__name__, 'error': str(error)})
        raise
