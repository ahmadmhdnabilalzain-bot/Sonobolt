"""Source phrase proposals from measured stems and an explicitly estimated grid.

The returned score is a ranking heuristic, not a probability or listening verdict.
Excluding a vocal stem later cannot establish absence of residual vocals.
"""
from contextlib import ExitStack
from pathlib import Path
import unicodedata

import numpy as np
import soundfile as sf

from .cache import file_hash


def _unsupported(reason):
    return {'status': 'unsupported', 'reason': reason, 'grid_status': 'estimated',
            'voice_absence_established': False, 'professional_qualified': False}


def _integer(value):
    return type(value) is int


def _grid_windows(grid, frames, rate):
    if not isinstance(grid, dict) or grid.get('status') != 'estimated':
        raise ValueError('An explicitly estimated rhythm grid is required.')
    meter = grid.get('beats_per_bar')
    if not _integer(meter) or not 2 <= meter <= 7:
        raise ValueError('A supported declared meter of 2 through 7 is required.')
    if not _integer(grid.get('sample_rate_hz')) or grid['sample_rate_hz'] != rate:
        raise ValueError('Grid and stem sample rates disagree.')
    if grid.get('time_origin_seconds', 0) != 0 or isinstance(grid.get('time_origin_seconds'), bool):
        raise ValueError('Grid must use the unchanged source time origin.')
    beats, downbeats = grid.get('beat_frames'), grid.get('downbeat_indices')
    if (not isinstance(beats, list) or not 2 <= len(beats) <= 100000
            or any(not _integer(v) or not 0 <= v <= frames for v in beats)
            or any(a >= b for a, b in zip(beats, beats[1:]))):
        raise ValueError('Contained increasing integer source beat frames are required.')
    if (not isinstance(downbeats, list) or len(downbeats) < 5
            or any(not _integer(v) or not 0 <= v < len(beats) for v in downbeats)
            or any(a >= b for a, b in zip(downbeats, downbeats[1:]))):
        raise ValueError('Increasing source downbeat positions are required.')
    windows = []
    for ordinal in range(len(downbeats) - 4):
        indices = downbeats[ordinal:ordinal + 5]
        if indices != list(range(indices[0], indices[0] + 4 * meter + 1, meter)):
            continue
        anchors = np.asarray(beats[indices[0]:indices[-1] + 1], dtype=np.float64)
        spans = np.diff(anchors)
        period = float(np.mean(spans))
        cv = float(np.std(spans) / period)
        residual = float(np.max(np.abs(anchors - np.linspace(anchors[0], anchors[-1], len(anchors)))) / period)
        if cv > .03 or residual > .03:
            continue
        first, last = beats[indices[0]], beats[indices[-1]]
        windows.append({'source_start_frame': first, 'source_end_frame': last,
                        'bar_offsets_frames': [beats[index] - first for index in indices],
                        'beat_interval_cv': cv, 'maximum_affine_residual_beats': residual})
    return windows, meter


def _opening_cue(grid, meter, rate):
    """Locate an estimated opening bar independently of donor-loop stability.

    A short pickup may precede the regular meter. Entry is bounded to the
    first two estimated bars and 30 seconds, so missing early rhythm evidence
    cannot turn a late donor into permission to discard minutes of the song.
    Timing jitter is retained here; strict repetition stability belongs to the
    donor selector, not to this structural opening hypothesis.
    """
    beats, downbeats = grid['beat_frames'], grid['downbeat_indices']
    period = float(np.median(np.diff(beats[:2 * meter + 1])))
    opening_limit = min(round(2 * meter * period), 30 * rate)
    for ordinal in range(len(downbeats) - 4):
        indices = downbeats[ordinal:ordinal + 5]
        if indices != list(range(indices[0], indices[0] + 4 * meter + 1, meter)):
            continue
        if indices[0] > 2 * meter or beats[indices[0]] > opening_limit:
            raise ValueError('Supported opening cue is too late; source material will not be skipped.')
        return {'status': 'estimated', 'source_beat_index': indices[0],
                'source_frame': beats[indices[0]],
                'supporting_downbeat_indices': indices, 'opening_limit_frames': opening_limit,
                'method': 'earliest regular meter-spaced opening sequence, independent of donor jitter',
                'limitations': ['Source bar-one position remains a model hypothesis.',
                                'Local timestamp jitter is not repaired or treated as a stable donor clock.']}
    raise ValueError('No supported opening cue; source material will not be skipped.')


def _vocal_activity(reader, rate):
    """A sustained separated-stem energy onset, explicitly not voice verification."""
    window = max(1, round(rate * .05))
    minimum = max(1, round(rate * .15))
    reader.seek(0)
    strongest = 0.
    while reader.tell() < reader.frames:
        samples = reader.read(window, dtype='float64', always_2d=True)
        strongest = max(strongest, float(np.sqrt(np.mean(samples * samples))))
    threshold = max(10 ** (-45 / 20), .2 * strongest)
    if strongest < threshold:
        raise ValueError('No sustained vocal-stem activity supports a first-vocal cue.')
    reader.seek(0)
    onset = None
    while reader.tell() < reader.frames:
        first = reader.tell()
        samples = reader.read(window, dtype='float64', always_2d=True)
        energy = float(np.sqrt(np.mean(samples * samples)))
        if energy < threshold:
            onset = None
            continue
        active = np.flatnonzero(np.max(np.abs(samples), axis=1) >= threshold)
        if not len(active):
            onset = None
            continue
        if onset is None:
            onset = first + int(active[0])
        last = first + int(active[-1]) + 1
        if last - onset >= minimum:
            return {'onset_frame': onset, 'status': 'estimated',
                    'evidence_kind': 'separated_vocals_activity_heuristic',
                    'method': 'sustained separated-stem 50ms RMS activity, with source-amplitude onset refinement',
                    'threshold_rms': threshold, 'strongest_window_rms': strongest,
                    'minimum_sustained_frames': minimum, 'window_frames': window,
                    'limitations': ['Stem activity can be percussion leakage or other separation artifacts.',
                                    'Quiet or breathy early singing may fall below the activity threshold.',
                                    'Amplitude onset is not a verified word, phrase or vocal onset.']}
    raise ValueError('No sustained vocal-stem activity supports a first-vocal cue.')


def _bound_voice_activity(evidence, path, frames, rate):
    if (not isinstance(evidence, dict) or evidence.get('status') != 'estimated'
            or not _integer(evidence.get('frames')) or evidence['frames'] != frames
            or not _integer(evidence.get('sample_rate_hz')) or evidence['sample_rate_hz'] != rate
            or evidence.get('time_origin_seconds', 0) != 0
            or isinstance(evidence.get('time_origin_seconds'), bool)
            or evidence.get('vocals_sha256') != file_hash(path)
            or not isinstance(evidence.get('method'), str) or not evidence['method'].strip()):
        raise ValueError('Independent vocal activity does not bind this unchanged stem timeline.')
    intervals = evidence.get('intervals')
    if not isinstance(intervals, list) or not 1 <= len(intervals) <= 100000:
        raise ValueError('Independent vocal activity requires positive contained intervals.')
    last = -1
    for interval in intervals:
        if not isinstance(interval, dict):
            raise ValueError('Independent vocal activity intervals are invalid.')
        first, end = interval.get('start_frame'), interval.get('end_frame')
        if (not _integer(first) or not _integer(end) or not 0 <= first < end <= frames
                or first < last):
            raise ValueError('Independent vocal activity intervals must be ordered and contained.')
        last = end
    return {'onset_frame': intervals[0]['start_frame'], 'status': 'estimated',
            'evidence_kind': 'bound_independent_voice_activity', 'method': evidence['method'],
            'vocals_sha256': evidence['vocals_sha256'], 'intervals': intervals,
            'limitations': ['Independent activity estimates and their source association are supplied by the caller.',
                            'Their voice accuracy and onset timing are not established by this selector.']}


