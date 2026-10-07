"""Tiny independent signal checks for the staged finite scratch resampler."""
import importlib.util
from pathlib import Path
import sys

import numpy as np
import pytest


@pytest.fixture
def effects(monkeypatch):
    name = 'djai.effects_staged'
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name('effects.py'))
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize('half_width', [32, 64])
def test_fourfold_speed_suppresses_high_frequency_alias_over_linear(effects, half_width):
    phase = 2*np.pi*.375*np.arange(3072)+.2
    source = np.column_stack((np.sin(phase), .3*np.cos(phase)))
    positions = 128.3+4*np.arange(512)
    gains = np.ones(len(positions))
    linear = effects.sample_cue_trajectory(source, positions, gains)
    filtered = effects.sample_bandlimited_cue_trajectory(source, positions, gains, half_width=half_width)
    # This source tone lies above the speed-4 source-domain cutoff and aliases
    # under point sampling; compare actual RMS, independent of filter internals.
    old_rms = np.sqrt(np.mean(linear**2, axis=0))
    new_rms = np.sqrt(np.mean(filtered**2, axis=0))
    assert np.all(old_rms > .02)
    assert np.all(new_rms <= old_rms*.1)  # at least 20 dB attenuation


@pytest.mark.parametrize('half_width', [32, 64])
def test_truncated_edge_kernel_preserves_stereo_dc_and_gain(effects, half_width):
    source = np.tile([.7, -.25], (9, 1))
    positions = np.array([0., .1, 2.1, 6.1, 8., 4., 0.])
    gains = np.array([1., .5, 0., .75, .1, 1., .9])
    output = effects.sample_bandlimited_cue_trajectory(source, positions, gains, half_width=half_width)
    np.testing.assert_allclose(output, gains[:, None]*[.7, -.25], atol=1e-14)


@pytest.mark.parametrize('reverse', [False, True])
def test_unit_integer_speed_preserves_original_samples(effects, reverse):
    index = np.arange(97)
    source = np.column_stack((np.sin(index*.31), np.cos(index*.53)))
    positions = index[::-1] if reverse else index
    output = effects.sample_bandlimited_cue_trajectory(source, positions, np.ones(len(positions)))
    np.testing.assert_allclose(output, source[positions], atol=2e-14)


def test_fractional_hold_and_fader_cuts_repeat_one_source_value(effects):
    index = np.arange(257)
    source = np.column_stack((np.sin(index*.13), np.cos(index*.21)))
    positions = np.full(25, 128.375)
    gains = np.linspace(0, 1, 25)
    output = effects.sample_bandlimited_cue_trajectory(source, positions, gains)
    np.testing.assert_allclose(output, gains[:, None]*output[-1], atol=1e-14)
    assert output[0].tolist() == [0., 0.]
    assert abs(output[-1, 0]-output[-1, 1]) > .05


def test_fractional_low_frequency_phase_matches_independent_sine(effects):
    index = np.arange(1024)
    source = np.column_stack((np.sin(2*np.pi*.02*index), np.cos(2*np.pi*.015*index)))
    positions = 128.375+np.arange(128)*.9
    expected = np.column_stack((np.sin(2*np.pi*.02*positions), np.cos(2*np.pi*.015*positions)))
    output = effects.sample_bandlimited_cue_trajectory(source, positions, np.ones(len(positions)))
    np.testing.assert_allclose(output, expected, atol=1e-4)
    reversed_output = effects.sample_bandlimited_cue_trajectory(source, positions[::-1], np.ones(len(positions)))
    np.testing.assert_allclose(reversed_output, output[::-1], atol=1e-14)


def test_cutoff_accounts_for_incoming_and_outgoing_velocity_at_acceleration(effects):
    source = np.tile(np.sin(2*np.pi*.375*np.arange(512)+.3)[:, None], (1, 2))
    positions = np.array([100., 101., 105., 109., 110.])
    output = effects.sample_bandlimited_cue_trajectory(source, positions, np.ones(len(positions)))
    assert abs(output[0, 0]-source[100, 0]) < 1e-13
    # The first accelerated output must see its outgoing speed4; the last fast
    # output must see its incoming speed4, even though outgoing speed is1.
    assert np.max(np.abs(output[1:4])) < .03
    assert abs(output[4, 0]-source[110, 0]) < 1e-13


def test_chunk_boundaries_do_not_change_velocity_context_or_output(effects, monkeypatch):
    source = np.tile(np.sin(np.arange(1024)*.43)[:, None], (1, 2))
    positions = 128.+np.cumsum(np.tile([1., 4., 0., -3.], 24))
    expected = effects.sample_bandlimited_cue_trajectory(source, positions, np.ones(len(positions)))
    monkeypatch.setattr(effects, 'BANDLIMIT_CHUNK_FRAMES', 1)
    actual = effects.sample_bandlimited_cue_trajectory(source, positions, np.ones(len(positions)))
    np.testing.assert_allclose(actual, expected, atol=1e-14)


def test_single_source_frame_and_single_output_have_no_extrapolation(effects):
    actual = effects.sample_bandlimited_cue_trajectory(np.array([[.3, -.2]]), [0.], [.5])
    np.testing.assert_array_equal(actual, [[.15, -.1]])


@pytest.mark.parametrize('positions,gains', [
    ([-.01], [1.]), ([16.], [1.]), ([np.nan], [1.]), ([np.inf], [1.]),
    ([0., 4.001], [1., 1.]), ([5., .999], [1., 1.]),
    ([0.], [-.01]), ([0.], [1.01]), ([0.], [np.inf]), ([0.], [np.nan]),
    ([0., 1.], [1.]), ([[0.]], [[1.]]), ([], []),
    (np.array([1+2j]), [1.]), ([0.], np.array([1+2j])),
])
def test_invalid_source_positions_gain_and_velocity_reject(effects, positions, gains):
    with pytest.raises(ValueError):
        effects.sample_bandlimited_cue_trajectory(np.ones((16, 2)), positions, gains)


@pytest.mark.parametrize('half_width', [0, 31, 65, 32., True])
def test_only_declared_kernel_half_widths_are_supported(effects, half_width):
    with pytest.raises(ValueError):
        effects.sample_bandlimited_cue_trajectory(np.ones((16, 2)), [0.], [1.], half_width=half_width)


@pytest.mark.parametrize('half_width', [np.int64(32), np.uint64(64)])
def test_numpy_integer_half_widths_execute_declared_policy(effects, half_width):
    output = effects.sample_bandlimited_cue_trajectory(np.ones((16, 2)), [0.], [1.], half_width=half_width)
    np.testing.assert_allclose(output, [[1., 1.]], atol=1e-14)


@pytest.mark.parametrize('source', [np.ones((16, 1)), np.ones((16, 3)),
                                  np.array([[np.inf, 0.]]), np.array([[np.nan, 0.]])])
def test_invalid_stereo_source_rejects(effects, source):
    with pytest.raises(ValueError):
        effects.sample_bandlimited_cue_trajectory(source, [0.], [1.])


def test_overflowing_finite_filter_arithmetic_is_rejected(effects):
    positions = np.array([80.5])
    index = np.arange(161)
    source = np.tile((np.sign(np.sinc(80.5-index))*np.finfo(np.float64).max)[:, None], (1, 2))
    with pytest.raises(ValueError, match='nonfinite'):
        effects.sample_bandlimited_cue_trajectory(source, positions, [1.])
