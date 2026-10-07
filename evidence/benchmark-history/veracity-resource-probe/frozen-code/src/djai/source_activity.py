"""Streaming channel-preserving measurements on estimated broad stems."""
from contextlib import ExitStack
import json
import math
from pathlib import Path
import re
import numpy as np
import soundfile as sf
from .cache import file_hash, fingerprint

NAMES = ('drums', 'bass', 'other', 'vocals')
RATE = 44100
BLOCK = 11025


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
        raise ValueError('Invalid source or model digest.')
    return value


def analyze_source_activity(separation_path: Path) -> dict:
    path = Path(separation_path).resolve()
    manifest_hash = file_hash(path)
    record = json.loads(path.read_text(encoding='utf-8'))
    if record.get('status') != 'complete':
        raise ValueError('Source separation must be complete.')
    source_hash = _digest(record['source_sha256'])
    model_hash = _digest(record['model']['sha256'])
    source = Path(record['source']).resolve()
    if file_hash(source) != source_hash:
        raise ValueError('Original source identity changed.')
    frames = record['canonical_frames']
    duration = record['duration_seconds']
    if isinstance(frames, bool) or not isinstance(frames, int) or not 0 < frames <= RATE * 1200:
        raise ValueError('Invalid canonical frame count.')
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 0 < duration <= 1200 or abs(duration - frames / RATE) > 1 / RATE:
        raise ValueError('Invalid separation duration.')
    stems = record['stems']
    if len(stems) != 4 or {s['name'] for s in stems} != set(NAMES):
        raise ValueError('Exactly four unique named stems required.')
    indexed = {s['name']: s for s in stems}
    identities = [(path, manifest_hash), (source, source_hash)]
    windows = []
    with ExitStack() as stack:
        readers = {}
        seen_paths = set()
        for name in NAMES:
            row = indexed[name]
            stem_path = Path(row['path']).resolve()
            if stem_path in seen_paths or stem_path == source:
                raise ValueError('Stem paths must be distinct derived files.')
            seen_paths.add(stem_path)
            digest = _digest(row['sha256'])
            if file_hash(stem_path) != digest:
                raise ValueError('Stem identity changed.')
            identities.append((stem_path, digest))
            if row['frames'] != frames or row['channels'] != 2 or row['sample_rate_hz'] != RATE or row['time_origin_seconds'] != 0:
                raise ValueError('Misaligned stem metadata.')
            reader = stack.enter_context(sf.SoundFile(stem_path))
            if reader.frames != frames or reader.channels != 2 or reader.samplerate != RATE:
                raise ValueError('Misaligned stem audio.')
            readers[name] = reader
        for start in range(0, frames, BLOCK):
            count = min(BLOCK, frames - start)
            measurements = {}
            energies = {}
            for name, reader in readers.items():
                samples = reader.read(count, dtype='float64', always_2d=True)
                if samples.shape != (count, 2) or not np.isfinite(samples).all():
                    raise ValueError('Invalid or nonfinite stem samples.')
                peak = float(np.max(np.abs(samples)))
                # Normalize before squaring to avoid overflow in intermediate arithmetic.
                rms = peak * float(np.sqrt(np.mean((samples / peak) ** 2))) if peak else 0.
                measurements[name] = {'rms': rms, 'sample_peak': peak,
                    'rms_dbfs': 20 * math.log10(rms) if rms else None}
                energies[name] = rms
            scale = max(energies.values())
            normalized = {name: (value / scale) ** 2 for name, value in energies.items()} if scale else {}
            total = sum(normalized.values())
            for name in NAMES:
                measurements[name]['sum_stem_energy_fraction'] = normalized[name] / total if total else None
            windows.append({'start_seconds': start / RATE, 'end_seconds': (start + count) / RATE,
                            'frames': count, 'stems': measurements})
    if any(file_hash(p) != digest for p, digest in identities):
        raise ValueError('Source, separation record or stem changed during measurement.')
    configuration = {'window_seconds': .25, 'window_frames': BLOCK, 'sample_rate_hz': RATE,
                     'channels': 2, 'energy_policy': 'Mean squared samples across both channels; no mono downmix.'}
    return {'status': 'complete', 'capability_status': 'measured', 'source_sha256': source_hash,
        'duration_seconds': duration, 'windows': windows, 'configuration': configuration,
        'separation_path': str(path), 'separation_sha256': manifest_hash,
        'separation_model_sha256': model_hash, 'separation_model': record['model'],
        'separation_configuration': record.get('configuration', {}),
        'implementation_fingerprint': fingerprint({'configuration': configuration, 'separation_sha256': manifest_hash}),
        'method': 'Quarter-second stereo RMS/sample peaks and normalized sum-of-stem-energy fractions.',
        'limitations': ['Measurements are on estimated separated stems, not independently observed original sources.',
            'Fractions normalize separate stem energies; cross terms and leakage prevent interpreting them as original-mixture contributions.',
            'Stem names do not establish instrument identity, musical role or voice presence.',
            'Zero-energy windows have null fractions; RMS dBFS is null for exact zero.',
            'Activity windows do not identify entrances, exits, phrases or perceptual energy.']}
