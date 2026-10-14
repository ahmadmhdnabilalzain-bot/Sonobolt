"""Eight prospectively fixed controls; development reuse, not unseen music."""
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


HERE = Path(__file__).resolve().parent


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


@pytest.fixture(scope="module")
def subject():
    original_manifest = (HERE / "MANIFEST.json").read_bytes()
    original = {}
    for row in json.loads(original_manifest)["files"]:
        path = HERE / row["path"]
        assert path.parent == HERE and path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        assert len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]
        original[path] = data
    spec = importlib.util.spec_from_file_location("private_spectral_excess", HERE / "spectral_location.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        yield module
    finally:
        assert (HERE / "MANIFEST.json").read_bytes() == original_manifest
        for path, data in original.items():
            assert path.read_bytes() == data


def _unknown_truth(record):
    assert record["clock_activation"] is False and record["calibrated_error_bound"] is False
    assert all(record[key] == "unknown" for key in ("beat_truth", "metrical_unit", "onset_time", "phrase"))


def _constructed(np, bpm, carrier, *, triangle=False):
    rate, frames = 44100, 4 * 44100
    mono = .08 * np.sin(2 * np.pi * carrier * np.arange(frames) / rate)
    width = 441 if triangle else 220
    envelope = (1 - np.abs(np.arange(width) - 220) / 220) if triangle else np.hanning(width)
    burst = .6 * np.sin(2 * np.pi * 5000 * np.arange(width) / rate) * envelope
    pickup = Fraction(37, 1000) if triangle else Fraction(1, 5)
    reports, centers = [], []
    index = 0
    while True:
        start = round((pickup + Fraction(index * 60, bpm)) * rate)
        if start + width >= frames - 2048:
            break
        mono[start:start + width] += burst
        reports.append(round(Fraction(start, 1024)) * 1024)
        centers.append(Fraction(2 * start + width - 1, 2))
        index += 1
    return np.column_stack((mono, mono * .97)), reports, centers


def _saved_pair_before_scoring(subject, tmp_path, sources):
    # Both complete observations must be frozen before ANY center comparison.
    observations = [subject.observe_locations(pcm, reports) for pcm, reports, _ in sources]
    frozen = []
    for index, record in enumerate(observations):
        data = _encode(record)
        path = tmp_path / ("observation-" + str(index) + ".json")
        with path.open("xb") as output:
            output.write(data)
        assert path.read_bytes() == data
        frozen.append((path, data, hashlib.sha256(data).hexdigest()))
    for path, data, digest in frozen:
        assert path.read_bytes() == data and hashlib.sha256(path.read_bytes()).hexdigest() == digest
    for (path, data, _), (_, reports, centers) in zip(frozen, sources):
        record = json.loads(data)
        assert len(record["events"]) == len(reports) == len(centers)
        _unknown_truth(record)
        for event, known_center in zip(record["events"], centers):
            assert event["status"] == "narrow_spectral_concentration"
            lo, hi = (Fraction(*pair) for pair in event["location_interval"])
            assert hi - lo <= 44
            # This is scorer-only, never an observer-selected position.
            assert abs((lo + hi) / 2 - known_center) <= 44
        assert record["all_events_narrow"]
        assert path.read_bytes() == data


def test_S1_exact_even_centers_global_grid_and_window_energy(subject):
    import numpy as np
    pcm = np.column_stack((np.sin(np.arange(4096) / 7), np.cos(np.arange(4096) / 11)))
    record = subject.observe_locations(pcm, [Fraction(4097, 2)])
    event = record["events"][0]
    assert event["rounded_report_center"] == 2048
    assert event["rounding_residual"] == [-1, 2]
    for scale in event["scales"]:
        size = scale["window_frames"]
        independent = np.hanning(size)
        independent /= np.sqrt(np.dot(independent, independent))
        np.testing.assert_allclose(subject._window(size), independent, atol=2e-15, rtol=2e-15)
        assert abs(scale["window_energy"] - 1) <= 1e-14
        expected = [start for start in range(0, len(pcm) - size + 1, 22)
                    if 1024 <= Fraction(2 * start + size - 1, 2) <= 3072]
        assert [row["start_frame"] for row in scale["curve"]] == expected
        assert scale["bin_indices"] == list(range(1, size // 2 + 1))
        for row in scale["curve"]:
            assert row["center_frame"] == [2 * row["start_frame"] + size - 1, 2]
            assert row["last_frame"] == row["start_frame"] + size - 1
    _unknown_truth(record)


def test_S2_independent_perbin_excess_matches_direct_spectrum(subject):
    import numpy as np
    t = np.arange(4096)
    pcm = np.column_stack((np.sin(t / 13) * (1 + (t % 997) / 997), np.cos(t / 19)))
    event = subject.observe_locations(pcm, [2048])["events"][0]
    demonstrated_nonlinearity = False
    for scale in event["scales"]:
        n = scale["window_frames"]
        window = np.hanning(n)
        window /= np.sqrt(np.dot(window, window))
        powers = []
        for row in scale["curve"]:
            start = row["start_frame"]
            channels = []
            for channel in (0, 1):
                bins = np.fft.rfft(pcm[start:start + n, channel] * window)[1:]
                channels.append(np.abs(bins) ** 2)
            powers.append(channels)
        powers = np.array(powers)
        baseline = np.median(powers, axis=0)
        expected = np.maximum(powers - baseline, 0).sum(axis=(1, 2))
        wrong_after_sum = np.maximum((powers - baseline).sum(axis=(1, 2)), 0)
        np.testing.assert_allclose(scale["bin_baseline_by_channel"], baseline, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose([row["excess"] for row in scale["curve"]], expected, rtol=1e-11, atol=1e-11)
        demonstrated_nonlinearity |= bool(np.max(np.abs(expected - wrong_after_sum)) > 1e-6)
    assert demonstrated_nonlinearity


def test_S3_all_plateaus_edges_ties_and44_boundary(subject):
    def curve(values):
        return [{"center_frame": [2 * index * 22 + 1, 2], "excess": value}
                for index, value in enumerate(values)]
    peaks = subject.plateau_candidates(curve([0, 10, 0, 0, 9, 0, 0, 10, 0]))
    retained = [row for row in peaks["candidates"] if row["retained"]]
    assert len(retained) == 3
    assert [row["absolute_excess"] for row in retained] == [10, 9, 10]
    edge = subject.plateau_candidates(curve([10, 10, 0, 0, 10, 0]))
    assert edge["candidates"][0]["rejection"] == "edge_or_nonpositive_or_weak_support"
    assert not edge["candidates"][0]["retained"]
    flat = subject.plateau_candidates(curve([0, 0, 10, 10, 10, 0, 0]))
    flat_kept = [row for row in flat["candidates"] if row["retained"]]
    assert len(flat_kept) == 1
    assert Fraction(*flat_kept[0]["last_frame"]) - Fraction(*flat_kept[0]["first_frame"]) == 44
    for width, expected in ((44, "narrow_spectral_concentration"), (45, "broad_location_unknown")):
        scales = [{"window_frames": n, "candidates": [
            {"retained": True, "first_frame": [1, 2], "last_frame": [2 * width + 1, 2]}]}
            for n in (256, 512)]
        result = subject.summarize_candidates(scales)
        assert result["status"] == expected and result["location_width_frames"] == [width, 1]
    summary = subject.summarize_candidates([
        {"window_frames": n, **peaks} for n in (256, 512)])
    assert summary["retained_plateau_counts"] == [3, 3]
    assert summary["status"] == "broad_location_unknown"


def test_S4_reused_hann_source_pair_freezes_before_envelope_center_metric(subject, tmp_path):
    import numpy as np
    sources = [_constructed(np, 90, 440), _constructed(np, 92, 660)]
    _saved_pair_before_scoring(subject, tmp_path, sources)


def test_S5_reused_triangle_source_pair_freezes_before_envelope_center_metric(subject, tmp_path):
    import numpy as np
    sources = [_constructed(np, 87, 330, triangle=True), _constructed(np, 89, 550, triangle=True)]
    _saved_pair_before_scoring(subject, tmp_path, sources)


def test_S6_polarity_channel_swap_and_common_gain_preserve_locations(subject):
    import numpy as np
    pcm, reports, _ = _constructed(np, 90, 440)
    original = subject.observe_locations(pcm, reports)
    for changed, gain_squared in ((-pcm, 1), (pcm[:, ::-1], 1), (pcm * 8, 64)):
        result = subject.observe_locations(changed, reports)
        assert [e["status"] for e in result["events"]] == [e["status"] for e in original["events"]]
        assert [e["location_interval"] for e in result["events"]] == [e["location_interval"] for e in original["events"]]
        for left, right in zip(original["events"], result["events"]):
            for a, b in zip(left["scales"], right["scales"]):
                np.testing.assert_allclose([r["excess"] * gain_squared for r in a["curve"]],
                                           [r["excess"] for r in b["curve"]], rtol=1e-11, atol=1e-11)
        _unknown_truth(result)


def test_S7_missing_nonfinite_order_and_strict_source_boundaries(subject):
    import numpy as np
    silence = np.zeros((4096, 2), dtype=np.float64)
    result = subject.observe_locations(silence, [1279, 1280, 2815, 2816])
    assert [e["status"] for e in result["events"]] == ["source_support_outside_unknown",
        "missing_scale_candidates_unknown", "missing_scale_candidates_unknown", "source_support_outside_unknown"]
    invalid = silence.copy()
    invalid[0, 0] = np.nan
    assert subject.observe_locations(invalid, [2048])["events"][0]["status"] == "nonfinite_source_unknown"
    for reported in ([], [True], [1.0], [2048, 2048], [-1], [2048, 1024]):
        with pytest.raises(ValueError):
            subject.observe_locations(silence, reported)
    for pcm in (np.zeros(4096), np.zeros((4096, 1)), np.zeros((4096, 2), dtype=np.int16)):
        with pytest.raises(ValueError):
            subject.observe_locations(pcm, [2048])
    _unknown_truth(result)


def test_S8_stationary_carrier_and_competing_attacks_do_not_earn_truth(subject, tmp_path):
    import numpy as np
    t = np.arange(20000) / 44100
    stationary = np.column_stack((.08 * np.sin(2 * np.pi * 440 * t), .08 * np.sin(2 * np.pi * 660 * t)))
    competing = np.zeros((20000, 2), dtype=np.float64)
    burst = .6 * np.sin(2 * np.pi * 5000 * np.arange(220) / 44100) * np.hanning(220)
    for start in (8000, 8500):
        competing[start:start + 220, :] += burst[:, None]
    records = [subject.observe_locations(pcm, [8192]) for pcm in (stationary, competing)]
    for i, record in enumerate(records):
        path = tmp_path / ("blind-observation-" + str(i) + ".json")
        data = _encode(record)
        with path.open("xb") as output:
            output.write(data)
        assert path.read_bytes() == data
    for record in records:
        _unknown_truth(record)
        assert record["reported_event_count"] == 1
        for scale in record["events"][0]["scales"]:
            kept = [row for row in scale["candidates"] if row["retained"]]
            if kept:
                maximum = scale["maximum_admitted_excess"]
                assert all(row["retained"] == (row["admitted"] and 10 * row["absolute_excess"] >= 9 * maximum)
                           for row in scale["candidates"])
    # No hidden stationary/competing label is used to force a status: that
    # would make a vacuous refusal control. Preserve all observed candidates.