# Exact whole-segment captions only. This does not classify arbitrary text as
# non-lyrics, and never removes the same word from a longer lyrical segment.
_NON_LYRICAL_CAPTIONS = frozenset({
    'music', 'instrumental', 'musique', 'música', 'musica', 'musik',
    'музыка', '音乐', '音樂', '音楽', '음악', 'संगीत', 'موسيقى', 'الموسيقى',
})


def _caption_text(text):
    if not isinstance(text, str):
        return None
    normalized = unicodedata.normalize('NFKC', text).casefold().strip()
    normalized = ''.join(character for character in normalized
                         if unicodedata.category(character) != 'Cf')
    return normalized.strip(' [](){}<>♪♫.,!?:;_-—。،؛؟').strip()


def lexical_word_projection(words):
    """Retain raw rows and audit narrowly excluded whole music annotations."""
    if not isinstance(words, list) or len(words) > 10000:
        raise ValueError('Caption projection needs a bounded raw word list.')
    kept, excluded = [], []
    for index, word in enumerate(words):
        if not isinstance(word, dict) or not isinstance(word.get('text'), str):
            raise ValueError('Caption projection needs original word mappings and text.')
        text = _caption_text(word['text'])
        segment = _caption_text(word.get('segment_text'))
        if text in _NON_LYRICAL_CAPTIONS and segment == text:
            excluded.append({'word_index': index, 'word': dict(word),
                'reason': 'explicit_known_non_lyrical_whole_segment_annotation',
                'normalized_caption': text})
        else:
            kept.append(word)
    return {'words': kept, 'excluded': excluded,
            'policy': {'kind': 'exact_known_whole_segment_annotation',
                       'captions': sorted(_NON_LYRICAL_CAPTIONS),
                       'normalization': 'NFKC casefold, format-mark removal, boundary punctuation stripping',
                       'unknown_words_retained': True,
                       'raw_words_preserved': True,
                       'limitations': ['A literal caption token can also be sung; this narrow textual rule is not acoustic proof.',
                                       'Unknown annotations remain words and can make the cue unsupported.']}}


def _bound_acoustic_voice_v2(evidence, activity, transcription, projection, rate, frames):
    """Earliest positive sustained voice hypothesis; no lexical prerequisite."""
    voice = activity['intervals'][0]
    first = evidence.get('earliest_positive_voice_witness')
    if (voice['end_frame']-voice['start_frame'] < int(np.ceil(.15*rate))
            or not isinstance(first, dict) or first.get('interval') != voice
            or first.get('sample_rate_hz') != rate or first.get('frames') != frames
            or first.get('coverage_start_frame') != 0
            or first.get('coverage_end_frame') != transcription['coverage_end_frame']
            or first.get('threshold') != .51 or first.get('comparison') != 'strictly_greater'
            or first.get('short_positive_events_retained') is not True):
        raise ValueError('Earliest raw positive voice must itself be sustained; earlier short or unknown activity cannot be skipped.')
    lexical = projection['words']
    if any(word['end_frame'] <= voice['start_frame'] for word in lexical):
        raise ValueError('Earlier lexical evidence remains unexplained before the acoustic anchor.')
    overlapping = [word for word in lexical if word['start_frame'] < voice['end_frame']
                   and voice['start_frame'] < word['end_frame']]
    span = [min([voice['start_frame'], *(word['start_frame'] for word in overlapping)]),
            max([voice['end_frame'], *(word['end_frame'] for word in overlapping)])]
    return {'schema': 'acoustic-voice-anchor-v2', 'status': 'estimated', 'onset_frame': voice['start_frame'],
            'evidence_kind': 'acoustic_voice_anchor_v2', 'onset_basis': 'earliest_raw_positive_sustained_voice',
            'vocal_anchor_policy': 'acoustic_phrase_start_v2', 'method': evidence['method'],
            'vocals_sha256': evidence['vocals_sha256'], 'corroborating_voice_interval': voice,
            'earliest_positive_voice_witness': first, 'sustained_voice_intervals': activity['intervals'],
            'protected_source_span_frames': span,
            'protected_span_basis': 'earliest_voice_interval_union_overlapping_original_lexical_estimates',
            'original_transcription': transcription, 'excluded_non_lyrical_annotations': projection['excluded'],
            'caption_projection_policy': projection['policy'], 'word_onset_tolerance_applied': False,
            'lexical_prerequisite_applied': False, 'lexical_onset_agreement_established': False,
            'lead_phrase_established': False,
            'earlier_voice_completeness': {'later_phrase_cannot_replace_earlier_voice': True,
                'earlier_voice_classified_as_adlib_or_instrumental': False,
                'quiet_or_undetected_voice_absence_established': False},
            'limitations': ['Dedicated voice scores are uncalibrated estimates, not first-phonation or lead-vocal truth.',
                'All earlier short/raw positive events remain refusal conditions, never silently removed.',
                'A brief earliest sustained event can be a sample or effect; this policy does not skip it for a later lead.',
                'Wordless or uncertain-language singing needs no ASR word count; original words remain unchanged.',
                'Clean-stem quality and source-domain detector accuracy require independent validation.']}


def _same_sustained_record(left, right):
    """JSON record equality that distinguishes integer frames from booleans/floats."""
    import json
    return json.dumps(left, sort_keys=True, allow_nan=False, ensure_ascii=False) == json.dumps(right, sort_keys=True, allow_nan=False, ensure_ascii=False)


