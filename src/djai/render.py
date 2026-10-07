"""Bounded-memory, two-deck bass exchange for already aligned stereo WAVs.

This executes a supplied overlap; it does not find beats or select musical cues.
"""
from pathlib import Path
import math
import os
import tempfile

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

BLOCK = 16384
CROSSOVER_HZ = 180.0
CEILING = 10 ** (-1 / 20)


def render_transition(first: Path, second: Path, destination: Path,
                      overlap_seconds: float) -> dict:
    """Render A followed by B with complementary bass/high-band automation.

    The high band is input minus causal low pass (exact additive reconstruction,
    not a conventional phase-matched crossover). Bass exchange spans the central
    half of the overlap. A constant attenuation enforces -1 dBFS sample headroom;
    this is not a true-peak limiter. Output is stereo float WAV.
    """
    first, second, destination = map(lambda p: Path(p).resolve(),
                                     (first, second, destination))
    if not math.isfinite(overlap_seconds) or overlap_seconds <= 0:
        raise ValueError('overlap_seconds must be finite and positive')
    if destination in (first, second) or destination.exists():
        raise FileExistsError('Destination must be a new file distinct from inputs')
    with sf.SoundFile(first) as a, sf.SoundFile(second) as b:
        if any(f.format not in ('WAV', 'WAVEX') or f.channels != 2 for f in (a, b)):
            raise ValueError('Inputs must be stereo WAV files')
        if a.samplerate != b.samplerate or a.samplerate < 8000:
            raise ValueError('Inputs must have the same sample rate of at least 8000 Hz')
        rate = a.samplerate
        overlap = int(round(overlap_seconds * rate))
        if overlap < 2 or overlap > min(len(a), len(b)):
            raise ValueError('Overlap must span at least two samples and fit both inputs')
        offset = len(a) - overlap
        total = len(a) + len(b) - overlap
        source_stats = [p.stat() for p in (first, second)]
        sos = butter(2, CROSSOVER_HZ, fs=rate, output='sos')
        states = [np.zeros((len(sos), 2, 2)), np.zeros((len(sos), 2, 2))]
        destination.parent.mkdir(parents=True, exist_ok=True)
        peak = 0.0
        with tempfile.TemporaryDirectory(prefix='djai-render-', dir=destination.parent) as scratch:
            raw = Path(scratch) / 'unscaled.wav'
            # Attenuation is known only after this pass. Preserve the finite
            # float64 mix here so float32 conversion cannot overflow first.
            with sf.SoundFile(raw, mode='w', samplerate=rate, channels=2, subtype='DOUBLE') as out:
                for start in range(0, total, BLOCK):
                    count = min(BLOCK, total-start)
                    timeline = np.arange(start, start+count)
                    decks = []
                    lows = []
                    for index, (reader, origin) in enumerate(((a, 0), (b, offset))):
                        data = np.zeros((count, 2))
                        mask = (timeline >= origin) & (timeline < origin+len(reader))
                        n = int(mask.sum())
                        if n:
                            chunk = reader.read(n, dtype='float64', always_2d=True)
                            if len(chunk) != n or not np.isfinite(chunk).all():
                                raise ValueError('Truncated or nonfinite input audio')
                            data[mask] = chunk
                        low, states[index] = sosfilt(sos, data, axis=0, zi=states[index])
                        decks.append(data)
                        lows.append(low)
                    progress = np.clip((timeline-offset)/(overlap-1), 0, 1)[:, None]
                    bass = np.clip((progress-.25)/.5, 0, 1)
                    bass = bass*bass*(3-2*bass)
                    mixed = ((decks[0]-lows[0])*(1-progress)
                             + (decks[1]-lows[1])*progress
                             + lows[0]*(1-bass) + lows[1]*bass)
                    if not np.isfinite(mixed).all():
                        raise ValueError('Nonfinite rendered audio')
                    peak = max(peak, float(np.max(np.abs(mixed))))
                    out.write(mixed)
            if any((p.stat().st_size, p.stat().st_mtime_ns) != (s.st_size, s.st_mtime_ns)
                   for p, s in zip((first, second), source_stats)):
                raise ValueError('Input changed during rendering')
            gain = min(1.0, CEILING/peak) if peak else 1.0
            # Exclusive creation also protects against another writer racing us.
            fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, 'wb') as handle:
                    with sf.SoundFile(handle, mode='w', samplerate=rate, channels=2,
                                      format='WAV', subtype='FLOAT') as out:
                        with sf.SoundFile(raw) as source:
                            for block in source.blocks(blocksize=BLOCK, dtype='float64', always_2d=True):
                                scaled = block*gain
                                if not np.isfinite(scaled).all():
                                    raise ValueError('Nonfinite audio during render publication')
                                with np.errstate(over='ignore', invalid='ignore'):
                                    published = scaled.astype(np.float32)
                                if not np.isfinite(published).all():
                                    raise ValueError('Rendered audio exceeds finite FLOAT output range')
                                out.write(published)
            except BaseException:
                destination.unlink(missing_ok=True)
                raise
    return {'status': 'complete', 'path': str(destination), 'sample_rate': rate,
            'channels': 2, 'frames': total, 'duration_seconds': total/rate,
            'overlap_frames': overlap, 'second_start_frame': offset,
            'method': 'complementary-residual-two-band-bass-exchange-v1',
            'crossover_hz': CROSSOVER_HZ, 'unscaled_sample_peak': peak,
            'gain': gain, 'sample_peak_upper_estimate': peak*gain,
            'sample_headroom_db': -20*math.log10(peak*gain) if peak else None,
            'limits': ['Inputs must already be temporally aligned; no beatmatching or time stretch.',
                       'Causal low-pass residual split; crossover coloration during exchange is possible.',
                       'Sample peak headroom only; intersample peaks are not limited.',
                       'Technical execution does not establish musical transition quality.']}
