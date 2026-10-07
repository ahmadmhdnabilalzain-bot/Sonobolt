"""Sixteen serial bounded jobs comparing two waveforms into the same Beat This! API."""
import argparse
import json
from pathlib import Path
import uuid

import numpy as np

from djai.audio import ROOT
from djai.cache import atomic_json, file_hash
from djai.jobs import run_worker
from djai.models import installed_model
from djai.music_reference import parse_guitarset
from evaluate_guitarset_timing import event_scores, tempo_scores

MODES = ('native-soxr', 'ffmpeg-22050')
FROZEN_IDS = [f'{i:02}_BN1-129-Eb_solo' for i in range(6)] + ['00_BN1-129-Eb_comp', '01_BN1-129-Eb_comp']


def nearest_differences(first, second):
    first, second = np.asarray(first, dtype=float), np.asarray(second, dtype=float)
    if not len(first) or not len(second):
        return {'count': 0, 'median_absolute_ms': None, 'maximum_absolute_ms': None, 'signed_ms': []}
    positions = np.searchsorted(second, first)
    left, right = np.maximum(positions - 1, 0), np.minimum(positions, len(second) - 1)
    matched = np.where(abs(first - second[left]) <= abs(first - second[right]), left, right)
    delta = (second[matched] - first) * 1000
    return {'count': len(first), 'median_absolute_ms': float(np.median(abs(delta))),
            'maximum_absolute_ms': float(np.max(abs(delta))), 'signed_ms': delta.tolist(),
            'limit': 'Nearest-neighbor diagnostics can reuse events; one-to-one agreement is reported separately.'}