def sustained_phrase_groups(events, rate, frames, coverage_end):
    """Fixed arrangement hypothesis on all raw positives, never an FX classifier."""
    if (type(rate) is not int or not 8000 <= rate <= 192000
            or type(frames) is not int or frames <= 0 or type(coverage_end) is not int
            or not 0 < coverage_end <= frames or not isinstance(events, list)
            or not 1 <= len(events) <= 100000):
        raise ValueError('Complete bounded native raw voice events are required.')
    groups, previous = [], -1
    for index, event in enumerate(events):
        if (not isinstance(event, dict) or set(event) != {'start_frame', 'end_frame'}
                or any(type(event.get(k)) is not int for k in ('start_frame', 'end_frame'))
                or not 0 <= event['start_frame'] < event['end_frame'] <= coverage_end
                or event['start_frame'] <= previous):
            raise ValueError('Raw positive events must be distinct ordered native intervals.')
        if not groups or event['start_frame']-previous > rate:
            groups.append({'event_indices': [], 'start_frame': event['start_frame'],
                           'end_frame': event['end_frame'], 'voiced_frames': 0})
        group = groups[-1]
        group['event_indices'].append(index)
        group['end_frame'] = event['end_frame']
        group['voiced_frames'] += event['end_frame']-event['start_frame']
        previous = event['end_frame']
    for group in groups:
        stop = group['start_frame']+8*rate
        total, qualified = 0, None
        for index in group['event_indices']:
            event = events[index]
            length = max(0, min(stop, event['end_frame'])-event['start_frame'])
            if qualified is None and total+length >= 3*rate:
                qualified = event['start_frame']+3*rate-total
            total += length
        group.update(qualifying_prefix_voiced_frames=total,
                     qualification_context_end_frame=qualified,
                     qualifies=qualified is not None, classification='unknown_voice')
    selected = next((index for index, group in enumerate(groups) if group['qualifies']), None)
    if selected is None:
        raise ValueError('No group supplies three voiced seconds within its first eight seconds.')
    group = groups[selected]
    if group['end_frame'] == coverage_end and coverage_end < frames:
        raise ValueError('Selected voice group is truncated by analyzed coverage.')
    if any(prefix['voiced_frames'] >= 3*rate for prefix in groups[:selected]):
        raise ValueError('An earlier nonqualifying group is not a short isolated prefix.')
    gap = None if selected == 0 else group['start_frame']-groups[selected-1]['end_frame']
    if gap is not None and gap < 5*rate:
        raise ValueError('Earlier short voice is not isolated by the declared five-second gap.')
    return {'schema': 'sustained-voice-grouping-v1', 'all_positive_intervals': events,
            'groups': groups, 'selected_group_index': selected,
            'omitted_prefix_group_indices': list(range(selected)),
            'isolation_gap_frames': gap, 'first_positive_event': events[0],
            'selected_onset_frame': group['start_frame'],
            'policy': {'minimum_voiced_frames': 3*rate, 'maximum_rest_frames': rate,
                       'qualifying_prefix_frames': 8*rate, 'minimum_isolation_gap_frames': 5*rate},
            'earlier_groups_classified_as_effects': False, 'lead_phrase_established': False}


def sustained_phrase_record(context, transcription):
    """Recompute membership and lexical associations; no caller grouping authority."""
    if (not isinstance(context, dict) or context.get('schema') != 'validated-raw-voice-context-v1'
            or context.get('time_origin_seconds') != 0
            or context.get('coverage_start_frame') != 0
            or context.get('threshold') != .51 or context.get('comparison') != 'strictly_greater'
            or context.get('short_positive_events_retained') is not True
            or not isinstance(context.get('voice_report_path'), str)
            or not isinstance(context.get('model'), dict)):
        raise ValueError('Validated original report context is required for sustained voice.')
    for key in ('source_sha256', 'voice_report_sha256'):
        value = context.get(key)
        if not isinstance(value, str) or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
            raise ValueError('Sustained context lacks its original source/report hash.')
    rate, frames, end = context.get('sample_rate_hz'), context.get('frames'), context.get('coverage_end_frame')
    grouping = sustained_phrase_groups(context.get('all_positive_intervals'), rate, frames, end)
    if not _same_sustained_record(context.get('grouping'), grouping):
        raise ValueError('Sustained group membership differs from all original raw voice events.')
    if (not isinstance(transcription, dict) or not isinstance(transcription.get('method'), str)
            or not transcription['method'].strip() or transcription.get('coverage_start_frame') != 0
            or transcription.get('coverage_end_frame') != end
            or not isinstance(transcription.get('words'), list) or len(transcription['words']) > 10000):
        raise ValueError('Original unchanged transcription and coverage are required.')
    last = -1
    for word in transcription['words']:
        if (not isinstance(word, dict) or any(type(word.get(k)) is not int for k in ('start_frame', 'end_frame'))
                or not 0 <= word['start_frame'] < word['end_frame'] <= end or word['start_frame'] < last
                or not isinstance(word.get('text'), str) or not word['text'].strip() or len(word['text']) > 8192
                or type(word.get('score')) not in (int, float) or not np.isfinite(word['score'])
                or not 0 <= word['score'] <= 1):
            raise ValueError('Original word rows must retain ordered finite native spans and scores.')
        last = word['start_frame']
    projection = lexical_word_projection(transcription['words'])
    selected = grouping['selected_group_index']; group = grouping['groups'][selected]
    span = [group['start_frame'], group['end_frame']]
    associations = []
    for index, word in enumerate(projection['words']):
        hits = [i for i, event in enumerate(grouping['all_positive_intervals'])
                if event['start_frame'] < word['end_frame'] and word['start_frame'] < event['end_frame']]
        if not hits:
            raise ValueError('Lexical evidence outside all raw voice events remains an unresolved conflict.')
        members = [i for i, row in enumerate(grouping['groups']) if any(x in row['event_indices'] for x in hits)]
        associations.append({'lexical_word_index': index, 'raw_event_indices': hits, 'group_indices': members,
                             'retained_omitted_prefix_evidence': any(i < selected for i in members)})
        if selected in members:
            span = [min(span[0], word['start_frame']), max(span[1], word['end_frame'])]
    return {'schema': 'first-sustained-phrase-anchor-v1', 'status': 'estimated',
            'evidence_kind': 'first_sustained_voice_phrase', 'vocal_anchor_policy': 'first_sustained_phrase_v1',
            'onset_frame': group['start_frame'], 'onset_basis': 'first_event_of_earliest_qualifying_raw_voice_group',
            'raw_voice_context': context, 'voice_grouping': grouping,
            'original_transcription': transcription, 'lexical_group_associations': associations,
            'excluded_non_lyrical_annotations': projection['excluded'], 'caption_projection_policy': projection['policy'],
            'protected_source_span_frames': span,
            'protected_span_basis': 'selected_full_raw_group_union_overlapping_original_lexical_spans',
            'lexical_prerequisite_applied': False, 'lead_phrase_established': False,
            'first_phonation_qualified': False, 'earlier_voice_classified_as_effects': False,
            'limitations': ['Fixed duration/rest/isolation rules are arrangement hypotheses, not lead or FX classification.',
                'An earlier genuine short lyric can satisfy the same omitted-prefix pattern; all original events and words remain audited.',
                'Quiet undetected singing and the accuracy of either model remain unqualified.']}


def _bound_sustained_phrase(evidence, path, frames, rate):
    if (not isinstance(evidence, dict) or evidence.get('status') != 'estimated'
            or evidence.get('evidence_kind') != 'corroborated_vocal_phrase'
            or evidence.get('frames') != frames or evidence.get('sample_rate_hz') != rate
            or evidence.get('time_origin_seconds') != 0 or type(evidence.get('time_origin_seconds')) is bool
            or evidence.get('vocals_sha256') != file_hash(path)
            or not isinstance(evidence.get('method'), str) or not evidence['method'].strip()):
        raise ValueError('Sustained phrase evidence must bind the unchanged source/stem clock.')
    context = evidence.get('raw_voice_context')
    if (not isinstance(context, dict) or context.get('source_sha256') != evidence.get('source_sha256')
            or context.get('frames') != frames or context.get('sample_rate_hz') != rate):
        raise ValueError('Sustained raw report context belongs to another source clock.')
    result = sustained_phrase_record(context, evidence.get('transcription'))
    return dict(result, method=evidence['method'], vocals_sha256=evidence['vocals_sha256'])


