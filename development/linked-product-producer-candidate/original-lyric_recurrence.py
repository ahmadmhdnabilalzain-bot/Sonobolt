"""Bound saved recurrence observations without assigning musical function.

Standard-library only. This module consumes evidence; it does not run ASR,
parse instructions, search for new pairs, or establish section/chorus truth.
"""
from copy import deepcopy
import hashlib
import json
import math
import unicodedata


POLICY = 'source-bound-lyric-acoustic-recurrence-v1'
MAX_SECONDS = 1200
MAX_PAIRS = 20
MAX_ROWS = 4800
MAX_TEXT = 8192
MAX_INPUT_BYTES = 16*1024**2
VOICE_THRESHOLD = .2
ACOUSTIC_THRESHOLD = .95
ACCEPTED_WINDOW = 'transcribed_candidate'
WINDOW_STATES = {ACCEPTED_WINDOW, 'silence', 'not_attempted_low_vocal_evidence',
                 'unintelligible_or_uncertain', 'uncertain'}
LIMITATIONS = [
    'Acoustic recurrence and repeated ASR text do not establish a chorus or other section role.',
    'Voice scores are uncalibrated observations and do not establish voice absence.',
    'ASR may hallucinate repeated text; lyrics and voice gating may share a model.',
    'Word counts, exact normalization and score thresholds are uncalibrated policy choices.',
    'Unspaced scripts, short refrains, changed lyrics and timing errors can cause abstention.',
    'Acoustic pairs are supplied local observations, not full section boundaries or whole-song occurrences.',
    'Exact historical ASR gate-artifact identity is not published by the supplied contract.',
]


def _json(value):
    try:
        payload = json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':'), allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, UnicodeError) as error:
        raise ValueError('Evidence must be finite, valid Unicode JSON.') from error
    if len(payload) > MAX_INPUT_BYTES:
        raise ValueError('Evidence exceeds the 16 MiB semantic JSON budget.')
    return payload


def _digest(value):
    return hashlib.sha256(_json(value)).hexdigest()


def _object(value, name):
    if not isinstance(value, dict):
        raise ValueError(name+' must be an object.')
    return value


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name+' must be a finite non-boolean number.')
    return value


def _sha(value, name):
    if (not isinstance(value, str) or len(value) != 64
            or any(c not in '0123456789abcdef' for c in value)):
        raise ValueError(name+' must be a lowercase SHA-256 identity.')
    return value


def _rows(value, maximum, name):
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError(name+' must be a bounded list.')
    return value


def _interval(row, duration, name, lower=0., upper=None):
    _object(row, name)
    start = _number(row.get('start_seconds'), name+' start')
    end = _number(row.get('end_seconds'), name+' end')
    if not lower <= start < end <= (duration if upper is None else upper):
        raise ValueError(name+' is outside its source/window timeline.')
    return start, end


def _identity(branch, source, name, *, status_required):
    _object(branch, name)
    if branch.get('source_sha256') != source['sha256']:
        raise ValueError(name+' belongs to another source.')
    # The completed sound worker publishes an inner estimated analysis. Its
    # completion is checked by fusion/orchestration, not inferred from scores.
    allowed_states = ('complete',) if status_required else ('complete', 'estimated')
    if ((status_required or 'status' in branch) and branch.get('status') not in allowed_states):
        raise ValueError(name+' is not a completed supplied branch.')
    if status_required or 'duration_seconds' in branch:
        duration = _number(branch.get('duration_seconds'), name+' duration')
        if abs(duration-source['duration_seconds']) > .1:
            raise ValueError(name+' has a different source timeline.')
    _sha(branch.get('implementation_fingerprint'), name+' implementation fingerprint')


def _voice_model(model, name):
    _object(model, name)
    assets = _object(model.get('assets'), name+' assets')
    checkpoint = _object(assets.get('checkpoint.pth'), name+' checkpoint')
    return _sha(checkpoint.get('sha256'), name+' checkpoint identity')


def _lyric_model(model):
    """Admit supplied checkpoint identity; never resolve/open manifest assets."""
    _object(model, 'Lyric model')
    top = _sha(model['sha256'], 'Lyric model identity') if 'sha256' in model else None
    checkpoint = None
    if 'assets' in model:
        assets = _object(model['assets'], 'Lyric model assets')
        for name, asset in assets.items():
            # These are flat saved manifest keys, not executable paths. Check
            # every supplied entry, including ancillary tokenizer/config files.
            if (not isinstance(name, str) or not name or name in {'.', '..'}
                    or any(c in name for c in '/\\:')
                    or any(unicodedata.category(c).startswith('C') for c in name)):
                raise ValueError('Lyric model asset names must be safe flat filenames.')
            _sha(_object(asset, 'Lyric model asset').get('sha256'), 'Lyric model asset identity')
        checkpoint = _sha(_object(assets.get('model.bin'), 'Lyric checkpoint').get('sha256'),
                          'Lyric checkpoint identity')
    if top is not None and checkpoint is not None and top != checkpoint:
        raise ValueError('Lyric model and checkpoint identities disagree.')
    if top is None and checkpoint is None:
        raise ValueError('Lyric model is missing its supplied checkpoint identity.')
    return checkpoint if checkpoint is not None else top


