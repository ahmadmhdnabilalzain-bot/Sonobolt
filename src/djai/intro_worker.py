"""Bounded source-derived intro worker; credentials and network are absent."""
import json
from pathlib import Path
import sys
import gc
import math

import numpy as np
import soundfile as sf

from .cache import atomic_json, file_hash
from .intro_preparation import (prepare_from_evidence, revoke_intro_publication, _inputs,
                                _verify, verify_vocal_entry_evidence_publication)


def installed_vocal_entry_models():
    """Offline model preflight; never install or repair missing assets."""
    from .veracity_model import installed_veracity_model
    from .turbo_int8_model import installed_turbo_int8_model, load_turbo_int8_model, MODEL_ROOT as turbo_root
    from .fast_lyric_model import installed_fast_model, load_fast_model, MODEL_ROOT as small_root
    voice = installed_veracity_model()
    if voice is None:
        raise ValueError('Installed independent singing-voice model is required for a vocal-entry cue.')
    transcript = installed_turbo_int8_model()
    if transcript is not None:
        return voice, transcript, load_turbo_int8_model, turbo_root, 'turbo-int8'
    transcript = installed_fast_model()
    if transcript is None:
        raise ValueError('Installed multilingual INT8 word-timing model is required for a vocal-entry cue.')
    return voice, transcript, load_fast_model, small_root, 'small-int8'


def voice_intervals(voice, rate, frames, coverage_end_frame, *, retain_short_positive=False):
    """Preserve author smoothing and diagnostic threshold; do not infer silence."""
    centers = voice.get('frame_centers_seconds')
    scores = voice.get('author_smoothed_scores')
    if (voice.get('evidence_kind') != 'dedicated_voice_activity'
            or not isinstance(centers, list) or not isinstance(scores, list)
            or len(centers) != len(scores) or len(centers) < 2):
        raise ValueError('Independent singing detector lacks a complete score timeline.')
    values = np.asarray(centers, dtype=np.float64)
    probabilities = np.asarray(scores, dtype=np.float64)
    if (not np.isfinite(values).all() or not np.isfinite(probabilities).all()
            or values[0] != 0 or np.any(np.diff(values) <= 0)
            or np.any((probabilities < 0) | (probabilities > 1))
            or abs(values[-1]-frames/rate) > .03):
        raise ValueError('Independent singing detector has an invalid native source clock.')
    if type(retain_short_positive) is not bool:
        raise ValueError('Positive voice-event retention requires an explicit boolean.')
    intervals, start = [], None
    for index in range(len(values)-1):
        first = min(coverage_end_frame, round(values[index]*rate))
        last = min(coverage_end_frame, round(values[index+1]*rate))
        if probabilities[index] > .51 and last > first:
            if start is None:
                start = first
        elif start is not None:
            if (first-start > 0 and (retain_short_positive or first-start >= math.ceil(.15*rate))):
                intervals.append({'start_frame': start, 'end_frame': first})
            start = None
        if last == coverage_end_frame:
            if start is not None and (last-start > 0 and (retain_short_positive or last-start >= math.ceil(.15*rate))):
                intervals.append({'start_frame': start, 'end_frame': last})
            start = None
            break
    if start is not None:
        last = min(coverage_end_frame, round(values[-1]*rate))
        if (last-start > 0 and (retain_short_positive or last-start >= math.ceil(.15*rate))):
            intervals.append({'start_frame': start, 'end_frame': last})
    return intervals