def _bound_vocal_phrase(evidence, path, frames, rate, minimum_word_score, *,
                        vocal_anchor_policy='corroborated_word_timestamp'):
    """Cross-check estimated words against an independent sustained voice timeline.

    This contract makes acoustic stem amplitude insufficient to choose an entry.
    It does not qualify either model, identify the lead singer, or certify that
    earlier quiet singing was absent. The pipeline must additionally validate
    both underlying reports against the unchanged original/canonical source.
    """
    if vocal_anchor_policy == 'first_sustained_phrase_v1':
        return _bound_sustained_phrase(evidence, path, frames, rate)
    if vocal_anchor_policy not in ('corroborated_word_timestamp', 'acoustic_phrase_start_v1', 'acoustic_phrase_start_v2'):
        raise ValueError('Unknown vocal anchor policy.')
    acoustic = vocal_anchor_policy == 'acoustic_phrase_start_v1'
    acoustic_v2 = vocal_anchor_policy == 'acoustic_phrase_start_v2'
    if not isinstance(evidence, dict) or evidence.get('evidence_kind') != 'corroborated_vocal_phrase':
        raise ValueError('A source-bound corroborated vocal phrase with independent voice and word timing is required.')
    activity = _bound_voice_activity(evidence, path, frames, rate)
    transcription = evidence.get('transcription')
    if (not isinstance(transcription, dict)
            or not isinstance(transcription.get('method'), str) or not transcription['method'].strip()
            or not _integer(transcription.get('coverage_start_frame'))
            or transcription['coverage_start_frame'] != 0
            or not _integer(transcription.get('coverage_end_frame'))
            or not 0 < transcription['coverage_end_frame'] <= frames):
        raise ValueError('Word evidence must cover the unchanged source opening on its native frame clock.')
    words = transcription.get('words')
    if not isinstance(words, list) or not (0 if acoustic_v2 else 1) <= len(words) <= 10000:
        raise ValueError('Positive bounded original-script word evidence is required; activity alone is insufficient.')
    previous_start, previous_end = -1, -1
    overlapping_spans = []
    for index, word in enumerate(words):
        if not isinstance(word, dict):
            raise ValueError('Word evidence must contain mappings.')
        first, end, score = word.get('start_frame'), word.get('end_frame'), word.get('score')
        if (not _integer(first) or not _integer(end)
                or not 0 <= first < end <= transcription['coverage_end_frame']
                or first < previous_start or not isinstance(word.get('text'), str)
                or not word['text'].strip() or len(word['text']) > 8192
                or isinstance(score, bool) or not isinstance(score, (int, float))
                or not np.isfinite(score) or not 0 <= score <= 1):
            raise ValueError('Word text, score and ordered contained source-frame timing are invalid.')
        if first < previous_end:
            overlapping_spans.append({'previous_word_index': index-1,
                                      'word_index': index,
                                      'overlap_frames': previous_end-first})
        previous_start, previous_end = first, end
    sustained = [interval for interval in activity['intervals']
                 if interval['end_frame'] - interval['start_frame'] >= round(.15 * rate)]
    if not sustained:
        raise ValueError('No independent sustained voice interval corroborates the first word.')
    projection = lexical_word_projection(words)
    if acoustic_v2:
        return _bound_acoustic_voice_v2(evidence, activity, transcription, projection, rate, frames)
    lexical = projection['words']
    if len(lexical) < 3:
        raise ValueError('At least three contiguous lexical word estimates are required to support a first vocal phrase.')
    word = lexical[0]
    voice = next((interval for interval in sustained
                  if interval['start_frame'] < word['end_frame']
                  and word['start_frame'] < interval['end_frame']), None)
    if voice is None:
        raise ValueError('The earliest lexical word does not overlap a sustained independent voice interval.')
    earlier_voice = [interval for interval in sustained
                     if interval['end_frame'] <= word['start_frame']]
    if earlier_voice:
        raise ValueError('Earlier sustained independent voice remains unexplained before the first lexical word; a later phrase cannot establish the opening.')
    if acoustic and (voice is not activity['intervals'][0]
                     or not word['start_frame'] <= voice['start_frame'] < word['end_frame']):
        raise ValueError('Acoustic phrase anchor requires the earliest positive voice interval to start inside the first lexical span; earlier or short activity remains unknown.')
    first_positive = evidence.get('earliest_positive_voice_witness') if acoustic else None
    if first_positive is not None:
        if (not isinstance(first_positive, dict)
                or first_positive.get('interval') != voice
                or first_positive.get('sample_rate_hz') != rate
                or first_positive.get('frames') != frames
                or first_positive.get('coverage_start_frame') != 0
                or first_positive.get('coverage_end_frame') != transcription['coverage_end_frame']
                or first_positive.get('threshold') != .51
                or first_positive.get('comparison') != 'strictly_greater'
                or first_positive.get('short_positive_events_retained') is not True):
            raise ValueError('Earlier positive source voice remains unexplained, including short events; a later sustained phrase cannot replace it.')
    if word['score'] < minimum_word_score:
        raise ValueError('The first word fails the declared engineering score minimum; later words cannot replace an uncertain opening.')
    anchor_words = lexical[:3]
    # The cue's actual earliest anchors retain the strict original nonoverlap
    # contract. An unrelated later ASR span overlap is retained as evidence,
    # rather than making a supported opening depend on the entire120s transcript.
    if any(right['start_frame'] < left['end_frame']
           for left, right in zip(anchor_words, anchor_words[1:])):
        raise ValueError('The first lexical phrase contains overlapping word-span estimates.')
    for anchor in anchor_words:
        if anchor['score'] < minimum_word_score:
            raise ValueError('The first lexical phrase includes a word below the declared engineering score minimum.')
        if not (voice['start_frame'] < anchor['end_frame']
                and anchor['start_frame'] < voice['end_frame']):
            raise ValueError('The first three lexical words do not share an independent sustained voice interval.')
    maximum_gap = round(1.5 * rate)
    if any(right['start_frame'] - left['end_frame'] > maximum_gap
           for left, right in zip(anchor_words, anchor_words[1:])):
        raise ValueError('The first lexical word estimates are not a contiguous phrase under the declared engineering gap limit.')
    disagreement = abs(voice['start_frame'] - word['start_frame'])
    bound = round(.75 * rate)
    if not acoustic and disagreement > bound:
        raise ValueError('Independent voice and word onset estimates disagree beyond the bounded timing tolerance.')
    result = {'status': 'estimated', 'onset_frame': word['start_frame'],
            'evidence_kind': 'corroborated_vocal_phrase',
            'onset_basis': 'corroborated_word_timestamp', 'method': evidence['method'],
            'vocals_sha256': evidence['vocals_sha256'],
            'first_word': word, 'corroborating_voice_interval': voice,
            'phrase_anchor_words': anchor_words,
            'minimum_phrase_anchor_words': 3,
            'overlapping_word_spans': overlapping_spans,
            'word_span_validation_scope': {
                'all_words_positive_contained_finite_and_start_ordered': True,
                'earliest_phrase_anchor_spans_nonoverlapping': True,
                'all_original_word_rows_preserved': True,
                'later_span_overlaps_are_not_first_cue_evidence': True},
            'maximum_phrase_word_gap_frames': maximum_gap,
            'phrase_coherence_kind': 'engineering_temporal_filter_not_verified_semantic_coherence',
            'excluded_non_lyrical_annotations': projection['excluded'],
            'caption_projection_policy': projection['policy'],
            'earlier_unmatched_voice_intervals': earlier_voice,
            'earlier_voice_completeness': {
                'unexplained_sustained_intervals_before_first_lexical_word': 0,
                'later_phrase_cannot_replace_earlier_voice': True,
                'earlier_voice_classified_as_adlib_or_instrumental': False,
                'quiet_or_undetected_voice_absence_established': False},
            'minimum_first_word_score': minimum_word_score,
            'word_score_threshold_kind': 'engineering_filter_not_calibrated_accuracy',
            'transcription_method': transcription['method'],
            'transcription_coverage_frames': [0, transcription['coverage_end_frame']],
            'onset_disagreement_frames': disagreement,
            'onset_disagreement_bound_frames': bound,
            'onset_disagreement_bound_kind': 'engineering_tolerance_not_certified_model_error',
            'minimum_sustained_voice_frames': round(.15 * rate),
            'lead_phrase_established': False,
            'limitations': ['Two model estimates agree temporally; agreement is not professional listening qualification.',
                            'Word scores are uncalibrated and are not a probability of correct lyrics or cue timing.',
                            'Lead lyrics, adlibs and background singing are not differentiated by this contract.',
                            'No absence of earlier quiet or unrecognized singing is established; unmatched earlier voice scores remain unknown.',
                            'Three temporally adjacent words are a development coherence filter, not language or lyrical accuracy qualification.']}
    if acoustic:
        result.update(onset_frame=voice['start_frame'], evidence_kind='acoustic_phrase_anchor',
                      onset_basis='independent_voice_onset_within_first_lexical_span',
                      vocal_anchor_policy=vocal_anchor_policy,
                      word_onset_tolerance_applied=False,
                      acoustic_anchor_inside_original_first_word_span=True,
                      original_first_word_onset_frame=word['start_frame'],
                      lexical_onset_agreement_established=False)
        if first_positive is not None:
            result['earliest_positive_voice_witness'] = first_positive
        result['limitations'][0] = ('The earliest positive sustained voice onset lies inside the original first-word span; '
                                    'the two onset estimates need not agree and neither is ground truth.')
        result['limitations'].append('The original first-word span must be retained, including uncertain pre-roll; no word estimate is shifted or replaced.')
    return result


