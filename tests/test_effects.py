import numpy as np
import pytest
from djai.effects import beat_delay_samples, feedforward_echo, sample_cue_trajectory, MAX_OUTPUT_FRAMES


def test_echo_exact_beat_delay_tail_and_independent_channels():
    assert beat_delay_samples(8000,120,.5) == 2000
    audio=np.zeros((5,2))
    audio[0,0]=1
    audio[2,1]=.8
    original=audio.copy()
    result=feedforward_echo(audio,7,(.5,.25,.125))
    assert result.shape == (26,2)
    expected=np.zeros_like(result)
    for index,gain in enumerate((1,.5,.25,.125)):
        expected[index*7,0]=gain
        expected[index*7+2,1]=.8*gain
    np.testing.assert_array_equal(result,expected)
    np.testing.assert_array_equal(audio,original)


def test_overlapping_echoes_sum_without_saturation():
    y=feedforward_echo(np.ones((4,2)),1,(.5,.25))
    np.testing.assert_array_equal(y[:,0],[1,1.5,1.75,1.75,.75,.25])


def test_reverse_fractional_ramp_and_cuts():
    source=np.column_stack((np.arange(5),10+np.arange(5)))
    positions=np.array([4,3.5,2,2,0])
    gain=np.array([1,1,0,.5,1])
    result=sample_cue_trajectory(source,positions,gain)
    expected=np.column_stack((positions,10+positions))*gain[:,None]
    np.testing.assert_array_equal(result,expected)
    np.testing.assert_array_equal(sample_cue_trajectory(source,[4],[0]),[[0,0]])


@pytest.mark.parametrize('delay,decays',[(0,(.5,)),(1.5,(.5,)),(True,(.5,)),(1,()),(1,(.5,)*5),
                                       (1,(.2,.5)),(1,(-.1,)),(1,(float('nan'),)),
                                       (MAX_OUTPUT_FRAMES,(.5,))])
def test_echo_rejects_invalid_controls(delay,decays):
    with pytest.raises(ValueError):
        feedforward_echo(np.zeros((3,2)),delay,decays)


@pytest.mark.parametrize('positions,gains',[([-1],[1]),([3],[1]),([np.nan],[1]),([0],[np.inf]),
                                           ([0],[-1]),([0],[2]),([0,1],[1]),([],[]),([[0]],[[1]])])
def test_trajectory_rejects_invalid_controls(positions,gains):
    with pytest.raises(ValueError):
        sample_cue_trajectory(np.zeros((3,2)),positions,gains)


@pytest.mark.parametrize('source',[np.zeros((3,1)),np.zeros((0,2)),np.full((3,2),np.nan),np.ones((2,2))*1j])
def test_effects_reject_invalid_audio(source):
    with pytest.raises(ValueError):
        feedforward_echo(source,1)
    with pytest.raises(ValueError):
        sample_cue_trajectory(source,[0],[1])


@pytest.mark.parametrize('rate,bpm,beats',[(0,120,1),(8000,0,1),(8000,np.nan,1),(8000,120,-1),(True,120,1)])
def test_beat_delay_rejects_invalid_values(rate,bpm,beats):
    with pytest.raises(ValueError):
        beat_delay_samples(rate,bpm,beats)
