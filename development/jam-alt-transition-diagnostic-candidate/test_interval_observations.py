"""Independent hand-calculated source/output timing examples; no gold text."""
from copy import deepcopy
import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_jam_interval_fixture', HERE / 'harness.py')
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)
subject = f.load('_jam_interval_subject', 'scorer_candidate.py')


@pytest.fixture
def media(tmp_path):
    return f.recordings(tmp_path)


def score(tmp_path, plan, reference):
    ref, value = f.prediction(tmp_path, plan)
    original = Path(ref['path']).read_bytes()
    result = subject.score_prediction(ref['path'], expected_sha256=ref['sha256'], reference=reference)
    assert Path(ref['path']).read_bytes() == original
    return result


def event(result, track, kind, line):
    found = [row for row in result['dry_events'] if row['track_id'] == track and row['kind'] == kind]
    assert len(found) == 1
    observations = [row for row in found[0]['line_observations'] if row['line_id'] == line]
    assert len(observations) == 1
    return found[0], observations[0]


def test_known_fixture_passes_genuine_source_geometry_and_control_validator(media, tmp_path):
    for kind in ('bass_exchange', 'cut_exchange', 'echo', 'scratch'):
        plan = f.effect_plan(media, kind) if kind in ('echo', 'scratch') else f.manual_plan(media, kind=kind)
        ref, value = f.prediction(tmp_path, plan)
        assert value['normalized']['target_frames'] == 6 * f.RATE
        assert len(value['normalized']['tracks']) == 2
        assert f.identity(ref['path']) == ref


def test_strict_interior_passage_entry_and_exit_use_original_source_clock(media, tmp_path):
    result = score(tmp_path, f.manual_plan(media), f.reference(media,
        [[('entry', .5, 1.5), ('exit', 5.5, 6.5)], []]))
    start, inside_start = event(result, 'track-001', 'passage_entry', 'entry')
    end, inside_end = event(result, 'track-001', 'passage_exit', 'exit')
    assert (start['output_seconds'], start['source_seconds']) == (0., 1.)
    assert (end['output_seconds'], end['source_seconds']) == (4., 6.)
    for row in (inside_start, inside_end):
        assert row['strict_interior'] is True
        assert row['from_line_start_seconds'] == pytest.approx(.5)
        assert row['to_line_end_seconds'] == pytest.approx(.5)


def test_annotation_edges_are_not_strict_interior_and_distances_stay_signed(media, tmp_path):
    result = score(tmp_path, f.manual_plan(media), f.reference(media,
        [[('edges', 1., 6.), ('later', 2., 3.)], []]))
    _, start = event(result, 'track-001', 'passage_entry', 'edges')
    _, end = event(result, 'track-001', 'passage_exit', 'edges')
    _, outside = event(result, 'track-001', 'passage_entry', 'later')
    assert start['strict_interior'] is end['strict_interior'] is outside['strict_interior'] is False
    assert (start['from_line_start_seconds'], start['to_line_end_seconds']) == (0., 5.)
    assert (end['from_line_start_seconds'], end['to_line_end_seconds']) == (5., 0.)
    assert (outside['from_line_start_seconds'], outside['to_line_end_seconds']) == (-1., 2.)


def test_unequal_playback_rates_map_potential_line_overlap_without_audibility_claim(media, tmp_path):
    # Outgoing [4,5] -> [2.4,3.2]; incoming [.4,1.2] -> [2.5,3.5].
    result = score(tmp_path, f.manual_plan(media), f.reference(media,
        [[('out', 4., 5.)], [('in', .4, 1.2)]]))
    assert result['potential_line_overlap']['seconds'] == pytest.approx(.7)
    pair = result['potential_line_overlap']['pairs'][0]
    assert pair['output_start_seconds'] == pytest.approx(2.5)
    assert pair['output_end_seconds'] == pytest.approx(3.2)
    assert result['potential_line_overlap']['audible_clash_established'] is False
    assert result['artistic_quality_established'] is False


def test_line_overlap_is_clipped_to_short_actual_deck_overlap(media, tmp_path):
    result = score(tmp_path, f.manual_plan(media, short_overlap=True), f.reference(media,
        [[('out', 5.75, 6.25)], [('in', 0., .16)]]))
    assert result['potential_line_overlap']['seconds'] == pytest.approx(.1)
    pair = result['potential_line_overlap']['pairs'][0]
    assert pair['output_start_seconds'] == pytest.approx(3.9)
    assert pair['output_end_seconds'] == pytest.approx(4.)


def test_no_observed_lines_means_unknown_coverage_not_no_vocals(media, tmp_path):
    result = score(tmp_path, f.manual_plan(media), f.reference(media, [[], []]))
    assert result['potential_line_overlap']['seconds'] == 0.
    assert len(result['coverage']) == 2
    for row in result['coverage']:
        assert row['status'] == 'no_observed_lines'
        assert row['unknown_scheduled_seconds'] == pytest.approx(4.)
        assert row['voice_absence_established'] is False
    assert result['evidence_of_artistic_improvement'] is False