def _first_vocal_cue(grid, meter, rate, reader, path, evidence, pickup_policy, minimum_word_score, *,
                     vocal_anchor_policy='corroborated_word_timestamp'):
    if vocal_anchor_policy == 'first_sustained_context_v1':
        return _first_context_cue(grid, rate, reader, path, evidence, pickup_policy)
    activity = _bound_vocal_phrase(evidence, path, reader.frames, rate, minimum_word_score,
                                   vocal_anchor_policy=vocal_anchor_policy)
    beats, downbeats = grid['beat_frames'], grid['downbeat_indices']
    onset = activity['onset_frame']
    preceding = [index for index in downbeats if beats[index] <= onset]
    musical_pickup = pickup_policy == 'preserve_half_beat_pickup'
    if not preceding and not musical_pickup:
        raise ValueError('No counted bar precedes the estimated vocal onset; vocal pickup cannot enter the instrumental intro.')
    supported = []
    for ordinal in range(len(downbeats) - 4):
        sequence = downbeats[ordinal:ordinal + 5]
        if sequence == list(range(sequence[0], sequence[0] + 4 * meter + 1, meter)):
            supported.append(sequence)
    if not preceding:
        index = downbeats[0]
        supporting = next((sequence for sequence in supported if sequence[0] == index), None)
        if supporting is None or index+meter >= len(beats):
            raise ValueError('A pre-first-bar pickup requires five forward observed downbeats.')
        pickup_bound = round(float(np.median(np.diff(beats[index:index+meter+1])))/2)
        if not 0 < beats[index]-onset <= pickup_bound:
            raise ValueError('Pre-first-bar vocal pickup exceeds half an observed local beat.')
    else:
        index = preceding[-1]
    supporting = next((sequence for sequence in supported if index in sequence), None)
    if (supporting is None or index + meter not in downbeats
            or (preceding and not beats[index] <= onset < beats[index + meter])):
        raise ValueError('No supported complete bar precedes and contains the estimated vocal onset.')
    # A near-boundary onset may be a phrase pickup or detector/grid timing
    # error. This is a bounded arrangement hypothesis, not a probability or
    # certified error interval. Preserve the source pickup; never quantize,
    # chop or move its first word onto the selected downbeat.
    pickup_bound = (round(float(np.median(np.diff(beats[index:index+meter+1])))/2)
                    if musical_pickup else round(rate * .07))
    next_index = index + meter
    next_support = next((sequence for sequence in supported if next_index in sequence), None)
    if (preceding and pickup_policy in {'preserve_bounded_pickup', 'preserve_half_beat_pickup'}
            and 0 < beats[next_index] - onset <= pickup_bound
            and next_support is not None and next_index + meter in downbeats):
        if musical_pickup:
            next_support = next((sequence for sequence in supported if sequence[0] == next_index), None)
            if next_support is None:
                raise ValueError('Musical pickup requires five forward observed downbeats.')
        index = next_index
        supporting = next_support
    start = beats[index]
    previous = beats[index - meter] if index - meter in downbeats else 0
    pickup = max(0, start - onset)
    acoustic = activity['evidence_kind'] == 'acoustic_phrase_anchor'
    word_preroll = max(0, start-activity['first_word']['start_frame']) if acoustic else 0
    if word_preroll and activity['first_word']['start_frame'] < previous:
        raise ValueError('Original first-word span starts before the observed preceding bar or native source boundary; it cannot be trimmed to fit an intro.')
    result = {'status': 'estimated', 'source_beat_index': index, 'source_frame': start,
            'supporting_downbeat_indices': supporting, 'vocal_onset_frame': onset,
            'onset_within_body_bar_frames': onset - start,
            'estimated_output_vocal_onset_relative_cue_frames': onset - start,
            'vocal_pickup_frames': pickup, 'pickup_policy': pickup_policy,
            'pickup_bound_frames': pickup_bound,
            'pickup_bound_method': ('half_median_observed_local_beat' if musical_pickup else 'fixed_70ms'),
            'instrumental_intro_voice_absence_claimed': False,
            'pickup_bound_kind': 'engineering_window_not_probability_or_certified_timing_error',
            'requires_outgoing_vocals_ended_before_pickup': pickup > 0,
            'body_bar_end_frame': beats[index + meter],
            'preroll_source_start_frame': previous,
            'evidence_kind': activity['evidence_kind'], 'vocal_activity': activity,
            'onset_basis': activity['onset_basis'],
            'lead_phrase_established': activity['lead_phrase_established'],
            'method': ('bounded following phrase-bar hypothesis with unchanged source vocal pickup'
                       if pickup else 'supported source bar containing earliest corroborated word timestamp; source timing remains unchanged'),
            'limitations': ['First vocal bar and vocal onset remain estimates, not certified musical labels.',
                            'A bounded pickup is retained in original pre-roll beneath the final intro bar; it is not removed or shifted.',
                            'Future mixes must end outgoing vocals and their effects before incoming pickup activity.',
                            'The selected pickup boundary is an explicit arrangement hypothesis requiring independent voice and grid qualification.',
                            'Agreement of voice and word estimates does not establish absence of quieter or earlier unrecognized singing.']}
    if acoustic:
        result.update(vocal_anchor_policy=vocal_anchor_policy,
                      word_span_preroll_frames=word_preroll,
                      protected_first_word_source_span_frames=[activity['first_word']['start_frame'], activity['first_word']['end_frame']],
                      requires_outgoing_vocals_ended_before_pickup=pickup > 0 or word_preroll > 0,
                      method='supported bar around the independent acoustic anchor; original lexical-span uncertainty is retained in pre-roll')
        result['limitations'].append('Conservative word-span pre-roll can precede the measured acoustic onset and is not proof of voice there.')
    if activity['evidence_kind'] == 'first_sustained_voice_phrase':
        span = activity['protected_source_span_frames']; preroll = max(0, start-span[0])
        if preroll and span[0] < previous:
            raise ValueError('Sustained phrase protected span precedes its observed pickup bar.')
        result.update(vocal_anchor_policy=vocal_anchor_policy,
            protected_span_preroll_frames=preroll, protected_vocal_source_span_frames=span,
            requires_outgoing_vocals_ended_before_pickup=pickup > 0 or preroll > 0,
            method='Observed bar around first qualifying voice group; isolated prefix remains unknown and audited.')
    if activity['evidence_kind'] == 'acoustic_voice_anchor_v2':
        span = activity['protected_source_span_frames']
        preroll = max(0, start-span[0])
        if preroll and span[0] < previous:
            raise ValueError('V2 protected span begins before the observed preceding bar.')
        result.update(vocal_anchor_policy=vocal_anchor_policy,
            protected_span_preroll_frames=preroll, protected_vocal_source_span_frames=span,
            requires_outgoing_vocals_ended_before_pickup=pickup > 0 or preroll > 0,
            method='Supported bar around earliest raw-positive sustained voice; no lexical prerequisite.')
    return result


