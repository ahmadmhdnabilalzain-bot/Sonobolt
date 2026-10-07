"""Prepare a bounded deck passage with explicit cue and tempo controls."""
import math
from pathlib import Path
import subprocess
import tempfile
import os
import numpy as np
import soundfile as sf
from .audio import probe, executable, _hidden, MAX_SECONDS
from .cache import file_hash


def prepare_deck(source, destination, *, start_seconds=0., duration_seconds=30., tempo=1.):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if destination.exists() or source == destination:
        raise ValueError('Deck output must be a new file.')
    if not all(math.isfinite(v) for v in (start_seconds, duration_seconds, tempo)):
        raise ValueError('Deck controls must be finite.')
    if start_seconds < 0 or not 0 < duration_seconds <= MAX_SECONDS or not .8 <= tempo <= 1.25:
        raise ValueError('Invalid cue/duration or tempo outside prototype range 0.8-1.25.')
    metadata = probe(source)
    if start_seconds + duration_seconds > metadata['duration_seconds'] + .001:
        raise ValueError('Requested passage extends beyond the recording.')
    # Decode/trimming operates on decoded samples, avoiding codec seek ambiguity.
    identity = file_hash(source)
    frames = round(duration_seconds * 44100 / tempo)
    if frames < 1:
        raise ValueError('Requested passage must span at least one output sample.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    trim_filters = f'atrim=start={start_seconds}:duration={duration_seconds},asetpts=PTS-STARTPTS'
    with tempfile.TemporaryDirectory(prefix='djai-deck-', dir=destination.parent) as scratch:
        def decode_attempt(name, native_padding):
            if file_hash(source) != identity:
                raise ValueError('Source changed before deck decode attempt.')
            raw_path = Path(scratch)/name
            filters = trim_filters
            if native_padding:
                filters += ',apad=pad_len=1'
            if tempo != 1:
                filters += f',rubberband=tempo={tempo}:pitch=1'
            result = subprocess.run([executable('ffmpeg'), '-nostdin', '-v', 'error', '-xerror', '-n',
                                     '-protocol_whitelist', 'file,pipe', '-i', str(source), '-map', '0:a:0', '-vn',
                                     '-af', filters, '-ac', '2', '-ar', '44100', '-c:a', 'pcm_f32le', str(raw_path)],
                                    capture_output=True, timeout=180, **_hidden())
            if result.returncode:
                raise ValueError('Deck preparation failed: '+result.stderr[-800:].decode(errors='replace'))
            details = sf.info(raw_path)
            if details.samplerate != 44100 or details.channels != 2:
                raise ValueError('Decoder did not produce canonical stereo 44100 Hz audio.')
            return raw_path, details
        raw, info = decode_attempt('raw.wav', 0)
        initial_raw_frames = info.frames
        retried = tempo != 1 and 0 < info.frames < frames - 2205
        retry_frames = None
        if retried:
            # Bounded EOF recovery only after an actual short-output failure.
            # Do not pad successful inputs: +1 can itself create an exact EOF block.
            raw, info = decode_attempt('retry-one-native-zero.wav', 1)
            retry_frames = info.frames
        if info.frames == 0 or abs(info.frames - frames) > 2205:
            raise ValueError('Passage unavailable or stretched duration differs by more than 50 ms. '
                             f'Expected frames={frames}; initial frames={initial_raw_frames}; '
                             f'retry frames={retry_frames}; native padding={1 if retried else 0}.')
        if file_hash(source) != identity:
            raise ValueError('Source changed during deck preparation.')
        raw_frames = info.frames
        # Publish a precise timeline, recording any small decoder/stretch tail correction.
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, 'wb') as handle, sf.SoundFile(raw) as reader:
                with sf.SoundFile(handle, mode='w', format='WAV', samplerate=44100, channels=2, subtype='FLOAT') as writer:
                    remaining = frames
                    while remaining:
                        count = min(16384, remaining)
                        audio = reader.read(count, dtype='float32', always_2d=True)
                        if not np.isfinite(audio).all():
                            raise ValueError('Nonfinite decoded deck audio.')
                        if len(audio) < count:
                            audio = np.pad(audio, ((0,count-len(audio)),(0,0)))
                        writer.write(audio)
                        remaining -= count
                if file_hash(source) != identity:
                    raise ValueError('Source changed during deck publication.')
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
    return {'source_path': str(source), 'source_sha256': identity, 'path': str(destination),
            'source_start_seconds': start_seconds, 'source_duration_seconds': duration_seconds,
            'tempo_multiplier': tempo, 'frames': frames, 'sample_rate_hz': info.samplerate,
            'raw_duration_error_samples': raw_frames - frames,
            'decode_recovery': {'attempt_count': 2 if retried else 1,
                'initial_raw_frames': initial_raw_frames, 'initial_error_samples': initial_raw_frames - frames,
                'retry_raw_frames': retry_frames,
                'retry_error_samples': retry_frames - frames if retry_frames is not None else None,
                'native_zero_padding_samples': 1 if retried else 0,
                'method': 'One native zero sample before RubberBand only after nonempty stretched output falls short by more than 2205 frames.' if retried else 'Original decode accepted; no recovery.',
                'guard_samples': 2205, 'limitations': ['Bounded FFmpeg EOF recovery, not a universal flush fix or musical timing guarantee.']},
            'tail_padding_samples': max(0,frames-raw_frames), 'tail_trim_samples': max(0,raw_frames-frames),
            'duration_error_samples': 0,
            'method': 'FFmpeg decoded trim and Rubber Band constant tempo, pitch multiplier 1; float stereo 44100 Hz.'}
