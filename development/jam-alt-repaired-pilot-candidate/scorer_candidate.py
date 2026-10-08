"""Independent source-line timing diagnostic; no aesthetic or voice-absence score.

The scorer uses only the standard library. Its inputs are immutable
prediction bytes frozen after genuine control validation and reference intervals
opened afterward. It must not read audio, call models or consult selector queries.
"""
import hashlib
import json
import math
from pathlib import Path
import stat

PREDICTION_SCHEMA = 'jam-alt-transition-prediction-v1'
REFERENCE_SCHEMA = 'jam-alt-line-envelope-reference-v1'
SCORE_SCHEMA = 'jam-alt-transition-observations-v1'
RATE = 44100
LIMIT = 16 * 1024**2


def _json(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
    if len(raw) > LIMIT:
        raise ValueError('Diagnostic JSON exceeds its bounded input budget.')
    return raw


def _sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def _number(value, label, low=0., high=1200.):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Invalid finite ' + label + '.')
    return value


def _integer(value, label, low=0, high=1200 * RATE):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('Invalid integer ' + label + '.')
    return value


def _stamp(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Prediction identity must use an original absolute physical path.')
    for part in [*path.parents, path]:
        item = part.lstat()
        if stat.S_ISLNK(item.st_mode) or getattr(item, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Prediction authority contains a link.')
    item = path.stat()
    if not stat.S_ISREG(item.st_mode) or item.st_nlink != 1 or item.st_size > LIMIT:
        raise ValueError('Prediction authority is not one bounded regular file.')
    return (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)


def _read(path, expected):
    if not _sha(expected):
        raise ValueError('Invalid original prediction hash.')
    path = Path(path); before = _stamp(path)
    with path.open('rb') as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT or len(raw) != before[2] or hashlib.sha256(raw).hexdigest() != expected or _stamp(path) != before:
        raise ValueError('Frozen prediction identity changed.')
    value = json.loads(raw.decode('utf-8'), parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    _json(value)
    return value, before


def _union(intervals):
    result = []
    for start, end in sorted(intervals):
        if start >= end:
            continue
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(end, result[-1][1]))
        else:
            result.append((start, end))
    return result


def _seconds(intervals):
    return sum(end - start for start, end in _union(intervals))


def _intersect(first, second):
    start, end = max(first[0], second[0]), min(first[1], second[1])
    return (start, end) if start < end else None


def _source(track, output_seconds):
    return track['source_start_seconds'] + (output_seconds - track['start_frame'] / RATE) * track['tempo_multiplier']


def _output(track, source_seconds):
    return track['start_frame'] / RATE + (source_seconds - track['source_start_seconds']) / track['tempo_multiplier']


def _geometry(prediction):
    if not isinstance(prediction, dict) or prediction.get('schema_version') != PREDICTION_SCHEMA:
        raise ValueError('Unsupported frozen prediction schema.')
    plan, normalized = prediction['plan'], prediction['normalized']
    if hashlib.sha256(_json(plan)).hexdigest() != prediction.get('plan_sha256'):
        raise ValueError('Frozen plan semantic identity changed.')
    if plan.get('plan_schema_version') not in {'scheduled-performance-plan-v1', 'scheduled-performance-plan-v2'} or plan.get('sample_rate_hz') != RATE:
        raise ValueError('Unsupported frozen plan geometry.')
    target = _integer(normalized['target_frames'], 'target frames', 2)
    if target != plan['target_frames']:
        raise ValueError('Normalized target differs from original plan.')
    tracks, edges, effects = normalized['tracks'], normalized['transitions'], normalized['effect_automation']
    if len(tracks) != 2 or len(edges) != 1 or len(plan['tracks']) != 2 or edges != plan['transitions']:
        raise ValueError('Diagnostic requires the exact two-track/one-edge plan.')
    keys = {'track_id', 'source_path', 'source_sha256', 'source_start_seconds', 'tempo_multiplier', 'start_frame', 'frames'}
    for track, original in zip(tracks, plan['tracks']):
        if set(track) != keys or track != {key: original[key] for key in keys}:
            raise ValueError('Normalized source passage differs from original controls.')
        _integer(track['start_frame'], 'passage origin'); _integer(track['frames'], 'passage frames', 2)
        _number(track['source_start_seconds'], 'source cue'); _number(track['tempo_multiplier'], 'tempo', .8, 1.25)
        if not _sha(track['source_sha256']) or not isinstance(track['track_id'], str) or not Path(track['source_path']).is_absolute():
            raise ValueError('Invalid source-bound passage identity.')
    first, second = tracks
    end = first['start_frame'] + first['frames']
    if (first['start_frame'] != 0 or not 0 < second['start_frame'] < end < target
            or second['start_frame'] + second['frames'] != target or first['track_id'] == second['track_id']):
        raise ValueError('Invalid advancing two-deck output geometry.')
    edge = edges[0]
    if (edge['outgoing_track_id'] != first['track_id'] or edge['incoming_track_id'] != second['track_id']
            or edge['start_frame'] != second['start_frame'] or edge['frames'] != end-second['start_frame']):
        raise ValueError('Transition differs from its actual overlap.')
    if edge['technique'] == 'cut_exchange':
        begin = _integer(edge['cut_start_frame'], 'cut placement')
        length = _integer(edge['cut_frames'], 'cut ramp', 2, RATE // 100)
        if not edge['start_frame'] <= begin < begin+length <= end:
            raise ValueError('Cut ramp lies outside its overlap.')
    elif edge['technique'] != 'bass_exchange':
        raise ValueError('Unknown transition controls.')
    if normalized['master_fades'] != [plan.get('master_fade_in_frames', 0), plan.get('master_fade_out_frames', 0)]:
        raise ValueError('Master fade controls differ from original plan.')
    for fade in normalized['master_fades']:
        _integer(fade, 'master fade', 0, RATE // 2)
    originals = plan.get('effect_automation', [])
    if len(effects) != len(originals) or len(effects) > 1:
        raise ValueError('Effect collection differs from original controls.')
    if plan['plan_schema_version'].endswith('-v1') and (effects or edge['technique'] != 'bass_exchange'):
        raise ValueError('Baseline schema cannot execute v2 controls.')
    for effect, original in zip(effects, originals):
        if any(effect.get(key) != value for key, value in original.items()):
            raise ValueError('Normalized effect differs from original controls.')
        if effect['track_id'] != first['track_id'] or effect['source_sha256'] != first['source_sha256'] or effect['transition_index'] != 0:
            raise ValueError('Effect uses a different source passage.')
        cue = _integer(effect['prepared_start_frame'], 'effect cue')
        length = _integer(effect['source_frames'], 'effect source frames', 1, 2 * RATE)
        start = _integer(effect['start_frame'], 'effect start')
        finish = _integer(effect['output_end_frame'], 'effect end')
        _number(effect['wet_gain'], 'wet gain', 0, 1)
        if cue+length > first['frames'] or not edge['start_frame'] <= start < end or finish > target:
            raise ValueError('Effect source/output interval escapes its declared passage.')
        source_start = first['source_start_seconds'] + cue / RATE * first['tempo_multiplier']
        source_end = first['source_start_seconds'] + (cue+length) / RATE * first['tempo_multiplier']
        if effect['source_start_seconds'] != source_start or effect['source_end_seconds'] != source_end:
            raise ValueError('Effect source clock was changed.')
        if effect['kind'] == 'echo':
            delay = _integer(effect['delay_frames'], 'echo delay', 1, RATE // 2)
            decays = effect['decays']
            if not 1 <= len(decays) <= 4 or any(b > a for a, b in zip(decays, decays[1:])):
                raise ValueError('Invalid finite echo returns.')
            for decay in decays: _number(decay, 'echo decay', 0, 1)
            frames = length + delay * len(decays)
            if start != first['start_frame'] + cue:
                raise ValueError('Echo exciter is not aligned to its source.')
        elif effect['kind'] == 'scratch':
            frames = _integer(effect['frames'], 'scratch output frames', 2, 2 * RATE)
            for key in ('position_knots', 'gain_knots', 'dry_gain_knots'):
                knots = effect[key]
                if not 2 <= len(knots) <= 64 or knots[0]['frame'] != 0 or knots[-1]['frame'] != frames-1:
                    raise ValueError('Scratch knots do not cover original endpoints.')
                for knot in knots:
                    _integer(knot['frame'], 'knot frame', 0, frames-1)
                    _number(knot['value'], 'knot value', 0, length-1 if key == 'position_knots' else 1)
                if any(a['frame'] >= b['frame'] for a, b in zip(knots, knots[1:])):
                    raise ValueError('Scratch knot times must advance.')
            expected_knots = [{'output_frame': start+knot['frame'],
                'source_seconds': first['source_start_seconds']+(cue+knot['value'])/RATE*first['tempo_multiplier']}
                for knot in effect['position_knots']]
            if effect['original_source_position_knots'] != expected_knots or finish > end:
                raise ValueError('Scratch nominal source remapping changed.')
        else:
            raise ValueError('Unknown source remapping kind.')
        if effect['frames'] != frames or finish != start+frames:
            raise ValueError('Effect tail is incomplete or truncated.')
    return target, tracks, edge, effects


def _references(reference, tracks):
    reference = json.loads(_json(reference))
    if reference.get('schema_version') != REFERENCE_SCHEMA or not isinstance(reference.get('sources'), list):
        raise ValueError('Invalid source reference schema.')
    rows = reference['sources']
    expected = {track['source_sha256'] for track in tracks}
    if len(rows) != len(expected) or {row.get('source_sha256') for row in rows} != expected:
        raise ValueError('Reference recording/source identities differ from frozen predictions.')
    scope = reference['scope']
    required = {'annotation_unit': 'lyric_line_envelope', 'unannotated_time': 'unknown',
        'development_reuse': True, 'pretraining_overlap': 'unknown', 'population_acceptance': False, 'arabic': False}
    if any(scope.get(key) != value for key, value in required.items()):
        raise ValueError('Reference scope or unknown-coverage semantics changed.')
    result = {}
    for row in rows:
        duration = _number(row['duration_seconds'], 'reference duration', 0.000001)
        if not isinstance(row['lines'], list) or len(row['lines']) > 20000:
            raise ValueError('Invalid bounded reference line collection.')
        seen = set()
        for line in row['lines']:
            label = line['line_id']
            if not isinstance(label, str) or not label or label in seen:
                raise ValueError('Reference line identities must be unique.')
            seen.add(label)
            start = _number(line['start_seconds'], 'line start', 0, duration)
            end = _number(line['end_seconds'], 'line end', 0, duration)
            if start >= end: raise ValueError('Reference line duration must be positive.')
        result[row['source_sha256']] = row
    for track in tracks:
        if _source(track, (track['start_frame']+track['frames'])/RATE) > result[track['source_sha256']]['duration_seconds']+1e-9:
            raise ValueError('Source passage exceeds its full reference timeline.')
    return result, scope


def _nominal_scratch(effect, line):
    output = []
    for first, second in zip(effect['original_source_position_knots'], effect['original_source_position_knots'][1:]):
        a, b = first['source_seconds'], second['source_seconds']
        begin, finish = first['output_frame']/RATE, second['output_frame']/RATE
        if a == b:
            if line['start_seconds'] <= a < line['end_seconds']: output.append((begin, finish))
            continue
        low, high = sorted(((line['start_seconds']-a)/(b-a), (line['end_seconds']-a)/(b-a)))
        low, high = max(0., low), min(1., high)
        if low < high: output.append((begin+low*(finish-begin), begin+high*(finish-begin)))
    return output


def score_prediction(prediction_path, *, expected_sha256, reference):
    """Return independent interval observations as specified in CONTRACT.md."""
    prediction, original_stamp = _read(prediction_path, expected_sha256)
    _, tracks, edge, effects = _geometry(prediction)
    references, scope = _references(reference, tracks)
    result = {'schema_version': SCORE_SCHEMA, 'prediction_sha256': expected_sha256,
        'dry_events': [], 'zero_gain_exposures': [], 'effect_reads': [], 'coverage': [],
        'potential_line_overlap': {'seconds': 0., 'pairs': [], 'audible_clash_established': False},
        'reference_scope': scope, 'artistic_quality_established': False,
        'evidence_of_artistic_improvement': False}
    mapped = {}
    for index, track in enumerate(tracks):
        lines = references[track['source_sha256']]['lines']
        begin, finish = track['start_frame']/RATE, (track['start_frame']+track['frames'])/RATE
        events = [('passage_entry', begin), ('passage_exit', finish)]
        suppressed = []
        if edge['technique'] == 'cut_exchange':
            cut_begin = edge['cut_start_frame']/RATE
            cut_finish = (edge['cut_start_frame']+edge['cut_frames']-1)/RATE
            events += [('cut_ramp_start', cut_begin), ('cut_ramp_end', cut_finish)]
            suppressed.append((begin, cut_begin, 'cut_exchange') if index else (cut_finish, finish, 'cut_exchange'))
        for kind, output in events:
            source = _source(track, output)
            result['dry_events'].append({'track_id': track['track_id'], 'kind': kind,
                'output_seconds': output, 'source_seconds': source,
                'line_observations': [{'line_id': line['line_id'],
                    'from_line_start_seconds': source-line['start_seconds'],
                    'to_line_end_seconds': line['end_seconds']-source,
                    'strict_interior': line['start_seconds'] < source < line['end_seconds']} for line in lines]})
        if index == 0:
            for effect in effects:
                if effect['kind'] == 'scratch':
                    for a, b in zip(effect['dry_gain_knots'], effect['dry_gain_knots'][1:]):
                        if a['value'] == b['value'] == 0:
                            suppressed.append(((effect['start_frame']+a['frame'])/RATE,
                                (effect['start_frame']+b['frame'])/RATE, 'scratch_dry_duck'))
        mapped[track['track_id']] = []
        for line in lines:
            interval = _intersect((_output(track, line['start_seconds']), _output(track, line['end_seconds'])), (begin, finish))
            if interval is None: continue
            mapped[track['track_id']].append((line['line_id'], interval))
            intersections, causes = [], set()
            for start, end, cause in suppressed:
                exposed = _intersect(interval, (start, end))
                if exposed is not None: intersections.append(exposed); causes.add(cause)
            if intersections:
                result['zero_gain_exposures'].append({'track_id': track['track_id'], 'line_id': line['line_id'],
                    'output_seconds': _seconds(intersections), 'output_intervals': _union(intersections), 'causes': sorted(causes)})
        known = _seconds([interval for _, interval in mapped[track['track_id']]])
        result['coverage'].append({'track_id': track['track_id'], 'source_sha256': track['source_sha256'],
            'status': 'line_envelopes_only' if known else 'no_observed_lines', 'known_scheduled_seconds': known,
            'unknown_scheduled_seconds': max(0., finish-begin-known), 'voice_absence_established': False})
    for effect in effects:
        observations = []
        for line in references[tracks[0]['source_sha256']]['lines']:
            read = _intersect((line['start_seconds'], line['end_seconds']),
                (effect['source_start_seconds'], effect['source_end_seconds']))
            if read is None: continue
            if effect['kind'] == 'echo':
                nominal = [(effect['start_frame']/RATE+(read[0]-effect['source_start_seconds'])/tracks[0]['tempo_multiplier']+(i+1)*effect['delay_frames']/RATE,
                    effect['start_frame']/RATE+(read[1]-effect['source_start_seconds'])/tracks[0]['tempo_multiplier']+(i+1)*effect['delay_frames']/RATE)
                    for i in range(len(effect['decays']))]
            else:
                nominal = _nominal_scratch(effect, line)
            observations.append({'line_id': line['line_id'], 'read_source_seconds': read[1]-read[0],
                'read_source_interval': read, 'nominal_output_intervals': nominal})
        result['effect_reads'].append({'kind': effect['kind'], 'track_id': effect['track_id'],
            'source_start_seconds': effect['source_start_seconds'], 'source_end_seconds': effect['source_end_seconds'],
            'line_observations': observations, 'perceived_audibility_established': False,
            'mapping_scope': ('nominal_position_centres_not_kernel_support_or_audibility' if effect['kind'] == 'scratch'
                              else 'declared_delayed_line_envelopes_not_audibility')})
    overlaps = []
    for first, a in mapped[tracks[0]['track_id']]:
        for second, b in mapped[tracks[1]['track_id']]:
            overlap = _intersect(a, b)
            if overlap is not None:
                overlaps.append(overlap)
                result['potential_line_overlap']['pairs'].append({'outgoing_line_id': first, 'incoming_line_id': second,
                    'output_start_seconds': overlap[0], 'output_end_seconds': overlap[1]})
    result['potential_line_overlap']['seconds'] = _seconds(overlaps)
    _json(result)
    _, final_stamp = _read(prediction_path, expected_sha256)
    if final_stamp != original_stamp:
        raise ValueError('Frozen prediction physical identity changed during scoring.')
    return result
