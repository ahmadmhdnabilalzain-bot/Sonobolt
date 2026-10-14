"""Declared native excerpt/control construction; execute only on Ubicloud.

No source files are edited. Outputs are private pilot inputs, never CI artifacts.
"""
import hashlib
from pathlib import Path
import struct

PREVIEW_SHA256 = 'fb9280723e033dd89dfcb4c63ae5bae07880401470823f3faf4a1951c2184d99'
PREVIEW_BYTES = 21168088
JOIN_FRAME = 613872
RATE = 44100
CHANNELS = 2


def inspect(data):
    """Exact RIFF/FLOAT32 geometry; rejects malformed or aliased chunk data."""
    if (data[:4] != b'RIFF' or data[8:12] != b'WAVE'
            or struct.unpack_from('<I', data, 4)[0] + 8 != len(data)):
        raise ValueError('Invalid native WAV geometry.')
    position, chunks = 12, {}
    while position < len(data):
        if position + 8 > len(data):
            raise ValueError('Incomplete native WAV chunk.')
        name = data[position:position + 4]
        size = struct.unpack_from('<I', data, position + 4)[0]
        end = position + 8 + size
        if end > len(data) or name in chunks:
            raise ValueError('Invalid or duplicate native WAV chunk.')
        chunks[name] = data[position + 8:end]
        position = end + (size & 1)
    if position != len(data) or b'fmt ' not in chunks or b'data' not in chunks:
        raise ValueError('Native WAV chunks incomplete.')
    fmt = chunks[b'fmt ']
    if len(fmt) < 16:
        raise ValueError('Native format incomplete.')
    tag, channels, rate, byte_rate, align, bits = struct.unpack_from('<HHIIHH', fmt)
    pcm = chunks[b'data']
    if (tag != 3 or channels != CHANNELS or rate != RATE or bits != 32
            or align != 8 or byte_rate != RATE * 8 or len(pcm) % align):
        raise ValueError('Expected bound stereo 44.1 kHz FLOAT32 geometry.')
    return {'frames': len(pcm) // align, 'rate': rate, 'channels': channels,
        'pcm': pcm, 'native_pcm_sha256': hashlib.sha256(pcm).hexdigest()}


def wav_bytes(pcm):
    fmt = struct.pack('<HHIIHH', 3, CHANNELS, RATE, RATE * 8, 8, 32)
    fact = struct.pack('<I', len(pcm) // 8)
    chunks = b'fmt ' + struct.pack('<I', len(fmt)) + fmt
    chunks += b'fact' + struct.pack('<I', 4) + fact
    chunks += b'data' + struct.pack('<I', len(pcm)) + pcm
    return b'RIFF' + struct.pack('<I', len(chunks) + 4) + b'WAVE' + chunks


def prepare(preview_path, private_directory):
    import numpy as np
    data = Path(preview_path).read_bytes()
    if len(data) != PREVIEW_BYTES or hashlib.sha256(data).hexdigest() != PREVIEW_SHA256:
        raise ValueError('Approved preview identity differs.')
    authority = inspect(data)
    if authority['frames'] <= JOIN_FRAME + 10 * RATE:
        raise ValueError('Approved preview lacks the fixed passage.')
    start, end = JOIN_FRAME - 10 * RATE, JOIN_FRAME + 10 * RATE
    baseline_pcm = authority['pcm'][start * 8:end * 8]
    baseline = np.frombuffer(baseline_pcm, dtype='<f4').astype(np.float64)
    if not np.isfinite(baseline).all():
        raise ValueError('Nonfinite source samples.')
    peak = float(np.abs(baseline).max())
    rms = float(np.sqrt(np.mean(baseline ** 2, dtype=np.float64)))
    if peak <= 0 or rms <= 0:
        raise ValueError('Silent passage cannot define this control.')
    threshold = peak * .1
    clipped = np.clip(baseline, -threshold, threshold)
    clipped_rms = float(np.sqrt(np.mean(clipped ** 2, dtype=np.float64)))
    matched = (clipped * (rms / clipped_rms)).astype('<f4')
    control_pcm = matched.tobytes()
    # Separate saved-data verification, without calling the generation operation.
    verified = inspect(wav_bytes(control_pcm))
    saved = np.frombuffer(verified['pcm'], dtype='<f4')
    expected = np.minimum(np.maximum(baseline, -threshold), threshold)
    expected = (expected * (rms / clipped_rms)).astype('<f4')
    if saved.tobytes() != expected.tobytes() or not np.isfinite(saved).all():
        raise ValueError('Saved control sample identity differs.')
    actual_rms = float(np.sqrt(np.mean(saved.astype(np.float64) ** 2)))
    if abs(actual_rms / rms - 1) > 1e-6 or baseline_pcm == control_pcm:
        raise ValueError('Control RMS or changed-sample contract differs.')
    root = Path(private_directory)
    root.mkdir(parents=True, exist_ok=True)
    cases = []
    for opaque, pcm in (('a', baseline_pcm), ('b', control_pcm)):
        path = root / (opaque + '.wav')
        with path.open('xb') as handle:
            handle.write(wav_bytes(pcm))
        saved_data = path.read_bytes()
        geometry = inspect(saved_data)
        if geometry['pcm'] != pcm or geometry['frames'] != 20 * RATE:
            raise ValueError('Saved input native identity differs.')
        cases.append({'case_id': opaque, 'path': str(path),
            'sha256': hashlib.sha256(saved_data).hexdigest(), 'bytes': len(saved_data),
            'native_pcm_sha256': geometry['native_pcm_sha256'], 'frames': geometry['frames']})
    return {'source_sha256': PREVIEW_SHA256, 'source_pcm_sha256': authority['native_pcm_sha256'],
        'source_start_frame': start, 'source_end_frame': end, 'join_frame': JOIN_FRAME,
        'rate': RATE, 'channels': CHANNELS, 'threshold': threshold,
        'baseline_rms': rms, 'control_rms': actual_rms, 'cases': cases,
        'professional_qualified': False}