@pytest.mark.parametrize('side,line,seconds', [
    ('track-001', ('after-ramp', 5.125, 5.75), .5),
    ('track-002', ('before-ramp', .2, .4), .25),
])
def test_cut_zero_gain_covers_suppressed_overlap_beyond_the_ten_ms_ramp(media, tmp_path, side, line, seconds):
    rows = [[line], []] if side == 'track-001' else [[], [line]]
    result = score(tmp_path, f.manual_plan(media, kind='cut_exchange'), f.reference(media, rows))
    affected = [row for row in result['zero_gain_exposures'] if row['track_id'] == side and row['line_id'] == line[0]]
    assert len(affected) == 1 and affected[0]['output_seconds'] == pytest.approx(seconds)
    assert 'cut_exchange' in affected[0]['causes']


def test_cut_ramp_events_inside_line_are_distinct_from_passage_exit(media, tmp_path):
    result = score(tmp_path, f.manual_plan(media, kind='cut_exchange'),
        f.reference(media, [[('crosses-cut', 4.7, 4.8)], []]))
    start, inside = event(result, 'track-001', 'cut_ramp_start', 'crosses-cut')
    end, end_inside = event(result, 'track-001', 'cut_ramp_end', 'crosses-cut')
    _, dry_end = event(result, 'track-001', 'passage_exit', 'crosses-cut')
    assert start['output_seconds'] == 3.
    assert end['output_seconds'] == pytest.approx(3 + 440 / f.RATE)
    assert inside['strict_interior'] is end_inside['strict_interior'] is True
    assert dry_end['strict_interior'] is False


def test_echo_read_and_delayed_line_returns_are_not_reported_as_dry_cuts(media, tmp_path):
    result = score(tmp_path, f.effect_plan(media, 'echo'),
        f.reference(media, [[('read', 4.1875, 4.3125)], []]))
    assert not any(row['kind'].startswith('cut_') for row in result['dry_events'])
    effect = result['effect_reads'][0]
    assert effect['kind'] == 'echo'
    line = effect['line_observations'][0]
    assert line['line_id'] == 'read' and line['read_source_seconds'] == pytest.approx(.125)
    assert len(line['nominal_output_intervals']) == 2
    for actual, expected in zip(line['nominal_output_intervals'], [(2.8, 2.9), (3.05, 3.15)]):
        assert actual == pytest.approx(expected)
    assert effect['perceived_audibility_established'] is False


def test_scratch_reverse_trajectory_and_dry_duck_are_separate_observations(media, tmp_path):
    result = score(tmp_path, f.effect_plan(media, 'scratch'),
        f.reference(media, [[('remap', 3.75, 4.), ('duck', 4.5, 4.625)], []]))
    effect = result['effect_reads'][0]
    observed = next(row for row in effect['line_observations'] if row['line_id'] == 'remap')
    intervals = observed['nominal_output_intervals']
    middle, last = (f.RATE - 1) // 2, f.RATE - 1
    # The chosen original-source band is 20%-40% of 44100 prepared frames.
    expected = [(2.5 + middle / f.RATE * (8820 / last), 2.5 + middle / f.RATE * (17640 / last)),
        (2.5 + (middle + (last - middle) * (1 - 17640 / last)) / f.RATE,
         2.5 + (middle + (last - middle) * (1 - 8820 / last)) / f.RATE)]
    assert len(intervals) == 2
    for actual, wanted in zip(intervals, expected):
        assert actual == pytest.approx(wanted)
    exposure = next(row for row in result['zero_gain_exposures'] if row['line_id'] == 'duck')
    assert exposure['output_seconds'] == pytest.approx(.1)
    assert 'scratch_dry_duck' in exposure['causes']
    assert effect['mapping_scope'] == 'nominal_position_centres_not_kernel_support_or_audibility'


def test_changed_frozen_prediction_cannot_be_scored_under_original_authority(media, tmp_path):
    ref, _ = f.prediction(tmp_path, f.manual_plan(media))
    Path(ref['path']).write_bytes(Path(ref['path']).read_bytes() + b' ')
    with pytest.raises(ValueError, match='[Ii]dentity|[Hh]ash|[Cc]hanged|[Aa]uthority'):
        subject.score_prediction(ref['path'], expected_sha256=ref['sha256'],
            reference=f.reference(media, [[], []]))


def test_reference_for_different_recording_cannot_be_scored(media, tmp_path):
    ref, _ = f.prediction(tmp_path, f.manual_plan(media))
    reference = f.reference(media, [[('line', 1., 2.)], []])
    reference['sources'][0]['source_sha256'] = 'f' * 64
    with pytest.raises(ValueError, match='[Ss]ource|[Rr]eference|[Rr]ecording'):
        subject.score_prediction(ref['path'], expected_sha256=ref['sha256'], reference=reference)


def test_nonfinite_reference_interval_is_rejected(media, tmp_path):
    ref, _ = f.prediction(tmp_path, f.manual_plan(media))
    reference = f.reference(media, [[('line', 1., 2.)], []])
    reference['sources'][0]['lines'][0]['end_seconds'] = float('nan')
    with pytest.raises(ValueError):
        subject.score_prediction(ref['path'], expected_sha256=ref['sha256'], reference=reference)