def vocal_entry_work(job):
    """Two independent installed models, actual words and unchanged source clock.

    This emits candidate evidence, never expert acceptance. The selector must
    still reject unsupported or disagreeing onset hypotheses.
    """
    from .veracity_activity_worker import work as detect_voice
    from .audio import decode_file
    from .ct2_lyric_output import collect_segments, language_metadata
    from .lyrics_worker import inspect_decoded_segments
    source, canonical, stems, grid, info, dependencies = _inputs(
        job['source'], job['separation_path'], job['grid_path'])
    if file_hash(source) != job['source_sha256']:
        raise ValueError('Vocal-entry source changed before analysis.')
    if info.duration > 1200:
        raise ValueError('Independent vocal-entry analysis is bounded to sources of at most1200seconds.')
    voice_manifest, lyric_manifest, loader, model_root, backend = installed_vocal_entry_models()
    context_mode = job.get('word_context_policy') == 'first_sustained_context_v1'
    if ('word_context_policy' in job and not context_mode) or context_mode and (backend != 'turbo-int8' or job.get('language') is not None):
        raise ValueError('Context entry requires unprompted original Turbo and its explicit policy.')
    languages = lyric_manifest.get('semantics', {}).get('language_codes', lyric_manifest.get('language_vocabulary', {}))
    language = job.get('language')
    if language is not None and language not in languages:
        raise ValueError('Requested language is outside the installed word-timing vocabulary.')
    destination = Path(job['destination']).absolute()
    voice_folder = destination/'independent-voice'
    voice_folder.mkdir(exist_ok=False)
    voice = detect_voice(dict(job, destination=str(voice_folder)))
    if voice.get('model') != voice_manifest or voice.get('source_sha256') != job['source_sha256']:
        raise ValueError('Independent singing detector changed its model or source identity.')
    gc.collect()
    # Decode directly from the recording, not from the separated vocal stem.
    # This prevents separator leakage from being the only voice evidence.
    decoded = destination/'word-timing-canonical.wav'
    decode_file(source, decoded, sample_rate=16000, channels=1)
    decoded_info = sf.info(decoded)
    if (decoded_info.samplerate != 16000 or decoded_info.channels != 1
            or abs(decoded_info.duration-info.duration) > .02):
        raise ValueError('Word-timing decode differs from the native source clock.')
    decoded_hash = file_hash(decoded)
    coverage_seconds = min(120., info.duration)
    coverage_end_frame = min(info.frames, round(coverage_seconds*info.samplerate))
    intervals = voice_intervals(voice, info.samplerate, info.frames, coverage_end_frame)
    model, loaded = loader()
    if loaded != lyric_manifest:
        raise ValueError('Installed word-timing model changed while loading.')
    words, windows, offset = [], [], 0
    with sf.SoundFile(decoded) as reader:
        while offset < round(coverage_seconds*16000):
            audio = reader.read(min(30*16000, round(coverage_seconds*16000)-offset), dtype='float32')
            if not len(audio) or not np.isfinite(audio).all():
                raise ValueError('Word-timing prefix is incomplete or nonfinite.')
            segments, metadata = model.transcribe(audio, language=language, task='transcribe',
                word_timestamps=True, temperature=0, beam_size=3,
                condition_on_previous_text=False, vad_filter=False)
            projected, counts = collect_segments(segments, lambda *args, **kwargs: None)
            accepted, diagnostics = inspect_decoded_segments(projected, offset/16000, len(audio)/16000)
            detected, hypotheses, language_diagnostics = language_metadata(metadata)
            windows.append({'start_seconds': offset/16000, 'end_seconds': (offset+len(audio))/16000,
                            'segments': accepted, 'diagnostics': diagnostics,
                            'decoded_segments': projected, 'detected_language': detected,
                            'language_hypotheses': hypotheses, 'language_diagnostics': language_diagnostics,
                            'decoder_output_counts': counts})
            for segment in accepted:
                for word in segment['words']:
                    first, last = round(word['start_seconds']*info.samplerate), round(word['end_seconds']*info.samplerate)
                    if 0 <= first < last <= coverage_end_frame and word['text'].strip():
                        words.append({'start_frame': first, 'end_frame': last, 'text': word['text'],
                                      'score': word['score'], 'language': detected['code'],
                                      'segment_text': segment['text']})
            offset += len(audio)
            atomic_json(destination/'worker-progress.json', {'processed_seconds': offset/16000,
                                                           'coverage_seconds': coverage_seconds})
    if not context_mode:
        del model
    gc.collect()
    _verify(dependencies)
    if file_hash(decoded) != decoded_hash or installed_vocal_entry_models()[:2] != (voice_manifest, lyric_manifest):
        raise ValueError('Voice/word model or transcription canonical changed before publication.')
    for path in model_root.iterdir():
        if path.is_file():
            dependencies[str(path.resolve(strict=True))] = file_hash(path)
    from .veracity_model import MODEL_ROOT as voice_model_root
    for name in (*voice_manifest['assets'], 'acquisition-manifest.json'):
        path = (voice_model_root/name).resolve(strict=True)
        dependencies[str(path)] = file_hash(path)
    transcript_path = destination/'word-timing.json'
    atomic_json(transcript_path, {'status': 'complete', 'evidence_kind': 'word_timing',
                                 'source_sha256': job['source_sha256'], 'backend': backend,
                                 'time_origin_seconds': 0, 'source_timeline': voice['source_timeline'],
                                 'canonical': {'path': str(decoded), 'sha256': decoded_hash,
                                               'frames': decoded_info.frames,
                                               'sample_rate_hz': 16000, 'channels': 1},
                                 'configuration': {'window_seconds': 30, 'maximum_coverage_seconds': 120,
                                                   'task': 'transcribe', 'word_timestamps': True,
                                                   'temperature': 0, 'beam_size': 3,
                                                   'condition_on_previous_text': False, 'vad_filter': False,
                                                   'prompt': None, 'device': 'cpu', 'compute_type': 'int8'},
                                 'model': lyric_manifest, 'windows': windows,
                                 'coverage_seconds': coverage_seconds, 'language': language})
    phrase_path = None
    if context_mode:
        from .intro_selection import sustained_phrase_groups
        positive = voice_intervals(voice, info.samplerate, info.frames, coverage_end_frame, retain_short_positive=True)
        try:
            grouping = sustained_phrase_groups(positive, info.samplerate, info.frames, coverage_end_frame)
        except ValueError as error:
            grouping = {'schema': 'sustained-voice-grouping-v1', 'status': 'unsupported', 'reason': str(error)}
        canonical_record = {'path': str(decoded), 'sha256': decoded_hash, 'frames': decoded_info.frames,
                            'sample_rate_hz': 16000, 'channels': 1}
        try:
            phrase_report = _phrase_context_report(model, decoded, canonical_record, voice, grouping, info, lyric_manifest, backend, job)
            phrase_path = destination/'phrase-context-words.json'
            atomic_json(phrase_path, phrase_report)
        finally:
            del model
            gc.collect()
        _verify(dependencies)
        if file_hash(decoded) != decoded_hash or installed_vocal_entry_models()[:2] != (voice_manifest, lyric_manifest):
            raise ValueError('Context source/model/canonical changed before publication.')
    voice_path = voice_folder/'voice-activity.json'
    from .intro_selection import lexical_word_projection
    lexical_projection = lexical_word_projection(words)
    result = {'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase',
              'source_sha256': job['source_sha256'], 'canonical_sha256': file_hash(canonical),
              'vocals_sha256': file_hash(stems['vocals']), 'sample_rate_hz': info.samplerate,
              'frames': info.frames, 'time_origin_seconds': 0,
              'method': 'independent Veracity singing activity plus original-script Whisper word timestamps',
              'intervals': intervals, 'transcription': {
                  'method': 'installed '+backend+' CPU INT8; unprompted original-script transcription',
                  'coverage_start_frame': 0, 'coverage_end_frame': coverage_end_frame, 'words': words,
                  'lexical_projection': lexical_projection},
              'models': {'voice': voice_manifest, 'words': lyric_manifest},
              'reports': {'voice': {'path': str(voice_path), 'sha256': file_hash(voice_path)},
                          'words': {'path': str(transcript_path), 'sha256': file_hash(transcript_path)}},
              'dependencies_sha256': dependencies,
              'evidence_exports_sha256': {str(path): file_hash(path) for path in
                                          (voice_path, transcript_path, decoded, Path(voice['canonical']['path']))},
              'professional_qualified': False, 'lead_vocal_identification_qualified': False,
              'limitations': ['Independent activity and word timing are estimates, not expert musical judgment.',
                              'Only the first120seconds receive word timing; later first vocal entries are unsupported.',
                              'Voice threshold.51 and150ms persistence are diagnostic engineering policy, not calibrated probabilities.',
                              'The models can confuse accompaniment, adlibs, samples and lead vocals; no language-wide accuracy claim.',
                              'Transcription alone cannot establish that an instrumental passage has no vocals.']}
    if context_mode:
        result = dict(result, word_context_policy='first_sustained_context_v1',
                      reports=dict(result['reports'], phrase_context={'path': str(phrase_path), 'sha256': file_hash(phrase_path)}),
                      evidence_exports_sha256=dict(result['evidence_exports_sha256'], **{str(phrase_path): file_hash(phrase_path)}))
    verify_vocal_entry_evidence_publication(result, destination, source)
    atomic_json(destination/'intro.json', result)
    return result


