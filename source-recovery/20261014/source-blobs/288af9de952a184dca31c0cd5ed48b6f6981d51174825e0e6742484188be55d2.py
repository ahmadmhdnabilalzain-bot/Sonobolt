"""Fixed first60-second source-bound stem ASR diagnostic; never selects a cue.

Root must launch through its existing3072MiB/600-second process guard. This
helper adds no model, download, prompt, acceptance route or primary mutation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time

WINDOW_SECONDS = 30
COVERAGE_SECONDS = 60
MAX_SOURCE_JSON = 16 * 1024**2
CONFIGURATION = {
    'window_seconds': 30, 'maximum_coverage_seconds': 60,
    'task': 'transcribe', 'word_timestamps': True, 'temperature': 0,
    'beam_size': 3, 'condition_on_previous_text': False, 'vad_filter': False,
    'prompt': None, 'device': 'cpu', 'compute_type': 'int8',
}


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while block := stream.read(1024**2):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    path = Path(path)
    if path.stat().st_size > MAX_SOURCE_JSON:
        raise ValueError('Input JSON exceeds the fixed16MiB evidence budget.')
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError('Duplicate evidence key.')
            value[key] = item
        return value
    with path.open(encoding='utf8') as stream:
        return json.load(stream, object_pairs_hook=pairs,
                         parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite evidence.')))


def write_json(path, data):
    path = Path(path)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('x', encoding='utf8', newline='\n') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    temporary.replace(path)


def unique(paths, label):
    paths = list(paths)
    if len(paths) != 1:
        raise ValueError(f'Exactly one actual source-bound{label} is required; got{len(paths)}.')
    return paths[0].resolve(strict=True)


def owned(path, root):
    actual, root = Path(path).resolve(strict=True), Path(root).resolve(strict=True)
    if not actual.is_relative_to(root) or not actual.is_file():
        raise ValueError('Diagnostic input escaped the existing owned case.')
    return actual


def fixed_windows(duration):
    if type(duration) not in (int, float) or not math.isfinite(duration) or duration < COVERAGE_SECONDS:
        raise ValueError('All diagnostic cases must support the fixed first60-second coverage.')
    return [(0., 30.), (30., 60.)]


def projection(accepted_segments, detected_language, source_rate, coverage_end_frame):
    """Same source-time frame projection as the original worker, no retiming."""
    words = []
    for segment in accepted_segments:
        for word in segment['words']:
            first = round(word['start_seconds'] * source_rate)
            last = round(word['end_seconds'] * source_rate)
            if 0 <= first < last <= coverage_end_frame and word['text'].strip():
                words.append({'start_frame': first, 'end_frame': last,
                              'text': word['text'], 'score': word['score'],
                              'language': detected_language['code'], 'segment_text': segment['text']})
    return words


def execute(args):
    started = time.monotonic()
    repository = args.repository.resolve(strict=True)
    case = args.case_root.resolve(strict=True)
    destination = args.output.absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError('Diagnostic output must have fresh exclusive ownership.')
    sys.path.insert(0, str(repository / 'src'))
    # These are the existing typed identity verifiers, not an alternate model
    # launch route. The only inference below is the explicit stem decoder view.
    from djai.intro_preparation import _inputs, _vocal_entry_input, _verify_mono_source_decode
    from djai.intro_worker import installed_vocal_entry_models
    from djai.audio import decode_file
    from djai.ct2_lyric_output import collect_segments, language_metadata
    from djai.lyrics_worker import inspect_decoded_segments
    import numpy as np
    import soundfile as sf

    source = owned(case / 'source.mp3', case)
    separation = unique((case / 'output' / 'analysis').glob('job-*/separation.json'), 'separation report')
    grid = unique((case / 'output').glob('intro-grid-*/grid.json'), 'grid report')
    if args.primary_evidence is None:
        candidates = []
        for path in (case / 'output' / 'analysis').glob('job-*/intro.json'):
            if read_json(path).get('evidence_kind') == 'corroborated_vocal_phrase':
                candidates.append(path)
        primary_path = unique(candidates, 'completed primary vocal report')
    else:
        primary_path = owned(args.primary_evidence, case)
    for path in (separation, grid, primary_path):
        owned(path, case)
    source, canonical, stems, _, info, dependencies = _inputs(source, separation, grid)
    for path in [canonical, *stems.values()]:
        owned(path, case)
    primary = _vocal_entry_input(primary_path, source, canonical, stems, info, dependencies)
    windows_plan = fixed_windows(info.duration)
    voice_model, word_model, loader, model_root, backend = installed_vocal_entry_models()
    if backend != 'turbo-int8':
        raise ValueError('This fixed diagnostic requires the already installedTurboINT8 model; no fallback or install.')
    if primary.get('models') != {'voice': voice_model, 'words': word_model}:
        raise ValueError('Primary and secondary views must retain the same installed model identities.')
    primary_raw = {role: read_json(record['path']) for role, record in primary['reports'].items()}
    parent_request = read_json(primary_path.parent / 'job.json')
    requested_language = parent_request.get('language')
    metadata = {}
    for name in ('catalog-row.json', 'acquisition.json', 'license-verification.json', 'source-metadata.json'):
        path = case / name
        if path.exists():
            metadata[name] = read_json(path)
            dependencies[str(path.resolve(strict=True))] = sha(path)
    if metadata.get('catalog-row.json', {}).get('split') != 'development':
        raise ValueError('Do not expose held-out material through this development diagnostic.')
    if metadata.get('acquisition.json', {}).get('source_actual_sha256') != sha(source):
        raise ValueError('Original acquisition no longer binds this recording.')
    source_inventory = {str(path.resolve()): sha(path) for path in sorted((repository / 'src' / 'djai').glob('*.py'))}
    source_inventory[str(Path(__file__).resolve())] = sha(__file__)
    dependencies[str(primary_path)] = sha(primary_path)
    before = dict(dependencies)
    destination.mkdir(parents=True, exist_ok=False)
    request = {
        'schema': 'djai.fixed-vocal-stem-diagnostic.request.v1',
        'source': str(source), 'source_sha256': sha(source), 'case_root': str(case),
        'original_vocal_evidence': str(primary_path), 'original_vocal_evidence_sha256': sha(primary_path),
        'separation_path': str(separation), 'separation_sha256': sha(separation),
        'vocals_path': str(stems['vocals']), 'vocals_sha256': sha(stems['vocals']),
        'source_frame_clock': {'frames': info.frames, 'sample_rate_hz': info.samplerate, 'time_origin_seconds': 0},
        'coverage_seconds': [0., 60.], 'configuration': CONFIGURATION,
        'requested_language': requested_language, 'primary_raw_reports_unchanged': True,
        'automatic_cue_acceptance_change': False, 'professional_qualified': False,
        'expected_outer_guard': {'memory_mib': 3072, 'wall_seconds': 600},
    }
    write_json(destination / 'REQUEST.json', request)
    try:
        # Retain the unchanged complete primary words, source SVD and raw120s
        # decoder windows; these copies remain separate from secondary output.
        write_json(destination / 'PRIMARY-PRESERVED.json', {
            'original_result': primary, 'raw_reports': primary_raw,
            'full_separation_metadata': read_json(separation), 'full_grid_metadata': read_json(grid),
            'acquisition_metadata': metadata, 'original_request': parent_request,
            'source_inventory_sha256': source_inventory, 'dependencies_sha256': before,
            'automatic_cue_acceptance_change': False})
        decoded = destination / 'vocals-stem-word-canonical.wav'
        decode_file(stems['vocals'], decoded, sample_rate=16000, channels=1)
        secondary_header = sf.info(decoded)
        if (secondary_header.channels != 1 or secondary_header.samplerate != 16000
                or abs(secondary_header.duration - info.duration) > .02):
            raise ValueError('Secondary canonical is not aligned to the unchanged source-bound stem.')
        _verify_mono_source_decode(stems['vocals'], decoded, 16000)
        decoded_hash = sha(decoded)
        model, loaded = loader()
        if loaded != word_model:
            raise ValueError('Installed word model changed before secondary inference.')
        windows, words = [], []
        coverage_end_frame = round(60 * info.samplerate)
        with sf.SoundFile(decoded) as reader:
            for start, end in windows_plan:
                reader.seek(round(start * 16000))
                audio = reader.read(round((end - start) * 16000), dtype='float32')
                if len(audio) != 30 * 16000 or not np.isfinite(audio).all():
                    raise ValueError('Secondary input has missing or nonfinite opening frames.')
                segments, language = model.transcribe(audio, language=requested_language, task='transcribe',
                    word_timestamps=True, temperature=0, beam_size=3,
                    condition_on_previous_text=False, vad_filter=False)
                raw, counts = collect_segments(segments, lambda *args, **kwargs: None)
                accepted, diagnostics = inspect_decoded_segments(raw, start, end - start)
                detected, hypotheses, language_diagnostics = language_metadata(language)
                windows.append({'start_seconds': start, 'end_seconds': end,
                    'decoded_segments': raw, 'segments': accepted, 'diagnostics': diagnostics,
                    'detected_language': detected, 'language_hypotheses': hypotheses,
                    'language_diagnostics': language_diagnostics, 'decoder_output_counts': counts,
                    'native_input_pcm_sha256': hashlib.sha256(audio.astype('<f4', copy=False).tobytes()).hexdigest()})
                words.extend(projection(accepted, detected, info.samplerate, coverage_end_frame))
                write_json(destination / 'PROGRESS.json', {'stage': 'secondary_ASR', 'completed_window_seconds': end})
        del model
        if sha(decoded) != decoded_hash:
            raise ValueError('Secondary canonical changed during inference.')
        for name, expected in {**before, **source_inventory}.items():
            if sha(name) != expected:
                raise ValueError('Original source/evidence/implementation changed during diagnostic: ' + name)
        current_voice, current_words, _, _, current_backend = installed_vocal_entry_models()
        if (current_voice, current_words, current_backend) != (voice_model, word_model, backend):
            raise ValueError('Installed model identities changed during diagnostic.')
        result = {
            'schema': 'djai.fixed-vocal-stem-diagnostic.result.v1',
            'status': 'diagnostic_complete', 'evidence_kind': 'secondary_source_vocals_word_view',
            'source_sha256': sha(source), 'vocals_sha256': sha(stems['vocals']),
            'canonical_source_sha256': sha(canonical), 'original_vocal_evidence_sha256': sha(primary_path),
            'request_sha256': sha(destination / 'REQUEST.json'),
            'primary_preserved_sha256': sha(destination / 'PRIMARY-PRESERVED.json'),
            'canonical': {'path': str(decoded), 'sha256': decoded_hash, 'frames': secondary_header.frames,
                          'sample_rate_hz': 16000, 'channels': 1, 'input_role': 'source_bound_vocals_stem'},
            'source_timeline': primary_raw['voice']['source_timeline'],
            'source_frame_clock': request['source_frame_clock'], 'coverage_seconds': [0., 60.],
            'model': word_model, 'backend': backend, 'configuration': CONFIGURATION,
            'requested_language': requested_language, 'windows': windows,
            'transcription': {'coverage_start_frame': 0, 'coverage_end_frame': coverage_end_frame, 'words': words},
            'dependencies_sha256': before, 'implementation_sha256': source_inventory,
            'elapsed_seconds': time.monotonic() - started,
            'automatic_cue_acceptance_change': False, 'lead_phrase_established': False,
            'professional_qualified': False,
            'limitations': ['SameWhisper model on a second input view is not an independent linguistic expert.',
                'All primary words, SVD scores and raw windows remain unchanged and authoritative evidence of disagreements.',
                'Secondary coverage is only the fixed first60seconds; no later or absent earlier vocals are established.',
                'Raw decoder rows are retained; projected accepted words use the unchanged original worker inspection policy.',
                'No fusion, first-vocal selection, threshold change, retiming or musical acceptance occurs here.',
                'Root outer3072MiB/600second process guard is required; this helper is not an installed production worker.'],
        }
        write_json(destination / 'SECONDARY-DIAGNOSTIC.json', result)
        print(json.dumps({'status': 'diagnostic_complete', 'output': str(destination),
                          'secondary_word_count': len(words), 'coverage_seconds': [0., 60.],
                          'professional_qualified': False}))
        return 0
    except Exception as error:
        write_json(destination / 'FAILURE.json', {'status': 'failed', 'error_type': type(error).__name__,
            'error': str(error), 'automatic_cue_acceptance_change': False, 'professional_qualified': False})
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, default=Path.cwd())
    parser.add_argument('--case-root', type=Path, required=True)
    parser.add_argument('--primary-evidence', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    if sys.platform != 'linux' or sys.byteorder != 'little':
        raise ValueError('Use the existing authorized little-endianLinux cloud runtime.')
    return execute(args)


if __name__ == '__main__':
    raise SystemExit(main())
