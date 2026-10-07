"""Explicitly frozen Jam-ALT pilot through public production transcription.

One shared vocal result per excerpt, then base and optional turbo-int8. No forced
decoding, language hint, gate override, default promotion or automatic fallback.
"""
from __future__ import annotations

import argparse
from collections import Counter
import importlib.metadata
import json
import math
from pathlib import Path
import sys
import time
import uuid

from djai.audio import ROOT, executable
from djai.cache import atomic_json, file_hash
from djai.text_evaluation import score_text_detailed

INPUT = ROOT / 'benchmarks/jam-alt-pilot'
PREPARED = INPUT / 'prepared.json'
OUT = ROOT / 'benchmarks/jam-alt-production'
PROTOCOL = OUT / 'protocol.json'
BACKENDS = ('base', 'turbo-int8')
MODULES = ('lyrics.py', 'lyrics_worker.py', 'ct2_lyric_output.py', 'lyric_model.py',
           'turbo_int8_model.py', 'fast_lyric_model.py', 'vocal_worker.py', 'tag_model.py',
           'sound_tags.py', 'audio.py', 'jobs.py', 'cache.py', 'text_evaluation.py')
GATE_STATES = {'silence', 'not_attempted_low_vocal_evidence',
               'transcribed_candidate', 'unintelligible_or_uncertain'}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def identities():
    from djai.lyric_model import installed_lyric_model
    from djai.turbo_int8_model import installed_turbo_int8_model
    from djai.tag_model import installed_tag_model
    models = {'base': installed_lyric_model(), 'turbo-int8': installed_turbo_int8_model(),
              'tagger': installed_tag_model()}
    if any(value is None for value in models.values()):
        raise ValueError('All three verified local checkpoints must already be installed')
    return {'driver_sha256': file_hash(Path(__file__)),
        'code_hashes': {name: file_hash(ROOT / 'src/djai' / name) for name in MODULES},
        'python': {'version': sys.version, 'executable': str(Path(sys.executable).resolve()),
                   'executable_sha256': file_hash(Path(sys.executable))},
        'ffmpeg': {name: {'path': executable(name), 'sha256': file_hash(Path(executable(name)))}
                   for name in ('ffmpeg', 'ffprobe')},
        'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions() if d.metadata['Name']},
        'models': models}