def select_intro(stems: dict[str, Path], grid: dict, *, cue_policy='opening', vocal_evidence=None,
                 vocal_pickup_policy='preserve_bounded_pickup', minimum_vocal_word_score=.5,
                 vocal_anchor_policy='corroborated_word_timestamp') -> dict:
    """Propose a four-bar donor for repetition as an eight-bar intro.

    PCM is read in bounded chunks. At most 128 timing-eligible windows are
    measured, sampled evenly across a longer recording; at most three admitted
    candidates are retained. The original musical downbeat remains an estimate.
    """
    names = ('drums', 'bass', 'other', 'vocals')
    vocal_activity_diagnostic = None
    try:
        if (isinstance(minimum_vocal_word_score, bool)
                or not isinstance(minimum_vocal_word_score, (int, float))
                or not np.isfinite(minimum_vocal_word_score)
                or not 0 < minimum_vocal_word_score <= 1):
            raise ValueError('A finite positive bounded first-word engineering score minimum is required.')
        if cue_policy == 'first_sustained_phrase':
            if vocal_anchor_policy not in ('first_sustained_phrase_v1', 'first_sustained_context_v1'):
                raise ValueError('Sustained phrase cue requires its own explicit anchor policy.')
        elif (vocal_anchor_policy not in ('corroborated_word_timestamp', 'acoustic_phrase_start_v1', 'acoustic_phrase_start_v2')
                or vocal_anchor_policy != 'corroborated_word_timestamp' and cue_policy != 'first_vocal'):
            raise ValueError('Vocal anchor policy must be supported and acoustic opt-in requires first_vocal.')
        if cue_policy != 'first_sustained_phrase' and cue_policy not in ('opening', 'first_vocal'):
            raise ValueError('Cue policy must be opening or first_vocal.')
        if vocal_pickup_policy not in ('preserve_bounded_pickup', 'containing_bar', 'preserve_half_beat_pickup'):
            raise ValueError('Vocal pickup policy must preserve_bounded_pickup or containing_bar.')
        if not isinstance(stems, dict) or set(stems) != set(names):
            raise ValueError('All four aligned source stems are required.')
        paths = {name: Path(stems[name]).resolve(strict=True) for name in names}
        identities = {(path.stat().st_dev, path.stat().st_ino) for path in paths.values()}
        if len(identities) != 4:
            raise ValueError('Different stem names must have distinct source files.')
        with ExitStack() as stack:
            readers = {name: stack.enter_context(sf.SoundFile(paths[name])) for name in names}
            original = readers['drums']
            rate, frames = original.samplerate, original.frames
            if frames <= 0 or not 8000 <= rate <= 192000:
                raise ValueError('A nonempty supported source clock is required.')
            for reader in readers.values():
                if ((reader.samplerate, reader.frames, reader.channels) != (rate, frames, 2)
                        or reader.format not in ('WAV', 'WAVEX')):
                    raise ValueError('Stem WAV headers must share stereo source rate and frame count.')
                # Validate excluded vocals too; no missing file or NaN is silence evidence.
                for block in reader.blocks(blocksize=16384, dtype='float64', always_2d=True):
                    if not np.isfinite(block).all():
                        raise ValueError('Source stems must contain finite PCM.')
            windows, meter = _grid_windows(grid, frames, rate)
            if not windows:
                raise ValueError('No complete stable four-bar source window is supported.')
            if cue_policy == 'first_vocal' and vocal_evidence is None:
                try:
                    vocal_activity_diagnostic = _vocal_activity(readers['vocals'], rate)
                except ValueError as diagnostic_error:
                    vocal_activity_diagnostic = {'status': 'unsupported', 'reason': str(diagnostic_error),
                        'evidence_kind': 'separated_vocals_activity_heuristic'}
            cue_selection = (_opening_cue(grid, meter, rate) if cue_policy == 'opening'
                             else _first_vocal_cue(grid, meter, rate, readers['vocals'],
                                                   paths['vocals'], vocal_evidence, vocal_pickup_policy,
                                                   minimum_vocal_word_score, vocal_anchor_policy=vocal_anchor_policy))
            cue = cue_selection['source_frame']
            word_preroll = max(cue_selection.get('word_span_preroll_frames', 0),
                               cue_selection.get('protected_span_preroll_frames', 0))
            if word_preroll:
                # Existing pickup-head ramp is 128 frames. Retain the entire
                # estimated word span beyond that ramp, never truncate it.
                windows = [row for row in windows
                           if row['bar_offsets_frames'][-1]-row['bar_offsets_frames'][-2] >= word_preroll+128]
                if not windows:
                    raise ValueError('No timing-eligible donor final bar retains the original first-word pre-roll beyond its pickup head fade.')
            available = len(windows)
            if available > 128:
                indices = np.linspace(0, available - 1, 128, dtype=int)
                windows = [windows[int(index)] for index in indices]
            measured = []
            for window in windows:
                metrics = {}
                for name in names:
                    reader = readers[name]
                    reader.seek(window['source_start_frame'])
                    remaining = window['source_end_frame'] - window['source_start_frame']
                    energy, count = 0., 0
                    while remaining:
                        block = reader.read(min(16384, remaining), dtype='float64', always_2d=True)
                        if not len(block) or not np.isfinite(block).all():
                            raise ValueError('Source phrase PCM is incomplete or nonfinite.')
                        energy += float(np.sum(block * block))
                        count += block.size
                        remaining -= len(block)
                    metrics[name + '_rms'] = float(np.sqrt(energy / count))
                rhythm = float(np.hypot(metrics['drums_rms'], metrics['bass_rms']))
                metrics['melody_to_rhythm_ratio'] = metrics['other_rms'] / max(rhythm, 1e-160)
                metrics['source_vocal_to_rhythm_ratio'] = metrics['vocals_rms'] / max(rhythm, 1e-160)
                measured.append({**window, 'metrics': metrics})
            strongest = max(row['metrics']['drums_rms'] for row in measured)
            admitted = [row for row in measured if row['metrics']['drums_rms'] > 10 ** (-45 / 20)
                        and row['metrics']['drums_rms'] >= .25 * strongest]
            if not admitted:
                raise ValueError('No measured donor retains sufficient actual drum energy.')
            admitted.sort(key=lambda row: (row['metrics']['melody_to_rhythm_ratio'],
                                          row['metrics']['source_vocal_to_rhythm_ratio'],
                                          row['source_start_frame']))
            return {'status': 'selected', **admitted[0], 'cue_source_frame': cue,
                    'cue_selection': cue_selection, 'cue_policy': cue_policy,
                    'beats_per_bar': meter, 'sample_rate_hz': rate,
                    'candidate_count': len(measured), 'available_candidate_count': available,
                    'search_truncated': available > 128, 'candidates': admitted[:3],
                    'grid_status': 'estimated', 'voice_absence_established': False,
                    'professional_qualified': False,
                    'method': 'low other-stem RMS relative to rhythmic stems; tied donors prefer lower measured source-vocal workload',
                    'limitations': ['Predicted meter, downbeat and cue are estimates.',
                                    'Other-stem RMS is a melody proxy, not perceptual melody prominence.',
                                    'Source vocal RMS tie-break is separation workload evidence, not residual-voice or artifact certification.',
                                    'Vocal-stem omission does not establish absence of voice leakage.',
                                    'Drum eligibility is relative to measured windows; longer searches are sampled.']}
    except (ValueError, TypeError, KeyError, OSError, RuntimeError) as error:
        result = _unsupported(str(error))
        actual_status = grid.get('status') if isinstance(grid, dict) else None
        result['grid_status'] = (actual_status if isinstance(actual_status, str)
                                 and actual_status in {'estimated', 'unsupported', 'unavailable'} else 'unknown')
        if vocal_activity_diagnostic is not None:
            result['vocal_activity_diagnostic'] = vocal_activity_diagnostic
        return result



