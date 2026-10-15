"""Retained-posterior sensitivity only; no waveform/model/network operations."""
from pathlib import Path, PurePosixPath
import argparse
import ast
import copy
import hashlib
import importlib.metadata
import importlib.util
import io
import json
import math
import stat
import time
import zipfile

THRESHOLDS = (.1, .2, .3, .4, .5)
ORDERS = (12, 17)
SAFE = frozenset((
    'rhythm_source_binding_invalid', 'rhythm_unavailable', 'rhythm_events_invalid',
    'rhythm_native_event_collision', 'downbeat_not_observed_on_beat',
    'downbeat_indices_invalid', 'unsupported_or_inconsistent_observed_meter',
    'unsupported_explicit_grid_policy', 'no_four_bar_sustained_vocal_cue',
    'no_supported_sustained_vocal_activity',
    'earlier_sustained_voice_precedes_supported_local_cue',
    'local_observed_no_supported_four_bar_run', 'local_observed_supported_meter_ambiguous',
    'local_observed_event_geometry_invalid', 'local_voice_guard_geometry_invalid',
    'threshold_diagnostic_deadline', 'threshold_diagnostic_binding_invalid',
    'threshold_diagnostic_baseline_mismatch'))


def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def save(path, value):
    with Path(path).open('x', encoding='utf8', newline='\n') as output:
        json.dump(value, output, indent=2, sort_keys=True, allow_nan=False)
        output.write('\n')


def require(condition):
    if not condition:
        raise ValueError('threshold_diagnostic_binding_invalid')


def load_renderer(repo):
    path = repo / 'development/playlist24-engine/runner.py'
    spec = importlib.util.spec_from_file_location('threshold_original_renderer', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def retained_archive(path, specification):
    path = Path(path)
    require(not path.is_symlink() and path.is_file())
    require(path.stat().st_size == specification['bytes'])
    data = path.read_bytes()
    require(identity(data) == {k: specification[k] for k in ('bytes', 'sha256')})
    archive = zipfile.ZipFile(io.BytesIO(data))
    rows = archive.infolist()
    require(len(rows) == 60 and len({x.filename for x in rows}) == len(rows))
    require(sum(x.file_size for x in rows) < 32 * 1024**2)
    for row in rows:
        p = PurePosixPath(row.filename)
        require(not p.is_absolute() and '..' not in p.parts and ':' not in row.filename
                and '\\' not in row.filename and stat.S_IFMT(row.external_attr >> 16) != stat.S_IFLNK)
        require(p.suffix in ('.json', '.txt', '.xml', '.npy'))
        if p.suffix == '.npy':
            require(p.name in ('RAW-LOGITS.npy', 'PROBABILITIES.npy'))
    require(archive.testzip() is None)
    return archive


def peak_function(source):
    """Only the two diagnostic threshold literals differ from pinned D."""
    tree = ast.parse(source)
    original = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                    and n.name == 'peak_hypothesis')
    function = copy.deepcopy(original)
    function.name = 'threshold_peaks'
    function.args.args.append(ast.arg(arg='diagnostic_threshold'))
    changes = 0
    for node in ast.walk(function):
        if isinstance(node, ast.keyword) and node.arg == 'height':
            require(isinstance(node.value, ast.Constant) and node.value.value == .5)
            node.value = ast.Name(id='diagnostic_threshold', ctx=ast.Load())
            changes += 1
        if isinstance(node, ast.Dict):
            for index, key in enumerate(node.keys):
                if isinstance(key, ast.Constant) and key.value == 'probability_threshold':
                    require(isinstance(node.values[index], ast.Constant)
                            and node.values[index].value == .5)
                    node.values[index] = ast.Name(id='diagnostic_threshold', ctx=ast.Load())
                    changes += 1
    require(changes == 3)
    namespace = {'HOP': 1024, 'RATE': 44100}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[])),
                 '<pinned_threshold_peak_diagnostic>', 'exec'), namespace)
    return namespace['threshold_peaks'], identity(ast.dump(original).encode())