def _validate(report):
    _object(report, 'Report')
    source = _object(report.get('source'), 'Source')
    _sha(source.get('sha256'), 'Source identity')
    duration = _number(source.get('duration_seconds'), 'Source duration')
    if not 0 < duration <= MAX_SECONDS:
        raise ValueError('Source duration must be within the 1200-second budget.')
    analysis = _object(report.get('analysis'), 'Analysis')
    structure = _object(analysis.get('structure', {}), 'Structure')
    acoustic = _object(structure.get('repetition', {}), 'Acoustic recurrence')
    pairs = _rows(acoustic.get('pairs', []), MAX_PAIRS, 'Acoustic pairs')
    if 'status' in acoustic and acoustic['status'] not in {'candidates', 'unavailable'}:
        raise ValueError('Acoustic recurrence has an unsupported supplied state.')
    if pairs and acoustic.get('status') != 'candidates':
        raise ValueError('Acoustic pairs need candidate status.')
    if 'source_sha256' in acoustic and acoustic['source_sha256'] != source['sha256']:
        raise ValueError('Acoustic recurrence belongs to another source.')
    if ('duration_seconds' in acoustic
            and abs(_number(acoustic['duration_seconds'], 'Acoustic source duration')-duration) > .1):
        raise ValueError('Acoustic recurrence has a different source timeline.')
    for pair in pairs:
        _object(pair, 'Acoustic pair')
        first = _number(pair.get('first_start_seconds'), 'First acoustic start')
        second = _number(pair.get('second_start_seconds'), 'Second acoustic start')
        length = _number(pair.get('duration_seconds'), 'Acoustic duration')
        similarity = _number(pair.get('similarity'), 'Acoustic similarity')
        if not (length > 0 and 0 <= first and first+length <= second
                and second+length <= duration and 0 <= similarity <= 1):
            raise ValueError('Invalid overlapping/out-of-source acoustic pair or score.')
    lyrics = analysis.get('lyrics')
    if lyrics is not None:
        _identity(lyrics, source, 'Lyrics', status_required=True)
        _lyric_model(lyrics.get('model'))
        windows = _rows(lyrics.get('windows'), MAX_ROWS, 'Lyric windows')
        previous, segment_count = 0., 0
        for window in windows:
            # Preserve the producer's own timeline within its admitted clock
            # difference; this does not extend acoustic passages past the map.
            start, end = _interval(window, duration, 'Lyric window',
                                   upper=lyrics['duration_seconds'])
            if start < previous or window.get('status') not in WINDOW_STATES:
                raise ValueError('Lyric windows overlap or have an unknown processing state.')
            previous = end
            segments = _rows(window.get('segments'), MAX_ROWS, 'Lyric segments')
            segment_count += len(segments)
            if segment_count > MAX_ROWS:
                raise ValueError('Lyric segments exceed the collection budget.')
            if segments and window['status'] != ACCEPTED_WINDOW:
                raise ValueError('Unaccepted lyric window cannot supply accepted segments.')
            previous_segment = start
            for segment in segments:
                begin, finish = _interval(segment, duration, 'Lyric segment', start, end)
                if begin < previous_segment:
                    raise ValueError('Lyric segments overlap or are out of order.')
                previous_segment = finish
                text = segment.get('text')
                if not isinstance(text, str) or len(text) > MAX_TEXT:
                    raise ValueError('Lyric text must be a bounded original-script string.')
                if 'language' in segment and not isinstance(segment['language'], (str, type(None))):
                    raise ValueError('Lyric language metadata must be a string or unknown.')
        configuration = _object(lyrics.get('configuration', {}), 'Lyric configuration')
        if 'vocal_gate' in configuration:
            gate = _number(configuration['vocal_gate'], 'ASR vocal gate')
            if not 0 <= gate <= 1:
                raise ValueError('ASR gate is outside the score range.')
        if 'vocal_model' in lyrics:
            _voice_model(lyrics['vocal_model'], 'ASR gate model')
    voice = analysis.get('sound_evidence')
    if voice is not None:
        # attach_derived deliberately retains the inner sound analysis, without
        # the worker's outer status/duration; validate those only if supplied.
        _identity(voice, source, 'Sound evidence', status_required=False)
        _voice_model(voice.get('model'), 'Sound model')
        previous = 0.
        for interval in _rows(voice.get('intervals'), MAX_ROWS, 'Voice intervals'):
            upper = min(voice.get('duration_seconds', duration+.001), duration+.001)
            start, end = _interval(interval, duration, 'Voice interval', upper=upper)
            if start < previous:
                raise ValueError('Voice intervals overlap or are out of order.')
            previous = end
            for key in ('vocal_score', 'instrument_score'):
                if key == 'vocal_score' or key in interval:
                    score = _number(interval.get(key), key)
                    if not 0 <= score <= 1:
                        raise ValueError('Voice/instrument score is outside its range.')
    return source, acoustic, lyrics, voice


