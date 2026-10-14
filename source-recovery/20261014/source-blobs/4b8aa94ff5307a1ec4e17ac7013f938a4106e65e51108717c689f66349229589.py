"""Cloud-only source-bound controls; no downloads, model imports or inference."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

CONTROL_IDS = ['clean', 'clean_repeat', 'hard_clip', 'lowpass_2khz', 'pink_noise_snr10db',
               'mp3_32kbps', 'gain_step_plus12db', 'inserted_gap_1sec']


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_json(path):
    path = Path(path)
    if path.stat().st_size > 2 * 1024**2:
        raise ValueError('Control JSON exceeds bounds.')
    return json.loads(path.read_text(encoding='utf-8'),
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON.')))


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def command(arguments, log):
    completed = subprocess.run(arguments, capture_output=True, text=True, timeout=60, check=False)
    log.write_text(completed.stdout + completed.stderr, encoding='utf-8')
    if completed.returncode:
        raise ValueError('Control audio operation failed; inspect retained command log.')


def owned_fresh(path):
    path = Path(path).resolve()
    if path == Path('/tmp') or not path.is_relative_to('/tmp') or path.exists():
        raise ValueError('A fresh owned /tmp output directory is required.')
    path.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(path.parent).free < 256 * 1024**2:
        raise ValueError('At least 256 MiB scratch storage is required.')
    path.mkdir()
    return path


def create(args):
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter, sosfiltfilt
    case = Path(args.case_root).resolve(strict=True)
    source, row_path, acquisition_path = case/'source.mp3', case/'catalog-row.json', case/'acquisition.json'
    row, acquired = read_json(row_path), read_json(acquisition_path)
    identity = sha(source)
    if (row.get('split') != 'development' or acquired.get('status') != 'acquired'
            or acquired.get('source_actual_sha256') != identity
            or source.stat().st_size != row.get('expected_bytes')
            or not row.get('attribution') or not row.get('track_license_evidence')):
        raise ValueError('Use a source-bound acquired development case with track licence evidence.')
    licence = row.get('license_url', '').replace('http://', 'https://').rstrip('/')
    if not (licence.startswith('https://creativecommons.org/licenses/by/')
            or licence.startswith('https://creativecommons.org/licenses/by-sa/')):
        raise ValueError('This pilot uses the admitted CC BY/BY-SA public-source subset only.')
    duration = acquired.get('measured_geometry', {}).get('duration_seconds')
    start = args.start_seconds
    if (not isinstance(duration, (int, float)) or not math.isfinite(duration)
            or not math.isfinite(start) or not 0 <= start or start+10 > duration):
        raise ValueError('An actual complete ten-second source excerpt is required.')
    root = owned_fresh(args.output)
    inputs = {str(path): sha(path) for path in (source, row_path, acquisition_path)}
    ffmpeg = shutil.which('ffmpeg')
    if ffmpeg is None:
        raise ValueError('Reuse installed FFmpeg; this helper never installs one.')
    clean_file = root/'native-excerpt.wav'
    command([ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-n', '-protocol_whitelist', 'file,pipe',
             '-ss', str(start), '-i', str(source), '-t', '10', '-map', '0:a:0', '-vn',
             '-ac', '2', '-ar', '44100', '-c:a', 'pcm_f32le', str(clean_file)], root/'decode.log')
    with sf.SoundFile(clean_file) as reader:
        if (reader.samplerate, reader.channels, reader.frames) != (44100, 2, 441000):
            raise ValueError('Decoded control excerpt is not exactly ten seconds stereo 44100 Hz.')
        original = reader.read(dtype='float32', always_2d=True)
    if not np.isfinite(original).all():
        raise ValueError('Control reference is nonfinite.')
    original_peak = float(np.max(np.abs(original)))
    original_rms = float(np.sqrt(np.mean(original.astype(np.float64)**2)))
    if original_peak < 1e-5 or original_rms < 1e-5:
        raise ValueError('Control excerpt has insufficient activity for a fidelity probe.')
    # One common transparent input gain leaves room for all deliberate controls.
    clean = original.astype(np.float64) * (.2/original_peak)
    target_rms = float(np.sqrt(np.mean(clean**2)))
    def matched(value):
        rms = float(np.sqrt(np.mean(value**2)))
        if not math.isfinite(rms) or rms <= 1e-12:
            raise ValueError('Defect control cannot be level-matched.')
        result = value * (target_rms/rms)
        if not np.isfinite(result).all() or float(np.max(np.abs(result))) >= .98:
            raise ValueError('Control lacks headroom; no second limiter/defect is added.')
        return result
    clipping_threshold = .04
    clipped = matched(np.clip(clean, -clipping_threshold, clipping_threshold))
    clipped_fraction = float(np.mean(np.abs(clean) > clipping_threshold))
    if clipped_fraction <= 0:
        raise ValueError('Clipping control did not actually alter samples.')
    lowpassed = matched(sosfiltfilt(butter(8, 2000, fs=44100, output='sos'), clean, axis=0))
    rng = np.random.default_rng(20261014)
    white = rng.normal(size=clean.shape)
    spectrum = np.fft.rfft(white, axis=0)
    frequencies = np.fft.rfftfreq(len(clean), 1/44100)
    weight = np.zeros_like(frequencies)
    weight[1:] = 1/np.sqrt(frequencies[1:])
    pink = np.fft.irfft(spectrum*weight[:, None], n=len(clean), axis=0)
    pink *= (target_rms/(10**(.5))) / float(np.sqrt(np.mean(pink**2)))
    noisy = matched(clean+pink)
    encoded_source = root/'clean-for-codec.wav'
    sf.write(encoded_source, clean.astype(np.float32), 44100, subtype='FLOAT')
    encoded, decoded = root/'low-bitrate-control.mp3', root/'low-bitrate-decoded.wav'
    command([ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-n', '-protocol_whitelist', 'file,pipe',
             '-i', str(encoded_source), '-c:a', 'libmp3lame', '-b:a', '32k', str(encoded)], root/'encode.log')
    command([ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-n', '-protocol_whitelist', 'file,pipe',
             '-i', str(encoded), '-ac', '2', '-ar', '44100', '-c:a', 'pcm_f32le', str(decoded)], root/'codec-decode.log')
    codec, codec_rate = sf.read(decoded, dtype='float64', always_2d=True)
    if codec.shape != clean.shape or codec_rate != 44100:
        raise ValueError('MP3 control duration/clock changed; no truncation or padding hides it.')
    codec = matched(codec)
    stepped = clean.copy()
    stepped[220500:] *= 10**(12/20)
    gap = clean.copy()
    gap[198450:242550] = 0  # Original-clock 4.5-5.5 s interval, no sample shift.
    arrays = [clean, clean.copy(), clipped, lowpassed, noisy, codec, stepped, gap]
    for value in arrays:
        if value.shape != (441000, 2) or not np.isfinite(value).all() or np.max(np.abs(value)) >= .98:
            raise ValueError('A control has invalid ten-second geometry, values or headroom.')
    rows = []
    for ordinal, (name, pcm) in enumerate(zip(CONTROL_IDS, arrays)):
        pcm = np.asarray(pcm, dtype='<f4')
        path = root/(name+'.wav')
        sf.write(path, pcm, 44100, subtype='FLOAT')
        rows.append({'id': name, 'path': str(path), 'sha256': sha(path),
                     'native_pcm_sha256': hashlib.sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest(),
                     'pack_start_frame': ordinal*441000, 'pack_end_frame': (ordinal+1)*441000,
                     'sample_peak': float(np.max(np.abs(pcm))),
                     'rms': float(np.sqrt(np.mean(pcm.astype(np.float64)**2)))})
    pack = root/'controls.wav'
    sf.write(pack, np.concatenate(arrays).astype(np.float32), 44100, subtype='FLOAT')
    request = {'source': str(pack), 'source_sha256': sha(pack),
               'segments': [{'id': name, 'start_seconds': ordinal*10, 'end_seconds': (ordinal+1)*10}
                            for ordinal, name in enumerate(CONTROL_IDS)]}
    write_json(root/'REQUEST.json', request)
    if any(sha(path) != expected for path, expected in inputs.items()):
        raise ValueError('Original public-source acquisition changed during control creation.')
    defects = {
        'clean': 'No artificial defect; common transparent gain applied to all controls.',
        'clean_repeat': 'Exact clean PCM repeat for same-process repeatability.',
        'hard_clip': {'threshold_before_RMS_match': clipping_threshold, 'affected_sample_fraction': clipped_fraction},
        'lowpass_2khz': {'cutoff_hz': 2000, 'butterworth_order': 8, 'zero_phase': True},
        'pink_noise_snr10db': {'SNR_db': 10, 'seed': 20261014, 'independent_stereo_noise': True},
        'mp3_32kbps': {'encoder': 'libmp3lame', 'bitrate_bps': 32000, 'decoded_clock_preserved': True},
        'gain_step_plus12db': {'time_seconds': 5, 'gain_db': 12, 'RMS_matching': False},
        'inserted_gap_1sec': {'start_seconds': 4.5, 'end_seconds': 5.5, 'frame_count_unchanged': True}}
    write_json(root/'CONTROLS.json', {'status': 'controls_created_not_scored',
        'case_id': row['id'], 'split': row['split'], 'source_start_seconds': start,
        'original_source_sha256': identity, 'input_receipts_sha256': inputs,
        'attribution': row['attribution'], 'licence_url': row['license_url'],
        'adaptation': 'Private diagnostic excerpts with independently declared controlled degradations.',
        'reference_quality': 'Unmodified-content reference, not professionally certified pristine audio.',
        'original_peak': original_peak, 'original_rms': original_rms,
        'common_reference_gain': .2/original_peak, 'controlled_reference_peak': .2,
        'defect_RMS_matching': ['hard_clip', 'lowpass_2khz', 'pink_noise_snr10db', 'mp3_32kbps'],
        'controls': rows, 'defects': defects, 'pack_sha256': sha(pack),
        'request_sha256': sha(root/'REQUEST.json'), 'helper_sha256': sha(__file__),
        'ffmpeg_executable_sha256': sha(ffmpeg), 'professional_qualified': False,
        'score_threshold': None, 'inference_executed': False})
    print(json.dumps({'status': 'controls_created_not_scored', 'request': str(root/'REQUEST.json'),
                      'segments': len(rows), 'pack_sha256': sha(pack)}))


def compare(args):
    root = Path(args.controls).resolve(strict=True)
    manifest = read_json(root/'CONTROLS.json')
    request = read_json(root/'REQUEST.json')
    result_path = Path(args.result).resolve(strict=True)
    result = read_json(result_path)
    if (sha(root/'REQUEST.json') != manifest['request_sha256']
            or sha(root/'controls.wav') != manifest['pack_sha256']
            or result.get('status') != 'diagnostic_scored'
            or result.get('source_sha256') != manifest['pack_sha256']
            or result.get('request_sha256') != manifest['request_sha256']
            or result.get('professional_qualified') is not False):
        raise ValueError('Scored controls do not match frozen audio/request identities.')
    expected = manifest['controls']
    scored = result.get('segments')
    if not isinstance(scored, list) or len(scored) != 8:
        raise ValueError('All eight control scores are required.')
    values = {}
    for control, row, requested in zip(expected, scored, request['segments']):
        if (row.get('id') != control['id'] or requested['id'] != control['id']
                or row.get('source_start_frame') != control['pack_start_frame']
                or row.get('source_end_frame') != control['pack_end_frame']
                or row.get('native_pcm_sha256') != control['native_pcm_sha256']
                or sha(control['path']) != control['sha256']
                or set(row.get('scores', {})) != {'CE', 'CU', 'PC', 'PQ'}
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in row['scores'].values())):
            raise ValueError('Control score identity/geometry/values differ.')
        values[row['id']] = row['scores']
    clean = values['clean']['PQ']
    comparisons = [{'control': name, 'clean_PQ': clean, 'control_PQ': values[name]['PQ'],
                    'clean_minus_control_PQ': clean-values[name]['PQ'],
                    'clean_ranks_higher': clean > values[name]['PQ']}
                   for name in CONTROL_IDS[2:]]
    write_json(args.output, {'status': 'diagnostic_comparison_not_qualification',
        'controls_manifest_sha256': sha(root/'CONTROLS.json'), 'scored_result_sha256': sha(result_path),
        'four_axis_scores': values, 'PQ_comparisons': comparisons,
        'clean_repeat_exactly_equal': values['clean'] == values['clean_repeat'],
        'score_threshold': None, 'professional_qualified': False,
        'limitations': ['One development recording is only a feasibility/control probe.',
                        'Rankings are observed, not enforced or tuned to force a passing result.',
                        'Gap/gain controls test blind spots; their PQ ordering is not assumed.',
                        'Whole-item quality cannot certify first vocals, bar count, source kick or groove.']})
    print(json.dumps({'status': 'diagnostic_comparison_not_qualification', 'output': args.output,
                      'clean_repeat_exactly_equal': values['clean'] == values['clean_repeat']}))


def main():
    if sys.platform != 'linux' or sys.byteorder != 'little':
        raise ValueError('Use the existing authorized little-endian Linux cloud runtime.')
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='mode', required=True)
    make = commands.add_parser('create')
    make.add_argument('--case-root', required=True)
    make.add_argument('--output', required=True)
    make.add_argument('--start-seconds', type=float, default=30.)
    review = commands.add_parser('compare')
    review.add_argument('--controls', required=True)
    review.add_argument('--result', required=True)
    review.add_argument('--output', required=True)
    args = parser.parse_args()
    (create if args.mode == 'create' else compare)(args)


if __name__ == '__main__':
    main()
