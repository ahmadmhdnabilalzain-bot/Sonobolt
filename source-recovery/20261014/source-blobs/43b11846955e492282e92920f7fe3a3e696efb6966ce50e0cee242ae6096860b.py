"""Prospective independent finite controls; run only under root's cloud guard."""
import math
from joint_decoder import _enumerate, decode_saved_logits


def brute(beat, down, groups, periods, delta):
    """Enumerate every complete tiny path directly, without DP/backpointers."""
    n = len(beat); paths = []
    def visit(group, frames, phases, last_period, score):
        allowed = [d for d in periods if abs(d-last_period) <= delta]
        outside = [d for d in allowed if frames[-1]+d >= n]
        if outside:
            paths.append((score+math.log(len(outside)/len(allowed)), tuple(frames),
                          tuple(t for t, p in zip(frames, phases) if p == 0), group))
        for step in allowed:
            t = frames[-1]+step
            if t < n:
                phase = (phases[-1]+1) % group
                visit(group, frames+[t], phases+[phase], step,
                    score-math.log(len(allowed))+beat[t]+(down[t] if phase == 0 else 0.))
    for group in groups:
        for period in periods:
            for phase in range(group):
                for t in range(min(period, n)):
                    initial = -math.log(len(groups))-math.log(len(periods))-math.log(group)-math.log(period)
                    visit(group, [t], [phase], period, initial+beat[t]+(down[t] if phase == 0 else 0.))
    return paths


def run_controls(guard):
    passed = []
    b = [0.7, -1.1, 0.2, -0.8, 1.7, -1., -0.3, 0.6, 1.1, -0.4, 0.9, -1.2, 0.3, 0.4]
    d = [1.2, -0.9, -1.3, 0.2, -0.7, -1., 0.4, -0.3, 1.8, -0.1, -0.7, 0.3, 0.6, -0.4]
    expected = brute(b, d, (2, 3), (4, 5), 1)
    maximum = max(x[0] for x in expected)
    result = _enumerate(b, d, (2, 3), (4, 5), 1, guard)
    primary = result[0]
    assert abs(primary['path_log_likelihood_relative_to_no_events']-maximum) <= 1e-12
    assert any(abs(x[0]-maximum) <= 1e-12 and (tuple(primary['beat_frames']), tuple(primary['downbeat_frames']),
        primary['group_count_hypothesis']) == x[1:] for x in expected)
    passed.append('D1_independent_exhaustive_tiny_path_maximum_and_clock')

    b = [-2.]*16; d = [-4.]*16
    b[0] = b[12] = 12.; d[0] = d[8] = 12.
    rows = _enumerate(b, d, (2,), (4,), 0, guard)
    assert rows[0]['beat_frames'] == [0, 4, 8, 12]
    assert rows[0]['downbeat_frames'] == [0, 8]
    assert rows[0]['nonpositive_beat_logit_event_frames'] == [4, 8]
    passed.append('D2_missing_positive_peaks_recovered_by_joint_path')

    b = [12. if i % 4 == 0 else -12. for i in range(16)]; d = [0.]*16
    rows = _enumerate(b, d, (2,), (4,), 0, guard)
    tied = [r for r in rows if r['full_log_likelihood'] == rows[0]['full_log_likelihood']]
    assert {tuple(r['downbeat_frames']) for r in tied} == {(0, 8), (4, 12)}
    assert all(r['comparable_retained_likelihood'] for r in tied)
    passed.append('D3_equal_bar_phases_remain_competing_not_qualified')

    rows = _enumerate([0.3]*40, [-0.7]*40, (2, 3, 4, 6), (4, 5, 6), 1, guard)
    assert {r['group_count_hypothesis'] for r in rows} == {2, 3, 4, 6}
    for r in rows:
        steps = r['pulse_intervals_frames']
        assert all(x in (4, 5, 6) for x in steps) and all(abs(a-b) <= 1 for a,b in zip(steps,steps[1:]))
        assert r['beat_frames'][0] < 6 and r['beat_frames'][-1]+7 >= 40
    passed.append('D4_bounded_local_tempo_changes_and_all_groups_retained')

    for bad in ([float('nan')]*60, [True]*60, [0.]*1502):
        try:
            decode_saved_logits(bad, bad, fps=50, guard=guard)
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid logit domain accepted.')
    b = [0.]*60; d = [0.]*60; called = [False]
    def mutate():
        guard()
        if not called[0]:
            b[0] = 1.; called[0] = True
    try:
        decode_saved_logits(b, d, fps=50, guard=mutate)
    except ValueError as error:
        assert 'changed' in str(error)
    else:
        raise AssertionError('Late caller mutation was accepted.')
    passed.append('D5_invalid_inputs_and_late_input_mutation_refused')
    guard()
    return {'schema': 'joint-decoder-five-software-controls-v1', 'passed': len(passed),
            'case_names': passed, 'audio_calls': 0, 'model_calls': 0}