def prepared_cases():
    data = read(PREPARED)
    if data['status'] != 'prepared_verified_no_model_inference' or len(data['items']) != 4:
        raise ValueError('Expected verified four-song preparation')
    selection = read(data['selection_path'])
    expected = {str(PREPARED): file_hash(PREPARED),
        str(Path(data['selection_path'])): data['selection_sha256'],
        str(INPUT / 'readiness.json'): data['pre_decode_readiness_sha256'],
        str(INPUT / 'replacement-container-tag-observations.json'): data['license_observation_sha256'],
        str(Path(data['preparation_result_path'])): data['preparation_result_sha256'],
        str(INPUT / 'excerpt-protocol.json'): data['excerpt_protocol_sha256'],
        str(INPUT / 'selection-frozen.json'): selection['replaces_selection_sha256'],
        str(INPUT / 'container-tag-observations.json'): selection['exclusion_evidence_sha256']}
    for relative, asset in selection['metadata_inventory'].items():
        expected[str(INPUT / relative)] = asset['sha256']
    cases = []
    for song in data['items']:
        expected[song['original']['local_path']] = song['original']['sha256']
        expected[song['canonical']['canonical_path']] = song['canonical']['canonical_sha256']
        if song['license']['family'] not in {'CC BY', 'CC BY-SA'} or song['license']['version'] != '3.0':
            raise ValueError('Unexpected eligible song terms')
        for clip in song['excerpts']:
            if not clip['pcm_prepared'] or not clip['exact_float_sample_copy_verified']:
                raise ValueError('Unprepared excerpt')
            if clip['full_song_id'] != song['id'] or clip['source_sha256'] != song['original']['sha256']:
                raise ValueError('Clip/full-song identity mismatch')
            if (clip['clip_sample_rate_hz'], clip['clip_channels'], clip['clip_subtype']) != (16000, 1, 'FLOAT'):
                raise ValueError('Unexpected prepared PCM format')
            if not isinstance(clip['reference'], str) or not clip['reference'].strip() or not 0 < clip['clip_duration_seconds'] <= 30:
                raise ValueError('Invalid positive reference or clip duration')
            if clip['clip_frames'] != clip['planned_end_frame_exclusive'] - clip['planned_start_frame'] or clip['clip_frames'] / 16000 != clip['clip_duration_seconds']:
                raise ValueError('Invalid clip frame accounting')
            if clip['reference_vocable_case'] and clip['eligible_for_language_identification_denominator'] is not False:
                raise ValueError('Vocable reference must not enter language-ID denominator')
            expected[clip['excerpt_file']] = clip['excerpt_sha256']
            cases.append({'id': clip['id'], 'group': song['id'], 'kind': 'mixed_song_line',
                'source': clip['excerpt_file'], 'sha256': clip['excerpt_sha256'],
                'duration_seconds': clip['clip_duration_seconds'], 'frames': clip['clip_frames'],
                'full_song_sha256': song['original']['sha256'], 'full_song_path': song['original']['local_path'],
                'source_line_index': clip['line_index'], 'source_start_frame': clip['planned_start_frame'],
                'source_end_frame_exclusive': clip['planned_end_frame_exclusive'],
                'reference': clip['reference'], 'song_language_label': song['language'],
                'reference_vocable_case': clip['reference_vocable_case'],
                'language_identification_reference_status': clip['language_identification_reference_status'],
                'eligible_for_language_identification_denominator': clip['eligible_for_language_identification_denominator'],
                'artist': song['artist'], 'title': song['title'], 'license': song['license']})
    if len(cases) != 8 or len({c['id'] for c in cases}) != 8 or len({c['group'] for c in cases}) != 4 or sum(c['reference_vocable_case'] for c in cases) != 3:
        raise ValueError('Expected eight distinct excerpts, four songs and three reference-vocable cases')
    for path, digest in expected.items():
        if file_hash(Path(path)) != digest:
            raise ValueError('Prepared source/provenance changed: ' + path)
    return cases, expected


def freeze():
    if PROTOCOL.exists():
        raise FileExistsError('Never overwrite a frozen production comparison')
    cases, hashes = prepared_cases()
    identity = identities()
    protocol = {'status': 'frozen_before_predictions', 'cases': cases, 'input_hashes': hashes,
        'identities': identity, 'backends': list(BACKENDS),
        'settings': {'language': None, 'timeout_seconds_per_call': 600, 'memory_mib': 3072,
            'available_memory_floor_mib': 256, 'serial': True, 'vocal_model': 'cnn6', 'vocal_window_seconds': 2,
            'reuse_one_verified_vocal_job_per_clip': True, 'planned_vocal_jobs': 8, 'planned_lyric_jobs': 16},
        'scoring': {'version': 'accepted-output-cer-v1', 'text_source': 'Concatenate complete public result windows[].segments[].text in returned order; no extra separators or reference edits.',
            'metrics': ['raw_characters', 'normalized_characters'], 'word_policy': 'none',
            'gate_skipped_completed_case': 'Score actual empty accepted output as deletion errors; separately report that the decoder was not invoked.',
            'failure_policy': 'No text score for missing, execution-failed, validation-failed or scoring-failed cases; report expected and common successfully scored coverage.',
            'truncation': 'Bounded raw diagnostics are not used to reconstruct accepted text. A diagnostic truncation flag does not truncate full accepted segments or invalidate their CER.',
            'language_identification': 'No accuracy scored; reference vocables explicitly excluded and remaining references have song-level labels only.',
            'word_timing': 'No accuracy scored; references are line-level.',
            'negative_controls': 'Not included; no negative false-output metric or denominator.'},
        'policy_comparability': 'Shared production outer silence/vocal gates and segment acceptance. Base uses OpenAI Whisper with explicit internal auto-detected language; Turbo uses faster-whisper auto detection. Numerical/decoder equivalence is not asserted.',
        'limitations': ['Four songs/eight dependent reference-assisted line crops; model-training overlap unknown.',
            'French excerpts are vocables, so French lexical transcription is not tested.',
            'Retained repetitions, original formatting and vocable spelling affect codepoint errors.',
            'No forced decoding, gate tuning, hints, new selection, automatic fallback or default-model promotion.',
            'Worker resource totals include imports/loading/integrity work; shared vocal cost is counted once, not again per backend.']}
    OUT.mkdir(parents=True, exist_ok=True)
    with PROTOCOL.open('x', encoding='utf-8') as stream:
        json.dump(protocol, stream, ensure_ascii=False, indent=2, allow_nan=False)
    print('Frozen protocol:', PROTOCOL, file_hash(PROTOCOL), flush=True)


