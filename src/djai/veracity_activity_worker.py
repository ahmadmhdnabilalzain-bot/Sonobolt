"""Experimental complete-source voice evidence; independent of lyric gates."""
import json
from pathlib import Path
import sys
import time

import numpy as np
import soundfile as sf

from .audio import decode_file, native_decoded_timeline
from .cache import atomic_json, file_hash, fingerprint
from .veracity_model import installed_veracity_model, load_veracity_state


def work(job):
    source, destination = Path(job['source']), Path(job['destination'])
    if file_hash(source) != job['source_sha256']:
        raise ValueError('Voice activity source changed before decoding.')
    canonical = destination / 'canonical.wav'
    started = time.monotonic()
    source_clock = native_decoded_timeline(source, expected_sha256=job['source_sha256'])
    source_timeline = source_clock['source_timeline']
    if file_hash(source) != job['source_sha256']:
        raise ValueError('Voice activity source changed during decoding.')
    decode_file(source, canonical, sample_rate=22050, channels=1)
    timings = {'decode_seconds': time.monotonic() - started}
    info = sf.info(canonical)
    if (info.samplerate != 22050 or info.channels != 1 or info.subtype != 'FLOAT'
            or not 513 <= info.frames <= 26460000
            or abs(info.duration - source_timeline['duration_seconds']) > .02):
        raise ValueError('Invalid voice activity canonical timeline.')
    canonical_hash = file_hash(canonical)
    if file_hash(source) != job['source_sha256']:
        raise ValueError('Voice activity source changed during decoding.')
    from .veracity_network import build_network
    from .veracity_streaming import stream_logits, smooth_scores
    import torch
    started = time.monotonic()
    state, manifest = load_veracity_state()
    model = build_network().load_tensor_state(state)
    timings['restricted_load_seconds'] = time.monotonic() - started
    started = time.monotonic()
    logits = stream_logits(model, canonical, output_chunk_frames=16)
    scores = torch.sigmoid(torch.from_numpy(logits)).numpy()
    smoothed = smooth_scores(scores)
    count = 1 + info.frames // 315
    if (len(logits) != count or len(smoothed) != count
            or not np.isfinite(logits).all() or not np.isfinite(smoothed).all()):
        raise ValueError('Invalid complete voice score timeline.')
    timings['inference_seconds'] = time.monotonic() - started
    if (file_hash(source) != job['source_sha256']
            or file_hash(canonical) != canonical_hash
            or installed_veracity_model() != manifest):
        raise ValueError('Voice activity source, canonical or model changed during inference.')
    configuration = {
        'output_chunk_frames': 16, 'sample_rate_hz': 22050, 'hop_samples': 315,
        'context_frames': 115, 'spectrogram_border_frames': 57,
        'smoothing': '56-frame upper median; replicate 28 left/27 right; rank 29',
        'diagnostic_threshold': .51, 'comparison': 'strictly_greater',
        'silence_shortcut': False,
    }
    result = {
        'status': 'complete', 'evidence_kind': 'dedicated_voice_activity',
        'source_sha256': job['source_sha256'],
        'source_duration_seconds': source_clock['source_duration_seconds'],
        'source_timeline': source_timeline,
        'canonical': {'path': str(canonical), 'sha256': canonical_hash,
                      'frames': info.frames, 'sample_rate_hz': 22050,
                      'channels': 1, 'duration_seconds': info.duration},
        'model': manifest, 'configuration': configuration, 'timings': timings,
        'implementation_fingerprint': fingerprint({'voice_activity': configuration, 'model': manifest}),
        'frame_count': count, 'frame_centers_seconds': [i / 70 for i in range(count)],
        'raw_logits': logits.tolist(), 'raw_scores': scores.tolist(),
        'author_smoothed_scores': smoothed.tolist(),
        'raw_max': float(scores.max()), 'smoothed_max': float(smoothed.max()),
        'author_threshold_pass_frames': int(np.count_nonzero(smoothed > .51)),
        'limitations': [
            'Experimental model evidence; not a production lyric gate or calibrated voice probability.',
            'Low scores do not establish instrumental audio, voice absence or unintelligible lyrics.',
            'Frame centers and threshold crossings are not verified voice onset/offset annotations.',
            'A terminal frame can equal the recording duration and has no following positive-length bin.',
            'Passing-frame counts are not exact vocal duration or accuracy.',
            'Internal chunks use real recording context; only true recording edges receive padding.',
            'FFmpeg resampling is not established as numerically identical to the legacy training frontend.',
            'Container duration is descriptive; source time uses native decoded frames rounded to six decimals, and any uncovered canonical tail remains unknown.',
        ],
    }
    atomic_json(destination / 'voice-activity.json', result)
    return result


if __name__ == '__main__':
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination']) / 'worker-error.json',
                    {'type': type(error).__name__, 'error': str(error)})
        raise
