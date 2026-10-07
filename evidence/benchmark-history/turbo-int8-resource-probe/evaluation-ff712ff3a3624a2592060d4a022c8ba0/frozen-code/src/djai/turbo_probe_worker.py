"""Offline CPU-INT8 Turbo resource probe; deliberately bypasses outer audio gates.

Standalone diagnostic only. The existing upstream decoder and accepted-segment
policy are retained; no production lyric default or language coverage changes.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import sys
import time

import numpy as np
import soundfile as sf

from .audio import decode_file, probe
from .cache import atomic_json, file_hash, fingerprint
from .lyrics_worker import capture_internal_skips, inspect_decoded_segments
from .turbo_lyric_model import installed_turbo_model, load_turbo_model


RATE = 16000
MAX_SECONDS = 30
MAX_SEGMENTS = 1024
MAX_WORDS = 10000
MAX_TEXT_CHARACTERS = 1024 * 1024
MAX_SEGMENT_TEXT_CHARACTERS = 65536
TRANSCRIBE_PARAMETERS = {'language': None, 'task': 'transcribe', 'word_timestamps': True,
    'temperature': 0, 'beam_size': 3, 'condition_on_previous_text': False, 'vad_filter': False}
CHECKPOINT_PROFILES = ('published-fp16', 'prequantized-int8')


def _field(value, name, default=None):
    return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)


def _collect_segments(segments, progress):
    """Project only fields consumed by existing lyric policy; never copy tokens."""
    rows, words_seen, characters = [], 0, 0
    for index, segment in enumerate(segments):
        if index >= MAX_SEGMENTS:
            raise ValueError('Turbo decoder exceeded the 1024-segment probe budget')
        row = {key: _field(segment, key) for key in ('start', 'end', 'text', 'avg_logprob', 'no_speech_prob')}
        text = row['text']
        if isinstance(text, str):
            if len(text) > MAX_SEGMENT_TEXT_CHARACTERS:
                raise ValueError('Turbo segment text exceeded the 65536-character probe budget')
            characters += len(text)
        raw_words = _field(segment, 'words')
        if raw_words is None:
            raw_words = []
        if not isinstance(raw_words, (list, tuple)) or words_seen + len(raw_words) > MAX_WORDS:
            raise ValueError('Turbo word output exceeded its bounded list contract')
        row['words'] = []
        for word in raw_words:
            item = {key: _field(word, key) for key in ('start', 'end', 'word', 'probability')}
            if not isinstance(item['word'], str):
                raise ValueError('Turbo word text must be a string')
            characters += len(item['word'])
            # Existing bounded_words validates numeric finiteness/timing. Numeric
            # values that cannot be converted fail explicitly instead of being
            # silently coerced into successful word timing.
            try:
                for key in ('start', 'end', 'probability'):
                    float(item[key])
            except (ValueError, TypeError, OverflowError) as error:
                raise ValueError('Malformed Turbo word numeric metadata') from error
            row['words'].append(item)
        words_seen += len(raw_words)
        if characters > MAX_TEXT_CHARACTERS:
            raise ValueError('Turbo text exceeded the one-Mi-character probe budget')
        rows.append(row)
        if (index + 1) % 16 == 0:
            progress('decoding', observed_segments=index + 1, observed_words=words_seen)
    return rows, {'segments': len(rows), 'words': words_seen, 'text_characters': characters}


def _language_metadata(info):
    """Bound language diagnostics without inventing probabilities or valid codes."""
    def row(code, score):
        invalid = []
        if not isinstance(code, str) or not re.fullmatch('[a-z]{2,3}', code):
            code = None
            invalid.append('code')
        if isinstance(score, bool):
            number = None
        else:
            try:
                number = float(score)
            except (ValueError, TypeError, OverflowError):
                number = None
        if number is None or not math.isfinite(number) or not 0 <= number <= 1:
            number = None
            invalid.append('score')
        return {'code': code, 'score': number, 'invalid_metadata_fields': invalid}
    detected = row(_field(info, 'language'), _field(info, 'language_probability'))
    values = _field(info, 'all_language_probs')
    malformed = values is not None and not isinstance(values, (list, tuple))
    if malformed or not values:
        hypotheses = [detected]
        total = 1
    else:
        total = len(values)
        if total > 256:
            raise ValueError('Turbo language hypotheses exceeded the 256-entry probe budget')
        hypotheses = []
        for value in values[:5]:
            if not isinstance(value, (list, tuple)) or len(value) != 2:
                hypotheses.append({'code': None, 'score': None, 'invalid_metadata_fields': ['hypothesis_pair']})
            else:
                hypotheses.append(row(*value))
    return detected, hypotheses, {'reported_count': total, 'retained_count': len(hypotheses),
        'omitted_count': max(0, total - len(hypotheses)), 'maximum_retained': 5,
        'malformed_all_language_probs': malformed, 'order': 'upstream reported order; no renormalization'}


def work(job):
    required = {'source', 'source_sha256', 'destination'}
    if not isinstance(job, dict) or not required <= set(job) or set(job) - required - {'checkpoint_profile'}:
        raise ValueError('Turbo probe requires source, source_sha256 and destination, with optional checkpoint_profile only; no prompt/language overrides')
    checkpoint_profile = job.get('checkpoint_profile', 'published-fp16')
    if not isinstance(checkpoint_profile, str) or checkpoint_profile not in CHECKPOINT_PROFILES:
        raise ValueError('Turbo checkpoint_profile must be published-fp16 or prequantized-int8')
    identity = job['source_sha256']
    if not isinstance(identity, str) or not re.fullmatch('[0-9a-f]{64}', identity):
        raise ValueError('Turbo probe requires a lowercase source SHA256')
    source, destination = Path(job['source']).resolve(), Path(job['destination']).resolve()
    if not destination.is_dir() or (destination / 'turbo-probe.json').exists():
        raise ValueError('Turbo probe requires an existing job directory without a result')
    started = time.perf_counter()
    def progress(stage, **details):
        atomic_json(destination / 'worker-progress.json', {'stage': stage,
            'elapsed_seconds': time.perf_counter() - started, **details})
    before = source.stat()
    if file_hash(source) != identity:
        raise ValueError('Turbo probe source identity mismatch before decoding')
    header = probe(source)
    duration = header['duration_seconds']
    if isinstance(duration, bool) or not isinstance(duration, (float, int)) or not math.isfinite(duration) or not 0 < duration <= MAX_SECONDS:
        raise ValueError('Turbo resource probe accepts positive sources of at most 30 seconds')
    canonical = destination / 'canonical.wav'
    progress('preparing_audio', source_duration_seconds=duration)
    preparing = time.perf_counter()
    decode_file(source, canonical, sample_rate=RATE, channels=1)
    with sf.SoundFile(canonical) as reader:
        if reader.samplerate != RATE or reader.channels != 1 or not 0 < len(reader) <= RATE * MAX_SECONDS:
            raise ValueError('Turbo canonical audio must be 16 kHz mono and at most 30 seconds')
        audio = reader.read(RATE * MAX_SECONDS + 1, dtype='float32')
        if len(audio) != len(reader):
            raise ValueError('Incomplete Turbo canonical audio read')
    if audio.ndim != 1 or not np.isfinite(audio).all() or np.any(np.abs(audio) > 1e6):
        raise ValueError('Invalid/nonfinite Turbo canonical audio')
    decoded_duration = len(audio) / RATE
    if abs(decoded_duration - duration) > .02:
        raise ValueError('Turbo canonical/source header duration discrepancy exceeds 20 ms')
    canonical_hash = file_hash(canonical)
    if file_hash(source) != identity:
        raise ValueError('Turbo probe source changed during audio preparation')
    preparing_seconds = time.perf_counter() - preparing
    progress('loading_model', canonical_frames=len(audio), canonical_duration_seconds=decoded_duration)
    loading = time.perf_counter()
    if checkpoint_profile == 'published-fp16':
        load_model, verify_model = load_turbo_model, installed_turbo_model
    else:
        # This optional checkpoint route must not become a dependency of default
        # probe preparation. Import/load failures propagate; there is no fallback.
        from .turbo_int8_model import load_turbo_int8_model, installed_turbo_int8_model
        load_model, verify_model = load_turbo_int8_model, installed_turbo_int8_model
    model, manifest = load_model()
    try:
        runtime_compute_type = model.model.compute_type
    except (AttributeError, RuntimeError):
        runtime_compute_type = None
    if not isinstance(runtime_compute_type, str) or not runtime_compute_type.strip() or len(runtime_compute_type) > 64:
        runtime_compute_type = None
    encoded_manifest = json.dumps(manifest, sort_keys=True, allow_nan=False)
    if not isinstance(manifest, dict) or len(encoded_manifest.encode()) > 1024 * 1024:
        raise ValueError('Invalid or oversized Turbo model manifest')
    manifest = json.loads(encoded_manifest)
    load_seconds = time.perf_counter() - loading
    progress('decoding', model_load_seconds=load_seconds)
    decoding = time.perf_counter()
    with capture_internal_skips(model.logger, 0., decoded_duration) as internal:
        segments, info = model.transcribe(audio, **TRANSCRIBE_PARAMETERS)
        decoded, consumed = _collect_segments(segments, progress)
    decode_seconds = time.perf_counter() - decoding
    accepted, diagnostics = inspect_decoded_segments(decoded, 0., decoded_duration)
    detected, hypotheses, language_diagnostics = _language_metadata(info)
    for segment in accepted:
        segment['language'] = detected['code']
    diagnostics['internal_skip_events'] = internal
    progress('validating_output', accepted_segments=len(accepted), observed_segments=len(decoded))
    after = source.stat()
    if file_hash(source) != identity or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('Turbo probe source changed during model execution')
    if file_hash(canonical) != canonical_hash:
        raise ValueError('Turbo canonical audio changed during model execution')
    if verify_model() != manifest:
        raise ValueError('Turbo model identity changed during the resource probe')
    configuration = {'resource_probe_only': True, 'forced_decoding': True,
        'backend': 'large-v3-turbo-int8', 'device': 'cpu', 'compute_type': 'int8',
        'checkpoint_profile': checkpoint_profile,
        'runtime_reported_compute_type': runtime_compute_type,
        'runtime_compute_type_status': 'reported' if runtime_compute_type is not None else 'unavailable',
        'sample_rate_hz': RATE, 'maximum_source_seconds': MAX_SECONDS,
        'outer_vocal_gate_bypassed': True, 'outer_silence_gate_bypassed': True,
        'upstream_decoder_filter_unchanged': True, 'accepted_segment_policy': 'existing inspect_decoded_segments',
        'reference_prompt': None, 'initial_prompt': None, 'decoding_parameters': dict(TRANSCRIBE_PARAMETERS),
        'maximum_decoder_segments': MAX_SEGMENTS, 'maximum_decoder_words': MAX_WORDS,
        'maximum_total_text_characters': MAX_TEXT_CHARACTERS,
        'maximum_segment_text_characters': MAX_SEGMENT_TEXT_CHARACTERS}
    result = {'status': 'complete', 'source': str(source), 'source_sha256': identity,
        'source_header_duration_seconds': duration, 'duration_seconds': decoded_duration,
        'canonical': {'path': str(canonical), 'sha256': canonical_hash, 'sample_rate_hz': RATE,
            'channels': 1, 'frames': len(audio), 'duration_difference_seconds': decoded_duration - duration},
        'model': manifest, 'score_kind': 'uncalibrated_model', 'configuration': configuration,
        'transcription_status': 'transcribed_candidate' if accepted else 'unintelligible_or_uncertain',
        'accepted_segments': accepted, 'decoder_diagnostics': diagnostics,
        'detected_language': detected, 'language_hypotheses': hypotheses,
        'language_diagnostics': language_diagnostics, 'consumed_decoder_output': consumed,
        'timing_seconds': {'audio_preparation': preparing_seconds, 'model_load': load_seconds,
                          'decoder_iteration': decode_seconds},
        'implementation_fingerprint': fingerprint({'worker': 'turbo-resource-probe-v1',
            'model': manifest, 'configuration': configuration}),
        'limitations': ['Forced decoding is a resource experiment, not production vocal/silence policy.',
            'Empty accepted output remains uncertain; raw/rejected candidates are not accepted transcription.',
            'Upstream internal no-speech filtering remains active; captured events are bounded diagnostic observations.',
            'Language scores, word timings and text are model estimates; no singing or all-language accuracy is established.',
            'No translation, reference text, prompt hints, API calls or automatic model downloads are used.',
            'Inference CPU/time/memory bounds are enforced by the parent run_worker process monitor; this module is not a standalone resource sandbox.']}
    # Finite JSON is checked before publication; malformed metadata cannot leak NaN.
    json.dumps(result, allow_nan=False)
    atomic_json(destination / 'turbo-probe.json', result)
    progress('complete', accepted_segments=len(accepted), decoder_segments=len(decoded))
    return result


if __name__ == '__main__':
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination']) / 'worker-error.json',
                    {'error': str(error), 'type': type(error).__name__})
        raise