def check(protocol):
    if read(PROTOCOL) != protocol or identities() != protocol['identities']:
        raise ValueError('Frozen protocol/code/model/runtime changed')
    for path, digest in protocol['input_hashes'].items():
        if file_hash(Path(path)) != digest:
            raise ValueError('Frozen input/provenance changed: ' + path)


def job_evidence(folder):
    """Best-effort evidence capture must not mask a worker's own failure."""
    evidence = []
    allowed = {'job.json', 'job-status.json', 'worker-error.json', 'worker-progress.json',
               'worker.log', 'sound-evidence.json', 'lyrics.json', 'canonical.wav'}
    def failure(path, key, error):
        return {'path': str(path), 'integrity_status': 'unavailable',
                key: {'type': type(error).__name__, 'message': str(error)}}
    try:
        jobs = sorted(path for path in folder.iterdir() if path.name.startswith('job-'))
    except Exception as error:
        return [failure(folder, 'enumeration_error', error)]
    for job in jobs:
        try:
            paths = sorted(job.iterdir())
        except Exception as error:
            evidence.append(failure(job, 'enumeration_error', error))
            continue
        for path in paths:
            if path.name not in allowed:
                continue
            entry = {'path': str(path), 'integrity_status': 'captured'}
            try:
                if not path.is_file():
                    raise ValueError('Expected a regular job evidence file')
                entry['bytes'] = path.stat().st_size
                entry['sha256'] = file_hash(path)
            except Exception as error:
                entry.update(failure(path, 'hash_error', error))
            if path.name in {'job.json', 'job-status.json', 'worker-error.json', 'worker-progress.json'}:
                try:
                    entry['record'] = read(path)
                except Exception as error:
                    entry.update(failure(path, 'read_error', error))
            evidence.append(entry)
    return evidence


def invoke(stage, folder, function):
    folder.mkdir(parents=True, exist_ok=False)
    stage.update(status='running', folder=str(folder), attempted=True)
    started = time.monotonic()
    try:
        value = function()
        stage.update(status='complete', resources=value.get('resources'), result_path=value['result_path'],
                     result_sha256=file_hash(Path(value['result_path'])))
        return value
    except BaseException as error:
        stage.update(status='cancelled' if isinstance(error, KeyboardInterrupt) else 'failed',
                     error={'type': type(error).__name__, 'message': str(error)})
        if not isinstance(error, Exception):
            raise
        return None
    finally:
        stage['call_elapsed_seconds'] = time.monotonic() - started
        stage['job_evidence'] = job_evidence(folder)


