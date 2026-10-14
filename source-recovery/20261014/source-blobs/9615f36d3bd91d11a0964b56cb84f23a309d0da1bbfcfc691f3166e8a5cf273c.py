"""Independent signal fixtures; no listening or professional acceptance claim."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest


def module():
    spec = importlib.util.spec_from_file_location("grounding", Path(__file__).parents[1] / "grounding.py")
    assert spec.origin and Path(spec.origin).exists(), "PCM grounding implementation is missing"
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def report(description, issue_type="timing_gap", start=0, end=1):
    return {"uncertain": True, "summary": "Model observation, not qualified.", "findings": [{
        "issue_type": issue_type, "start_seconds": start, "end_seconds": end,
        "description": description, "severity": "major",
    }]}


def test_constant_quarter_scale_measures_amplitude_without_stereo_cancellation():
    # Averaging antiphase channels before RMS would incorrectly yield silence.
    samples = np.tile([.25, -.25], (100, 1))
    actual = module().measure_interval(samples, 100, .2, .7)
    assert actual["frames"] == 50
    assert actual["start_frame"] == 20
    assert actual["end_frame"] == 70
    assert actual["rms_dbfs"] == pytest.approx(-12.041199826559248)
    assert actual["peak_dbfs"] == pytest.approx(-12.041199826559248)
    assert actual["nearzero_fraction"] == 0


def test_silence_has_explicit_finite_floor_and_all_nearzero_samples():
    actual = module().measure_interval(np.zeros(100), 100, 0, 1)
    assert actual["rms_dbfs"] == -160
    assert actual["peak_dbfs"] == -160
    assert actual["nearzero_fraction"] == 1
    assert actual["dbfs_floor_applied"] is True


def test_literal_half_scale_sine_measures_known_rms_and_peak():
    # Four-sample periodic sine has mean square 0.125 and peak 0.5.
    samples = np.tile([0, .5, 0, -.5], 25)
    actual = module().measure_interval(samples, 100, 0, 1)
    assert actual["rms_dbfs"] == pytest.approx(-9.030899869919436)
    assert actual["peak_dbfs"] == pytest.approx(-6.020599913279624)
    assert actual["nearzero_fraction"] == .5


@pytest.mark.parametrize("args", [
    (np.zeros(100), 0, 0, 1), (np.zeros(100), True, 0, 1),
    (np.zeros(100), 100, -.1, 1), (np.zeros(100), 100, 0, 1.01),
    (np.zeros(100), 100, 1, 1), (np.zeros(100), 100, float("nan"), 1),
    (np.zeros(100), 100, "0", 1), (np.full(100, np.inf), 100, 0, 1),
    (np.zeros((100, 0)), 100, 0, 1), (np.zeros((2, 2, 2)), 100, 0, .02),
])
def test_invalid_audio_or_interval_is_refused(args):
    with pytest.raises(ValueError):
        module().measure_interval(*args)


def test_wrong_complete_silence_claim_is_marked_contradicted_and_text_preserved():
    original = report("Complete silence throughout this interval.")
    actual = module().annotate_report(original, np.full(100, .25), 100)
    evidence = actual["findings"][0]["technical_evidence"]
    assert evidence["silence_claim_contradicted"] is True
    assert evidence["measurement"]["rms_dbfs"] == pytest.approx(-12.041199826559248)
    assert actual["uncertain"] is True
    assert actual["findings"][0]["description"] == original["findings"][0]["description"]
    assert "technical_evidence" not in original["findings"][0]


def test_real_complete_silence_is_not_promoted_to_professional_acceptance():
    actual = module().annotate_report(report("Completely silent here."), np.zeros(100), 100)
    evidence = actual["findings"][0]["technical_evidence"]
    assert evidence["silence_claim_contradicted"] is False
    assert evidence["status"] == "measurement_only"
    assert actual["uncertain"] is True


@pytest.mark.parametrize("description", [
    "A brief gap somewhere in this interval.",
    "A short silence interrupts the otherwise continuous sound.",
    "Possible momentary dead air around the junction.",
    "The transient is slightly displaced.",
])
def test_wide_interval_does_not_disprove_a_local_gap(description):
    samples = np.full(1000, .25)
    samples[450:475] = 0
    actual = module().annotate_report(report(description, end=10), samples, 100)
    evidence = actual["findings"][0]["technical_evidence"]
    assert evidence["silence_claim_contradicted"] is None
    assert evidence["measurement"]["nearzero_fraction"] == .025


def test_energy_description_is_not_qualified_by_amplitude():
    actual = module().annotate_report(report("Complete silence ruins the energy.", "energy_drop"), np.full(100, .25), 100)
    assert actual["findings"][0]["technical_evidence"]["silence_claim_contradicted"] is None


@pytest.mark.parametrize("start,end", [("0", 1), (float("nan"), 1), (0, 2), (1, 0)])
def test_invalid_finding_timestamps_remain_unknown_not_silently_clipped(start, end):
    actual = module().annotate_report(report("Complete silence.", start=start, end=end), np.zeros(100), 100)
    evidence = actual["findings"][0]["technical_evidence"]
    assert evidence["status"] == "unmeasurable"
    assert evidence["silence_claim_contradicted"] is None


def test_custom_nearzero_threshold_is_recorded_and_applied():
    actual = module().measure_interval(np.full(100, .0005), 100, 0, 1, nearzero_threshold=.001)
    assert actual["nearzero_fraction"] == 1
    assert actual["definitions"]["nearzero_threshold"] == .001


def test_subsample_interval_reports_touched_sample_frames():
    actual = module().measure_interval(np.array([.25, .5, .75]), 10, .11, .19)
    assert actual["frames"] == 1
    assert actual["start_frame"] == 1
    assert actual["end_frame"] == 2
    assert actual["peak_dbfs"] == pytest.approx(-6.020599913279624)
