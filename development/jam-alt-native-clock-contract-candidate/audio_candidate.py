"""Bounded local decoding and source-domain measurements, without source writes."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ANALYSIS_RATE = 22050
MAX_SECONDS = 20 * 60
MAX_DECODE_SECONDS = 180
EXTENSIONS = {'.wav', '.mp3', '.flac', '.ogg', '.m4a', '.aac', '.aif', '.aiff', '.opus', '.wma'}


class AudioError(ValueError):
    """Readable input/decoder error."""


def executable(name: str) -> str:
    suffix = '.exe' if os.name == 'nt' else ''
    local = ROOT / '.runtime' / 'ffmpeg' / (name + suffix)
    found = str(local) if local.exists() else shutil.which(name)
    if not found:
        raise AudioError(f'{name} is missing. Run Setup.ps1 to install local dependencies.')
    return found


def probe(path: Path) -> dict:
    path = path.resolve()
    if not path.is_file():
        raise AudioError(f'Audio file does not exist: {path}')
    if path.suffix.lower() not in EXTENSIONS:
        raise AudioError('Unsupported extension. Select WAV, MP3, FLAC, OGG, M4A, AAC, AIFF, OPUS or WMA.')
    if path.stat().st_size > 2 * 1024 ** 3:
        raise AudioError('This baseline accepts files up to 2 GB.')
    command = [executable('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
               '-select_streams', 'a:0', '-show_entries',
               'stream=sample_rate,channels,duration:format=duration', '-of', 'json', str(path)]
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                                errors='replace', timeout=30, **_hidden())
        data = json.loads(result.stdout) if result.returncode == 0 else {}
        stream = data.get('streams', [])[0]
        duration = float(stream.get('duration', data.get('format', {}).get('duration', 0)))
        rate, channels = int(stream['sample_rate']), int(stream['channels'])
    except (IndexError, KeyError, ValueError, subprocess.TimeoutExpired) as exc:
        raise AudioError('Could not decode this audio file or determine its duration.') from exc
    if not math.isfinite(duration) or duration <= 0:
        raise AudioError('Audio has no valid positive duration.')
    if duration > MAX_SECONDS + .1:
        raise AudioError('This baseline accepts individual recordings up to 20 minutes; it never silently truncates.')
    if not 8000 <= rate <= 192000 or not 1 <= channels <= 8:
        raise AudioError('Supported source range is 8–192 kHz and 1–8 channels.')
    return {'name': path.name, 'path': str(path), 'sample_rate_hz': rate,
            'channels': channels, 'duration_seconds': duration}


def _hidden() -> dict:
    return {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}


def decode_file(path: Path, destination: Path, *, sample_rate: int, channels: int) -> None:
    """Create a bounded canonical float WAV without holding a decoder during inference."""
    if destination.exists() or path.resolve() == destination.resolve():
        raise AudioError('Canonical decode destination must be a new file.')
    if sample_rate not in {16000, 22050, 32000, 44100, 48000} or channels not in {1, 2}:
        raise AudioError('Unsupported canonical format.')
    probe(path)
    try:
        result = subprocess.run([executable('ffmpeg'), '-nostdin', '-v', 'error', '-xerror', '-n',
                '-protocol_whitelist', 'file,pipe', '-i', str(path.resolve()), '-map', '0:a:0', '-vn',
                '-t', str(MAX_SECONDS+1), '-ac', str(channels), '-ar', str(sample_rate),
                '-c:a', 'pcm_f32le', str(destination.resolve())], capture_output=True,
                timeout=MAX_DECODE_SECONDS, **_hidden())
    except subprocess.TimeoutExpired as exc:
        raise AudioError('Canonical decoder exceeded its deadline.') from exc
    if result.returncode:
        raise AudioError('Canonical decode failed: '+result.stderr[-800:].decode('utf-8',errors='replace'))
    import soundfile as sf
    info = sf.info(destination)
    if not 0 < info.duration <= MAX_SECONDS+.1 or info.channels != channels or info.samplerate != sample_rate:
        raise AudioError('Canonical decode has invalid duration or format.')


@contextmanager
def decoded_stream(path: Path, *, mono: bool = False, sample_rate: int = ANALYSIS_RATE):
    command = [executable('ffmpeg'), '-nostdin', '-v', 'error', '-xerror',
               '-protocol_whitelist', 'file,pipe', '-i', str(path.resolve()),
               '-map', '0:a:0', '-vn', '-t', str(MAX_SECONDS + 1)]
    if mono:
        command += ['-ac', '1', '-ar', str(sample_rate)]
    command += ['-f', 'f32le', '-c:a', 'pcm_f32le', 'pipe:1']
    with tempfile.TemporaryFile() as error_stream:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=error_stream, **_hidden())
        timed_out = threading.Event()

        def stop_stalled_decoder():
            if process.poll() is None:
                timed_out.set()
                try:
                    process.kill()
                except OSError:
                    pass

        watchdog = threading.Timer(MAX_DECODE_SECONDS, stop_stalled_decoder)
        watchdog.daemon = True
        watchdog.start()
        try:
            yield process.stdout
            code = process.wait(timeout=30)
            if timed_out.is_set():
                raise AudioError(f'Audio decoding exceeded the {MAX_DECODE_SECONDS:g}-second deadline.')
            if code:
                error_stream.seek(0)
                message = error_stream.read(800).decode('utf-8', errors='replace')
                raise AudioError(f'Audio decoding failed: {message.strip()}')
        finally:
            watchdog.cancel()
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()


def _db(value: float) -> float:
    return round(20 * math.log10(max(value, 1e-8)), 3)


def load_audio(path: Path) -> tuple[dict, dict, np.ndarray, list[str]]:
    """Measure native-rate samples, then separately decode low-rate analysis audio.

    Peak is a decoded sample peak, not oversampled true peak. Near-full-scale
    samples are a diagnostic count, not proof of clipping. RMS is not LUFS.
    """
    source = probe(path)
    stat_before = path.stat()
    digest = hashlib.sha256()
    with path.open('rb') as content:
        for block in iter(lambda: content.read(1024 * 1024), b''):
            digest.update(block)
    source['sha256'] = digest.hexdigest()
    sr, channels = source['sample_rate_hz'], source['channels']
    frames = 0
    square_sum = peak = 0.0
    near_full = 0
    waveform = []
    quiet = []
    stereo = np.zeros(3, dtype=np.float64)
    # Fixed 100 ms windows keep silence decisions and memory independent of length.
    chunk_frames = max(1, sr // 10)
    with decoded_stream(path) as stream:
        while True:
            raw = stream.read(chunk_frames * channels * 4)
            if not raw:
                break
            if len(raw) % (4 * channels):
                raise AudioError('Decoder returned an incomplete sample frame.')
            samples = np.frombuffer(raw, dtype='<f4').reshape(-1, channels)
            if not np.all(np.isfinite(samples)):
                raise AudioError('Audio contains non-finite samples.')
            count = samples.shape[0]
            start, end = frames / sr, (frames + count) / sr
            squared = float(np.sum(np.square(samples, dtype=np.float64)))
            magnitude = np.abs(samples)
            if float(magnitude.max()) > 1e6:
                raise AudioError('Decoded amplitude exceeds the supported numeric range (absolute sample value 1,000,000).')
            peak = max(peak, float(magnitude.max()))
            near_full += int(np.count_nonzero(magnitude >= .999))
            square_sum += squared
            waveform.append({'time_seconds': round(start, 4), 'min': float(samples.min()), 'max': float(samples.max())})
            if math.sqrt(squared / samples.size) < .001:
                quiet.append((start, end))
            if channels == 2:
                left, right = samples[:, 0].astype(np.float64), samples[:, 1].astype(np.float64)
                stereo += [np.dot(left, right), np.dot(left, left), np.dot(right, right)]
            frames += count
            if frames / sr > MAX_SECONDS + .1:
                raise AudioError('Decoded audio exceeds the 20-minute limit.')
    if frames == 0:
        raise AudioError('The decoder produced no audio samples.')
    duration = frames / sr
    source['duration_seconds'] = round(duration, 6)
    intervals = []
    for start, end in quiet:
        if intervals and abs(intervals[-1]['end_seconds'] - start) < .001:
            intervals[-1]['end_seconds'] = end
        else:
            intervals.append({'start_seconds': start, 'end_seconds': end})
    intervals = [{k: round(v, 4) for k, v in row.items()} for row in intervals
                 if row['end_seconds'] - row['start_seconds'] >= .49]
    stride = max(1, math.ceil(len(waveform) / 2000))
    envelope = []
    for index in range(0, len(waveform), stride):
        group = waveform[index:index + stride]
        envelope.append({'time_seconds': group[0]['time_seconds'],
                         'min': min(row['min'] for row in group), 'max': max(row['max'] for row in group)})
    correlation = float(stereo[0] / np.sqrt(stereo[1] * stereo[2])) if stereo[1] * stereo[2] > 0 else None
    technical = {'sample_peak_dbfs': _db(peak),
                 'rms_dbfs': _db(math.sqrt(square_sum / (frames * channels))),
                 'near_full_scale_fraction': near_full / (frames * channels),
                 'stereo_correlation': correlation, 'silence_intervals': intervals,
                 'waveform': envelope, 'measurement_sample_rate_hz': sr,
                 'silence_threshold_dbfs': -60, 'silence_window_seconds': .1,
                 'method': 'Native-rate decoded samples; 100 ms silence windows; sample peak (not true peak), RMS (not LUFS); floor -160 dBFS.'}
    with decoded_stream(path, mono=True) as stream:
        raw_mono = stream.read((MAX_SECONDS + 1) * ANALYSIS_RATE * 4 + 4)
        # An extra byte check detects a duration that differed from container metadata.
        if stream.read(1) or len(raw_mono) > int((MAX_SECONDS + .1) * ANALYSIS_RATE) * 4:
            raise AudioError('Analysis audio exceeds the 20-minute limit.')
    mono = np.frombuffer(raw_mono, dtype='<f4').copy()
    if not len(mono) or not np.all(np.isfinite(mono)):
        raise AudioError('Analysis audio is empty or invalid.')
    stat_after = path.stat()
    if (stat_before.st_size, stat_before.st_mtime_ns) != (stat_after.st_size, stat_after.st_mtime_ns):
        raise AudioError('The source file changed during analysis. Retry when it is no longer being edited.')
    warnings = []
    if near_full:
        warnings.append('Near-full-scale samples detected; this alone does not prove clipping.')
    if channels > 2:
        warnings.append('Multichannel source: musical features use the FFmpeg mono downmix.')
    if correlation is not None and correlation < -.5:
        warnings.append('Strongly opposing stereo channels may cancel in the mono analysis; rhythm and timbre estimates may be unreliable.')
    if duration < 3:
        warnings.append('Very short audio: musical estimates have limited evidence.')
    return source, technical, mono, warnings


def native_decoded_timeline(path: Path, *, expected_sha256: str) -> dict:
    """Count original native frames; keep container time descriptive and separate.

    This bounded pass shares the baseline's native decoder and six-decimal
    source clock without computing its waveform/features or using resampled time.
    """
    path = Path(path)
    if (not isinstance(expected_sha256, str) or len(expected_sha256) != 64
            or any(character not in '0123456789abcdef' for character in expected_sha256)):
        raise AudioError('Source SHA-256 must be a lowercase 64-character digest.')

    def source_hash():
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
        return digest.hexdigest()

    if source_hash() != expected_sha256:
        raise AudioError('Source identity differs before native decoding.')
    header = probe(path)
    rate, channels = header['sample_rate_hz'], header['channels']
    frame_bytes = 4 * channels
    block_bytes = max(1, rate // 10) * frame_bytes
    frames = 0
    with decoded_stream(path) as stream:
        while True:
            raw = stream.read(block_bytes)
            if not raw:
                break
            if len(raw) > block_bytes or len(raw) % frame_bytes:
                raise AudioError('Native decoder returned an invalid sample frame block.')
            samples = np.frombuffer(raw, dtype='<f4')
            if not np.isfinite(samples).all() or np.any(np.abs(samples) > 1e6):
                raise AudioError('Native decoded samples contain nonfinite or excessive amplitudes.')
            frames += len(raw) // frame_bytes
            if frames > rate * MAX_SECONDS:
                raise AudioError('Native decoded audio exceeds the 1200-second limit.')
    duration = frames / rate
    if not .025 <= duration <= MAX_SECONDS:
        raise AudioError('Native decoded duration must be 0.025–1200 seconds.')
    if source_hash() != expected_sha256:
        raise AudioError('Source changed during native decoding.')
    return {'source_sha256': expected_sha256,
            'source_duration_seconds': round(duration, 6),
            'source_timeline': {'method': 'native_decoded_frame_count', 'frames': frames,
                'sample_rate_hz': rate, 'channels': channels, 'duration_seconds': duration,
                'container_duration_seconds': header['duration_seconds']}}
