"""Prospective software controls; run only in the authorized cloud job."""
import numpy as np
import pytest

from adapter import DRUM_HEADS, assemble_groups, separate_drum_kit


def fixture_audio():
    # Distinct channel/frame signatures expose cropping, transposition and gain.
    canonical = np.arange(26, dtype=np.float32).reshape(13, 2) / 4
    broad = {name: canonical * np.float32(scale) for name, scale in
             (("vocals", .1), ("other", .2), ("bass", .3), ("drums", .4))}
    heads = {name: broad["drums"] * np.float32((i + 1) / 32)
             for i, name in enumerate(DRUM_HEADS)}
    return canonical, broad, heads


def test_original_four_stems_do_not_provide_a_kick_head():
    canonical, broad, _ = fixture_audio()
    with pytest.raises(ValueError, match="exact six drum heads"):
        assemble_groups(canonical, broad, broad, sample_rate=44100)


def test_complete_groups_preserve_individual_stems_and_all_percussion():
    canonical, broad, heads = fixture_audio()
    result = assemble_groups(canonical, broad, heads, sample_rate=44100)
    assert tuple(result["groups"]) == ("vocals", "melodic", "bass", "kick", "nonkick_percussion")
    for group, source in (("vocals", "vocals"), ("melodic", "other"), ("bass", "bass")):
        np.testing.assert_array_equal(result["groups"][group], broad[source])
    np.testing.assert_array_equal(result["groups"]["kick"], heads["kick"])
    expected = sum((heads[name].astype(np.float64) for name in DRUM_HEADS[1:]),
                   np.zeros(canonical.shape, dtype=np.float64))
    np.testing.assert_array_equal(result["groups"]["nonkick_percussion"], expected)
    for name in DRUM_HEADS:
        np.testing.assert_array_equal(result["drum_heads"][name], heads[name])
    assert result["metadata"]["dedicated_clap_head"] is False


def test_two_explicit_residuals_reconstruct_original_without_hidden_gain():
    canonical, broad, heads = fixture_audio()
    result = assemble_groups(canonical, broad, heads, sample_rate=44100)
    reconstructed = sum((value.astype(np.float64) for value in result["groups"].values()),
                        np.zeros(canonical.shape, dtype=np.float64))
    reconstructed += result["residuals"]["drum_separation"]
    reconstructed += result["residuals"]["broad_separation"]
    np.testing.assert_allclose(reconstructed, canonical, rtol=0, atol=1e-12)
    assert float(result["groups"]["nonkick_percussion"].max()) > 1
    assert result["metadata"]["normalization_applied"] is False
    assert result["metadata"]["sample_rate_hz"] == 44100
    assert result["metadata"]["frames"] == 13


@pytest.mark.parametrize("bad", ["missing", "extra", "short", "transpose", "nan", "inf", "integer"])
def test_bad_drum_output_is_refused(bad):
    canonical, broad, heads = fixture_audio()
    if bad == "missing":
        del heads["hh"]
    elif bad == "extra":
        heads["clap"] = heads["snare"]
    elif bad == "short":
        heads["kick"] = heads["kick"][:-1]
    elif bad == "transpose":
        heads["kick"] = heads["kick"].T
    elif bad == "integer":
        heads["kick"] = heads["kick"].astype(np.int16)
    else:
        heads["kick"][4, 1] = np.nan if bad == "nan" else np.inf
    with pytest.raises(ValueError):
        assemble_groups(canonical, broad, heads, sample_rate=44100)


@pytest.mark.parametrize("rate", [48000, 22050, True, 44100.0])
def test_resampling_is_not_silently_performed(rate):
    canonical, broad, heads = fixture_audio()
    with pytest.raises(ValueError, match="44100"):
        assemble_groups(canonical, broad, heads, sample_rate=rate)


def test_broad_frame_mismatch_is_refused_before_model_call():
    canonical, broad, _ = fixture_audio()
    broad["bass"] = broad["bass"][:-1]
    class MustNotRun:
        model_name = "drumsep-6stem"
        status = "ready"
        def infer(self, *args, **kwargs):
            pytest.fail("Invalid broad stems reached the model")
    with pytest.raises(ValueError):
        separate_drum_kit(canonical, broad, session=MustNotRun(), sample_rate=44100)


def test_exact_drum_input_one_call_and_caller_arrays_remain_unchanged():
    canonical, broad, heads = fixture_audio()
    snapshot = {name: value.copy() for name, value in broad.items()}
    class ControlledSession:
        model_name = "drumsep-6stem"
        status = "ready"
        calls = 0
        def infer(self, audio, **kwargs):
            self.calls += 1
            np.testing.assert_array_equal(audio, snapshot["drums"])
            assert kwargs == {"sample_rate": 44100, "batch_size": 1, "overlap": 4, "progress": False}
            audio[:] = 99  # Upstream receives a private copy, not caller storage.
            return heads
    session = ControlledSession()
    result = separate_drum_kit(canonical, broad, session=session, sample_rate=44100)
    assert session.calls == 1
    for name in broad:
        np.testing.assert_array_equal(broad[name], snapshot[name])
    assert result["metadata"]["input_drum_pcm_sha256"] == result["metadata"]["broad_pcm_sha256"]["drums"]


def test_returned_arrays_do_not_alias_inputs():
    canonical, broad, heads = fixture_audio()
    result = assemble_groups(canonical, broad, heads, sample_rate=44100)
    result["groups"]["kick"][:] = 0
    assert np.any(heads["kick"])
    assert np.any(result["drum_heads"]["kick"])


@pytest.mark.parametrize("kind", ["empty", "mono", "nonfinite"])
def test_invalid_original_geometry_refused(kind):
    canonical, broad, heads = fixture_audio()
    if kind == "empty":
        canonical = np.empty((0, 2), dtype=np.float32)
    elif kind == "mono":
        canonical = canonical[:, 0]
    else:
        canonical[0, 0] = np.nan
    with pytest.raises(ValueError):
        assemble_groups(canonical, broad, heads, sample_rate=44100)
