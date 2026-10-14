"""Admit the saved FFmpeg canonical original to the SVD native clock."""
from pathlib import Path
import hashlib
import math
import soundfile as sf


def file_sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def original_view(row, separation, clock):
    """Caller must first admit separation/clock through supervised origin checks.

    This validates physical identities/geometry, not trust in self-hashed JSON.
    Original recording identity and decoded view identity remain distinct.
    """
    if separation['source_sha256'] != row['source_sha256'] or file_sha(row['source_path']) != row['source_sha256']:
        raise ValueError('Original recording identity mismatch.')
    path = Path(separation['canonical_path'])
    digest = file_sha(path)
    if digest != separation['canonical_sha256']:
        raise ValueError('Canonical original identity mismatch.')
    header = sf.info(path)
    if (header.format not in ('WAV','WAVEX') or header.subtype != 'FLOAT'
        or header.samplerate != clock['sample_rate_hz'] or header.samplerate != 44100
        or header.channels != clock['channels'] or header.channels != 2
        or header.frames != clock['frames']):
        raise ValueError('Canonical original does not match FFmpeg SVD native clock.')
    return {'path': str(path), 'decoded_input_sha256': digest,
            'original_recording_sha256': row['source_sha256'],
            'decode_origin': 'supervised separation FFmpeg canonical original FLOAT WAV',
            'native_sample_rate_hz': header.samplerate, 'native_channels': header.channels,
            'native_full_frames': header.frames}


def coverage_note(full, prefix, *, rate, frames):
    """Keep sustained out-of-scope activity distinct from a short full event."""
    limit = min(frames, 120*rate)
    minimum = math.ceil(.15*rate)
    first = full[0] if full else None
    clipped = prefix[0] if prefix else None
    crossing = bool(first and first['start_frame'] < limit < first['end_frame'])
    insufficient = bool(crossing and clipped and clipped['end_frame']-clipped['start_frame'] < minimum
                        and first['end_frame']-first['start_frame'] >= minimum)
    return {'coverage_end_frame': limit, 'earliest_full_interval_crosses_coverage_boundary': crossing,
            'earliest_full_interval_duration_frames': first['end_frame']-first['start_frame'] if first else None,
            'earliest_in_scope_interval_duration_frames': clipped['end_frame']-clipped['start_frame'] if clipped else None,
            'insufficient_in_scope_persistence_of_sustained_full_interval': insufficient}
