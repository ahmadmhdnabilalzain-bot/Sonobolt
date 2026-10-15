"""Software-only controls; source job on Ubicloud, no model/acquisition calls."""
import math
from pathlib import Path
import time

import numpy as np
import pytest
import soundfile as sf

import natural_preview as M


def report(peak, duration=30.):
    return {"status": "measured", "true_peak_dbfs": peak,
            "complete_source_duration_seconds": duration}


@pytest.fixture
def saved_candidates(tmp_path):
    # The actual pinned file/save/ownership helpers execute; model and media
    # acquisition are never invoked. Toy PCM is not separation-quality evidence.
    _, R, C, T, _ = M.load_reused()
    raw = tmp_path / "raw"
    raw.mkdir()
    arrays, records, proofs = {}, {}, []
    for index, name in enumerate(M.AUDIO_ORDER):
        value = np.zeros((M.FRAMES, 2), dtype="float32")
        if name != "melodic":
            value[0] = [.85 - index * .05, -(.85 - index * .05)]
        actual, row, proof = M.owned_record(R, T, raw / (name + ".wav"), value)
        arrays[name], records[name] = actual, row
        proofs.append(proof)
    calls = []
    def meter(path, duration):
        value, rate = sf.read(path, dtype="float32", always_2d=True)
        assert rate == M.RATE and len(value) == M.FRAMES
        calls.append((Path(path).parent.name, Path(path).stem))
        peak = float(np.max(np.abs(value)))
        assert peak > 0, "digital-zero files must be handled explicitly"
        return report(20 * math.log10(peak), duration)
    return R, C, T, arrays, records, tuple(proofs), meter, calls


def test_one_common_gain_uses_loudest_file_and_never_boosts():
    meters = {"reference": {"sample_peak": .5, "complete_file_meter": report(-6.)},
              "kick": {"sample_peak": 1.5, "complete_file_meter": report(4.)}}
    gain, gain_db = M.common_gain(meters)
    assert gain_db == -7.2
    assert gain == 10 ** (-7.2 / 20)
    assert M.common_gain({"quiet": {"sample_peak": .1, "complete_file_meter": report(-20.)}}) == (1., 0.)


def test_all_ten_saved_files_share_exact_gain_and_individual_saved_meters(tmp_path, saved_candidates):
    R, C, T, arrays, records, proofs, meter, calls = saved_candidates
    # Real adapter sums are float64 even though the reusable raw writer saves
    # FLOAT32. Delivery must use those saved values, not an unrounded sum.
    raw_inference = {"kit": {
        "groups": {name: arrays[name].astype("float64") if name == "nonkick_percussion" else arrays[name]
                   for name in M.PRIMARY[1:]},
        "drum_heads": {"snare": arrays["snare"], "hh": arrays["hi_hat"]},
        "residuals": {"drum_separation": arrays["drum_residual"].astype("float64"),
                      "broad_separation": arrays["broad_residual"].astype("float64")}}}
    raw_inference["kit"]["groups"]["nonkick_percussion"][1, 0] = 1e-50
    arrays = M.candidates(arrays["reference"], raw_inference)
    assert all(value.dtype == np.dtype("float32") for value in arrays.values())
    assert arrays["nonkick_percussion"][1, 0] == 0
    outputs, owned, raw, gain_db = M.export_common(R, C, T, arrays, records, proofs, tmp_path, meter, time.monotonic())
    assert tuple(outputs) == M.AUDIO_ORDER and len(outputs) == len(owned) == 10
    gains = {row["common_gain_linear"] for row in outputs.values()}
    assert len(gains) == 1
    gain = gains.pop()
    assert 0 < gain <= 1 and gain_db <= 0
    for name, row in outputs.items():
        actual, rate = sf.read(row["path"], dtype="float32", always_2d=True)
        expected = (arrays[name].astype("float64") * gain).astype("float32")
        assert rate == M.RATE and np.array_equal(actual, expected)
        assert R.pcm_sha(actual) == row["decoded_pcm_sha256"]
        if name == "melodic":
            assert row["meter"]["complete_file_meter"]["status"] == "exact_digital_silence"
        else:
            assert calls.count(("raw", name)) == calls.count(("export", name)) == 1
            assert row["meter"]["true_peak_dbfs"] <= -3
        R.reprove(owned[M.AUDIO_ORDER.index(name)])


def test_changed_saved_pcm_refuses_without_success_result(tmp_path, saved_candidates, monkeypatch):
    R, C, T, arrays, records, proofs, meter, calls = saved_candidates
    original_save = T._save_float
    def incorrect_save(path, value):
        changed = value.copy()
        changed[1, 0] = np.float32(.001)
        return original_save(path, changed)
    monkeypatch.setattr(T, "_save_float", incorrect_save)
    with pytest.raises(ValueError, match="exact candidate PCM"):
        M.export_common(R, C, T, arrays, records, proofs, tmp_path, meter, time.monotonic())
    assert not (tmp_path / "export/RESULT.json").exists()
    for proof in proofs:
        R.reprove(proof)


def test_saved_true_peak_failure_is_not_repaired_with_per_stem_gain(tmp_path, saved_candidates):
    R, C, T, arrays, records, proofs, meter, calls = saved_candidates
    def failed_saved_meter(path, duration):
        measured = meter(path, duration)
        if Path(path).parent.name == "export" and Path(path).stem == "kick":
            measured["true_peak_dbfs"] = -2.9
        return measured
    with pytest.raises(ValueError, match="minus3dB"):
        M.export_common(R, C, T, arrays, records, proofs, tmp_path, failed_saved_meter, time.monotonic())
    assert calls.count(("export", "kick")) == 1
    assert not (tmp_path / "export/RESULT.json").exists()
    assert (tmp_path / "export/reference.wav").is_file()


def test_nonzero_missing_incomplete_nonfinite_meter_or_wrong_proof_refuses(tmp_path, saved_candidates):
    R, C, T, arrays, records, proofs, meter, calls = saved_candidates
    for level in ({}, report(float("nan")), report(-6., 29.), report(True)):
        with pytest.raises(ValueError, match="complete-file"):
            M.measured_peak(.5, level, duration=30.)
    first = M.AUDIO_ORDER[0]
    wrong_row = {**records[first], "sha256": "0" * 64}
    with pytest.raises(ValueError, match="proof association"):
        M.meter_saved(R, Path(wrong_row["path"]), arrays[first], wrong_row, proofs[0], meter)
    with pytest.raises(ValueError, match="nonzero reference"):
        M.common_gain({"zero": {"sample_peak": 0., "complete_file_meter": {"status": "exact_digital_silence"}}})
