"""Six reached metadata controls; synthetic curves, no acoustic qualification."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import stat

import pytest


HERE = Path(__file__).resolve().parent
ROOT = next(path for path in HERE.parents if (path / "src/djai/__init__.py").is_file())


def _encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


@pytest.fixture(scope="module")
def subjects():
    held = {}

    def retain(path, expected=None):
        before = path.stat()
        assert path.resolve() == path and not path.is_symlink() and stat.S_ISREG(before.st_mode)
        data = path.read_bytes()
        after = path.stat()
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        assert stamp(before) == stamp(after)
        if expected:
            assert len(data) == expected["bytes"] and hashlib.sha256(data).hexdigest() == expected["sha256"]
        if path in held:
            assert held[path] == (stamp(before), data)
        held[path] = (stamp(before), data)
        return data

    pins = json.loads(retain(HERE / "CONSUMER-SOURCE-PINS.json"))
    for row in pins["files"]:
        assert not Path(row["path"]).is_absolute() and ".." not in Path(row["path"]).parts
        retain(ROOT / row["path"], row)
    origin = json.loads(retain(ROOT / pins["canonical_membership_origin"]["path"], pins["canonical_membership_origin"]))
    sources = origin["production_source_members"]
    tests = origin["permanent_test_members"]
    assert len(sources) == 114 and len(tests) == 125
    assert sources == sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / "src/djai").rglob("*.py"))
    assert tests == sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / "tests").rglob("*.py"))
    for name in sources + tests:
        retain(ROOT / name, origin["files"][name])

    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    consumer = load("private_original_pair_consumer", HERE / "consumer.py")
    spectral = load("private_original_pair_spectral", ROOT / pins["spectral_source_path"])
    try:
        yield consumer, spectral
    finally:
        for path, (original_stamp, data) in held.items():
            current = path.stat()
            assert (current.st_dev, current.st_ino, current.st_mode, current.st_nlink, current.st_size,
                    current.st_mtime_ns, current.st_ctime_ns) == original_stamp
            assert path.read_bytes() == data
        assert sources == sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / "src/djai").rglob("*.py"))
        assert tests == sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / "tests").rglob("*.py"))


def _observation(spectral, kinds, reports=None):
    """Declared synthetic scalar curves run through genuine frozen peak helpers.

    No FFT/PCM or true source claim: these controls reach metadata consumption.
    """
    reports = reports or [4096 + 4096 * i for i in range(len(kinds))]
    events = []
    for index, (kind, center) in enumerate(zip(kinds, reports)):
        event = {"index": index, "reported_native_frame": [center, 1], "rounded_report_center": center,
                 "rounding_residual": [0, 1], "neighborhood": [center - 1024, center + 1024],
                 "scales": [], "location_interval": None}
        if kind == "outside":
            event["status"] = "source_support_outside_unknown"
        else:
            for size in (256, 512):
                half = Fraction(size - 1, 2)
                first = max(0, -(-(center - 1024 - half) // 22))
                last = (center + 1024 - half) // 22
                starts = [i * 22 for i in range(first, last + 1)]
                values = [0.0] * len(starts)
                mid = len(starts) // 2
                if kind in ("narrow", "edge", "weakedge"):
                    values[mid] = 10.0
                if kind == "broad":
                    values[mid - 4] = values[mid + 4] = 10.0
                if kind in ("edge", "weakedge"):
                    values[0] = 10.0 if kind == "edge" else 8.0
                curve = [{"start_frame": start, "last_frame": start + size - 1,
                          "center_frame": [2 * start + size - 1, 2], "excess": value}
                         for start, value in zip(starts, values)]
                event["scales"].append({"window_frames": size, "hop_frames": 22, "curve": curve,
                                        **spectral.plateau_candidates(curve)})
            event.update(spectral.summarize_candidates(event["scales"]))
        events.append(event)
    return {"schema": "spectral-excess-location-observation-v1", "status": "measured_not_a_clock",
            "sample_rate_hz": 44100, "channels": 2, "native_frames": max(20000, max(reports) + 4096),
            "reported_event_count": len(events), "events": events,
            "all_events_narrow": all(event["status"] == "narrow_spectral_concentration" for event in events),
            "clock_activation": False, "calibrated_error_bound": False,
            "beat_truth": "unknown", "metrical_unit": "unknown", "onset_time": "unknown", "phrase": "unknown"}


def _truth_and_denominator(original, result):
    assert result["clock_activation"] is False and result["calibrated_error_bound"] is False
    assert result["beat_truth"] == result["metrical_unit"] == result["outside_search_competitors"] == "unknown"
    assert result["original_event_count"] == len(original["events"]) == len(result["events"])
    assert sum(result["consumer_status_counts"].values()) == len(original["events"])
    assert sum(result["feature_status_counts"].values()) == len(original["events"])
    assert [row["original_index"] for row in result["events"]] == list(range(len(original["events"])))
    assert result["observation_content_sha256"] == hashlib.sha256(_encoded(original)).hexdigest()
    for before, after in zip(original["events"], result["events"]):
        assert after["feature_status_original"] == before["status"]
        assert after["location_interval_original"] == before["location_interval"]


def test_C1_strong_clipped_edge_reaches_refusal_after_original_narrow_union(subjects):
    consumer, spectral = subjects
    observation = _observation(spectral, ["narrow", "edge", "narrow"])
    original = _encoded(observation)
    assert observation["events"][1]["status"] == "narrow_spectral_concentration"
    result = consumer.consume_observation(observation)
    assert result["events"][1]["consumer_status"] == "unavailable"
    warnings = result["events"][1]["boundary_warnings"]
    assert [row["window_frames"] for row in warnings] == [256, 512]
    assert all(not row["original_candidate"]["retained"] for row in warnings)
    assert [run["original_indices"] for run in result["runs"]] == [[0], [2]]
    assert _encoded(observation) == original
    _truth_and_denominator(observation, result)


def test_C2_broad_complete_intervals_form_full_run_without44frame_pruning(subjects):
    consumer, spectral = subjects
    observation = _observation(spectral, ["broad", "broad", "narrow"])
    assert all(Fraction(*event["location_width_frames"]) > 44 for event in observation["events"][:2])
    result = consumer.consume_observation(observation)
    assert result["consumer_status_counts"] == {"complete_interval_hypothesis": 3, "unavailable": 0}
    assert len(result["runs"]) == 1 and result["runs"][0]["original_indices"] == [0, 1, 2]
    assert result["runs"][0]["intervals_original"] == [event["location_interval"] for event in observation["events"]]
    assert result["runs"][0]["solver_has_enough_events"] is True
    assert "affine" not in result["runs"][0]  # Wrapper owns the separate pinned solver.
    _truth_and_denominator(observation, result)


def test_C3_missing_unknown_never_bridges_or_drops_original_event(subjects):
    consumer, spectral = subjects
    observation = _observation(spectral, ["narrow", "missing", "broad", "narrow", "missing"])
    result = consumer.consume_observation(observation)
    assert [run["original_indices"] for run in result["runs"]] == [[0], [2, 3]]
    assert [run["solver_has_enough_events"] for run in result["runs"]] == [False, True]
    assert [row["original_index"] for row in result["events"] if row["consumer_status"] == "unavailable"] == [1, 4]
    _truth_and_denominator(observation, result)


def test_C4_overlapping_original_intervals_remain_visible_both_unavailable(subjects):
    consumer, spectral = subjects
    observation = _observation(spectral, ["broad", "broad", "narrow"], [4096, 4100, 8192])
    result = consumer.consume_observation(observation)
    assert [row["consumer_status"] for row in result["events"]] == ["unavailable", "unavailable", "complete_interval_hypothesis"]
    assert [run["original_indices"] for run in result["runs"]] == [[2]]
    assert all("overlapping_or_reversed_location_intervals_unknown" in row["reasons"] for row in result["events"][:2])
    _truth_and_denominator(observation, result)


def test_C5_malformed_omitted_or_promoted_metadata_cannot_be_consumed(subjects):
    consumer, spectral = subjects
    original = _observation(spectral, ["narrow"])
    mutations = []
    for key, value in (("clock_activation", True), ("beat_truth", "qualified"),
                       ("reported_event_count", 2), ("sample_rate_hz", 44100.0)):
        changed = deepcopy(original); changed[key] = value; mutations.append(changed)
    changed = deepcopy(original); changed["events"][0]["scales"][0]["candidates"].pop(); mutations.append(changed)
    changed = deepcopy(original); changed["events"][0]["scales"][0]["curve"].pop(0); mutations.append(changed)
    changed = deepcopy(original); changed["events"][0]["scales"][0]["maximum_admitted_excess"] = float("nan"); mutations.append(changed)
    changed = deepcopy(original); del changed["events"][0]["reported_native_frame"]; mutations.append(changed)
    for changed in mutations:
        with pytest.raises(ValueError):
            consumer.consume_observation(changed)
    assert consumer.consume_observation(original)["consumer_status_counts"]["unavailable"] == 0


def test_C6_weak_edge_remains_recorded_no_global_absence_or_input_rebaseline(subjects):
    consumer, spectral = subjects
    observation = _observation(spectral, ["outside", "weakedge"], [0, 4096])
    original = _encoded(observation)
    result = consumer.consume_observation(observation)
    assert result["events"][1]["boundary_warnings"] == []
    assert result["events"][1]["consumer_status"] == "complete_interval_hypothesis"
    assert result["events"][0]["consumer_status"] == "unavailable"
    assert result["runs"][0]["original_indices"] == [1]
    assert result["events"][1]["edge_candidates_original"][0]["original_candidate"]["peak_excess"] == 8
    result["events"][1]["location_interval_original"][0][0] = -1
    assert _encoded(observation) == original
    assert observation["events"][1]["scales"][0]["candidates"][0]["peak_excess"] == 8
    fresh = consumer.consume_observation(observation)
    _truth_and_denominator(observation, fresh)
