"""Finite saved-logit pulse/bar-phase experiment; no model or reference access.

Independent Bernoulli beat/downbeat emissions, uniform bounded-duration Markov
transitions. Group counts are hypotheses, never verified musical beat units.
"""
from array import array
import hashlib
import json
import math

FPS = 50
GROUPS = (2, 3, 4, 6)
PERIODS = tuple(range(14, 55))  # integer50Hz intervals inside original55..215BPM domain
MAX_FRAMES = 1501
MAX_PERIOD_CHANGE = 1
PATHS_PER_STATE = 2
COMPARABLE_LOG_RATIO = math.log(10.0)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def _heads(beat, down):
    if not isinstance(beat, (list, tuple)) or not isinstance(down, (list, tuple)):
        raise ValueError('Two original one-dimensional logit lists required.')
    if len(beat) != len(down) or not 1 <= len(beat) <= MAX_FRAMES:
        raise ValueError('Shared bounded50Hz timeline required.')
    if any(type(v) not in (float, int) or not math.isfinite(v) or abs(v) > 1e6 for v in (*beat, *down)):
        raise ValueError('Finite numeric original logits required.')
    return tuple(map(float, beat)), tuple(map(float, down))


def _log_no_event(value):
    return -max(value, 0.) - math.log1p(math.exp(-abs(value)))


def _enumerate(beat, down, groups, periods, max_change, guard):
    """Two highest-scoring latent paths per state; no beam or positive-peak gate.

    Keep two terminal paths per(group,last interval), across every end phase and
    right-censored endpoint. Exported hypotheses are bounded, not an exhaustive
    posterior and not a claim that absent alternatives have zero probability.
    """
    b, d = _heads(beat, down)
    if (not groups or any(type(x) is not int or not 2 <= x <= 6 for x in groups)
            or tuple(sorted(set(groups))) != tuple(groups)
            or not periods or tuple(sorted(set(periods))) != tuple(periods)
            or any(type(x) is not int or not 2 <= x <= 54 for x in periods)
            or type(max_change) is not int or not 0 <= max_change <= 1):
        raise ValueError('Finite declared state domain required.')
    n, width = len(b), len(periods)
    neighbors = [[j for j, other in enumerate(periods) if abs(other-period) <= max_change] for period in periods]
    baseline = math.fsum(_log_no_event(x) for x in (*b, *d))
    retained = []
    for group in groups:
        guard()
        size = n * width * group * PATHS_PER_STATE
        scores = array('d', [float('-inf')]) * size
        parents = array('h', [-3]) * size
        def index(t, interval_index, phase, rank=0):
            return (((t*width+interval_index)*group+phase)*PATHS_PER_STATE+rank)
        for t in range(n):
            if t % 32 == 0:
                guard()
            for di, period in enumerate(periods):
                previous_time = t-period
                for phase in range(group):
                    emission = b[t] + (d[t] if phase == 0 else 0.)
                    choices = []
                    # Left censor: first event may occur anywhere before one
                    # complete period. Uniform initial group/period/phase/offset.
                    if t < period:
                        prior = -math.log(len(groups))-math.log(width)-math.log(group)-math.log(period)
                        choices.append((prior+emission, -1))
                    if previous_time >= 0:
                        pp = (phase-1) % group
                        for previous_di in neighbors[di]:
                            penalty = math.log(len(neighbors[previous_di]))
                            for rank in range(PATHS_PER_STATE):
                                old = scores[index(previous_time, previous_di, pp, rank)]
                                if math.isfinite(old):
                                    choices.append((old-penalty+emission, previous_di*PATHS_PER_STATE+rank))
                    choices.sort(key=lambda value: (-value[0], value[1]))
                    for rank, (score, parent) in enumerate(choices[:PATHS_PER_STATE]):
                        at = index(t, di, phase, rank)
                        scores[at], parents[at] = score, parent
        for di, period in enumerate(periods):
            ends = []
            for t in range(max(0, n-max(periods)-1), n):
                crossing = sum(t+periods[j] >= n for j in neighbors[di])
                if not crossing:
                    continue
                survival = math.log(crossing/len(neighbors[di]))
                for phase in range(group):
                    for rank in range(PATHS_PER_STATE):
                        score = scores[index(t, di, phase, rank)]
                        if math.isfinite(score):
                            ends.append((score+survival, t, phase, rank))
            ends.sort(key=lambda value: (-value[0], value[1:]))
            for score, end_t, end_phase, end_rank in ends[:PATHS_PER_STATE]:
                t, current_di, phase, rank = end_t, di, end_phase, end_rank
                frames, phases, intervals = [], [], []
                while True:
                    frames.append(t); phases.append(phase)
                    parent = parents[index(t, current_di, phase, rank)]
                    if parent == -1:
                        break
                    if parent < 0:
                        raise RuntimeError('Incomplete decoder backpointer.')
                    step = periods[current_di]
                    intervals.append(step); t -= step; phase = (phase-1) % group
                    current_di, rank = divmod(parent, PATHS_PER_STATE)
                frames.reverse(); phases.reverse(); intervals.reverse()
                if (any(y-x != step for x, y, step in zip(frames, frames[1:], intervals))
                        or any((x+1) % group != y for x, y in zip(phases, phases[1:]))):
                    raise RuntimeError('Decoded pulse/phase path is inconsistent.')
                retained.append({'group_count_hypothesis': group, 'terminal_period_frames': period,
                    'first_phase': phases[0], 'beat_frames': frames,
                    'downbeat_frames': [f for f, p in zip(frames, phases) if p == 0],
                    'pulse_intervals_frames': intervals, 'path_log_likelihood_relative_to_no_events': score,
                    'full_log_likelihood': baseline+score,
                    'nonpositive_beat_logit_event_frames': [f for f in frames if b[f] <= 0],
                    'nonpositive_downbeat_logit_event_frames': [f for f, p in zip(frames, phases) if p == 0 and d[f] <= 0]})
    # Different terminal latent intervals can produce the same event sequence.
    # Preserve those latent explanations, but never count them as distinct clocks.
    unique = {}
    for row in retained:
        key = (row['group_count_hypothesis'], tuple(row['beat_frames']), tuple(row['downbeat_frames']))
        if key not in unique or row['full_log_likelihood'] > unique[key]['full_log_likelihood']:
            unique[key] = row
    result = sorted(unique.values(), key=lambda row: (-row['full_log_likelihood'], row['group_count_hypothesis'],
        row['beat_frames'], row['downbeat_frames'], row['terminal_period_frames']))
    for i, row in enumerate(result):
        row['prediction_id'] = 'hypothesis-'+str(i)
        row['prediction'] = {'beats_seconds': [f/FPS for f in row['beat_frames']],
                             'downbeats_seconds': [f/FPS for f in row['downbeat_frames']]}
        row['log_likelihood_gap_from_primary'] = result[0]['full_log_likelihood']-row['full_log_likelihood']
        row['comparable_retained_likelihood'] = row['log_likelihood_gap_from_primary'] <= COMPARABLE_LOG_RATIO
    guard()
    return result


