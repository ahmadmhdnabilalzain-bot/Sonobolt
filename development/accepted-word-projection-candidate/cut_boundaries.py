"""Shared estimated note/word intersections at explicit source-timeline cuts.

Loop-compatible interval and coverage semantics; no audio I/O or phrase inference.
"""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
from types import MappingProxyType

import numpy as np

MAX_PULSES = 24000
MAX_EVENTS = 100000
MAX_CROSSINGS = 128
MAX_CUTS = 128

def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{label} must be a finite number.')
    return float(value)


def _metadata(branch):
    """Retain bounded provenance without copying unused activation/bend arrays."""
    keys = ('status', 'capability_status', 'source_sha256', 'duration_seconds', 'method',
            'score_kind', 'model', 'configuration', 'implementation_fingerprint')
    encoded = json.dumps({key: branch[key] for key in keys if key in branch},
                         ensure_ascii=False, sort_keys=True, allow_nan=False)
    if len(encoded.encode()) > 1024 * 1024:
        raise ValueError('Loop input provenance exceeds one MiB.')
    return json.loads(encoded)


def _analysis_inputs(report, *, include_rhythm=True):
    analysis = report.get('analysis', {})
    if not isinstance(analysis, dict):
        raise ValueError('Invalid analysis input.')
    inputs = {}
    for name in (('rhythm', 'polyphonic_notes', 'lyrics') if include_rhythm else ('polyphonic_notes', 'lyrics')):
        branch = analysis.get(name)
        if branch is None:
            inputs[name] = None
            continue
        if not isinstance(branch, dict):
            raise ValueError(f'Invalid {name} input.')
        if name == 'rhythm':
            beats = branch.get('beats_seconds', [])
            if not isinstance(beats, list) or len(beats) > MAX_PULSES:
                raise ValueError('Invalid or too many pulse timestamps.')
            projected = _metadata(branch)
            projected['beats_seconds'] = [_number(value, 'Pulse timestamp') for value in beats]
        elif name == 'polyphonic_notes':
            rows = branch.get('note_events')
            if not isinstance(rows, list) or len(rows) > MAX_EVENTS:
                raise ValueError('Explicit bounded note_events are required.')
            projected = _metadata(branch)
            projected['note_events'] = [{'start_seconds': row.get('start_seconds'),
                                         'end_seconds': row.get('end_seconds')} for row in rows]
        else:
            windows = branch.get('windows', [])
            if not isinstance(windows, list) or len(windows) > MAX_EVENTS:
                raise ValueError('Invalid lyric windows.')
            projected = _metadata(branch)
            projected['windows'] = []
            segment_count = word_count = 0
            for window in windows:
                segments = window.get('segments', [])
                if not isinstance(segments, list):
                    raise ValueError('Invalid lyric segments.')
                segment_count += len(segments)
                if segment_count > MAX_EVENTS:
                    raise ValueError('Too many lyric segments.')
                saved_window = {key: window[key] for key in ('start_seconds', 'end_seconds', 'status') if key in window}
                saved_window['segments'] = []
                for segment in segments:
                    words = segment.get('words', [])
                    if not isinstance(words, list) or word_count + len(words) > MAX_EVENTS:
                        raise ValueError('Too many or invalid lyric words.')
                    word_count += len(words)
                    saved_segment = {key: segment[key] for key in ('start_seconds', 'end_seconds', 'status') if key in segment}
                    saved_segment['words'] = [{key: word[key] for key in ('start_seconds', 'end_seconds', 'text') if key in word}
                                              for word in words]
                    saved_window['segments'].append(saved_segment)
                projected['windows'].append(saved_window)
        inputs[name] = projected
    return inputs


def _inputs_digest(inputs):
    encoded = json.dumps(inputs, ensure_ascii=False, sort_keys=True, allow_nan=False,
                         separators=(',', ':')).encode()
    if len(encoded) > 32 * 1024 * 1024:
        raise ValueError('Projected loop inputs exceed 32 MiB.')
    return hashlib.sha256(encoded).hexdigest()