def phrase_context_window(grouping, rate, frames, decoded_frames):
    """One fixed original-source context; no words, scores or reference input."""
    if (type(rate) is not int or not 8000 <= rate <= 192000 or type(frames) is not int or frames <= 0
            or type(decoded_frames) is not int or decoded_frames <= 0
            or abs(decoded_frames/16000-frames/rate) > .02):
        raise ValueError('Context canonical/native geometry differs.')
    selected = grouping['selected_group_index']; onset = grouping['groups'][selected]['start_frame']
    first = max(0, round((onset/rate-5)*16000)); last = min(decoded_frames, first+30*16000)
    if not first < last or not first/16000 <= onset/rate < last/16000:
        raise ValueError('Selected voice group has no bounded context window.')
    return {'start_sample_16k': first, 'end_sample_16k': last,
            'start_seconds': first/16000, 'end_seconds': last/16000,
            'native_start_frame': round(first/16000*rate), 'native_end_frame': min(frames, round(last/16000*rate)),
            'sample_rate_hz': 16000, 'channels': 1, 'native_sample_rate_hz': rate,
            'native_frames': frames, 'native_time_origin_seconds': 0,
            'selected_group_index': selected, 'selected_group_start_frame': onset,
            'policy': 'one_original_30s_window_starting_group_minus5s_clipped_to_source'}


def _context_bar_geometry(grid, frames, rate, onset, pickup_policy):
    """Same observed-bar/pickup choices; context additionally needs a real preceding bar."""
    if pickup_policy not in ('preserve_bounded_pickup', 'containing_bar', 'preserve_half_beat_pickup'):
        raise ValueError('Unsupported contextual pickup policy.')
    windows, meter = _grid_windows(grid, frames, rate)
    if not windows:
        raise ValueError('Context entry needs an observed stable donor grid.')
    beats, downbeats = grid['beat_frames'], grid['downbeat_indices']
    preceding = [i for i in downbeats if beats[i] <= onset]
    supported = [downbeats[n:n+5] for n in range(len(downbeats)-4)
                 if downbeats[n:n+5] == list(range(downbeats[n], downbeats[n]+4*meter+1, meter))]
    musical = pickup_policy == 'preserve_half_beat_pickup'
    if not preceding:
        raise ValueError('Context entry needs an observed preceding bar, not source-zero inference.')
    index = preceding[-1]
    support = next((v for v in supported if index in v), None)
    if support is None or index+meter not in downbeats or not beats[index] <= onset < beats[index+meter]:
        raise ValueError('No complete observed bar contains the contextual voice onset.')
    bound = round(float(np.median(np.diff(beats[index:index+meter+1])))/2) if musical else round(rate*.07)
    following = index+meter
    next_support = next((v for v in supported if following in v), None)
    if (pickup_policy in ('preserve_bounded_pickup', 'preserve_half_beat_pickup')
            and 0 < beats[following]-onset <= bound and next_support is not None and following+meter in downbeats):
        if musical:
            next_support = next((v for v in supported if v[0] == following), None)
            if next_support is None:
                raise ValueError('Context musical pickup requires five forward observed downbeats.')
        index, support = following, next_support
    if index-meter not in downbeats:
        raise ValueError('Context active cut requires an observed preceding bar.')
    return {'source_beat_index': index, 'source_frame': beats[index],
            'supporting_downbeat_indices': support, 'preroll_source_start_frame': beats[index-meter],
            'body_bar_end_frame': beats[index+meter], 'pickup_bound_frames': bound,
            'pickup_bound_method': 'half_median_observed_local_beat' if musical else 'fixed_70ms',
            'active_cut_source_span_frames': [beats[index-meter], max(beats[index], onset)]}