def work(job):
    destination = Path(job['destination']).absolute()
    if destination.resolve(strict=True) != destination or not destination.is_dir():
        raise ValueError('Intro worker requires its unchanged owned job directory.')
    if job.get('mode') == 'vocal_evidence':
        for name in ('separation', 'grid'):
            if file_hash(Path(job[name+'_path'])) != job[name+'_sha256']:
                raise ValueError('Vocal-entry evidence changed before supervised execution.')
        return vocal_entry_work(job)
    if job.get('mode', 'prepare') != 'prepare':
        raise ValueError('Unsupported intro worker mode.')
    prepared = destination/'prepared'
    # A pre-existing directory or link belongs to someone else. Never revoke
    # it merely because this worker later refuses to prepare into that path.
    preparation_was_absent = not prepared.exists() and not prepared.is_symlink()
    invoked_preparation = False
    try:
        evidence_names = ['separation', 'grid']
        if job.get('vocal_evidence_path') is not None:
            evidence_names.append('vocal_evidence')
        for name in evidence_names:
            if file_hash(Path(job[name+'_path'])) != job[name+'_sha256']:
                raise ValueError('Intro evidence changed before supervised execution.')
        invoked_preparation = True
        headroom_options = {}
        if 'vocal_anchor_policy' in job:
            headroom_options['vocal_anchor_policy'] = job['vocal_anchor_policy']
        if 'headroom_policy' in job:
            headroom_options['headroom_policy'] = job['headroom_policy']
        if 'export_mp3' in job:
            headroom_options['export_mp3'] = job['export_mp3']
        result = prepare_from_evidence(Path(job['source']), Path(job['separation_path']),
                                       Path(job['grid_path']), prepared,
                                       cue_policy=job.get('cue_policy', 'first_vocal'),
                                       vocal_evidence_path=job.get('vocal_evidence_path'),
                                       vocal_pickup_policy=job.get('vocal_pickup_policy', 'preserve_bounded_pickup'),
                                       **headroom_options)
        for name in evidence_names:
            if file_hash(Path(job[name+'_path'])) != job[name+'_sha256']:
                raise ValueError('Intro evidence changed before terminal publication.')
        atomic_json(destination/'intro.json', result)
        return result
    except Exception as error:
        if preparation_was_absent and invoked_preparation and prepared.exists():
            # The shared helper validates the owner/receipt again before its
            # atomic failed-receipt replacement. Audio/log evidence stays put.
            revoke_intro_publication(prepared, error)
        raise




