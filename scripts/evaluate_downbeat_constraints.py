"""Frozen offline replay of saved logits; no inference, model load or promotion."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import uuid
import zipfile

import numpy as np
import mir_eval

from djai.audio import ROOT
from djai.cache import atomic_json, file_hash
from djai.downbeat_constraints import POLICY_ID, postprocess_downbeats
import djai.downbeat_constraints as implementation
import djai.music_reference as reference_implementation
from djai.music_reference import parse_guitarset
from evaluate_guitarset_timing import event_scores


GUITAR_IDS = tuple(f'{index:02d}_BN1-129-Eb_solo' for index in range(6)) + ('00_BN1-129-Eb_comp', '01_BN1-129-Eb_comp')
GTZAN_IDS = tuple('gtzan_' + name for name in ('blues_00000', 'classical_00000', 'country_00000', 'disco_00000',
    'hiphop_00000', 'jazz_00002', 'metal_00000', 'pop_00000', 'reggae_00000', 'rock_00000'))
CHECKPOINT = '6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b'
GUITAR_RUN = ROOT / 'benchmarks/guitarset-pilot/frontend-evaluation-d74656fb3be846288165df8c32a9d543'
GTZAN_RUN = ROOT / 'benchmarks/gtzan-features-pilot/evaluation-461fef16eb2a4449a5286f645be6fa32'


def read_json(path):
    if path.stat().st_size > 8 * 1024**2:
        raise ValueError('JSON input exceeds bounded 8 MiB limit.')
    return json.loads(path.read_text(encoding='utf-8'))


def identity(path, expected=None):
    path = Path(path).resolve()
    digest = file_hash(path)
    if expected is not None and digest != expected:
        raise ValueError('Frozen artifact changed: ' + str(path))
    return {'path': str(path), 'sha256': digest}


def logits(path, keys):
    # Check declared archive members and sizes before numpy allocates arrays.
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        if {item.filename for item in members} != {key + '.npy' for key in keys} or len(members) != 2:
            raise ValueError('Unexpected saved logit archive members.')
        if any(item.file_size > 20000 or item.flag_bits & 1 for item in members):
            raise ValueError('Logit archive exceeds bounded pilot member limits.')
        for item in members:
            with archive.open(item) as stream:
                version = np.lib.format.read_magic(stream)
                if version == (1, 0):
                    shape, _, dtype = np.lib.format.read_array_header_1_0(stream)
                elif version == (2, 0):
                    shape, _, dtype = np.lib.format.read_array_header_2_0(stream)
                else:
                    raise ValueError('Unsupported saved array header version.')
                if len(shape) != 1 or not 1 <= shape[0] <= 1600 or dtype.kind not in 'if' or dtype.itemsize > 8:
                    raise ValueError('Saved logit header exceeds bounded pilot shape/type.')
                if stream.tell() + shape[0] * dtype.itemsize != item.file_size:
                    raise ValueError('Saved logit payload size disagrees with its header.')
    with np.load(path, allow_pickle=False) as values:
        heads = [values[key] for key in keys]
    if any(head.ndim != 1 or not 1 <= len(head) <= 1600 or head.dtype.kind not in 'if' or not np.isfinite(head).all() for head in heads):
        raise ValueError('Unexpected saved pilot logit shape/type/range.')
    return heads


def collect_inputs():
    specs, anchors = [], []
    for dataset, base, saved, ids in (
            ('guitarset', ROOT / 'benchmarks/guitarset-pilot', GUITAR_RUN, GUITAR_IDS),
            ('gtzan', ROOT / 'benchmarks/gtzan-features-pilot', GTZAN_RUN, GTZAN_IDS)):
        manifest_path, results_path = base / 'manifest.json', saved / 'results.json'
        manifest, previous = read_json(manifest_path), read_json(results_path)
        if manifest['status'] != 'complete' or previous['status'] != 'complete':
            raise ValueError('Saved pilot must be complete.')
        if tuple(item['id'] for item in manifest['items']) != ids:
            raise ValueError('Frozen pilot selection changed.')
        anchors.extend([identity(manifest_path), identity(results_path)])
        manifest_hash_key = 'source_manifest_sha256' if dataset == 'guitarset' else 'manifest_sha256'
        if manifest_hash_key in previous and previous[manifest_hash_key] != file_hash(manifest_path):
            raise ValueError('Prior evaluation/manifest identity mismatch.')
        for item in manifest['items']:
            rows = [row for row in previous['results'] if row['id'] == item['id']]
            modes = ('native-soxr', 'ffmpeg-22050') if dataset == 'guitarset' else ('publisher-features',)
            if len(rows) != len(modes):
                raise ValueError('Prior evaluation item count mismatch.')
            for mode in modes:
                row = next((row for row in rows if dataset == 'gtzan' or row['frontend'] == mode), None)
                if row is None or row['status'] != 'complete':
                    raise ValueError('Expected saved frontend result absent.')
                prediction_file = identity(Path(row['prediction_path']), row['prediction_sha256'])
                prediction = read_json(Path(prediction_file['path']))
                if prediction['status'] != 'complete':
                    raise ValueError('Saved worker did not complete.')
                artifact_key = 'audio' if dataset == 'guitarset' else 'feature'
                model_hash = prediction['configuration']['checkpoint_sha256'] if dataset == 'guitarset' else prediction['model_sha256']
                if model_hash != CHECKPOINT:
                    raise ValueError('Exact frozen small0 checkpoint required.')
                if prediction['source_sha256' if dataset == 'guitarset' else 'feature_sha256'] != item[artifact_key + '_sha256']:
                    raise ValueError('Saved input identity mismatch.')
                if row['annotation_sha256'] != item['annotation_sha256']:
                    raise ValueError('Saved reference identity mismatch.')
                if dataset == 'guitarset':
                    archive = identity(Path(prediction['raw_logits']['path']), prediction['raw_logits']['sha256'])
                else:
                    archive = identity(Path(prediction_file['path']).with_suffix('.npz'))
                    if prediction['feature_fps'] != 50:
                        raise ValueError('Expected 50 fps retained features.')
                spec = {'id': item['id'], 'dataset': dataset, 'frontend': mode,
                    'split': 'development' if dataset == 'guitarset' else 'exploratory_already_inspected',
                    'input': identity(Path(item[artifact_key + '_path']), item[artifact_key + '_sha256']),
                    'reference': identity(Path(item['annotation_path']), item['annotation_sha256']),
                    'prediction': prediction_file, 'logits': archive,
                    'keys': ['beat', 'downbeat'] if dataset == 'guitarset' else ['beat_logits', 'downbeat_logits'],
                    'raw_archive_provenance': 'worker-captured SHA256 verified' if dataset == 'guitarset' else
                        'SHA256 frozen now; prior worker did not hash raw archive; exact baseline replay required'}
                specs.append(spec)
    return specs, anchors


def check_spec(spec):
    for key in ('input', 'reference', 'prediction', 'logits'):
        identity(Path(spec[key]['path']), spec[key]['sha256'])


def evaluate(spec):
    check_spec(spec)
    prediction = read_json(Path(spec['prediction']['path']))
    beat, downbeat = logits(Path(spec['logits']['path']), spec['keys'])
    result = postprocess_downbeats(beat, downbeat, max_snap_seconds=.07)
    if spec['dataset'] == 'guitarset':
        expected = prediction['prediction']
        expected_beats = expected['unfiltered_beats_seconds']
        expected_downbeats = expected['unfiltered_downbeats_seconds']
        reference = parse_guitarset(read_json(Path(spec['reference']['path'])))
        rb = [row['time_seconds'] for row in reference['beats']]
        rd = [row['time_seconds'] for row in reference['beats'] if row['position'] == 1]
        duration = prediction['duration_seconds']
        event_filter = lambda values: [round(value, 6) for value in values if 0 <= value <= duration]
        timeline = {'kind': 'source_duration_seconds', 'duration_seconds': duration}
    else:
        expected_beats, expected_downbeats = prediction['beats_seconds'], prediction['downbeats_seconds']
        ref = np.loadtxt(spec['reference']['path'], ndmin=2)
        if ref.shape[1] != 2 or not np.isfinite(ref).all() or np.any(np.diff(ref[:, 0]) <= 0) or np.any(ref[:, 0] < 0):
            raise ValueError('Invalid finite ordered reference.')
        rb, rd = ref[:, 0], ref[ref[:, 1] == 1, 0]
        event_filter = list
        if len(beat) != prediction['feature_frames']:
            raise ValueError('Saved feature timeline mismatch.')
        timeline = {'kind': 'feature_frame_extent_only', 'frame_count': len(beat),
            'last_frame_seconds': (len(beat) - 1) / 50, 'source_duration_seconds': None}
    if result['beats_seconds'] != expected_beats or result['baseline_downbeats_seconds'] != expected_downbeats:
        raise ValueError('Pure minimal replay differs from saved original events; comparison rejected.')
    scored_beats = event_filter(result['beats_seconds'])
    baseline = event_filter(result['baseline_downbeats_seconds'])
    candidate = event_filter(result['downbeats_seconds'])
    scored = {'unchanged_beats': event_scores(rb, scored_beats, .07),
        'baseline_downbeats': event_scores(rd, baseline, .07),
        'candidate_downbeats': event_scores(rd, candidate, .07)}
    # Head thresholds, reference metric and candidate were frozen before this
    # replay. The reference is used only here, never inside the postprocessor.
    result.update(scoring=scored, timeline=timeline, baseline_replay='exact',
        evaluated_candidate_downbeats_seconds=candidate, evaluated_baseline_downbeats_seconds=baseline)
    check_spec(spec)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root', type=Path, default=ROOT / 'benchmarks/downbeat-constraints')
    args = parser.parse_args()
    specs, anchors = collect_inputs()
    folder = args.output_root.resolve() / ('evaluation-' + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    code = [identity(Path(__file__)), identity(Path(implementation.__file__)),
            identity(Path(__file__).with_name('evaluate_guitarset_timing.py')),
            identity(Path(reference_implementation.__file__)), identity(Path(mir_eval.util.__file__))]
    protocol = {'policy_id': POLICY_ID, 'max_snap_seconds': .07, 'fps': 50,
        'event_tolerance_seconds': .07, 'initial_beats_trimmed': False,
        'candidates_tested': 1, 'threshold_search': False, 'inference_calls': 0,
        'max_logits_per_head': 1600, 'max_npz_member_bytes': 20000,
        'model_sha256': CHECKPOINT, 'code': code, 'anchors': anchors, 'inputs': specs,
        'runtime_versions': {name: importlib.metadata.version(name) for name in ('numpy', 'mir_eval')},
        'scope': ['GuitarSet original eight, both frontends: development only; dataset training overlap.',
            'GTZAN ten already inspected: exploratory reuse, not an untouched held-out test.',
            'Only feature logits retained for GTZAN; no waveform/frontend/audio quality inference.',
            '70 ms chosen as fixed movement ceiling matching existing event tolerance; not fitted or calibrated.',
            'No meter restriction, threshold selection, retraining or automatic promotion.',
            'GTZAN raw hashes first captured now; replay proves consistency, not original capture authenticity.']}
    atomic_json(folder / 'frozen-protocol.json', protocol)
    record = {'status': 'running', 'protocol_sha256': file_hash(folder / 'frozen-protocol.json'),
              'results': [], 'summary': {}, 'limits': protocol['scope']}
    atomic_json(folder / 'results.json', record)
    for spec in specs:
        row = {'id': spec['id'], 'dataset': spec['dataset'], 'frontend': spec['frontend'], 'split': spec['split']}
        try:
            for artifact in anchors + code:
                identity(Path(artifact['path']), artifact['sha256'])
            output = evaluate(spec)
            for artifact in anchors + code:
                identity(Path(artifact['path']), artifact['sha256'])
            path = folder / (spec['id'] + '-' + spec['frontend'] + '.json')
            atomic_json(path, {'input': spec, 'result': output})
            row.update(status='complete', artifact=identity(path), scoring=output['scoring'],
                       movement=output['summary'], baseline_replay=output['baseline_replay'])
        except (ValueError, KeyError, TypeError, OSError, EOFError, zipfile.BadZipFile) as error:
            row.update(status='failed', error=f'{type(error).__name__}: {error}')
        record['results'].append(row)
        atomic_json(folder / 'results.json', record)
        print(spec['id'], spec['frontend'], row['status'], row.get('error', ''), flush=True)
    for dataset, mode in (('guitarset', 'native-soxr'), ('guitarset', 'ffmpeg-22050'), ('gtzan', 'publisher-features')):
        selected = [row for row in record['results'] if row['dataset'] == dataset and row['frontend'] == mode]
        rows = [row for row in selected if row['status'] == 'complete']
        summary = {'eligible': len(selected), 'complete': len(rows), 'failed': len(selected) - len(rows)}
        for name in ('baseline_downbeats', 'candidate_downbeats', 'unchanged_beats'):
            summary[name] = {metric: float(np.mean([row['scoring'][name][metric] for row in rows])) if rows else None
                            for metric in ('precision', 'recall', 'f1')}
            summary[name]['emitted_events'] = sum(row['scoring'][name]['prediction_count'] for row in rows)
        summary['improved_downbeat_f1'] = sum(row['scoring']['candidate_downbeats']['f1'] > row['scoring']['baseline_downbeats']['f1'] for row in rows)
        summary['worsened_downbeat_f1'] = sum(row['scoring']['candidate_downbeats']['f1'] < row['scoring']['baseline_downbeats']['f1'] for row in rows)
        summary['unchanged_downbeat_f1'] = len(rows) - summary['improved_downbeat_f1'] - summary['worsened_downbeat_f1']
        summary['rejected_raw_peaks'] = sum(row['movement']['unmatched_distance'] + row['movement']['unmatched_no_beats'] for row in rows)
        record['summary'][dataset + '/' + mode] = summary
    record['status'] = 'complete' if len(record['results']) == 26 and all(row['status'] == 'complete' for row in record['results']) else 'partial'
    atomic_json(folder / 'results.json', record)
    print(json.dumps({'status': record['status'], 'summary': record['summary'], 'path': str(folder / 'results.json')}, indent=2), flush=True)


if __name__ == '__main__':
    main()
