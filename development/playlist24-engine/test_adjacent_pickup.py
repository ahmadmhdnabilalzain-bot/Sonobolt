"""Source-position pickup preservation controls; execute only in cloud CI."""
import copy
from types import SimpleNamespace

import numpy as np
import pytest

import test_local_grid as G


def fixture():
    runner = G.load('runner')
    local = G.load('local_grid')
    report, frames, *_ = G.synthetic([4] * 12)
    grid = runner.grid_from_rhythm(report, 'a' * 64, frames, 8000, grid_policy='local_observed')
    vocals = np.zeros((frames, 2), np.float32)
    # Two low-occupancy first bars prevent an earlier four-bar candidate.
    # Activity at7.8s is still part of the existing6..8s source bar.
    vocals[62400:64800] = .125
    vocals[80000:144000] = .125
    return runner, local, grid, vocals


def test_public_selector_preserves_adjacent_activity_and_rechecks_same_guard(monkeypatch):
    runner, local, grid, vocals = fixture()
    original_grid, original_pcm = copy.deepcopy(grid), vocals.tobytes()
    assert type(grid['invented_or_projected_anchors']) is int
    assert grid['invented_or_projected_anchors'] == 0
    calls = []
    def guard(active, supplied_grid, **kwargs):
        result = local.earlier_sustained_voice(active, supplied_grid, **kwargs)
        calls.append((kwargs['selected_onset_frame'], copy.deepcopy(result)))
        return result
    monkeypatch.setattr(runner, 'load_local_grid', lambda: SimpleNamespace(earlier_sustained_voice=guard))
    with monkeypatch.context() as scoped:
        scoped.setattr(runner, 'load_local_grid', lambda: SimpleNamespace(
            earlier_sustained_voice=lambda *args, **kwargs: {'status': 'no_earlier_sustained_activity_found'}))
        unguarded = runner.select_vocal_cue(vocals, grid, 8000)
    assert unguarded['cue_source_frame'] == unguarded['onset_frame'] == 64000
    assert unguarded['previous_bar_frame'] == 48000 and unguarded['pickup_frames'] == 0
    result = runner.select_vocal_cue(vocals, grid, 8000)
    assert calls[0][0] == 64000
    assert calls[0][1]['status'] == 'earlier_sustained_activity_estimated'
    assert calls[0][1]['onset_frame'] == 62400
    assert calls[1][0] == 62400 and calls[1][1]['status'] == 'no_earlier_sustained_activity_found'
    assert len(calls) == 2
    assert result['cue_source_frame'] == unguarded['cue_source_frame']
    assert result['onset_frame'] == 62400 and result['pickup_frames'] == 1600
    assert result['previous_bar_frame'] == 48000 and result['one_bar_pickup_available'] is True
    assert result['four_bar_activity_fractions'] == unguarded['four_bar_activity_fractions']
    assert result['threshold_rms'] == unguarded['threshold_rms']
    assert result['strongest_99th_percentile_window_rms'] == unguarded['strongest_99th_percentile_window_rms']
    assert result['earlier_voice_guard'] == calls[1][1]
    proof = result['pickup_preservation']
    assert proof['policy'] == 'adjacent_complete_four_beat_pickup_v1'
    assert proof['retained_source_pickup_frames'] == [62400, 64000]
    assert proof['previous_anchor_beat_index'] == 12 and proof['cue_anchor_beat_index'] == 16
    assert proof['qualified_cue_unchanged'] is proof['grid_unchanged'] is True
    assert proof['unchanged_guard_rechecked'] is True and proof['word_onset_verified'] is False
    assert proof['earlier_guard_before_preservation'] == calls[0][1]
    assert proof['final_intro_bar_fit'] == 'required_later_by_existing_renderer'
    assert vocals.tobytes() == original_pcm and grid == original_grid
    assert np.all(vocals[result['onset_frame']:result['cue_source_frame']] == .125)


@pytest.mark.parametrize('fault', ['unqualified_previous', 'three_beats', 'negative_index',
                                  'boolean_index', 'wrong_phase_frame', 'missing_beat_phase',
                                  'projected_anchor', 'missing_projection_count', 'boolean_false_projection_count',
                                  'float_zero_projection_count', 'negative_projection_count',
                                  'nonzero_projection_count', 'noninteger_qualified_index'])
def test_unproven_previous_bar_never_buys_automatic_pickup(monkeypatch, fault):
    runner, local, grid, vocals = fixture()
    if fault == 'unqualified_previous':
        grid['qualifying_local_four_bar_start_indices'].remove(3)
    elif fault == 'three_beats':
        grid['downbeat_indices'][3] = 13
    elif fault == 'negative_index':
        grid['downbeat_indices'][3] = -1
    elif fault == 'boolean_index':
        grid['downbeat_indices'][3] = True
    elif fault == 'wrong_phase_frame':
        grid['downbeat_frames'][3] += 1
    elif fault == 'missing_beat_phase':
        # The previous anchor's beat-frame identity is unavailable, even though
        # its declared numeric index spacing remains four.
        grid['beat_frames'][12] += 1
    elif fault == 'projected_anchor':
        grid['invented_or_projected_anchors'] = True
    elif fault == 'missing_projection_count':
        del grid['invented_or_projected_anchors']
    elif fault == 'boolean_false_projection_count':
        grid['invented_or_projected_anchors'] = False
    elif fault == 'float_zero_projection_count':
        grid['invented_or_projected_anchors'] = 0.
    elif fault == 'negative_projection_count':
        grid['invented_or_projected_anchors'] = -1
    elif fault == 'nonzero_projection_count':
        grid['invented_or_projected_anchors'] = 1
    elif fault == 'noninteger_qualified_index':
        grid['qualifying_local_four_bar_start_indices'].append(3.)
    before_grid, before_pcm = copy.deepcopy(grid), vocals.tobytes()
    monkeypatch.setattr(runner, 'load_local_grid', lambda: local)
    with pytest.raises(ValueError, match='^earlier_sustained_voice_precedes_supported_local_cue$'):
        runner.select_vocal_cue(vocals, grid, 8000)
    assert grid == before_grid and vocals.tobytes() == before_pcm