def _timeline_discrepancies(duration, lyrics, voice):
    """Describe admitted clock differences without altering supplied evidence."""
    discrepancies = {}
    for name, branch, key in (('lyrics', lyrics, 'windows'),
                              ('sound_evidence', voice, 'intervals')):
        if branch is None:
            continue
        extent = max((row['end_seconds'] for row in branch[key]), default=0.)
        declared = branch.get('duration_seconds')
        # A shorter interval extent alone is partial coverage, not a different
        # source duration. Flattened sound evidence has no outer worker clock.
        if declared is None and extent <= duration:
            continue
        supplied = extent if declared is None else declared
        if supplied == duration and extent <= duration:
            continue
        discrepancies[name] = {
            'report_duration_seconds': duration,
            'supplied_duration_seconds': supplied,
            'supplied_duration_basis': ('interval_extent' if declared is None else 'declared_branch_duration'),
            'supplied_interval_extent_seconds': extent,
            'tail_status': ('unknown_outside_report_timeline' if max(supplied, extent) > duration
                            else 'unknown_outside_supplied_timeline'),
        }
    return discrepancies


def _tokens(text):
    normalized = unicodedata.normalize('NFC', text).casefold()
    # Include marks in their tokens: Arabic diacritics must not disappear.
    characters = [c if unicodedata.category(c)[0] in {'L', 'M', 'N'} else ' '
                  for c in normalized]
    return ''.join(characters).split()


def _lyric_passage(lyrics, start, end):
    passage = {'start_seconds': start, 'end_seconds': end, 'segments': [], 'crossing_segments': [],
               'window_references': [], 'coverage_status': 'unknown'}
    if lyrics is None:
        return passage
    cursor, accepted_coverage, crossing = start, True, False
    for window_index, window in enumerate(lyrics['windows']):
        a, b = max(start, window['start_seconds']), min(end, window['end_seconds'])
        if a >= b:
            continue
        passage['window_references'].append({'window_index': window_index,
            'status': window['status'], 'overlap_start_seconds': a, 'overlap_end_seconds': b})
        if a > cursor or window['status'] != ACCEPTED_WINDOW:
            accepted_coverage = False
        cursor = b
        for segment_index, segment in enumerate(window['segments']):
            if segment['start_seconds'] >= end or segment['end_seconds'] <= start:
                continue
            if segment['start_seconds'] < start or segment['end_seconds'] > end:
                crossing = True
                retained = deepcopy(segment)
                retained['reference'] = {'window_index': window_index, 'segment_index': segment_index}
                passage['crossing_segments'].append(retained)
                continue
            retained = deepcopy(segment)
            retained['reference'] = {'window_index': window_index, 'segment_index': segment_index}
            passage['segments'].append(retained)
    if cursor < end:
        accepted_coverage = False
    passage['coverage_status'] = ('ambiguous_coverage' if crossing else
        'accepted_window_coverage' if accepted_coverage else 'unknown')
    return passage


def _lyric_observation(lyrics, first, second, length):
    passages = [_lyric_passage(lyrics, start, start+length) for start in (first, second)]
    if any(p['coverage_status'] == 'ambiguous_coverage' for p in passages):
        status = 'ambiguous_coverage'
    elif any(p['coverage_status'] != 'accepted_window_coverage' or not p['segments'] for p in passages):
        status = 'unknown'
    else:
        tokens = [_tokens('\n'.join(s['text'] for s in p['segments'])) for p in passages]
        if any(len(t) < 4 or len(set(t)) < 2 for t in tokens):
            status = 'insufficient_lexical_material'
        else:
            status = 'repeated_text_candidate' if tokens[0] == tokens[1] else 'different_text_candidates'
    return {'status': status, 'passages': passages,
            'comparison': 'Exact ordered NFC/casefold token equality; Unicode marks retained.'}


