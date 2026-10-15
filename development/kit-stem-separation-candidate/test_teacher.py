"""Prospective cloud controls; no model-quality claims from these arrays."""
import numpy as np
import pytest

from teacher import blob_sha1, mix_events, measure_named, compare_outputs


def test_git_blob_digest_includes_header():
    import hashlib
    assert blob_sha1(b"abc") == hashlib.sha1(b"blob 3\0abc").hexdigest()
    assert blob_sha1(b"abc") != hashlib.sha1(b"abc").hexdigest()


def test_complete_stereo_events_preserve_attack_tail_and_fixed_gain():
    sample = np.array([[1., -1.], [.5, -.5], [.25, -.25]], dtype=np.float32)
    result, support = mix_events(sample, [1, 5], frames=9, gain=.125)
    np.testing.assert_array_equal(result[1:4], sample * .125)
    np.testing.assert_array_equal(result[5:8], sample * .125)
    assert support == [[1, 4], [5, 8]]
    assert np.all(result[[0,4,8]] == 0)


def test_overlapping_events_add_without_normalization():
    sample = np.ones((3, 2), dtype=np.float32)
    result, _ = mix_events(sample, [0, 1], frames=4, gain=.75)
    assert result[1, 0] == 1.5
    assert result[0, 0] == .75


@pytest.mark.parametrize("starts", [[-1], [4], [0,0], [True], [1.5]])
def test_invalid_or_truncated_events_refused(starts):
    with pytest.raises(ValueError):
        mix_events(np.ones((3,2),dtype=np.float32), starts, frames=6, gain=.125)


def test_unfitted_error_exposes_gain_and_one_frame_delay():
    target = np.zeros((40,2),dtype=np.float32)
    target[8:12] = [[1.,-.5],[.7,-.3],[.4,-.2],[.1,-.1]]
    exact = measure_named(target,target,[[8,12]],rate=1000)
    gain = measure_named(target,target*.5,[[8,12]],rate=1000)
    delayed = np.roll(target,1,axis=0)
    timing = measure_named(target,delayed,[[8,12]],rate=1000)
    assert exact['error_energy'] == 0 and exact['snr_status'] == 'exact_zero_error'
    assert gain['error_energy'] > 0 and gain['snr_db'] < 7
    assert timing['error_energy'] > 0
    assert timing['events'][0]['attack_delay_frames'] == 1
    assert timing['latency_or_gain_fitted'] is False


def test_tail_loss_and_off_target_leakage_are_visible():
    target=np.zeros((20,2),dtype=np.float32)
    target[4:12]=np.linspace(1,.1,8)[:,None]
    estimate=target.copy()
    estimate[10:12]=0
    estimate[17]=.5
    m=measure_named(target,estimate,[[4,12]],rate=1000)
    assert m['target_absent_energy'] == .5
    assert m['events'][0]['tail_error_energy'] > 0
    assert m['envelope_rmse'] > 0


def test_named_stems_are_never_permutation_matched():
    kick=np.zeros((20,2),dtype=np.float32); kick[2:4]=1
    snare=np.zeros_like(kick); snare[8:10]=1
    bass=np.zeros_like(kick); bass[12:15]=.5
    refs={'kick':kick,'snare':snare,'bass':bass}
    supports={'kick':[[2,4]],'snare':[[8,10]],'bass':[[12,15]]}
    m=compare_outputs(refs,supports,baseline_drums=kick+snare,
                      baseline_bass=bass,drum_heads={'kick':snare,'snare':kick},rate=1000)
    assert m['mdx_kick']['error_energy'] > 0
    assert m['mdx_snare']['error_energy'] > 0
    assert m['hdemucs_bass']['error_energy'] == 0
    assert m['hdemucs_drums_as_kick_proxy']['estimate_is_isolated_kick'] is False


@pytest.mark.parametrize("bad", ['nonfinite','short','mono'])
def test_bad_estimate_refused(bad):
    target=np.ones((20,2),dtype=np.float32)
    estimate=target.copy()
    if bad=='nonfinite': estimate[0,0]=np.nan
    elif bad=='short': estimate=estimate[:-1]
    else: estimate=estimate[:,0]
    with pytest.raises(ValueError):
        measure_named(target,estimate,[[0,20]],rate=1000)


def test_no_energy_reference_reports_undefined_not_perfect_score():
    target=np.zeros((20,2),dtype=np.float32)
    m=measure_named(target,target,[],rate=1000)
    assert m['snr_db'] is None and m['snr_status']=='zero_reference_energy'


def test_direct_model_diagnostic_stays_separate_from_cascade():
    kick=np.zeros((20,2),dtype=np.float32); kick[2:4]=1
    snare=np.zeros_like(kick); snare[8:10]=1
    bass=np.zeros_like(kick); bass[12:15]=.5
    refs={'kick':kick,'snare':snare,'bass':bass}
    support={'kick':[[2,4]],'snare':[[8,10]],'bass':[[12,15]]}
    m=compare_outputs(refs,support,baseline_drums=kick+snare,baseline_bass=bass,
                      drum_heads={'kick':snare,'snare':kick},
                      direct_drum_heads={'kick':kick,'snare':snare},rate=1000)
    assert m['direct_known_drums_mdx_kick']['error_energy']==0
    assert m['direct_known_drums_mdx_snare']['error_energy']==0
    assert m['mdx_kick']['error_energy']>0


def test_empty_target_negatives_retain_false_allocation_energy():
    zero=np.zeros((20,2),dtype=np.float32)
    m=compare_outputs({'kick':zero,'snare':zero,'bass':zero},
                      {'kick':[],'snare':[],'bass':[]},baseline_drums=zero,baseline_bass=zero,
                      drum_heads={'kick':zero,'snare':zero},baseline_vocals=zero+.25,
                      baseline_other=zero,rate=1000)
    assert m['empty_target_vocals']['target_absent_energy']==2.5
    assert m['empty_target_vocals']['snr_db'] is None
    assert m['empty_target_other']['target_absent_energy']==0
