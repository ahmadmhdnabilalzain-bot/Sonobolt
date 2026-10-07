"""Bounded source loudness analysis using the local FFmpeg EBU R128 scanner."""
import math
from pathlib import Path
import re
import subprocess
from .audio import executable, _hidden, MAX_DECODE_SECONDS, MAX_SECONDS


def loudness(path: Path, duration: float) -> dict:
    before = path.stat()
    command = [executable('ffmpeg'), '-nostdin', '-hide_banner', '-nostats', '-v', 'info',
               '-xerror', '-protocol_whitelist', 'file,pipe', '-i', str(path.resolve()),
               '-map', '0:a:0', '-vn', '-t', str(MAX_SECONDS + 1),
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
            'method': 'FFmpeg ebur128, oversampled true peak; native source channels; dualmono=false.',
            'resolution': 'Summary rounded by FFmpeg to 0.1 LU/dB.',
            'limitations': ['Below-gate and sub-400ms loudness is unavailable.',
                            'Short recordings may not characterize loudness range meaningfully.',
                            'Channel layout follows decoder metadata or its layout inference.',
                            'This measures loudness and headroom, not perceived musical energy.']}