def _phrase_context_report(model, decoded, canonical_record, voice, grouping, info, lyric_manifest, backend, job):
    """One additional original-source decode with the already loaded model."""
    from .ct2_lyric_output import collect_segments, language_metadata
    from .lyrics_worker import inspect_decoded_segments
    from .intro_selection import phrase_context_window
    parameters = {'language': None, 'task': 'transcribe', 'word_timestamps': True,
                  'temperature': 0, 'beam_size': 3, 'condition_on_previous_text': False, 'vad_filter': False}
    report = {'schema': 'phrase-context-word-timing-v1', 'word_context_policy': 'first_sustained_context_v1',
        'source_sha256': job['source_sha256'], 'source_timeline': voice['source_timeline'],
        'time_origin_seconds': 0, 'canonical': canonical_record, 'backend': backend, 'model': lyric_manifest,
        'decoder_parameters': parameters, 'global_opening_report_replaced': False, 'additional_context_calls': 0,
        'grid_reference': {'path': str(Path(job['grid_path']).resolve(strict=True)),
                                                           'sha256': job['grid_sha256']}}
    if grouping.get('status') == 'unsupported':
        return dict(report, status='unsupported', reason=grouping['reason'])
    window = phrase_context_window(grouping, info.samplerate, info.frames, canonical_record['frames'])
    with sf.SoundFile(decoded) as reader:
        reader.seek(window['start_sample_16k'])
        audio = reader.read(window['end_sample_16k']-window['start_sample_16k'], dtype='float32')
    if len(audio) != window['end_sample_16k']-window['start_sample_16k'] or not np.isfinite(audio).all():
        raise ValueError('The original contextual sample window is incomplete or nonfinite.')
    segments, metadata = model.transcribe(audio, **parameters)
    projected, counts = collect_segments(segments, lambda *args, **kwargs: None)
    accepted, diagnostics = inspect_decoded_segments(projected, window['start_seconds'], window['end_seconds']-window['start_seconds'])
    detected, hypotheses, language_diagnostics = language_metadata(metadata)
    return dict(report, status='complete', window=window, decoded_segments=projected, segments=accepted,
        diagnostics=diagnostics, detected_language=detected, language_hypotheses=hypotheses,
        language_diagnostics=language_diagnostics, decoder_output_counts=counts,
        global_opening_report_replaced=False, additional_context_calls=1)


if __name__ == '__main__':
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination'])/'worker-error.json', {'error': str(error), 'type': type(error).__name__})
        raise
