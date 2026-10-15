"""Bounded source loudness analysis using the local FFmpeg EBU R128 scanner."""
import math
import json
from pathlib import Path
import re
import subprocess
from .audio import executable, _hidden, MAX_DECODE_SECONDS
from .cache import file_hash

MAX_METER_SECONDS = 2700


def peak_copy_gain(true_peak_dbfs, *, ceiling_dbfs=-3., meter_guard_db=.1, normalize_peak=False):
    """Default bounds only; explicit normalization also raises a quieter source."""
    if type(normalize_peak) is not bool:
        raise ValueError('normalize_peak must be an explicit boolean.')
    for value in (true_peak_dbfs, ceiling_dbfs, meter_guard_db):
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError('Peak-copy levels must be finite numbers, not booleans.')
    if (not -300 <= true_peak_dbfs <= 120 or not -60 <= ceiling_dbfs <= -1
            or not .05 <= meter_guard_db <= .5):
        raise ValueError('Unsupported peak ceiling or meter guard.')
    requested = ceiling_dbfs-meter_guard_db-true_peak_dbfs
    gain_db = requested if normalize_peak else min(0., requested)
    return {'gain_db': gain_db, 'gain_linear': float(10**(gain_db/20)),
            'normalize_peak': normalize_peak,
            'true_peak_ceiling_dbfs': ceiling_dbfs, 'meter_guard_db': meter_guard_db,
            'method': ('whole_file_constant_peak_normalization' if normalize_peak
                       else 'whole_file_constant_nonboosting_gain'),
            'lufs_normalization': False, 'limiting_or_compression': False}


def audit_peak_copy_pcm(source, output, gain, *, allow_boost=False):
    """Independently compare every saved frame against source FLOAT32 * gain.

    The expected transform deliberately does not call the production gain helper.
    Lossy MP3 is measured separately and cannot have this PCM identity guarantee.
    """
    import hashlib
    import numpy as np
    import soundfile as sf
    if type(allow_boost) is not bool:
        raise ValueError('allow_boost must be an explicit boolean.')
    if (type(gain) not in (int, float) or not math.isfinite(gain) or gain <= 0
            or (gain > 1 and not allow_boost)):
        raise ValueError('PCM audit requires a finite permitted constant gain.')
    source, output = Path(source).resolve(strict=True), Path(output).resolve(strict=True)
    before = {str(p): file_hash(p) for p in (source, output)}
    hashes = [hashlib.sha256() for _ in range(3)]
    sample_peak = 0.
    with sf.SoundFile(source) as original, sf.SoundFile(output) as saved:
        if (original.format not in ('WAV', 'WAVEX') or saved.format not in ('WAV', 'WAVEX')
                or original.subtype != 'FLOAT' or saved.subtype != 'FLOAT'
                or original.channels != 2 or saved.channels != 2
                or original.samplerate != saved.samplerate or len(original) != len(saved)):
            raise ValueError('Peak copy must preserve FLOAT stereo format and every source frame.')
        frames, rate = len(original), original.samplerate
        while True:
            block = original.read(16384, dtype='float32', always_2d=True)
            if not len(block):
                break
            actual = saved.read(len(block), dtype='float32', always_2d=True)
            expected = (block.astype(np.float64)*gain).astype(np.float32)
            if (not np.isfinite(block).all() or not np.isfinite(actual).all()
                    or not np.isfinite(expected).all() or not np.array_equal(expected, actual)):
                raise ValueError('Saved WAV differs from the single uniform source-gain transform.')
            for digest, pcm in zip(hashes, (block, expected, actual)):
                digest.update(np.asarray(pcm, dtype='<f4').tobytes(order='C'))
            sample_peak = max(sample_peak, float(np.max(np.abs(actual), initial=0)))
    if any(file_hash(Path(path)) != identity for path, identity in before.items()):
        raise ValueError('Audio changed during independent peak-copy PCM verification.')
    original_hash, expected_hash, actual_hash = [h.hexdigest() for h in hashes]
    if expected_hash != actual_hash:
        raise ValueError('Saved FLOAT32 PCM bytes differ from the uniform source-gain transform.')
    return {'status': 'passed_uniform_gain_equivalence', 'gain_linear': gain,
            'source_file_sha256': before[str(source)], 'output_file_sha256': before[str(output)],
            'source_float32_pcm_sha256': original_hash,
            'expected_gained_float32_pcm_sha256': expected_hash,
            'saved_float32_pcm_sha256': actual_hash,
            'source_float32_pcm_identity': original_hash == actual_hash,
            'uniform_gain_equivalence': expected_hash == actual_hash,
            'frames': frames, 'sample_rate_hz': rate, 'channels': 2,
            'saved_sample_peak_linear': sample_peak,
            'saved_sample_peak_dbfs': 20*math.log10(sample_peak) if sample_peak else None,
            'inserted_or_removed_frames': 0}