def mask_cue_function(renderer, source):
    """Exact cue continuation; supplies retained mask rather than fake audio."""
    original = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                    and n.name == 'select_vocal_cue')
    start = next(i for i, node in enumerate(original.body)
                 if isinstance(node, ast.Assign) and len(node.targets) == 1
                 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'candidates')
    tail = copy.deepcopy(original.body[start:])
    wrapper = ast.parse('def replay(active, grid, rate, strongest, threshold, frames, diagnostic_sink):\n'
                        ' anchors=grid["downbeat_frames"]\n'
                        ' hop=max(1,round(.05*rate))\n'
                        ' vocals=range(frames)\n').body[0]
    wrapper.body.extend(tail)
    require(ast.dump(ast.Module(body=wrapper.body[3:], type_ignores=[]))
            == ast.dump(ast.Module(body=original.body[start:], type_ignores=[])))
    namespace = dict(renderer.__dict__)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[wrapper], type_ignores=[])),
                 '<pinned_cue_continuation_from_retained_mask>', 'exec'), namespace)
    return namespace['replay'], identity(ast.dump(original).encode()), identity(ast.dump(ast.Module(body=tail, type_ignores=[])).encode())


def active_mask(diagnostic, inputs):
    import numpy as np
    rate = diagnostic['sample_rate_hz']
    frames = diagnostic['source_frames']
    require(type(rate) is int and rate == 44100 and type(frames) is int and frames > 0)
    require(diagnostic['source_sha256'] == inputs['files']['source']['sha256'])
    require(diagnostic['activity_hop_frames'] == 2205)
    require(inputs['whole_PCM']['vocals']['frames'] == frames)
    size = (frames + 2204) // 2205
    require(diagnostic['activity_window_count'] == size
            and diagnostic['last_activity_window_frames'] == frames - (size - 1) * 2205)
    mask = np.zeros(size, dtype=bool)
    previous = 0
    for a, b in diagnostic['active_window_runs']:
        require(type(a) is type(b) is int and previous <= a < b <= size)
        mask[a:b] = True
        previous = b
    require(int(mask.sum()) == diagnostic['active_window_count'])
    strongest, threshold = (diagnostic[k] for k in ('strongest_99th_percentile_window_rms', 'threshold_rms'))
    require(all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in (strongest, threshold)))
    require(threshold == max(10**(-45/20), strongest * 10**(-24/20)) and strongest >= threshold)
    return mask, rate, frames, strongest, threshold