@pytest.mark.parametrize('onset', [-1, None, True, 62400., '62400', float('nan'), 47999])
def test_malformed_or_before_adjacent_guard_onset_cannot_be_preserved(monkeypatch, onset):
    runner, local, grid, vocals = fixture()
    calls = []
    def guard(active, supplied_grid, **kwargs):
        result = local.earlier_sustained_voice(active, supplied_grid, **kwargs)
        assert result['status'] == 'earlier_sustained_activity_estimated'
        result['onset_frame'] = onset
        calls.append(kwargs['selected_onset_frame'])
        return result
    monkeypatch.setattr(runner, 'load_local_grid', lambda: SimpleNamespace(earlier_sustained_voice=guard))
    with pytest.raises(ValueError, match='^earlier_sustained_voice_precedes_supported_local_cue$'):
        runner.select_vocal_cue(vocals, grid, 8000)
    assert calls == [64000]


def test_second_guard_refusal_is_not_reclassified_or_silenced(monkeypatch):
    runner, local, grid, vocals = fixture()
    calls, diagnostics = [], []
    def guard(active, supplied_grid, **kwargs):
        result = local.earlier_sustained_voice(active, supplied_grid, **kwargs)
        calls.append(kwargs['selected_onset_frame'])
        if len(calls) == 2:
            result = {'status': 'earlier_sustained_activity_estimated', 'onset_frame': 47000}
        return result
    monkeypatch.setattr(runner, 'load_local_grid', lambda: SimpleNamespace(earlier_sustained_voice=guard))
    with pytest.raises(ValueError, match='^earlier_sustained_voice_precedes_supported_local_cue$'):
        runner.select_vocal_cue(vocals, grid, 8000, diagnostic_sink=diagnostics.append)
    assert calls == [64000, 62400]
    assert len(diagnostics) == 1
    assert diagnostics[0]['proposed_cue']['onset_frame'] == 64000
    assert 'pickup_preservation' not in diagnostics[0]['proposed_cue']
    assert diagnostics[0]['earlier_voice_guard']['onset_frame'] == 47000


def test_distant_earlier_activity_still_refuses_without_labels_or_threshold_changes():
    runner = G.load('runner')
    report, frames, *_ = G.synthetic([3, 5] * 4 + [4] * 8)
    grid = runner.grid_from_rhythm(report, report['source_sha256'], frames, 8000, grid_policy='local_observed')
    vocals = np.zeros((frames, 2), np.float32)
    vocals[:64000] = .125
    vocals[128000:192000] = .125
    diagnostics = []
    with pytest.raises(ValueError, match='^earlier_sustained_voice_precedes_supported_local_cue$'):
        runner.select_vocal_cue(vocals, grid, 8000, diagnostic_sink=diagnostics.append)
    assert diagnostics[0]['earlier_voice_guard']['onset_frame'] == 0
    assert diagnostics[0]['proposed_cue']['onset_frame'] == 128000
    assert diagnostics[0]['guard_unchanged'] is True


def test_global_policy_has_no_new_local_pickup_or_earlier_guard(monkeypatch):
    runner, _, grid, vocals = fixture()
    grid['grid_policy'] = 'global'
    def forbidden():
        raise AssertionError('Global cue policy must not load local pickup/guard logic.')
    monkeypatch.setattr(runner, 'load_local_grid', forbidden)
    result = runner.select_vocal_cue(vocals, grid, 8000)
    assert result['cue_source_frame'] == result['onset_frame'] == 64000
    assert result['pickup_frames'] == 0 and 'pickup_preservation' not in result


def test_three_or_six_meter_does_not_inherit_unverified_four_beat_pickup(monkeypatch):
    for meter in (3, 6):
        runner = G.load('runner')
        local = G.load('local_grid')
        report, frames, *_ = G.synthetic([meter] * 12)
        grid = runner.grid_from_rhythm(report, report['source_sha256'], frames, 8000, grid_policy='local_observed')
        # Make a real, fully supported later voice cue; an injected adjacent
        # activity estimate must still not activate the four-beat-only policy.
        vocals = np.zeros((frames, 2), np.float32)
        cue = grid['downbeat_frames'][4]
        vocals[cue:grid['downbeat_frames'][9]] = .125
        def guard(*args, **kwargs):
            return {'status': 'earlier_sustained_activity_estimated', 'onset_frame': cue - 400}
        monkeypatch.setattr(runner, 'load_local_grid', lambda: SimpleNamespace(earlier_sustained_voice=guard))
        with pytest.raises(ValueError, match='^earlier_sustained_voice_precedes_supported_local_cue$'):
            runner.select_vocal_cue(vocals, grid, 8000)