def _peak_measurement(report):
    peak = report.get('true_peak_dbfs') if isinstance(report, dict) else None
    if type(peak) not in (int, float) or not math.isfinite(peak):
        raise ValueError('A complete finite true-peak measurement is required.')
    return peak


def _decoded_sample_peak(path):
    """Read all native decoder samples, separately from the rounded R128 meter."""
    import hashlib
    import numpy as np
    import soundfile as sf
    path = Path(path).resolve(strict=True)
    identity = file_hash(path)
    peak, count = 0., 0
    pcm_hash = hashlib.sha256()
    with sf.SoundFile(path) as reader:
        if (reader.channels != 2 or not 8000 <= reader.samplerate <= 192000
                or not .4 <= len(reader)/reader.samplerate <= MAX_METER_SECONDS):
            raise ValueError('Native decoded peak requires bounded complete stereo audio.')
        rate, frames = reader.samplerate, len(reader)
        for block in reader.blocks(blocksize=16384, dtype='float32', always_2d=True):
            if not np.isfinite(block).all():
                raise ValueError('Nonfinite native decoded derivative samples.')
            count += len(block)
            peak = max(peak, float(np.max(np.abs(block), initial=0)))
            pcm_hash.update(np.asarray(block, dtype='<f4').tobytes(order='C'))
    if count != frames or file_hash(path) != identity:
        raise ValueError('Decoded sample-peak frame count or source identity changed.')
    return {'file_sha256': identity, 'frames': count, 'sample_rate_hz': rate,
            'channels': 2, 'sample_peak_linear': peak,
            'sample_peak_dbfs': 20*math.log10(peak) if peak else None,
            'decoded_float32_pcm_sha256': pcm_hash.hexdigest(),
            'method': 'complete_native_soundfile_float32_decode_sample_peak'}


