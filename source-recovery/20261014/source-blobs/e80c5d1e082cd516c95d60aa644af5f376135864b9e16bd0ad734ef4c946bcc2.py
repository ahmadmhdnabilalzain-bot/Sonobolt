"""Experimental real-song analysis, one serial stage per enclosing guard.

No installer, download, API, manual cue, or fabricated evidence path exists.
Invoke only through the existing 600s / 3072MiB / CPU2 guard. Reports are
estimates; completing a stage does not prove chorus or mixing accuracy.
"""
import argparse
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import sys
import time


def sha(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def file_row(path):
    path = Path(path).resolve()
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)}


def write(path, value):
    body = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('x', encoding='utf-8') as stream:
        stream.write(body)
    temporary.replace(path)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', required=True, choices=['preflight', 'separation', 'beat', 'structure', 'lyrics'])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--track-dir', type=Path, required=True)
    parser.add_argument('--engine-root', type=Path, required=True)
    parser.add_argument('--structure-model', choices=['auto', 'ensemble', 'fold0'], default='auto')
    parser.add_argument('--lyric-backend', choices=['auto', 'base', 'small-int8', 'turbo-int8'], default='auto')
    parser.add_argument('--language', default=None)
    args = parser.parse_args()
    started = time.monotonic()
    deadline = started + 590
    for key in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
        if os.environ.get(key) != '2':
            raise ValueError('The enclosing guard must set ' + key + '=2.')
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    os.environ['HF_DATASETS_OFFLINE'] = '1'
    source = args.source.resolve(strict=True)
    root = args.engine_root.resolve(strict=True)
    # -I deliberately ignores PYTHONPATH. Select the disclosed frozen engine
    # explicitly; child workers receive the engine's existing launch settings.
    sys.path.insert(0, str(root / 'src'))
    os.environ['PYTHONPATH'] = str(root / 'src')
    folder = args.track_dir.resolve() / args.stage
    folder.mkdir(parents=True, exist_ok=False)
    result = {'status': 'preparing', 'stage': args.stage, 'experimental': True,
              'limits': {'outer_seconds': 600, 'inner_deadline_seconds': 590, 'memory_mib': 3072, 'threads': 2},
              'limitations': ['Functional labels and beat positions are estimates, not calibrated truth.',
                              'Stems can retain vocal leakage; absent ASR text does not prove absent voice.',
                              'This analysis driver neither selects a manual cue nor renders a mix.']}
    assets = []
    def remaining():
        value = deadline - time.monotonic()
        if value < 1:
            raise TimeoutError('Original stage deadline expired.')
        return value
    def bind(path):
        row = file_row(path)
        assets.append(row)
        remaining()
        return row
    def registry(module_name, function):
        module = importlib.import_module(module_name)
        return module, getattr(module, function)()
    try:
        result['source'] = bind(source)
        audio = importlib.import_module('djai.audio')
        if Path(audio.ROOT).resolve() != root or not Path(audio.__file__).resolve().is_relative_to(root / 'src'):
            raise ValueError('Imported engine does not match --engine-root.')
        code_paths = sorted((root / 'src/djai').rglob('*.py'))
        code = [file_row(path) for path in code_paths]
        result['engine_source_at_launch'] = code
        result['source_probe'] = audio.probe(source)
        remaining()
        result['status'] = 'running'
        write(folder / 'state.json', result)
        if args.stage in {'preflight', 'separation'}:
            module, installed = registry('djai.stem_model', 'installed_stem_model')
            if installed is None:
                raise ValueError('Installed HDEMUCS checkpoint required; no download attempted.')
            bind(module.MODEL_ROOT / 'manifest.json')
            bind(installed[0])
            result['separation_model'] = installed[1]
        if args.stage in {'preflight', 'beat'}:
            module, installed_beat = registry('djai.models', 'installed_model')
            if installed_beat is None:
                raise ValueError('Installed BeatThis checkpoint required; no download attempted.')
            bind(module.MODEL_ROOT / 'manifest.json')
            bind(installed_beat[0])
            result['beat_model'] = installed_beat[1]
        if args.stage in {'preflight', 'structure'}:
            module = importlib.import_module('djai.structure_model')
            chosen = args.structure_model
            ensemble = module.installed_structure_ensemble() if chosen in {'auto', 'ensemble'} else None
            if ensemble is not None:
                chosen, manifest = 'ensemble', ensemble
                bind(module.ENSEMBLE_DIRECTORY / 'manifest.json')
                for row in manifest['checkpoints']:
                    bind(module.ENSEMBLE_DIRECTORY / row['name'])
            else:
                if chosen == 'ensemble':
                    raise ValueError('Requested ensemble absent; no silent model substitution.')
                manifest = module.installed_structure_model()
                if manifest is None:
                    raise ValueError('Installed structure checkpoint required; no download attempted.')
                chosen = 'fold0'
                bind(module.DIRECTORY / 'manifest.json')
                bind(module.DIRECTORY / module.FILENAME)
            result['structure_selection'] = {'model': chosen, 'manifest': manifest}
        if args.stage == 'separation':
            from djai.separation import separate
            report = separate(source, folder / 'jobs', model='hdemucs', segment_seconds=2,
                              timeout_seconds=remaining(), memory_mib=3072)
            if report.get('status') != 'complete' or report.get('source_sha256') != result['source']['sha256']:
                raise ValueError('Separation did not complete for the original recording.')
            result['worker_report'] = bind(report['result_path'])
            result['report'] = report
            for stem in report['stems']:
                if bind(stem['path'])['sha256'] != stem['sha256']:
                    raise ValueError('Separated stem identity mismatch.')
        if args.stage in {'beat', 'structure', 'lyrics'}:
            prior_path = args.track_dir.resolve() / 'separation/result.json'
            prior = read(prior_path)
            if prior.get('status') != 'complete' or prior['source'] != result['source']:
                raise ValueError('Completed separation belongs to another original recording.')
            bind(prior_path)
            if bind(prior['worker_report']['path']) != prior['worker_report']:
                raise ValueError('Frozen separation report changed.')
            separation = prior['report']
            canonical = Path(separation['canonical_path'])
            canonical_row = bind(canonical)
            if canonical_row['sha256'] != separation['canonical_sha256']:
                raise ValueError('Separated canonical decode identity changed.')
            import soundfile as sf
            info = sf.info(canonical)
            if info.samplerate != 44100 or info.channels != 2 or info.frames != separation['canonical_frames']:
                raise ValueError('Canonical geometry differs from the actual separation report.')
            result['canonical_probe'] = {'sample_rate_hz': info.samplerate, 'channels': info.channels,
                                         'frames': info.frames, 'duration_seconds': info.duration}
            for stem in separation['stems']:
                if bind(stem['path'])['sha256'] != stem['sha256']:
                    raise ValueError('Frozen stem changed before reuse.')
        if args.stage == 'beat':
            # Proven142 has an existing genuine learned-rhythm worker and
            # engine rhythm_threads=2. The old canonical checkout does not.
            # Require that worker; never silently change to an unsupervised
            # inference path or to the old helper's four-thread default.
            from djai.automatic_analysis import BRANCHES, LocalAdapters
            from djai.jobs import run_worker
            branch = next(item for item in BRANCHES if item.name == 'rhythm_model')
            selected = LocalAdapters().discover(branch)
            if selected is None:
                raise ValueError('Installed learned-rhythm selection absent.')
            for row in selected['local_assets']:
                if bind(row['path'])['sha256'] != row['sha256']:
                    raise ValueError('Learned-rhythm runtime asset changed.')
            report = run_worker(canonical, folder / 'jobs', module='djai.rhythm_worker', result_name='rhythm-model.json',
                                parameters={'selection': selected, 'cpu_threads': 2},
                                timeout_seconds=remaining(), memory_mib=3072)
            if report.get('status') != 'complete' or report.get('source_sha256') != canonical_row['sha256']:
                raise ValueError('Learned rhythm did not complete for the actual separated canonical WAV.')
            result['beat_input'] = {'original_source_sha256': result['source']['sha256'],
                                    'canonical': canonical_row, 'sample_rate_hz': 44100,
                                    'frames': separation['canonical_frames'], 'time_origin_seconds': 0,
                                    'note': 'Real separated canonical WAV; its own source identity is preserved.'}
            result['worker_report'] = bind(report['result_path'])
            result['report'] = report
        if args.stage in {'structure', 'lyrics'}:
            if args.stage == 'structure':
                from djai.structure import analyze_structure
                report = analyze_structure(source, folder / 'jobs', separation_path=prior['worker_report']['path'],
                                           model=chosen, window_seconds=180, timeout_seconds=remaining())
                if report.get('status') != 'complete' or report.get('source_sha256') != result['source']['sha256']:
                    raise ValueError('Structure did not complete for the original recording.')
            else:
                options = [('base', 'djai.lyric_model', 'installed_lyric_model'),
                           ('small-int8', 'djai.fast_lyric_model', 'installed_fast_model'),
                           ('turbo-int8', 'djai.turbo_int8_model', 'installed_turbo_int8_model')]
                selected = None
                for backend, module_name, function in options:
                    if args.lyric_backend not in {'auto', backend}:
                        continue
                    module, manifest = registry(module_name, function)
                    if manifest is not None:
                        selected = backend
                        bind(module.MODEL_ROOT / 'manifest.json')
                        names = ['base.pt'] if backend == 'base' else list(module.FILES if backend == 'small-int8' else manifest['assets'])
                        for name in names:
                            bind(module.MODEL_ROOT / name)
                        result['lyric_selection'] = {'backend': backend, 'manifest': manifest}
                        break
                tag_module, tags = registry('djai.tag_model', 'installed_tag_model')
                if selected is None or tags is None:
                    result.update(status='unavailable', reason='Optional installed Whisper and PANNs are required; no download attempted.')
                else:
                    bind(tag_module.MODEL_ROOT / 'manifest.json')
                    for name in tag_module.ASSETS:
                        bind(tag_module.MODEL_ROOT / name)
                    vocal = next(row for row in separation['stems'] if row['name'] == 'vocals')
                    from djai.lyrics import transcribe
                    report = transcribe(Path(vocal['path']), folder / 'jobs', language=args.language,
                                        backend=selected, timeout_seconds=remaining(), memory_mib=3072)
                    if report.get('status') != 'complete' or report.get('source_sha256') != vocal['sha256']:
                        raise ValueError('Lyrics did not complete for the actual vocal stem.')
                    result['lyric_input'] = {'original_source_sha256': result['source']['sha256'],
                                             'vocal_stem': vocal, 'time_origin_seconds': 0,
                                             'note': 'Genuine ASR on derived full-length vocal stem, retaining its own source identity.'}
            if result.get('status') != 'unavailable':
                result['worker_report'] = bind(report['result_path'])
                result['report'] = report
        remaining()
        for row in assets:
            if file_row(row['path']) != row:
                raise ValueError('Frozen original/model/report/stem changed: ' + row['path'])
        if [file_row(path) for path in sorted((root / 'src/djai').rglob('*.py'))] != code:
            raise ValueError('Recursive engine source changed during this stage.')
        remaining()
        result['status'] = result['status'] if result['status'] == 'unavailable' else 'complete'
        result['frozen_dependencies'] = assets
        result['elapsed_seconds'] = time.monotonic() - started
        write(folder / 'result.json', result)
        print(folder / 'result.json', flush=True)
        return 0
    except BaseException as error:
        result.update(status='failed', error=type(error).__name__ + ': ' + str(error),
                      elapsed_seconds=time.monotonic() - started, frozen_dependencies=assets)
        write(folder / 'failed.json', result)
        print(folder / 'failed.json', flush=True)
        raise


if __name__ == '__main__':
    raise SystemExit(main())