def probe(archive_path, work_root, *, ownership=None):
    started = time.monotonic()
    import numpy as np
    from scipy.signal import find_peaks
    def remaining():
        if time.monotonic() - started >= 600:
            raise ValueError('threshold_diagnostic_deadline')
    repo = Path(__file__).resolve().parents[2]
    config = json.loads(Path(__file__).with_name('THRESHOLD-SOURCE.json').read_bytes())
    require(tuple(config['thresholds']) == THRESHOLDS and tuple(config['orders']) == ORDERS)
    for name, expected in config['reused_files'].items():
        path = repo / name
        require(not path.is_symlink() and identity(path.read_bytes()) == expected)
    for package, version in config['dependency_versions'].items():
        require(importlib.metadata.version(package) == version)
    archive = retained_archive(archive_path, config['diagnostic_actual'])
    root = Path(work_root).absolute()
    require(not root.exists() and not root.is_symlink())
    root.mkdir(parents=True)
    if ownership is not None:
        info = root.stat()
        ownership['identity'] = (info.st_dev, info.st_ino)
    renderer = load_renderer(repo)
    peaks, peak_ast = peak_function((repo / 'development/playlist24-engine/diagnose_demixed.py').read_bytes())
    replay, cue_ast, continuation_ast = mask_cue_function(renderer, (repo / 'development/playlist24-engine/runner.py').read_bytes())
    outcomes = []
    for order in ORDERS:
        remaining()
        base = f'_temp/demixed-comparisons/{order}/'
        def read(name):
            return json.loads(archive.read(base + name))
        inputs, posterior = read('INPUTS.json'), read('POSTERIOR.json')
        reference, original = read('REFERENCE-CUE.json'), read('DEMIXED-local_observed-CUE.json')
        diagnostic = reference['refusal_diagnostics'][0]
        mask, rate, frames, strongest, threshold = active_mask(diagnostic, inputs)
        if original['refusal_diagnostics']:
            require(original['refusal_diagnostics'][0]['active_window_runs'] == diagnostic['active_window_runs'])
        raw = archive.read(base + 'PROBABILITIES.npy')
        require(identity(raw) == posterior['probabilities_identity'])
        probabilities = np.load(io.BytesIO(raw), allow_pickle=False)
        require(probabilities.dtype == np.float32 and probabilities.shape == ((frames + 4096)//1024 + 1, 2))
        require(np.isfinite(probabilities).all())
        for value in THRESHOLDS:
            remaining()
            hypothesis = peaks(probabilities, frames, value)
            record = {'order': order, 'diagnostic_threshold': value, 'hypothesis': hypothesis,
                      'all_raw_channel_peak_indices_including_after_EOF': {
                          name: find_peaks(probabilities[:, channel], height=value)[0].tolist()
                          for channel, name in enumerate(('beat', 'downbeat'))},
                      'activity_mask_identity': identity(mask.tobytes()),
                      'vocal_PCM_identity': inputs['whole_PCM']['vocals'],
                      'status': 'grid_refused', 'musical_acceptance': False}
            diagnostics = []
            try:
                report = {'status': 'complete', 'source_sha256': inputs['files']['source']['sha256'],
                          'analysis': {'rhythm': dict(hypothesis, status='estimated')}}
                grid = renderer.grid_from_rhythm(report, inputs['files']['source']['sha256'], frames, rate, grid_policy='local_observed')
                record['grid'] = grid
                record['status'] = 'cue_refused'
                record['cue'] = replay(mask, grid, rate, strongest, threshold, frames, diagnostics.append)
                record['status'] = 'cue_estimate_returned_not_accepted'
            except ValueError as error:
                code = error.args[0] if len(error.args) == 1 and type(error.args[0]) is str else None
                record['reason_code'] = code if code in SAFE else None
                record['exception_type'] = 'ValueError'
            record['refusal_diagnostics'] = diagnostics
            if value == .5:
                require(hypothesis == read('PEAK-HYPOTHESIS.json'))
                require(record['grid'] == original['grid'])
                require(record['status'] == original['status'].replace('cue_estimator_refused', 'cue_refused'))
                if 'cue' in record:
                    require(record['cue'] == original['cue'])
                else:
                    require(record['reason_code'] == original['reason_code']
                            and record['refusal_diagnostics'] == original['refusal_diagnostics'])
            save(root / f'CASE-{order}-THRESHOLD-{int(value*10):02d}.json', record)
            outcomes.append({k: record[k] for k in ('order', 'diagnostic_threshold', 'status')})
    remaining()
    for name, expected in config['reused_files'].items():
        require(identity((repo/name).read_bytes()) == expected)
    result = {'status': 'retained_threshold_diagnostic_complete', 'outcomes': outcomes,
              'baseline_point5_exact_reproduction': True, 'original_peak_function_AST': peak_ast,
              'original_cue_function_AST': cue_ast, 'unchanged_cue_continuation_AST': continuation_ast,
              'elapsed_seconds': time.monotonic()-started, 'activity_mask_recomputed_from_audio': False,
              'new_audio_model_provider_requests': 0, 'activation': False, 'musical_acceptance': False}
    save(root / 'THRESHOLD-RESULT.json', result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--work-root', required=True, type=Path)
    args = parser.parse_args()
    ownership = {}
    try:
        probe(args.archive, args.work_root, ownership=ownership)
        print(json.dumps({'status': 'retained_threshold_diagnostic_complete'}))
        return 0
    except Exception as error:
        code = error.args[0] if len(error.args) == 1 and type(error.args[0]) is str else None
        result = {'status': 'retained_threshold_diagnostic_failed', 'reason': code if code in SAFE else None,
                  'exception_type': type(error).__name__ if type(error).__name__ in ('ValueError', 'OSError', 'AssertionError', 'KeyError', 'TypeError') else 'Exception'}
        if (ownership.get('identity') is not None and args.work_root.is_dir()
                and not args.work_root.is_symlink()
                and (args.work_root.stat().st_dev, args.work_root.stat().st_ino) == ownership['identity']):
            path = args.work_root / 'THRESHOLD-FAILED.json'
            if not path.exists():
                save(path, result)
        print(json.dumps(result))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