def master_peak_copy(source: Path, output_directory: Path, *, ceiling_dbfs=-3., export_mp3=True,
                     normalize_peak=False):
    """Create verified WAV/MP3 with one gain; normalization is explicit opt-in.

    No song arrangement, local dynamics, EQ, timing, limiter or compressor changes.
    Up to three encoding attempts compensate measured lossy-codec overshoot using
    the same constant gain on the original source, never on a previous derivative.
    """
    import os
    import tempfile
    import numpy as np
    import soundfile as sf
    from .intro_audio import apply_uniform_output_gain
    if type(export_mp3) is not bool:
        raise ValueError('export_mp3 must be a boolean.')
    # Validate the policy before any new file or FFmpeg operation.
    peak_copy_gain(-3., ceiling_dbfs=ceiling_dbfs, normalize_peak=normalize_peak)
    source = Path(source).resolve(strict=True)
    directory = Path(output_directory).resolve()
    if directory.exists() or directory == source or source.is_relative_to(directory):
        raise FileExistsError('Mastering requires a new directory separate from the source.')
    info = sf.info(source)
    if (info.format not in ('WAV', 'WAVEX') or info.subtype != 'FLOAT' or info.channels != 2
            or not 8000 <= info.samplerate <= 192000 or not .4 <= info.duration <= MAX_METER_SECONDS):
        raise ValueError('Peak mastering requires a bounded complete stereo FLOAT WAV.')
    source_hash = file_hash(source)
    input_levels = loudness(source, info.duration)
    source_peak = _peak_measurement(input_levels)
    plan = peak_copy_gain(source_peak, ceiling_dbfs=ceiling_dbfs, normalize_peak=normalize_peak)
    gain_db, guard = plan['gain_db'], plan['meter_guard_db']
    directory.mkdir(parents=True, exist_ok=False)
    published = []
    attempts = []
    try:
        with tempfile.TemporaryDirectory(prefix='.peak-copy-', dir=directory) as scratch:
            scratch = Path(scratch)
            wav, mp3 = scratch/'mastered.wav', scratch/'mastered.mp3'
            for ordinal in range(1, 4):
                if file_hash(source) != source_hash:
                    raise ValueError('Original source changed during mastering.')
                gain = float(10**(gain_db/20))
                wav.unlink(missing_ok=True)
                mp3.unlink(missing_ok=True)
                with sf.SoundFile(source) as reader, sf.SoundFile(
                        wav, 'w', samplerate=info.samplerate, channels=2, format='WAV', subtype='FLOAT') as writer:
                    for block in reader.blocks(blocksize=16384, dtype='float32', always_2d=True):
                        writer.write(apply_uniform_output_gain(block, gain, allow_boost=normalize_peak))
                pcm = audit_peak_copy_pcm(source, wav, gain, allow_boost=normalize_peak)
                wav_levels = loudness(wav, info.duration)
                wav_peak = _peak_measurement(wav_levels)
                encoded_levels = None
                encoded_hash = None
                encoded_samples = None
                export = None
                encoded_peak = -math.inf
                if export_mp3:
                    command = [executable('ffmpeg'), '-nostdin', '-hide_banner', '-v', 'error', '-xerror',
                               '-protocol_whitelist', 'file,pipe', '-i', str(wav), '-map', '0:a:0', '-vn',
                               '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '320k', '-n', str(mp3)]
                    process = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                                             errors='replace', timeout=300, **_hidden())
                    if process.returncode or not mp3.is_file():
                        raise ValueError('Peak-copy MP3 encoding failed: '+process.stderr[-800:])
                    actual_duration = _meter_duration(mp3, info.duration)
                    encoded_levels = loudness(mp3, actual_duration)
                    encoded_peak = _peak_measurement(encoded_levels)
                    encoded_hash = file_hash(mp3)
                    encoded_samples = _decoded_sample_peak(mp3)
                    if encoded_samples['file_sha256'] != encoded_hash:
                        raise ValueError('Encoded derivative identity differs between independent meters.')
                    export = {'codec': 'libmp3lame', 'bitrate': '320k', 'exit_code': process.returncode,
                              'source_wav_sha256': file_hash(wav), 'encoded_sha256': encoded_hash,
                              'decoded_duration_seconds': actual_duration,
                              'pcm_identity_expected': False}
                attempts.append({'ordinal': ordinal, 'gain_db': gain_db, 'gain_linear': gain,
                                 'wav_true_peak_dbfs': wav_peak,
                                 'mp3_true_peak_dbfs': encoded_peak if export_mp3 else None,
                                 'wav_sha256': file_hash(wav), 'mp3_sha256': encoded_hash})
                sample_peaks = [pcm['saved_sample_peak_linear']]
                if export_mp3:
                    sample_peaks.append(encoded_samples['sample_peak_linear'])
                worst_peak = max(wav_peak, encoded_peak,
                                 *(20*math.log10(p) for p in sample_peaks if p > 0))
                # Rounded measurements receive a guard; a near-ceiling candidate is not published.
                if worst_peak <= ceiling_dbfs-guard:
                    break
                if ordinal == 3:
                    raise ValueError('Peak ceiling remained unverified after three bounded attempts.')
                gain_db -= max(guard, worst_peak-(ceiling_dbfs-guard))
            if file_hash(source) != source_hash:
                raise ValueError('Original source changed during mastering.')
            # Verify the exact final files again before publication, rather than only the gain arithmetic.
            pcm = audit_peak_copy_pcm(source, wav, gain, allow_boost=normalize_peak)
            if file_hash(wav) != attempts[-1]['wav_sha256'] or export_mp3 and file_hash(mp3) != encoded_hash:
                raise ValueError('Verified derivative changed before publication.')
            result = {'status': 'passed_engineering_peak_copy', 'source_path': str(source),
                      'source_sha256': source_hash, 'source_file_bytes_preserved': True,
                      'output_directory': str(directory), 'wav_path': str(directory/'mastered.wav'),
                      'mp3_path': str(directory/'mastered.mp3') if export_mp3 else None,
                      'true_peak_ceiling_dbfs': ceiling_dbfs, 'meter_guard_db': guard,
                      'normalize_peak': normalize_peak,
                      'applied_gain_db': gain_db, 'applied_gain_linear': gain,
                      'input_levels': input_levels, 'wav_levels': wav_levels, 'mp3_levels': encoded_levels,
                      'pcm_audit': pcm, 'export': export, 'attempts': attempts,
                      'mp3_decoded_sample_peak': encoded_samples,
                      'output_sha256': {'mastered.wav': file_hash(wav),
                                        **({'mastered.mp3': encoded_hash} if export_mp3 else {})},
                      'method': ('whole_file_constant_peak_normalization' if normalize_peak
                       else 'whole_file_constant_nonboosting_gain'),
                      'lufs_normalization': False, 'limiting_or_compression': False,
                      'professional_qualified': False,
                      'limitations': ['Peak compliance does not equal perceived loudness or musical acceptance.',
                                      'Lossy encoding can change PCM and has its own freshly measured ceiling.']}
            receipt = scratch/'mastering.json'
            receipt.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n', encoding='utf-8')
            for candidate in (wav, *((mp3,) if export_mp3 else ()), receipt):
                target = directory/candidate.name
                # Hard links publish immutable verified bytes and refuse an existing destination.
                os.link(candidate, target)
                published.append(target)
            if (file_hash(source) != source_hash
                    or any(file_hash(directory/name) != identity for name, identity in result['output_sha256'].items())):
                raise ValueError('Source or mastered derivative changed at publication.')
        return result
    except BaseException:
        for path in reversed(published):
            path.unlink(missing_ok=True)
        try:
            directory.rmdir()
        except OSError:
            pass
        raise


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