def compare_pair(native, ffmpeg):
    result = {}
    for task in ('beats_seconds', 'downbeats_seconds'):
        a, b = native['prediction'][task], ffmpeg['prediction'][task]
        result[task] = {'native_count': len(a), 'ffmpeg_count': len(b), 'identical_events': a == b,
            'agreement_70ms': event_scores(a, b, .07),
            'native_to_ffmpeg': nearest_differences(a, b),
            'ffmpeg_to_native': nearest_differences(b, a)}
    paths = [Path(row['prepared_audio']['path']) for row in (native, ffmpeg)]
    for row, path in zip((native, ffmpeg), paths):
        if file_hash(path) != row['prepared_audio']['sha256']:
            raise ValueError('Prepared waveform artifact changed.')
    arrays = [np.load(path, allow_pickle=False) for path in paths]
    if any(array.ndim != 1 or not len(array) or len(array) > 30 * 22050 or not np.isfinite(array).all()
           for array in arrays):
        raise ValueError('Invalid prepared waveform diagnostics.')
    length = min(map(len, arrays))
    a, b = [array[:length].astype(np.float64) for array in arrays]
    difference = a - b
    reference_rms = float(np.sqrt(np.mean(a * a)))
    difference_rms = float(np.sqrt(np.mean(difference * difference)))
    result['prepared_waveform_difference'] = {
        'native_samples': len(arrays[0]), 'ffmpeg_samples': len(arrays[1]), 'common_samples': length,
        'sample_rate_hz': 22050, 'rms_difference': difference_rms,
        'max_absolute_difference': float(np.max(abs(difference))),
        'difference_rms_over_native_rms': difference_rms / reference_rms if reference_rms else None,
        'limit': 'Sample-aligned common-prefix comparison; unequal trailing samples are reported, not padded or hidden.'}
    mel_arrays = []
    for row in (native, ffmpeg):
        path = Path(row['log_mel']['path'])
        if file_hash(path) != row['log_mel']['sha256']:
            raise ValueError('Actual log-mel artifact changed.')
        values = np.load(path, allow_pickle=False)
        if values.ndim != 2 or values.shape[1] != 128 or not 0 < len(values) <= 1600 or not np.isfinite(values).all():
            raise ValueError('Invalid actual log-mel artifact.')
        mel_arrays.append(values)
    common_frames = min(map(len, mel_arrays))
    mel_delta = mel_arrays[0][:common_frames].astype(np.float64) - mel_arrays[1][:common_frames]
    result['actual_log_mel_difference'] = {'native_frames': len(mel_arrays[0]),
        'ffmpeg_frames': len(mel_arrays[1]), 'common_frames': common_frames,
        'rms_difference': float(np.sqrt(np.mean(mel_delta * mel_delta))),
        'maximum_absolute_difference': float(np.max(abs(mel_delta)))}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', type=Path, default=ROOT / 'benchmarks/guitarset-pilot/manifest.json')
    parser.add_argument('--output-root', type=Path, default=ROOT / 'benchmarks/guitarset-pilot')
    args = parser.parse_args()
    manifest_path = args.manifest.resolve()
    manifest_hash = file_hash(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest.get('status') != 'complete' or [row['id'] for row in manifest['items']] != FROZEN_IDS:
        raise ValueError('Expected the unchanged ordered eight-item GuitarSet development selection.')
    checkpoint = installed_model()
    if checkpoint is None:
        raise ValueError('Exact local Beat This! checkpoint is required; this experiment never downloads it.')
    checkpoint_path, checkpoint_manifest = checkpoint
    if checkpoint_manifest['sha256'] != '6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b':
        raise ValueError('Frozen frontend comparison requires the recorded small0 checkpoint.')
    folder = args.output_root.resolve() / ('frontend-evaluation-' + uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    record = {'status': 'running', 'source_manifest': str(manifest_path),
        'source_manifest_sha256': manifest_hash, 'script_sha256': file_hash(Path(__file__)),
        'worker_sha256': file_hash(ROOT / 'src/djai/beat_frontend_worker.py'),
        'scoring_script_sha256': file_hash(Path(__file__).with_name('evaluate_guitarset_timing.py')),
        'checkpoint': checkpoint_manifest, 'results': [], 'pairs': [],
        'protocol': {'selection': FROZEN_IDS, 'frontend_order': list(MODES), 'fresh_workers': True,
            'cache': False, 'serial_jobs': 16, 'worker_memory_mib': 3072, 'worker_timeout_seconds': 600,
            'available_memory_floor_mib': 256, 'max_source_seconds': 30,
            'event_tolerance_seconds': .07, 'tempo_relative_tolerance': .04, 'initial_beats_trimmed': False,
            'downbeat_position': 1, 'runtime_comparison_limit': 'Fixed frontend order; runtime is descriptive, not controlled performance benchmarking.'},
        'limits': ['Eight related GuitarSet recordings with training-dataset overlap; not held-out/general accuracy.',
            'Reference is a provided template metrical grid, not independent human beat-feel annotation.',
            'No automatic frontend/default/model promotion.',
            'Failures retain coverage; process/resource limits are not relaxed after a failed job.',
            'Event-position agreement across frontends is separate from agreement with musical references.']}
    atomic_json(folder / 'frozen-protocol.json', record)
    atomic_json(folder / 'results.json', record)
    print(str(folder / 'results.json'), flush=True)
    for item in manifest['items']:
        completed = {}
        for mode in MODES:
            row = {'id': item['id'], 'frontend': mode, 'status': 'failed',
                'audio_sha256': item['audio_sha256'], 'annotation_sha256': item['annotation_sha256'],
                'performer': item['performer'], 'lead_sheet_group': item['lead_sheet_group']}
            job_root = folder / (item['id'] + '-' + mode)
            try:
                source, annotation = Path(item['audio_path']), Path(item['annotation_path'])
                if file_hash(manifest_path) != manifest_hash or file_hash(source) != item['audio_sha256'] or file_hash(annotation) != item['annotation_sha256']:
                    raise ValueError('Frozen pilot identity changed.')
                reference = parse_guitarset(json.loads(annotation.read_text(encoding='utf-8')))
                if reference['duration_seconds'] > 30:
                    raise ValueError('Reference exceeds frozen 30-second pilot limit.')
                beats = [event['time_seconds'] for event in reference['beats']]
                downbeats = [event['time_seconds'] for event in reference['beats'] if event['position'] == 1]
                if len(beats) < 2 or any(b <= a for a, b in zip(beats, beats[1:])):
                    raise ValueError('Invalid reference pulse grid.')
                prediction = run_worker(source, job_root, module='djai.beat_frontend_worker',
                    result_name='beat-frontends.json', parameters={'frontend': mode,
                        'checkpoint_path': str(checkpoint_path), 'checkpoint_sha256': checkpoint_manifest['sha256'],
                        'max_source_seconds': 30}, timeout_seconds=600, memory_mib=3072)
                if abs(prediction['duration_seconds'] - reference['duration_seconds']) > .05:
                    raise ValueError('Audio/reference timeline mismatch.')
                if file_hash(manifest_path) != manifest_hash or file_hash(source) != item['audio_sha256'] or file_hash(annotation) != item['annotation_sha256']:
                    raise ValueError('Pilot identity changed during evaluation.')
                row.update(status='complete', prediction_path=prediction['result_path'],
                    prediction_sha256=file_hash(Path(prediction['result_path'])), resources=prediction['resources'],
                    input=prediction['configuration'],
                    peak_projection={'raw_beat_peaks': len(prediction['peak_projection']['raw_beat_peak_seconds']),
                        'raw_downbeat_peaks': len(prediction['peak_projection']['raw_downbeat_peak_seconds']),
                        'maximum_absolute_snap_ms': max((1000*abs(value['snap_offset_seconds'])
                            for value in prediction['peak_projection']['downbeat_snaps'] if value['snap_offset_seconds'] is not None), default=None),
                        'snaps_over_70ms': sum(abs(value['snap_offset_seconds']) > .07
                            for value in prediction['peak_projection']['downbeat_snaps'] if value['snap_offset_seconds'] is not None)},
                    beat_scores=event_scores(beats, prediction['prediction']['beats_seconds'], .07),
                    downbeat_scores=event_scores(downbeats, prediction['prediction']['downbeats_seconds'], .07),
                    tempo_scores=tempo_scores(beats, prediction['prediction']['beats_seconds']))
                completed[mode] = prediction
            except (ValueError, RuntimeError, OSError, KeyError, ImportError) as error:
                row['error'] = f'{type(error).__name__}: {error}'
                row['job_artifacts'] = [str(path) for path in job_root.glob('job-*')] if job_root.exists() else []
            record['results'].append(row)
            atomic_json(folder / 'results.json', record)
            print(item['id'], mode, row['status'], row.get('error', ''), flush=True)
        if len(completed) == 2:
            try:
                pair = {'id': item['id'], 'status': 'complete', **compare_pair(completed[MODES[0]], completed[MODES[1]])}
            except (ValueError, OSError) as error:
                pair = {'id': item['id'], 'status': 'failed', 'error': str(error)}
        else:
            pair = {'id': item['id'], 'status': 'unavailable', 'reason': 'Both frontend jobs must complete.'}
        record['pairs'].append(pair)
        atomic_json(folder / 'results.json', record)
    record['summary'] = {}
    for mode in MODES:
        rows = [row for row in record['results'] if row['frontend'] == mode and row['status'] == 'complete']
        record['summary'][mode] = {'eligible_items': 8, 'completed_items': len(rows), 'failed_items': 8 - len(rows),
            'macro_beat_f1': float(np.mean([row['beat_scores']['f1'] for row in rows])) if rows else None,
            'macro_downbeat_f1': float(np.mean([row['downbeat_scores']['f1'] for row in rows])) if rows else None,
            'tempo_exact_count': sum(row['tempo_scores']['exact_within_4percent'] for row in rows),
            'tempo_exact_half_double_count': sum(row['tempo_scores']['exact_half_or_double_within_4percent'] for row in rows),
            'worker_seconds': sum(row['resources']['elapsed_seconds'] for row in rows),
            'max_worker_rss_mib': max((row['resources']['peak_process_tree_rss_mib'] for row in rows), default=None)}
    record['completed_pairs'] = sum(row['status'] == 'complete' for row in record['pairs'])
    record['status'] = 'complete' if len(record['results']) == 16 and all(row['status'] == 'complete' for row in record['results'] + record['pairs']) else 'partial'
    atomic_json(folder / 'results.json', record)
    print(json.dumps({'status': record['status'], 'summary': record['summary'],
                      'completed_pairs': record['completed_pairs'], 'path': str(folder / 'results.json')}, indent=2), flush=True)


if __name__ == '__main__':
    main()