def _voice_passage(voice, start, end):
    passage = {'start_seconds': start, 'end_seconds': end, 'observations': [],
               'coverage_status': 'unavailable', 'mean_vocal_score': None, 'minimum_vocal_score': None}
    if voice is None:
        return passage
    cursor, covered, weighted, gap = start, 0., 0., False
    for index, interval in enumerate(voice['intervals']):
        a, b = max(start, interval['start_seconds']), min(end, interval['end_seconds'])
        if a >= b:
            continue
        if a > cursor:
            gap = True
        cursor = b
        covered += b-a
        weighted += (b-a)*interval['vocal_score']
        passage['observations'].append({'interval_index': index,
            'interval': deepcopy(interval), 'overlap_start_seconds': a, 'overlap_end_seconds': b})
    passage['coverage_status'] = 'unknown_coverage' if gap or cursor < end else 'full_supplied_coverage'
    if covered:
        passage['mean_vocal_score'] = weighted/covered
        passage['minimum_vocal_score'] = min(r['interval']['vocal_score'] for r in passage['observations'])
    return passage


def _voice_observation(voice, first, second, length):
    passages = [_voice_passage(voice, start, start+length) for start in (first, second)]
    if voice is None:
        status = 'unavailable'
    elif any(p['coverage_status'] != 'full_supplied_coverage' for p in passages):
        status = 'unknown_coverage'
    else:
        status = ('score_support' if all(p['minimum_vocal_score'] >= VOICE_THRESHOLD for p in passages)
                  else 'low_score_observations')
    return {'status': status, 'passages': passages,
            'score_kind': 'uncalibrated_model', 'support_threshold': VOICE_THRESHOLD}


def correlate_recurrence(report):
    """Return acoustic/text/voice observations; every musical role stays unknown."""
    source, acoustic, lyrics, voice = _validate(report)
    input_identity = _digest(report)  # Includes raw text/provenance, not just normalized tokens.
    dependence = 'unknown'
    if (lyrics is not None and voice is not None and 'vocal_model' in lyrics
            and 'vocal_gate' in lyrics.get('configuration', {})):
        dependence = ('shared_model_gate' if lyrics['vocal_model'] == voice['model']
                      else 'gate_model_differs_from_supplied_voice')
    result = {'policy_version': POLICY, 'source_sha256': source['sha256'],
        'duration_seconds': source['duration_seconds'],
        'status': 'candidate_observations' if acoustic.get('pairs') else 'unavailable',
        'instruction_eligible': False, 'input_semantic_sha256': input_identity,
        'evidence_dependence': {'lyrics_voice_gate': dependence, 'exact_gate_artifact_bound': False},
        'upstream_provenance': {'acoustic_semantic_sha256': _digest(acoustic),
            'timeline_discrepancies': _timeline_discrepancies(source['duration_seconds'], lyrics, voice),
            'lyrics_semantic_sha256': _digest(lyrics) if lyrics is not None else None,
            'sound_semantic_sha256': _digest(voice) if voice is not None else None,
            'lyric_model_sha256': _lyric_model(lyrics['model']) if lyrics is not None else None,
            'lyric_implementation_fingerprint': lyrics['implementation_fingerprint'] if lyrics is not None else None,
            'voice_model_sha256': _voice_model(voice['model'], 'Sound model') if voice is not None else None,
            'voice_implementation_fingerprint': voice['implementation_fingerprint'] if voice is not None else None,
            'acoustic_source_binding': 'supplied_report_source',
            'persisted_artifact_bytes_verified_here': False},
        'decision_policy': {'minimum_tokens_per_passage': 4, 'minimum_distinct_tokens_per_passage': 2,
            'acoustic_support_threshold': ACOUSTIC_THRESHOLD, 'voice_support_threshold': VOICE_THRESHOLD,
            'voice_support_rule': 'Every overlapping supplied interval reaches threshold; both passages fully covered.',
            'normalization': 'NFC then casefold; Unicode letter/mark/number tokens; original text retained.',
            'maximum_pairs': MAX_PAIRS, 'maximum_segments_or_intervals': MAX_ROWS,
            'maximum_text_characters_per_segment': MAX_TEXT, 'maximum_source_seconds': MAX_SECONDS},
        'limitations': list(LIMITATIONS), 'pairs': []}
    for index, pair in enumerate(acoustic.get('pairs', [])):
        first, second, length = pair['first_start_seconds'], pair['second_start_seconds'], pair['duration_seconds']
        text = _lyric_observation(lyrics, first, second, length)
        scores = _voice_observation(voice, first, second, length)
        corroborated = (pair['similarity'] >= ACOUSTIC_THRESHOLD
                        and text['status'] == 'repeated_text_candidate' and scores['status'] == 'score_support')
        result['pairs'].append({'pair_index': index, 'acoustic': deepcopy(pair), 'lyrics': text, 'voice': scores,
            'status': 'corroborated_repetition_candidate' if corroborated else 'acoustic_recurrence_observation',
            'section_role': 'unknown', 'verified_occurrence_number': None})
    result['result_semantic_sha256'] = _digest(result)
    return result
