"""Eight prospective technical-location controls, never musical qualification.

The PCM constructors below are independently composed synthetic controls. The
observer receives only PCM and unchanged coarse report coordinates/BPM. Known
envelope centers enter the scorer only after original observation publication.
The future guarded pytest invocation is the only place target imports/numerics
occur; authoring this file does not execute any control.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
from itertools import product
import json
import os
from pathlib import Path
import stat
import sys
from types import ModuleType, SimpleNamespace
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'src/djai/__init__.py').is_file())
RATE = 44100
CONSTRUCTED_SECONDS = 8
# Prospective F2 recipe, frozen before any generation: odd441-frame triangle,
# amplitude .6 at5kHz,87/89BPM,330/550Hz carriers .08, pickup37ms, stereo .97.
HOLDOUT_RECIPE = {'bpms': (87, 89), 'carriers': (330, 550),
                  'pickup': Fraction(37, 1000), 'width': 441,
                  'burst_hz': 5000, 'burst_amplitude': .6,
                  'carrier_amplitude': .08, 'right_gain': .97}


def _encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode()


def _physical(path):
    s = path.lstat()
    assert path.is_absolute() and path.resolve() == path and not path.is_symlink()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    parents = []
    for parent in path.parents:
        p = parent.lstat()
        assert stat.S_ISDIR(p.st_mode) and not parent.is_symlink() and parent.resolve() == parent
        parents.append((str(parent), p.st_dev, p.st_ino, p.st_mode))
    return ((s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
             s.st_mtime_ns, s.st_ctime_ns), tuple(parents))


@pytest.fixture(scope='module')
def subjects():
    held = {}

    def retain(path, expected=None):
        before = _physical(path)
        data = path.read_bytes()
        assert _physical(path) == before
        if expected is not None:
            assert (len(data), hashlib.sha256(data).hexdigest()) == (expected['bytes'], expected['sha256'])
        if path in held:
            assert held[path] == (before, data)
        held[path] = (before, data)
        return data

    origin = json.loads(retain(HERE / 'SOURCE-ORIGIN.json'))
    for name, row in origin['files'].items():
        assert row['path'] == name and not Path(name).is_absolute() and '..' not in Path(name).parts
        retain(ROOT / name, row)
    sources = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    tests = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    assert sources == origin['production_source_members'] and len(sources) == 114
    assert tests == origin['permanent_test_members'] and len(tests) == 125
    assert all(name in origin['files'] for name in sources + tests)
    assert all((HERE / name).relative_to(ROOT).as_posix() in origin['files']
               for name in ('fine_phase.py', 'observe_originals.py', 'authority.py', 'test_fine_phase.py'))
    prefix = '_fine_phase_controls_' + uuid.uuid4().hex
    package = ModuleType(prefix)
    package.__path__ = [str(HERE)]
    sys.modules[prefix] = package

    def load(name):
        spec = importlib.util.spec_from_file_location(prefix + '.' + name, HERE / (name + '.py'))
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    try:
        import numpy as np
        yield SimpleNamespace(core=load('fine_phase'), measure=load('observe_originals'), np=np)
    finally:
        for name in list(sys.modules):
            if name == prefix or name.startswith(prefix + '.'):
                sys.modules.pop(name, None)
        for path, (before, data) in held.items():
            assert _physical(path) == before and path.read_bytes() == data and _physical(path) == before
        assert sources == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
        assert tests == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))


def _constructed(np, bpm, carrier, *, triangle=False, pickup=Fraction(1, 5), amplitudes=None):
    frames = CONSTRUCTED_SECONDS * RATE
    t = np.arange(frames, dtype=np.float64) / RATE
    mono = .08 * np.sin(2 * np.pi * carrier * t)
    width = HOLDOUT_RECIPE['width'] if triangle else 220
    local = np.arange(width, dtype=np.float64) / RATE
    if triangle:
        half = (width - 1) // 2
        envelope = 1 - np.abs(np.arange(width, dtype=np.float64) - half) / half
    else:
        envelope = np.hanning(width)
    known_centers = []
    starts = []
    beat = 0
    while True:
        start = round((pickup + Fraction(beat * 60, bpm)) * RATE)
        if start + width >= frames - 2048:
            break
        amplitude = .6 if amplitudes is None else amplitudes[beat % len(amplitudes)]
        mono[start:start + width] += amplitude * np.sin(2 * np.pi * 5000 * local) * envelope
        starts.append(start)
        known_centers.append(Fraction(2 * start + width - 1, 2))
        beat += 1
    # Report quantization is an explicit controlled input, never a correction.
    reported = [float(Fraction(round(Fraction(start, 1024)) * 1024, RATE)) for start in starts]
    return np.column_stack((mono, mono * .97)), reported, tuple(known_centers)


def _save_pair_before_scoring(subjects, tmp_path, observations):
    assert len(observations) == 2
    a = subjects.measure.a
    originals = [_encoded(value) for value in observations]
    saved = [a.publish(tmp_path / ('observation-' + uuid.uuid4().hex + '.json'), value)
             for value in observations]
    assert len({row['path'] for row in saved}) == 2
    for row, original in zip(saved, originals):
        frozen, _ = a.read(row)
        assert _encoded(frozen) == original
    a.verify(saved)
    return saved


def _save_then_score(subjects, tmp_path, observation, known_centers, saved):
    a = subjects.measure.a
    frozen, original = a.read(saved)
    assert _encoded(frozen) == _encoded(observation)
    # Labels first enter here, after durable original observation readback.
    assert len(frozen['events']) == len(known_centers)
    assert frozen['reported_event_count'] == len(known_centers)
    rows = []
    for index, (event, center) in enumerate(zip(frozen['events'], known_centers)):
        assert event['index'] == index
        assert event['status'] == 'narrow_location_observation'
        location = Fraction(*event['descriptive_midpoint'])
        error = abs(location - center)
        rows.append({'index': index, 'absolute_error_frames': [error.numerator, error.denominator]})
        assert error <= 44
        assert event['location_interval'][1] - event['location_interval'][0] <= 44
        assert len(event['scales']) == 3
        assert all(scale['candidates'] for scale in event['scales'])
    a.prove(original)
    a.publish(tmp_path / ('score-' + uuid.uuid4().hex + '.json'), {
        'observation_reference': original, 'scored_all_rows': rows,
        'denominator': len(known_centers), 'musical_accuracy_claim': False})
    assert frozen['complete_ordered_narrow_locations'] is True
    assert frozen['clock_activation'] is False
    assert frozen['beat_truth'] == frozen['metrical_unit'] == frozen['phrase'] == 'unknown'
    assert frozen['phase_precision_validated'] is False
    assert frozen['localization_intervals_are_calibrated_error_bounds'] is False
    return frozen


def _scales(subjects, values, first_frame=2000):
    return [{'window_frames': w, **subjects.core.plateau_candidates(values, first_frame=first_frame)}
            for w in (45, 89, 177)]


def _endpoint(excess, center, *, status='narrow_location_observation'):
    return {'status': status, 'neighborhood': [center - 1024, center + 1024],
            'scales': [{'window_frames': w, 'maximum_admitted_excess': d}
                       for w, d in zip((45, 89, 177), excess)]}


def _controlled_records(subjects, tmp_path, name):
    folder = tmp_path / name
    folder.mkdir()
    a = subjects.measure.a
    records = []
    for i in range(2):
        source = folder / f'controlled-decoder-input-{i}.bin'
        source.write_bytes(b'explicit TEST decoder boundary; not a WAV;' + bytes([i]))
        source_ref = a.reference(source)
        report = a.publish(folder / f'controlled-report-{i}.json', {
            'source': {'sha256': source_ref['sha256']},
            'analysis': {'rhythm': {'status': 'estimated', 'bpm': 90 + 2 * i,
                                     'beats_seconds': [.2, .9, 1.6]}}})
        records.append({'source_reference': source_ref, 'report_reference': report})
    return records, folder


def test_F1_constructed_sharp_pulses_freeze_before_known_center_score(subjects, tmp_path):
    cases = []
    observations = []
    for bpm, carrier in ((90, 440), (92, 660)):
        pcm, reported, centers = _constructed(subjects.np, bpm, carrier)
        original_pcm = pcm.copy()
        original_report = tuple(reported)
        observation = subjects.core.observe_pcm(pcm, reported_seconds=reported, reported_bpm=bpm)
        cases.append((bpm, pcm, reported, centers, original_pcm, original_report))
        observations.append(observation)
    saved = _save_pair_before_scoring(subjects, tmp_path, observations)
    for case, observation, row in zip(cases, observations, saved):
        bpm, pcm, reported, centers, original_pcm, original_report = case
        frozen = _save_then_score(subjects, tmp_path, observation, centers, row)
        assert subjects.np.array_equal(pcm, original_pcm)
        assert tuple(reported) == original_report
        assert frozen['reported_bpm_unchanged'] == bpm
        assert len(frozen['midpoints']) == len(reported) - 1
        assert [e['reported_seconds'] for e in frozen['events']] == reported
        subjects.measure.a.verify(saved)


def test_F2_declared_triangular_holdout_uses_identical_observer_and_metric(subjects, tmp_path):
    assert HOLDOUT_RECIPE == {'bpms': (87, 89), 'carriers': (330, 550),
        'pickup': Fraction(37, 1000), 'width': 441, 'burst_hz': 5000,
        'burst_amplitude': .6, 'carrier_amplitude': .08, 'right_gain': .97}
    cases = []
    observations = []
    for bpm, carrier in zip(HOLDOUT_RECIPE['bpms'], HOLDOUT_RECIPE['carriers']):
        pcm, reported, centers = _constructed(subjects.np, bpm, carrier, triangle=True,
                                              pickup=HOLDOUT_RECIPE['pickup'])
        observed = subjects.core.observe_pcm(pcm, reported_seconds=reported, reported_bpm=bpm)
        cases.append((bpm, reported, centers))
        observations.append(observed)
    saved = _save_pair_before_scoring(subjects, tmp_path, observations)
    for case, observed, row in zip(cases, observations, saved):
        bpm, reported, centers = case
        frozen = _save_then_score(subjects, tmp_path, observed, centers, row)
        assert frozen['reported_bpm_unchanged'] == bpm
        assert frozen['reported_event_count'] == len(reported)
        assert frozen['native_frames'] == CONSTRUCTED_SECONDS * RATE
        subjects.measure.a.verify(saved)


def test_F3_channel_power_polarity_swap_and_common_gain_keep_candidates(subjects):
    np = subjects.np
    pcm = np.zeros((9000, 2), dtype=np.float64)
    pcm[3999:4002, 0] = [1, 2, 1]
    pcm[3999:4002, 1] = [-1, -2, -1]
    original = subjects.core.observe_pcm(pcm, reported_seconds=[4000 / RATE], reported_bpm=90)
    for changed in (pcm[:, ::-1].copy(), -pcm, pcm * 2):
        result = subjects.core.observe_pcm(changed, reported_seconds=[4000 / RATE], reported_bpm=90)
        scale = 4 if np.array_equal(changed, pcm * 2) else 1
        assert result['events'][0]['location_interval'] == original['events'][0]['location_interval']
        for old, new in zip(original['events'][0]['scales'], result['events'][0]['scales']):
            assert len(old['candidates']) == len(new['candidates'])
            for a, b in zip(old['candidates'], new['candidates']):
                assert {k: a[k] for k in ('first_frame', 'last_frame', 'admitted', 'retained', 'rejection')} == {
                    k: b[k] for k in ('first_frame', 'last_frame', 'admitted', 'retained', 'rejection')}
                assert b['peak_power'] == a['peak_power'] * scale
                assert b['baseline_power'] == a['baseline_power'] * scale
                assert b['absolute_excess'] == a['absolute_excess'] * scale
                assert b['normalized_prominence'] == a['normalized_prominence']
        assert result['clock_activation'] is False
    assert np.all(np.mean(pcm, axis=1) == 0) and original['events'][0]['scales'][0]['maximum_admitted_excess'] > 0


def test_F4_all_plateaus_ties_and_global_width_limits_remain_visible(subjects):
    np = subjects.np
    for width, expected in ((44, 'narrow_location_observation'), (45, 'broad_location_unknown'),
                            (600, 'broad_location_unknown')):
        values = np.zeros(800, dtype=np.float64)
        values[50] = values[50 + width] = 10
        scales = _scales(subjects, values)
        result = subjects.core.summarize_scales(scales)
        assert result['status'] == expected
        assert result['location_interval'] == [2050, 2050 + width]
        assert result['plateau_counts'] == [2, 2, 2]
        assert result['unique_physical_attack'] == 'unknown'
        assert result['calibrated_error_bound'] is False
        assert all(len([r for r in s['candidates'] if r['retained']]) == 2 for s in scales)
    rows = subjects.core.plateau_candidates([7, 7, 0, 9, 9, 9, 0, 7, 7], first_frame=100)['candidates']
    edge = [r for r in rows if r['first_frame'] == 100 or r['last_frame'] == 108]
    assert len(edge) == 2 and all(not r['admitted'] and not r['retained'] for r in edge)
    assert all(r['rejection'] == 'no_two_in_neighborhood_lower_neighbors' for r in edge)
    maximum = next(r for r in rows if r['first_frame'] == 103)
    assert maximum['last_frame'] == 105 and maximum['two_sided_strict_maximum'] is True
    assert maximum['left_power'] < maximum['peak_power'] and maximum['right_power'] < maximum['peak_power']


def test_F5_saturation_boundaries_missing_and_nonfinite_never_earn_truth(subjects):
    core, np = subjects.core, subjects.np
    ranked = core.plateau_candidates([0, 1, 0, 0, 10, 0, 0], first_frame=0)
    maxima = [r for r in ranked['candidates'] if r['admitted']]
    assert ranked['baseline_power'] == 0 and [r['normalized_prominence'] for r in maxima] == [1, 1]
    assert [r['retained'] for r in maxima] == [False, True]
    assert maxima[0]['rejection'] == 'below_fixed_top_absolute_excess'
    pcm = np.zeros((8000, 2), dtype=np.float64)
    prepared = core.prepare_power(pcm)
    for center in (1112, len(pcm) - 1113):
        assert core.observe_neighborhood(prepared, center)['status'] == 'source_boundary_touch_unknown'
    for center in (1111, len(pcm) - 1112):
        assert core.observe_neighborhood(prepared, center)['status'] == 'source_support_outside_unknown'
    silent = core.observe_pcm(pcm, reported_seconds=[2000 / RATE, 5000 / RATE], reported_bpm=90)
    assert len(silent['events']) == 2 and all(e['status'] == 'missing_scale_candidates_unknown' for e in silent['events'])
    assert silent['complete_ordered_narrow_locations'] is False
    for bad in (float('nan'), float('inf'), 1e308):
        damaged = pcm.copy(); damaged[2000, 0] = bad
        assert core.observe_neighborhood(core.prepare_power(damaged), 3000)['status'] == 'nonfinite_source_power_unknown'
    t = np.arange(len(pcm)) / RATE
    carrier = np.column_stack((.08 * np.sin(2 * np.pi * 440 * t), .08 * np.sin(2 * np.pi * 440 * t)))
    sustained = core.observe_pcm(carrier, reported_seconds=[2000 / RATE, 5000 / RATE], reported_bpm=90)
    assert sustained['clock_activation'] is False and sustained['beat_truth'] == 'unknown'
    assert sustained['complete_ordered_narrow_locations'] is False
    assert all(e['status'] != 'narrow_location_observation' for e in sustained['events'])
    with pytest.raises(ValueError, match='native44100'):
        core.observe_pcm(pcm, reported_seconds=[.1], reported_bpm=90, sample_rate_hz=22050)


def test_F6_fixed_midpoint_comparison_preserves_alias_and_unknown_scope(subjects):
    core = subjects.core
    left, right = _endpoint((10, 10, 10), 3000), _endpoint((20, 20, 20), 10000)
    midpoint = _endpoint((9, 8, None), 6500, status='broad_location_unknown')
    exact = core.midpoint_comparison(left, right, midpoint)
    assert exact['status'] == 'compared_fixed_energy_rule'
    assert [r['comparable'] for r in exact['scales']] == [True, False, False]
    assert exact['possible_subdivision_warning'] is True
    assert exact['scales'][0]['midpoint_to_weaker_ratio'] == .9
    assert exact['scales'][2]['no_candidate_is_not_absence'] is True
    gain_left, gain_right, gain_midpoint = deepcopy(left), deepcopy(right), deepcopy(midpoint)
    for endpoint in (gain_left, gain_right, gain_midpoint):
        for scale in endpoint['scales']:
            if scale['maximum_admitted_excess'] is not None:
                scale['maximum_admitted_excess'] *= 4
    gain_comparison = core.midpoint_comparison(gain_left, gain_right, gain_midpoint)
    assert [r['comparable'] for r in gain_comparison['scales']] == [True, False, False]
    assert gain_comparison['possible_subdivision_warning'] is True
    for changed in (deepcopy(left), deepcopy(right)):
        changed['status'] = 'missing_scale_candidates_unknown'
        assert core.midpoint_comparison(changed, right, midpoint)['status'] == 'comparison_unknown'
    touching = deepcopy(midpoint); touching['neighborhood'] = [4024, 6072]
    assert core.midpoint_comparison(left, right, touching)['reason'] == 'inclusive_neighborhood_overlap'
    unavailable = deepcopy(midpoint); unavailable['scales'] = []
    assert core.midpoint_comparison(left, right, unavailable)['reason'] == 'unavailable_midpoint_support'
    for reported_stride, bpm in ((2, 45), (1, 90)):
        pcm, reported, _ = _constructed(subjects.np, 90, 440, amplitudes=(.6, .2))
        report = reported[::reported_stride]
        observed = core.observe_pcm(pcm, reported_seconds=report, reported_bpm=bpm)
        assert len(observed['events']) == len(report) and observed['reported_bpm_unchanged'] == bpm
        assert observed['clock_activation'] is False and observed['metrical_unit'] == 'unknown'
        assert all(m['comparison']['alias_absence_proved'] is False for m in observed['midpoints'])
    pcm, reported, _ = _constructed(subjects.np, 90, 440)
    half_observation = core.observe_pcm(pcm, reported_seconds=reported[::2], reported_bpm=45)
    assert not half_observation['complete_ordered_narrow_locations'] or any(
        row['comparison']['possible_subdivision_warning'] is True for row in half_observation['midpoints'])
    assert half_observation['metrical_unit'] == 'unknown' and half_observation['clock_activation'] is False
    doubled = sorted(reported + [(a + b) / 2 for a, b in zip(reported, reported[1:])])
    double_observation = core.observe_pcm(pcm, reported_seconds=doubled, reported_bpm=180)
    assert double_observation['reported_event_count'] == len(doubled)
    assert any(e['status'] != 'narrow_location_observation' for e in double_observation['events'])
    assert double_observation['metrical_unit'] == 'unknown' and double_observation['clock_activation'] is False


def test_F7_full_interval_corners_reject_midpoint_feasibility_false_pass(subjects):
    for intervals, gaps in (([[0, 1], [1000, 1001], [2000, 2001]], [1000, 1000]),
                            ([[0, 44], [1000, 1044], [2000, 2044]], [1000, 1000]),
                            ([[0, 0], [1000, 1000], [2100, 2100]], [1000, 1000])):
        original_intervals, original_gaps = deepcopy(intervals), list(gaps)
        actual = subjects.core.interval_rate_envelope(intervals, gaps)
        safe = True
        for i, gap in enumerate(gaps):
            speeds = [Fraction(b - a, gap) for a, b in product(intervals[i], intervals[i + 1])]
            assert actual['speed_ranges'][i] == {'minimum': [min(speeds).numerator, min(speeds).denominator],
                'maximum': [max(speeds).numerator, max(speeds).denominator]}
            safe &= min(speeds) >= Fraction(19, 20) and max(speeds) <= Fraction(21, 20)
        for i in range(len(intervals) - 2):
            corners = [(abs(Fraction(c - b, gaps[i + 1]) - Fraction(b - a, gaps[i])), (a, b, c))
                       for a, b, c in product(*intervals[i:i + 3])]
            maximum, corner = max(corners)
            assert Fraction(*actual['adjacent_jump_bounds'][i]['maximum_absolute']) == maximum
            assert actual['adjacent_jump_bounds'][i]['endpoint_corner'] == list(corner)
            safe &= maximum <= Fraction(1, 200)
        assert actual['constraint_status'] == ('all_interval_points_within_declared_bounds' if safe else 'counterexample')
        assert actual['clock_activation'] is False and actual['true_event_error_bounds_proved'] is False
        assert intervals == original_intervals and gaps == original_gaps
    false_pass = [[0, 44], [1000, 1044], [2000, 2044]]
    centers = [Fraction(a + b, 2) for a, b in false_pass]
    assert centers[1] - centers[0] == centers[2] - centers[1] == 1000
    assert subjects.core.interval_rate_envelope(false_pass, [1000, 1000])['constraint_status'] == 'counterexample'
    assert subjects.core.interval_rate_envelope([[0, 10], [10, 20]], [10])['constraint_status'] == 'overlap_unknown'


def test_F8_original_authority_reference_barrier_and_owned_retraction(subjects, tmp_path, monkeypatch):
    measure, a, np = subjects.measure, subjects.measure.a, subjects.np
    records, folder = _controlled_records(subjects, tmp_path, 'before-reference')
    attempted = []

    def early_decoder(path, gate):
        attempted.append(path)
        gate.read(lambda index: pytest.fail('Reference body became reachable before both observations froze.'))

    with pytest.raises(ValueError, match='precedes the complete observation freeze'):
        measure.collect_pair(records, folder / 'observed', _decoder=early_decoder)
    assert len(attempted) == 1 and not (folder / 'observed/result.json').exists()

    def controlled_decoder(path, gate):
        assert not gate._open and gate._index is None
        pcm = np.zeros((100000, 2), dtype=np.float64)
        pcm[8800:8803, :] = 1
        return pcm

    records, folder = _controlled_records(subjects, tmp_path, 'complete')
    original_records = _encoded(records)
    reached = []

    def score(gate):
        def read_labels(index):
            frozen, _ = a.read(index)
            assert frozen['sources'] == 2 and frozen['status'] == 'observations_saved_before_reference'
            assert len(frozen['source_observations']) == 2
            for ref in frozen['source_observations']:
                source, _ = a.read(ref)
                assert len(source['event_references']) == 3 and len(source['midpoint_references']) == 2
                for child in source['event_references'] + source['midpoint_references']:
                    a.read(child)
            reached.append('all_saved_before_labels')
            return {'explicit_TEST_scorer': True, 'all_three_rows_per_source_in_denominator': True}
        return gate.read(read_labels)

    complete = measure.collect_pair(records, folder / 'observed', _decoder=controlled_decoder, score_after_freeze=score)
    value, _ = a.read(complete)
    assert reached == ['all_saved_before_labels'] and _encoded(records) == original_records
    assert value['status'] == 'measurement_complete' and value['clock_activation'] is False
    assert value['metrical_unit'] == 'unknown' and value['phase_accuracy_claim'] is False

    # Actual default SoundFile decoder, original native geometry and block/EOF
    # path; no controlled decoder argument and no canonical-schema claim.
    import soundfile as sf
    native_folder = tmp_path / 'actual-native-default'
    native_folder.mkdir()
    native_records = []
    for index in range(2):
        original_pcm = np.zeros((100000, 2), dtype=np.float64)
        original_pcm[8800:8803, 0] = 1
        original_pcm[8800:8803, 1] = -.5
        path = native_folder / f'actual-native-{index}.wav'
        sf.write(path, original_pcm, RATE, subtype='FLOAT')
        source_ref = a.reference(path)
        with sf.SoundFile(path) as header:
            assert (header.frames, header.samplerate, header.channels, header.subtype) == (100000, RATE, 2, 'FLOAT')
        decoded = measure.native_decode(path, measure.ReferenceGate())
        assert decoded.shape == original_pcm.shape and np.array_equal(decoded, original_pcm)
        report_ref = a.publish(native_folder / f'actual-native-report-{index}.json', {
            'source': {'sha256': source_ref['sha256']},
            'analysis': {'rhythm': {'status': 'estimated', 'bpm': 90 + index * 2,
                                     'beats_seconds': [.2, .9, 1.6]}}})
        native_records.append({'source_reference': source_ref, 'report_reference': report_ref})
    native_result = measure.collect_pair(native_records, native_folder / 'observed')
    native_complete, _ = a.read(native_result)
    native_index, _ = a.read(native_complete['observation_reference'])
    assert len(native_index['source_observations']) == 2 and native_index['all_events_and_midpoints_retained'] is True
    for row, record in zip(native_index['source_observations'], native_records):
        summary, _ = a.read(row)
        assert summary['native_frames'] == 100000 and summary['channels'] == 2 and summary['sample_rate_hz'] == RATE
        assert len(summary['event_references']) == 3 and len(summary['midpoint_references']) == 2
        a.prove(record['source_reference'])
    assert native_complete['clock_activation'] is False and native_complete['phase_accuracy_claim'] is False

    # Disclosed SoundFile-boundary fault controls: delegate genuine original
    # reads, then corrupt only the returned block or EOF shape. These are not
    # claims about a naturally corrupt decoder or a production WAV failure.
    genuine_soundfile = sf.SoundFile
    for failure in ('short_block', 'extra_after_eof'):
        read_calls = []

        class ControlledReadBoundary:
            def __init__(self, *args, **kwargs):
                self.original = genuine_soundfile(*args, **kwargs)

            def __enter__(self):
                self.original.__enter__()
                return self

            def __exit__(self, *args):
                return self.original.__exit__(*args)

            def __getattr__(self, name):
                return getattr(self.original, name)

            def read(self, *args, **kwargs):
                block = self.original.read(*args, **kwargs)
                read_calls.append((kwargs['frames'], block.shape))
                if failure == 'short_block' and len(read_calls) == 1:
                    assert block.shape == (65536, 2)
                    return block[:-1]
                if failure == 'extra_after_eof' and block.shape == (0, 2):
                    return np.zeros((1, 2), dtype=np.float64)
                return block

        with monkeypatch.context() as boundary:
            boundary.setattr(sf, 'SoundFile', ControlledReadBoundary)
            reason = 'ended before its declared frame count' if failure == 'short_block' else 'exceeds its declared frame count'
            with pytest.raises(ValueError, match=reason):
                measure.native_decode(Path(native_records[0]['source_reference']['path']), measure.ReferenceGate())
        assert [n for n, shape in read_calls] == ([65536] if failure == 'short_block' else [65536, 34464, 1])
        for record in native_records:
            a.prove(record['source_reference'])

    for mutation in ('source', 'report', 'foreign_result'):
        records, folder = _controlled_records(subjects, tmp_path, mutation)
        touched = []
        foreign = b'Independent replacement; never this publication owner.'

        def after_publication(result):
            assert Path(result['path']).is_file()
            a.prove(result)
            touched.append('complete_publication_reached')
            if mutation == 'foreign_result':
                replacement = folder / 'independent-result.json'
                replacement.write_bytes(foreign)
                os.replace(replacement, result['path'])
            reference = records[0]['report_reference' if mutation == 'report' else 'source_reference']
            with Path(reference['path']).open('ab') as stream:
                stream.write(b'late original authority mutation')

        with pytest.raises(ValueError, match='Original transport bytes changed'):
            measure.collect_pair(records, folder / 'observed', _decoder=controlled_decoder,
                                 publication_observer=after_publication)
        assert touched == ['complete_publication_reached']
        result_path = folder / 'observed/result.json'
        if mutation == 'foreign_result':
            assert result_path.read_bytes() == foreign
        else:
            assert not result_path.exists()

    # A malicious observer cannot redefine original completion authority by
    # rewriting its received reference to an independently replaced inode.
    records, folder = _controlled_records(subjects, tmp_path, 'observer-reference-rebaseline')
    source_buffers = [Path(r['source_reference']['path']).read_bytes() for r in records]
    forged_reached = []
    foreign = a.encoded({'independent_result_owner': True, 'status': 'not_this_measurement'})

    def replace_and_rewrite_observer_reference(result):
        a.prove(result)
        replacement = folder / 'separate-inode.json'
        replacement.write_bytes(foreign)
        os.replace(replacement, result['path'])
        changed = a.reference(Path(result['path']))
        result.clear()
        result.update(changed)
        a.prove(result)
        forged_reached.append('foreign_result_and_observer_reference_replaced')

    with pytest.raises(ValueError, match='Original transport bytes changed'):
        measure.collect_pair(records, folder / 'observed', _decoder=controlled_decoder,
                             publication_observer=replace_and_rewrite_observer_reference)
    assert forged_reached == ['foreign_result_and_observer_reference_replaced']
    assert (folder / 'observed/result.json').read_bytes() == foreign
    assert [Path(r['source_reference']['path']).read_bytes() for r in records] == source_buffers
    for record in records:
        a.prove(record['source_reference'])
