"""Bounded source loudness analysis using the local FFmpeg EBU R128 scanner."""
import math
import json
from pathlib import Path
import re
import subprocess
from .audio import executable, _hidden, MAX_DECODE_SECONDS
from .cache import file_hash

MAX_METER_SECONDS = 2700


def _meter_duration(path, duration):
    if type(duration) not in (int, float) or not math.isfinite(duration) or not 0 < duration <= MAX_METER_SECONDS:
        raise ValueError('Loudness requires a finite bounded complete-source duration.')
    import soundfile as sf
    try:
        actual = sf.info(path).duration
    except (RuntimeError, OSError):
        process = subprocess.run([executable('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
                                  '-select_streams', 'a:0', '-show_entries', 'stream=duration:format=duration',
                                  '-of', 'json', str(Path(path).resolve())], capture_output=True, text=True,
                                 encoding='utf-8', errors='replace', timeout=30, **_hidden())
        data = json.loads(process.stdout) if process.returncode == 0 else {}
        try:
            actual = float(data['streams'][0].get('duration', data.get('format', {}).get('duration', 0)))
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise ValueError('Loudness source duration is unavailable.') from error
    if not math.isfinite(actual) or not 0 < actual <= MAX_METER_SECONDS or abs(actual-duration) > .5:
        raise ValueError('Loudness duration does not describe a supported complete source.')
    return actual


def temporal_loudness(path: Path, duration: float) -> dict:
    """Read continuous FFmpeg EBU M/S meters, preserving their source clock."""
    path = Path(path).resolve(strict=True)
    actual_duration = _meter_duration(path, duration)
    identity = file_hash(path)
    command = [executable('ffmpeg'), '-nostdin', '-hide_banner', '-nostats', '-v', 'verbose',
               '-xerror', '-protocol_whitelist', 'file,pipe', '-i', str(path),
               '-map', '0:a:0', '-vn', '-t', str(MAX_METER_SECONDS+1),
               '-af', 'ebur128=peak=true:framelog=verbose', '-f', 'null', '-']
    try:
        process = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                                 errors='replace', timeout=MAX_DECODE_SECONDS, **_hidden())
    except subprocess.TimeoutExpired as error:
        raise ValueError('Temporal loudness exceeded its decoder deadline.') from error
    if process.returncode or len(process.stderr) > 16*1024**2:
        raise ValueError('Temporal loudness scan failed or exceeded its log allowance.')
    frames = []
    pattern = r'\bt:\s*([\d.]+).*?\bM:\s*([-\d.]+)\s+S:\s*([-\d.]+)\s+I:'
    for match in re.finditer(pattern, process.stderr):
        t, momentary, short_term = map(float, match.groups())
        if (not all(math.isfinite(x) for x in (t, momentary, short_term))
                or t > actual_duration+.02 or frames and t <= frames[-1]['time_seconds']):
            raise ValueError('Invalid temporal loudness clock or measurement.')
        frames.append({'time_seconds': t,
                       'momentary_lufs': momentary if t >= .4 and momentary > -120.7 else None,
                       'short_term_lufs': short_term if t >= 3 and short_term > -120.7 else None})
    if not frames or len(frames) > MAX_METER_SECONDS*10+10:
        raise ValueError('Temporal loudness returned no supported bounded meter timeline.')
    summary = loudness(path, duration)
    if file_hash(path) != identity:
        raise ValueError('Source changed during temporal loudness analysis.')
    return {'status': summary['status'], 'source_sha256': identity, 'frames': frames,
            'summary': summary, 'method': 'continuous_FFmpeg_ebur128_M_400ms_S_3s_at_100ms_updates',
            'limitations': ['Initial incomplete windows and floor readings are unavailable.',
                            'FFmpeg logs rounded loudness observations at approximately100ms intervals.',
                            'Timing/levels do not establish perceived musical energy or professional taste.']}


def loudness(path: Path, duration: float) -> dict:
    path = Path(path).resolve(strict=True)
    actual_duration = _meter_duration(path, duration)
    before = path.stat()
    command = [executable('ffmpeg'), '-nostdin', '-hide_banner', '-nostats', '-v', 'info',
               '-xerror', '-protocol_whitelist', 'file,pipe', '-i', str(path.resolve()),
               '-map', '0:a:0', '-vn', '-t', str(MAX_METER_SECONDS + 1),
               '-af', 'ebur128=peak=true:framelog=verbose', '-f', 'null', '-']
    try:
        process = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                                 errors='replace', timeout=MAX_DECODE_SECONDS, **_hidden())
    except subprocess.TimeoutExpired as exc:
        raise ValueError('Loudness scan exceeded its decoder deadline.') from exc
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('Source changed during loudness analysis.')
    if process.returncode:
        raise ValueError('Local loudness scan failed: ' + process.stderr[-800:])
    summary = process.stderr.rsplit('Summary:', 1)[-1]
    def number(pattern):
        match = re.search(pattern, summary)
        if not match:
            raise ValueError('Loudness scanner returned an incomplete summary.')
        value = float(match.group(1))
        return value if math.isfinite(value) else None
    integrated = number(r'\bI:\s+([-\w.]+) LUFS')
    spread = number(r'\bLRA:\s+([-\w.]+) LU')
    peak = number(r'\bPeak:\s+([-\w.]+) dBFS')
    # FFmpeg reports its floor for silence/below-gate input; it is not a measured loudness.
    gated = integrated is None or integrated <= -70 or duration < .4
    return {'status': 'unavailable' if gated else 'measured',
            'integrated_lufs': None if gated else integrated,
            'loudness_range_lu': None if gated or duration < 3 else spread,
            'true_peak_dbfs': peak,
            'complete_source_duration_seconds': actual_duration,
            'method': 'FFmpeg ebur128, oversampled true peak; native source channels; dualmono=false.',
            'resolution': 'Summary rounded by FFmpeg to 0.1 LU/dB.',
            'limitations': ['Below-gate and sub-400ms loudness is unavailable.',
                            'Short recordings may not characterize loudness range meaningfully.',
                            'Channel layout follows decoder metadata or its layout inference.',
                            'This measures loudness and headroom, not perceived musical energy.']}