def decode_saved_logits(beat_logits, downbeat_logits, *, fps, guard):
    """Production-shaped observation fields; derived decoder predictions only."""
    if type(fps) is not int or fps != FPS or not callable(guard):
        raise ValueError('Original50Hz and caller-owned resource/deadline guard required.')
    b, d = _heads(beat_logits, downbeat_logits)
    before = hashlib.sha256(encoded([b, d])).hexdigest()
    candidates = _enumerate(b, d, GROUPS, PERIODS, MAX_PERIOD_CHANGE, guard)
    if not candidates:
        raise ValueError('No complete censored pulse path in the declared domain.')
    result = {'schema': 'saved-logit-joint-pulse-phase-development-v1', 'status': 'unqualified_competing_hypotheses',
        'fps': FPS, 'frame_count': len(b), 'input_logits_sha256': before,
        'primary_for_preregistered_scoring_only': candidates[0]['prediction_id'], 'candidates': candidates,
        'selected_customer_candidate': None, 'musical_beat_unit': 'unknown', 'meter_verified': False,
        'entry_eligible': False, 'render_authorized': False,
        'configuration': {'group_counts': list(GROUPS), 'period_frames': list(PERIODS),
            'maximum_adjacent_period_change_frames': MAX_PERIOD_CHANGE,
            'paths_per_state': PATHS_PER_STATE, 'maximum_exported_paths': len(GROUPS)*len(PERIODS)*2,
            'comparable_log_ratio': COMPARABLE_LOG_RATIO, 'emission_weights': [1, 1],
            'posterior_or_confidence_calibrated': False, 'path_family_exhaustively_exported': False,
            'left_censor': 'uniform first-event offset in0..period-1',
            'right_censor': 'sum uniform next-period mass whose next event is outside original frame extent'}}
    if hashlib.sha256(encoded(_heads(beat_logits, downbeat_logits))).hexdigest() != before:
        raise ValueError('Caller logit inputs changed during decoding.')
    return result