def context_phrase_record(context, transcription, phrase, grid, pickup_policy):
    """Explicit cut-scoped policy; full original opening words remain diagnostic."""
    rate, frames, end = context['sample_rate_hz'], context['frames'], context['coverage_end_frame']
    grouping = sustained_phrase_groups(context['all_positive_intervals'], rate, frames, end)
    if (context.get('schema') != 'validated-raw-voice-context-v1'
            or context.get('time_origin_seconds') != 0 or context.get('coverage_start_frame') != 0
            or context.get('short_positive_events_retained') is not True
            or context.get('threshold') != .51 or context.get('comparison') != 'strictly_greater'
            or not _same_sustained_record(grouping, context.get('grouping'))
            or phrase.get('schema') != 'validated-phrase-context-v1' or phrase.get('status') != 'complete'
            or phrase.get('source_sha256') != context.get('source_sha256')):
        raise ValueError('Original raw voice and typed contextual evidence required.')
    if (not isinstance(transcription, dict) or not isinstance(transcription.get('method'), str)
            or not transcription['method'].strip() or transcription.get('coverage_start_frame') != 0
            or transcription.get('coverage_end_frame') != end
            or not isinstance(transcription.get('words'), list) or len(transcription['words']) > 10000
            or grid.get('source_sha256') != context.get('source_sha256')):
        raise ValueError('Unchanged global transcription/native grid source is required.')
    last = -1
    for word in transcription['words']:
        if (not isinstance(word, dict) or any(type(word.get(k)) is not int for k in ('start_frame', 'end_frame'))
                or not 0 <= word['start_frame'] < word['end_frame'] <= end or word['start_frame'] < last
                or not isinstance(word.get('text'), str) or not word['text'].strip()):
            raise ValueError('Original global transcription ordering or clock changed.')
        last = word['start_frame']
    expected_window = phrase_context_window(grouping, rate, frames, phrase['canonical_frames_16k'])
    if phrase.get('window') != expected_window:
        raise ValueError('Context offset/group/window geometry was forged.')
    selected = grouping['selected_group_index']; group = grouping['groups'][selected]
    geometry = _context_bar_geometry(grid, frames, rate, group['start_frame'], pickup_policy)
    if phrase['window']['native_start_frame'] > geometry['active_cut_source_span_frames'][0]:
        raise ValueError('Context does not cover the observed preceding pickup bar.')
    global_projection = lexical_word_projection(transcription['words'])
    local_projection = lexical_word_projection(phrase['words'])
    if not local_projection['words']:
        raise ValueError('Empty contextual lexical output cannot grant recovery.')
    left = expected_window['native_start_frame']
    if expected_window['start_sample_16k'] > 0 and any(w['start_frame'] <= left+max(1, round(rate/16000)) for w in local_projection['words']):
        raise ValueError('Left-truncated contextual word cannot define a pickup.')
    events = grouping['all_positive_intervals']; associations = []
    span = [group['start_frame'], group['end_frame']]; local_entry = False
    cut_first, cut_last = geometry['active_cut_source_span_frames']
    for role, projection in (('global_diagnostic', global_projection), ('context', local_projection)):
        for i, word in enumerate(projection['words']):
            a, b = word['start_frame'], word['end_frame']
            if (type(a) is not int or type(b) is not int or not 0 <= a < b <= frames
                    or type(word.get('score')) not in (int, float) or not np.isfinite(word['score'])
                    or not 0 <= word['score'] <= 1):
                raise ValueError('Context/global original word clock or score is invalid.')
            hits = [j for j, event in enumerate(events) if a < event['end_frame'] and event['start_frame'] < b]
            members = [j for j, row in enumerate(grouping['groups']) if any(k in row['event_indices'] for k in hits)]
            active_cut = a < cut_last and cut_first < b
            if active_cut and not hits:
                raise ValueError('Unmatched lexical evidence at the active cut remains a conflict.')
            if selected in members:
                span = [min(span[0], a), max(span[1], b)]
                if role == 'context' and a < group['start_frame']+8*rate:
                    local_entry = True
            associations.append({'report_role': role, 'lexical_word_index': i,
                'raw_event_indices': hits, 'group_indices': members, 'active_cut': active_cut,
                'diagnostic_outside_active_cut': not active_cut,
                'retained_omitted_prefix_evidence': any(j < selected for j in members)})
    if not local_entry:
        raise ValueError('Context has no observed lexical overlap with the selected entry prefix.')
    if span[0] < geometry['preroll_source_start_frame']:
        raise ValueError('Whole lexical pickup precedes the observed preceding bar.')
    return {'schema': 'first-sustained-context-anchor-v1', 'status': 'estimated',
        'evidence_kind': 'first_sustained_context_phrase', 'vocal_anchor_policy': 'first_sustained_context_v1',
        'onset_frame': group['start_frame'], 'onset_basis': 'first_event_of_earliest_qualifying_raw_voice_group',
        'raw_voice_context': context, 'voice_grouping': grouping, 'original_transcription': transcription,
        'phrase_context': phrase, 'cut_geometry': geometry, 'pickup_policy': pickup_policy,
        'lexical_group_associations': associations,
        'excluded_non_lyrical_annotations': global_projection['excluded'],
        'caption_projection_policy': global_projection['policy'],
        'protected_source_span_frames': span, 'protected_span_basis': 'selected_group_union_whole_supported_global_and_context_word_spans',
        'global_ASR_erased': False, 'outside_cut_global_ASR_is_diagnostic': True,
        'lead_phrase_established': False, 'first_phonation_qualified': False,
        'earlier_voice_classified_as_effects': False, 'lexical_prerequisite_applied': True,
        'limitations': ['Context and group/bar rules are estimates, not lead/FX classification.',
            'Earlier quiet singing and eight vocal-free bars are not established.',
            'All original global ASR survives; later unchanged-body discordance is diagnostic.']}


def _first_context_cue(grid, rate, reader, path, evidence, pickup_policy):
    if (not isinstance(evidence, dict) or evidence.get('status') != 'estimated'
            or evidence.get('evidence_kind') != 'corroborated_vocal_phrase'
            or evidence.get('frames') != reader.frames or evidence.get('sample_rate_hz') != rate
            or evidence.get('vocals_sha256') != file_hash(path) or evidence.get('time_origin_seconds') != 0
            or not isinstance(evidence.get('method'), str) or not evidence['method'].strip()
            or evidence.get('raw_voice_context', {}).get('source_sha256') != evidence.get('source_sha256')
            or evidence.get('raw_voice_context', {}).get('frames') != reader.frames
            or evidence.get('raw_voice_context', {}).get('sample_rate_hz') != rate):
        raise ValueError('Contextual cue must bind actual source/stem geometry.')
    activity = context_phrase_record(evidence['raw_voice_context'], evidence['transcription'],
                                     evidence['phrase_context'], grid, pickup_policy)
    activity = dict(activity, method=evidence['method'], vocals_sha256=evidence['vocals_sha256'])
    geometry = activity['cut_geometry']; onset = activity['onset_frame']; start = geometry['source_frame']
    preroll = max(0, start-activity['protected_source_span_frames'][0]); pickup = max(0, start-onset)
    return dict(geometry, status='estimated', vocal_onset_frame=onset,
        onset_within_body_bar_frames=onset-start, estimated_output_vocal_onset_relative_cue_frames=onset-start,
        vocal_pickup_frames=pickup, pickup_policy=pickup_policy,
        pickup_bound_kind='engineering_window_not_probability_or_certified_timing_error',
        instrumental_intro_voice_absence_claimed=False,
        requires_outgoing_vocals_ended_before_pickup=pickup > 0 or preroll > 0,
        evidence_kind=activity['evidence_kind'], vocal_activity=activity, onset_basis=activity['onset_basis'],
        lead_phrase_established=False, vocal_anchor_policy='first_sustained_context_v1',
        protected_span_preroll_frames=preroll, protected_vocal_source_span_frames=activity['protected_source_span_frames'],
        method='Observed bar/group with real contextual lexical pickup; full opening ASR remains diagnostic',
        limitations=activity['limitations'])