def validate_vocals(result, case, manifest):
    if result.get('status') != 'complete' or result.get('source_sha256') != case['sha256']:
        raise ValueError('Vocal source identity/status mismatch')
    if not number(result.get('duration_seconds')) or abs(result['duration_seconds'] - case['duration_seconds']) > .02:
        raise ValueError('Vocal duration mismatch')
    analysis = result['analysis']
    if analysis['model'] != manifest or analysis['window_seconds'] != 2:
        raise ValueError('Vocal model/default window mismatch')
    intervals = analysis['intervals']
    if not isinstance(intervals, list) or not 1 <= len(intervals) <= 15:
        raise ValueError('Missing/excessive vocal evidence')
    previous = 0.
    for interval in intervals:
        begin, end, score = [interval.get(key) for key in ('start_seconds', 'end_seconds', 'vocal_score')]
        if not all(number(v) for v in (begin, end, score)) or abs(begin - previous) > 1e-4 or not begin < end <= case['duration_seconds'] + 1e-4 or not 0 <= score <= 1:
            raise ValueError('Vocal coverage/score invalid')
        previous = end
    if abs(previous - case['duration_seconds']) > 1e-4:
        raise ValueError('Vocal evidence does not cover the full clip')
    return [{'start_seconds': i['start_seconds'], 'end_seconds': i['end_seconds'],
             'vocal_score': i['vocal_score'], 'rms_dbfs': i['rms_dbfs'],
             'candidate_content_type': i['candidate_content_type']} for i in intervals]


def accepted_output(result, case, backend, models, vocal_result):
    if result.get('status') != 'complete' or result.get('source_sha256') != case['sha256'] or result.get('model') != models[backend] or result.get('vocal_model') != models['tagger']:
        raise ValueError('Public lyric result source/model/status mismatch')
    if not number(result.get('duration_seconds')) or abs(result['duration_seconds'] - case['duration_seconds']) > .02:
        raise ValueError('Public lyric duration mismatch')
    configuration = result['configuration']
    expected = {'backend': backend, 'language': None, 'vocal_gate': .2, 'window_seconds': 30,
                'task': 'transcribe', 'word_timestamps': True, 'temperature': 0, 'beam_size': 3}
    if any(configuration.get(k) != v for k, v in expected.items()) or result.get('vocal_stage_reused') is not True:
        raise ValueError('Public default gate/decoding/reuse configuration mismatch')
    if result.get('vocal_stage_resources') != vocal_result.get('resources'):
        raise ValueError('Unexpected reused vocal resource identity')
    windows = result['windows']
    if not isinstance(windows, list) or len(windows) != 1:
        raise ValueError('Prepared <=30-second clip must return one complete window')
    window = windows[0]
    if window['status'] not in GATE_STATES or abs(window['start_seconds']) > 1e-6 or abs(window['end_seconds'] - case['duration_seconds']) > .02:
        raise ValueError('Unknown/incomplete gate-window coverage')
    segments = window['segments']
    if not isinstance(segments, list) or any(not isinstance(s.get('text'), str) for s in segments):
        raise ValueError('Invalid accepted text shape')
    text = ''.join(s['text'] for s in segments)
    invoked = window['status'] in {'transcribed_candidate', 'unintelligible_or_uncertain'}
    if not invoked and segments:
        raise ValueError('Gate-skipped window unexpectedly contains accepted segments')
    return {'text': text, 'characters': len(text), 'nonempty': bool(text.strip()),
        'accepted_segment_count': len(segments), 'decoder_invoked': invoked,
        'gate_states': [window['status']], 'accepted_output_complete': True,
        'raw_diagnostic_truncated': bool(window.get('diagnostic_segments_truncated') or window.get('diagnostic_texts_truncated')),
        'language_hypotheses': window.get('language_hypotheses', []),
        'vocal_evidence_used': window.get('vocal_evidence', []),
        'internal_skip_events': window.get('internal_skip_events'),
        'configuration': configuration}


def aggregate(records):
    result = {'scored': len(records)}
    for metric in ('raw_characters', 'normalized_characters'):
        errors = sum(r['metrics'][metric]['errors'] for r in records)
        denominator = sum(r['metrics'][metric]['reference_codepoints'] for r in records)
        result[metric] = {'errors': errors, 'reference_codepoints': denominator,
                          'micro_cer': errors / denominator if denominator else None}
    return result