def _event_intervals(branch, kind, identity, duration):
    if branch is None:
        return None
    if not isinstance(branch, dict):
        raise ValueError(f'Invalid {kind} evidence.')
    if branch.get('status') != 'complete' or branch.get('source_sha256') != identity:
        raise ValueError(f'{kind} evidence is incomplete or belongs to another source.')
    if abs(_number(branch.get('duration_seconds'), 'Event duration') - duration) > .001:
        raise ValueError(f'{kind} evidence timeline mismatch.')
    coverage = []
    if kind == 'notes':
        if 'note_events' not in branch:
            raise ValueError('Note evidence lacks explicit note_events.')
        rows = branch['note_events']
        coverage = [(0., duration)]
    else:
        rows = []
        accepted_word_indices = set()
        windows = branch.get('windows', [])
        if not isinstance(windows, list) or len(windows) > MAX_EVENTS:
            raise ValueError('Invalid lyric windows.')
        segments_seen = 0
        for window in windows:
            segments = window.get('segments', [])
            if not isinstance(segments, list):
                raise ValueError('Invalid lyric segments.')
            segments_seen += len(segments)
            if segments_seen > MAX_EVENTS:
                raise ValueError('Too many lyric segments.')
            for segment in segments:
                words = segment.get('words', [])
                if not isinstance(words, list) or len(rows) + len(words) > MAX_EVENTS:
                    raise ValueError('Too many or invalid lyric words.')
                rows.extend(words)
                if words and window.get('status') in (None, 'transcribed_candidate') and segment.get('status') in (None, 'estimated'):
                    accepted_word_indices.update(range(len(rows)-len(words), len(rows)))
                    # Only regions with explicit word timing provide crossing coverage.
                    # Skipped windows and gaps between segments remain unknown.
                    begin = segment.get('start_seconds', min(word['start_seconds'] for word in words))
                    finish = segment.get('end_seconds', max(word['end_seconds'] for word in words))
                    begin, finish = _number(begin, 'Word coverage start'), _number(finish, 'Word coverage end')
                    if not 0 <= begin < finish <= duration + .001:
                        raise ValueError('Invalid word-aligned segment coverage.')
                    coverage.append((begin, finish))
    if not isinstance(rows, list) or len(rows) > MAX_EVENTS:
        raise ValueError('Too many or invalid event intervals.')
    intervals = []
    for index, row in enumerate(rows):
        start = _number(row.get('start_seconds'), 'Event start')
        end = _number(row.get('end_seconds'), 'Event end')
        if not 0 <= start < end <= duration + .001:
            raise ValueError('Event outside source timeline.')
        # Validate every retained word, including unaccepted rows, but only
        # the same accepted rows that supply coverage may become events.
        if kind != 'words' or index in accepted_word_indices:
            intervals.append((start, end))
    # Empty word output is not evidence that the recording has no lyrics.
    if kind == 'words' and not intervals:
        return None
    return {'intervals': np.asarray(intervals, dtype=np.float64).reshape(-1, 2),
            'coverage': np.asarray(coverage, dtype=np.float64).reshape(-1, 2)}


def _crossings(intervals, start, end):
    result = {'status': 'unknown' if intervals is None else 'estimated',
              'start_event_indices': [], 'end_event_indices': [],
              'start_count': None, 'end_count': None, 'reported_limit': MAX_CROSSINGS,
              'start_status': 'unknown', 'end_status': 'unknown'}
    if intervals is not None:
        rows, coverage = intervals['intervals'], intervals['coverage']
        for label, time in [('start', start), ('end', end)]:
            if not np.any((coverage[:, 0] <= time) & (coverage[:, 1] >= time)):
                continue
            indexes = np.flatnonzero((rows[:, 0] < time) & (rows[:, 1] > time))
            result[label + '_status'] = 'estimated'
            result[label + '_count'] = int(len(indexes))
            result[label + '_event_indices'] = indexes[:MAX_CROSSINGS].tolist()
    return result


@dataclass(frozen=True)
class CutEvidence:
    """Prepared source-bound interval context; reuse without mutating its contents."""
    source_sha256: str
    duration_seconds: float
    analysis_inputs_sha256: str
    notes: object
    words: object
    implementation_fingerprint: str


def _readonly(intervals):
    if intervals is None:
        return None
    for values in intervals.values():
        values.flags.writeable = False
    return MappingProxyType(intervals)