def summarize(cases):
    partitions = {'all': cases, 'lexical_reference': [c for c in cases if not c['reference_vocable_case']],
                  'reference_vocables': [c for c in cases if c['reference_vocable_case']]}
    partitions.update({'song:' + group: [c for c in cases if c['group'] == group] for group in sorted({c['group'] for c in cases})})
    partitions.update({'song_language:' + code: [c for c in cases if c['song_language_label'] == code] for code in sorted({c['song_language_label'] for c in cases})})
    output = {}
    for name, subset in partitions.items():
        common = [c for c in subset if all(c['backends'][b].get('scoring_status') == 'complete' for b in BACKENDS)]
        output[name] = {'expected_cases': len(subset), 'case_ids': [c['id'] for c in subset],
            'by_backend': {}, 'common_successfully_scored_case_ids': [c['id'] for c in common],
            'excluded_from_common': [c['id'] for c in subset if c not in common],
            'common_scores': {b: aggregate([c['backends'][b] for c in common]) for b in BACKENDS}}
        for backend in BACKENDS:
            rows = [c['backends'][backend] for c in subset]
            valid = [r for r in rows if r.get('scoring_status') == 'complete']
            output[name]['by_backend'][backend] = {'stage_status_counts': dict(Counter(r['status'] for r in rows)),
                'decoder_invoked_cases': sum(r.get('accepted_output', {}).get('decoder_invoked', False) for r in rows),
                'gate_state_counts': dict(Counter(state for r in rows for state in r.get('accepted_output', {}).get('gate_states', []))),
                'scored_case_ids': [c['id'] for c in subset if c['backends'][backend].get('scoring_status') == 'complete'],
                'unscored_case_ids': [c['id'] for c in subset if c['backends'][backend].get('scoring_status') != 'complete'],
                'scores': aggregate(valid)}
    return {'partitions': output, 'negative_controls': {'status': 'not_included', 'denominator': 0, 'metrics': None},
            'language_identification_accuracy': None, 'word_timing_accuracy': None}


def verify_recorded_evidence(result):
    issues, verified = [], 0
    def verify(path, digest):
        nonlocal verified
        if digest is None:
            issues.append({'path': str(path), 'status': 'unavailable', 'reason': 'No original captured hash'})
            return
        try:
            current = file_hash(Path(path))
        except Exception as error:
            issues.append({'path': str(path), 'status': 'unavailable',
                           'reason': 'Final hash unavailable', 'error': {'type': type(error).__name__, 'message': str(error)}})
            return
        if current != digest:
            issues.append({'path': str(path), 'status': 'mismatch', 'expected_sha256': digest, 'observed_sha256': current})
        else:
            verified += 1
    for case in result['cases']:
        for stage in [case['vocal_stage'], *case['backends'].values()]:
            for evidence in stage.get('job_evidence', []):
                if evidence.get('integrity_status') == 'unavailable':
                    issues.append({'path': evidence['path'], 'status': 'unavailable',
                        'reason': 'Evidence collection was incomplete',
                        'errors': {key: evidence[key] for key in ('hash_error', 'read_error', 'enumeration_error') if key in evidence}})
                verify(evidence['path'], evidence.get('sha256'))
            for field in ('result', 'canonical'):
                if field + '_path' in stage:
                    verify(stage[field + '_path'], stage.get(field + '_sha256'))
    return {'status': 'mismatch' if any(i['status'] == 'mismatch' for i in issues) else 'unavailable' if issues else 'verified',
            'verified_hash_comparisons': verified, 'issues': issues}


def run(protocol):
    from djai.jobs import run_worker
    from djai.lyrics import transcribe
    check(protocol)
    destination = OUT / ('evaluation-' + uuid.uuid4().hex)
    destination.mkdir()
    result = {'status': 'running', 'protocol_sha256': file_hash(PROTOCOL), 'final_freeze_verified': False,
        'cases': [{**case, 'vocal_stage': {'status': 'not_attempted', 'attempted': False},
                   'backends': {b: {'status': 'not_attempted', 'attempted': False, 'scoring_status': 'not_attempted'} for b in BACKENDS}}
                  for case in protocol['cases']]}
    def publish():
        result['summary'] = summarize(result['cases'])
        atomic_json(destination / 'results.json', result)
    publish()
    try:
        for case in result['cases']:
            check(protocol)
            folder = destination / case['id']
            print('Starting shared vocals ' + case['id'], flush=True)
            vocal = invoke(case['vocal_stage'], folder / 'vocal', lambda: run_worker(Path(case['source']), folder / 'vocal',
                module='djai.vocal_worker', result_name='sound-evidence.json', parameters={}, timeout_seconds=600, memory_mib=3072))
            if vocal is not None:
                try:
                    case['vocal_stage']['interval_observations'] = validate_vocals(vocal, case, protocol['identities']['models']['tagger'])
                    case['vocal_stage']['validation_status'] = 'complete'
                except Exception as error:
                    case['vocal_stage'].update(validation_status='failed', validation_error=str(error))
                    vocal = None
            publish()
            if vocal is None:
                for stage in case['backends'].values():
                    stage['not_attempted_reason'] = 'Shared vocal stage failed or did not validate'
                publish()
                continue
            vocal_path = Path(vocal['result_path'])
            vocal_digest = file_hash(vocal_path)
            for backend in BACKENDS:
                check(protocol)
                if file_hash(vocal_path) != vocal_digest:
                    raise ValueError('Shared vocal evidence changed before backend')
                stage = case['backends'][backend]
                stage.update(shared_vocal_path=str(vocal_path), shared_vocal_sha256=vocal_digest)
                print('Starting public transcribe ' + case['id'] + ' ' + backend, flush=True)
                value = invoke(stage, folder / backend, lambda: transcribe(Path(case['source']), folder / backend,
                    backend=backend, language=None, vocal_evidence_path=vocal_path, timeout_seconds=600, memory_mib=3072))
                if value is not None:
                    try:
                        stage['accepted_output'] = accepted_output(value, case, backend, protocol['identities']['models'], vocal)
                        if file_hash(vocal_path) != vocal_digest:
                            raise ValueError('Shared evidence changed during transcription')
                        canonical = Path(value['result_path']).parent / 'canonical.wav'
                        stage.update(canonical_path=str(canonical), canonical_sha256=file_hash(canonical))
                        other = case['backends']['base']
                        if backend == 'turbo-int8' and 'canonical_sha256' in other and stage['canonical_sha256'] != other['canonical_sha256']:
                            raise ValueError('Backend canonical WAV identities differ')
                        if backend == 'turbo-int8' and other.get('validation_status') == 'complete':
                            same_gate = stage['accepted_output']['decoder_invoked'] == other['accepted_output']['decoder_invoked']
                            stage['shared_outer_gate_decision_matches_base'] = same_gate
                            if not same_gate:
                                raise ValueError('Identical source/shared evidence produced different outer gate decisions')
                        stage['validation_status'] = 'complete'
                    except Exception as error:
                        stage.update(validation_status='failed', validation_error=str(error), scoring_status='not_attempted')
                    if stage.get('validation_status') == 'complete':
                        try:
                            stage['metrics'] = score_text_detailed(case['reference'], stage['accepted_output']['text'], word_policy='none')
                            stage['scoring_status'] = 'complete'
                        except Exception as error:
                            stage.update(scoring_status='failed', scoring_error=str(error))
                publish()
                print(case['id'], backend, stage['status'], stage['scoring_status'], flush=True)
        check(protocol)
        result['evidence_integrity'] = verify_recorded_evidence(result)
        if result['evidence_integrity']['status'] == 'mismatch':
            raise ValueError('Recorded output/job evidence changed; see evidence_integrity issues')
        result['final_freeze_verified'] = result['evidence_integrity']['status'] == 'verified'
        result['status'] = ('complete_with_integrity_gaps' if not result['final_freeze_verified'] else
            'complete' if all(c['backends'][b].get('scoring_status') == 'complete' for c in result['cases'] for b in BACKENDS) else 'complete_with_missing_coverage')
    except BaseException as error:
        result.update(status='aborted', fatal_error={'type': type(error).__name__, 'message': str(error)})
        publish()
        raise
    publish()
    print(destination / 'results.json', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--freeze', action='store_true')
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if args.freeze:
        freeze()
    else:
        protocol = read(PROTOCOL)
        run(protocol) if args.run else check(protocol)