def prepare_cut_evidence(report: dict) -> CutEvidence:
    """Validate/project notes and accepted lyric fields once; no rhythm or audio reads.

    Missing branches remain unknown. Existing malformed/incomplete/source-
    mismatched branches fail, as for loop analysis. A complete note result with
    an explicit empty event list gives zero observed predictions, not absence.
    """
    if not isinstance(report, dict) or not isinstance(report.get('source'), dict):
        raise ValueError('Cut evidence requires source identity and duration')
    source = report['source']
    identity = source.get('sha256')
    if not isinstance(identity, str) or not re.fullmatch('[0-9a-f]{64}', identity):
        raise ValueError('Cut source identity must be a lowercase SHA256 digest')
    duration = _number(source.get('duration_seconds'), 'Cut source duration')
    if not 0 < duration <= 1200:
        raise ValueError('Cut source must be within 1200 seconds')
    try:
        inputs = _analysis_inputs(report, include_rhythm=False)
        # Keep the legacy JSON projection before conversion: original text, times,
        # coverage/status and estimator provenance all participate in identity.
        digest = _inputs_digest(inputs)
        notes = _event_intervals(inputs['polyphonic_notes'], 'notes', identity, duration)
        words = _event_intervals(inputs['lyrics'], 'words', identity, duration)
    except (KeyError, AttributeError, TypeError) as error:
        raise ValueError('Malformed note/word interval or coverage evidence') from error
    implementation = hashlib.sha256(Path(__file__).read_bytes() + np.__version__.encode()).hexdigest()
    return CutEvidence(identity, duration, digest, _readonly(notes), _readonly(words), implementation)


def observe_cut_boundaries(context: CutEvidence, cuts: list[dict]) -> dict:
    """Observe 1..128 explicitly named cuts on the original source timeline.

    Times are preserved exactly as supplied; no tempo conversion, pulse snapping,
    margin, segment-label inference or acceptance/avoidance policy is applied.
    """
    if not isinstance(context, CutEvidence):
        raise ValueError('Prepare a CutEvidence context before observing boundaries')
    if not isinstance(cuts, list) or not 1 <= len(cuts) <= MAX_CUTS:
        raise ValueError('Supply one to 128 named cut boundaries')
    prepared = []
    seen = set()
    for cut in cuts:
        if not isinstance(cut, dict) or set(cut) != {'id', 'time_seconds'}:
            raise ValueError('Each cut needs exactly id and time_seconds')
        name = cut['id']
        if not isinstance(name, str) or not name.strip() or len(name) > 128 or name in seen:
            raise ValueError('Cut IDs must be unique nonempty strings of at most 128 characters')
        seen.add(name)
        value = _number(cut['time_seconds'], 'Cut time')
        if not 0 <= value <= context.duration_seconds:
            raise ValueError('Cut must lie on its original source timeline')
        prepared.append({'id': name, 'time_seconds': value})
    boundaries = []
    for cut in prepared:
        boundary = dict(cut)
        for kind in ('notes', 'words'):
            # Reuse the legacy strict-interior and coverage policy exactly.
            legacy = _crossings(getattr(context, kind), cut['time_seconds'], cut['time_seconds'])
            count, indices = legacy['start_count'], legacy['start_event_indices']
            boundary[kind] = {'status': legacy['start_status'], 'count': count,
                'event_indices': indices, 'reported_limit': MAX_CROSSINGS,
                'omitted_count': count - len(indices) if count is not None else None}
        boundaries.append(boundary)
    query = {'source_sha256': context.source_sha256, 'duration_seconds': context.duration_seconds,
             'analysis_inputs_sha256': context.analysis_inputs_sha256, 'cuts': prepared}
    return {'status': 'complete', 'method': 'source-cut-known-event-intersections-v1',
        'source_sha256': context.source_sha256, 'duration_seconds': context.duration_seconds,
        'analysis_inputs_sha256': context.analysis_inputs_sha256,
        'query_sha256': _inputs_digest(query), 'implementation_fingerprint': context.implementation_fingerprint,
        'cuts': boundaries,
        'configuration': {'max_cuts': MAX_CUTS, 'max_events_per_kind': MAX_EVENTS,
            'max_reported_indices_per_cut_kind': MAX_CROSSINGS,
            'timeline': 'Unrounded original source seconds; no tempo or output-frame transform.',
            'crossing_policy': 'event.start < cut < event.end; exact endpoints do not cross.',
            'coverage_policy': 'Legacy loop policy: complete note output covers source; words require an accepted word-timed segment at the cut.',
            'word_index_order': 'Flatten accepted windows/segments/words in retained source order; no deduplication.'},
        'limits': ['Counts describe observed estimates, not verified instrument/note/word absence.',
            'Missing word timing or coverage stays unknown; per-cut status overrides any coarse branch status.',
            'No chorus/phrase interpretation, safety score, automatic rejection or preservation guarantee.',
            'Source identity is checked against the report and branches; this pure observation does not rehash source audio.']}
