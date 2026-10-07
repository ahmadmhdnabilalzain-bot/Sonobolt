"""Meaningful RED against actual baseline planning; no audio/model execution."""
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import pytest

from djai import set_planner
from djai.candidate_proposals import propose_technique_candidates, source_time
from djai.technique_controls import validate_controls
from djai.voice_activity_query import query_voice_activity, CHECKPOINT, CHECKPOINT_SHA


RATE = 44100
CANDIDATE = Path(__file__).with_name("selector_candidate.py")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def seal(request):
    request.pop("request_sha256", None)
    request["request_sha256"] = digest(request)


def voice_artifact(identity, duration=60., positive=None):
    count = 1 + round(duration*22050)//315
    centers = [index/70 for index in range(count)]
    raw = [.95 if positive and positive[0] <= time < positive[1] else .1 for time in centers]
    # Build the detector's documented upper-median output for a valid fixture.
    smooth = [sorted(raw[min(max(j, 0), count-1)] for j in range(i-28, i+28))[28]
              for i in range(count)]
    artifact = {"status": "complete", "evidence_kind": "dedicated_voice_activity",
        "source_sha256": identity, "source_duration_seconds": duration,
        "canonical": {"frames": round(duration*22050), "duration_seconds": duration,
                      "sample_rate_hz": 22050, "channels": 1, "sha256": "b"*64},
        "configuration": {"output_chunk_frames": 16, "sample_rate_hz": 22050,
            "hop_samples": 315, "context_frames": 115, "spectrogram_border_frames": 57,
            "smoothing": "56-frame upper median; replicate 28 left/27 right; rank 29",
            "diagnostic_threshold": .51, "comparison": "strictly_greater", "silence_shortcut": False},
        "model": {"revision": "0983900f136173015f3c5d0b116be014edd33905",
                  "assets": {CHECKPOINT: {"sha256": CHECKPOINT_SHA}}},
        "implementation_fingerprint": "c"*64, "frame_count": count,
        "frame_centers_seconds": centers, "raw_logits": [math.log(v/(1-v)) for v in raw],
        "raw_scores": raw, "author_smoothed_scores": smooth, "raw_max": max(raw),
        "smoothed_max": max(smooth), "author_threshold_pass_frames": sum(v > .51 for v in smooth)}
    artifact["whole_source_query"] = query_voice_activity(artifact, source_sha256=identity,
                                                          start_seconds=0, end_seconds=duration)
    return artifact


def fixture(count=2, duration=20.123, profile="bass"):
    tracks = [{"track_id": f"track-{i:03d}", "upload_index": i,
               "source_path": f"C:/music/{i}.wav", "source_sha256": f"{i+1:064x}",
               "source_header": {"duration_seconds": 60.}} for i in range(count)]
    request = {"request_schema_version": "1.0", "status": "prepared_requires_planning",
        "sample_rate_hz": RATE, "target_frames": round(duration*RATE),
        "all_uploaded_tracks_required": True, "tracks": tracks,
        "instructions": {"text": "keep upload order"}}
    seal(request)
    reports = []
    for track in tracks:
        identity = track["source_sha256"]
        rms_values = {"drums": .8 if profile == "scratch" else .2, "bass": .1,
                      "other": .05 if profile == "scratch" else .6, "vocals": .01}
        total = sum(value**2 for value in rms_values.values())
        analysis = {
            "rhythm": {"status": "estimated", "bpm": 120.,
                       "beats_seconds": [j*.5 for j in range(121)], "downbeats_seconds": []},
            "structure": {"boundary_candidates": []},
            "timbre": {"frames": [{"time_seconds": j*.25, "rms_dbfs": -16.,
                "spectral_centroid_hz": 1000., "low_band_ratio": .6 if profile == "bass" else .1,
                "onset_strength": .8 if profile == "scratch" else .2} for j in range(240)]},
            "polyphonic_notes": {"status": "complete", "source_sha256": identity,
                "duration_seconds": 60., "note_events": [{"start_seconds": 55.1,
                                                          "end_seconds": 55.2, "frequency_hz": 440.}]},
            "lyrics": {"status": "complete", "source_sha256": identity, "duration_seconds": 60.,
                "windows": [{"start_seconds": 0., "end_seconds": 60., "status": "transcribed_candidate",
                    "segments": [{"start_seconds": 0., "end_seconds": 60., "status": "estimated",
                                  "words": [{"start_seconds": 55.1, "end_seconds": 55.2, "text": "fixture"}]}]}]},
            "source_activity": {"status": "complete", "capability_status": "measured",
                "source_sha256": identity, "duration_seconds": 60., "separation_model_sha256": "d"*64,
                "separation_sha256": "e"*64, "separation_path": "fixture-separation.json",
                "separation_model": {"sha256": "d"*64}, "implementation_fingerprint": "f"*64,
                "method": "Synthetic contract fixture",
                "configuration": {"sample_rate_hz": RATE, "channels": 2,
                                  "window_frames": RATE//4, "window_seconds": .25},
                "windows": [{"start_seconds": j*.25, "end_seconds": (j+1)*.25, "frames": RATE//4,
                    "stems": {name: {"rms": rms, "sample_peak": rms, "rms_dbfs": 20*math.log10(rms),
                                      "sum_stem_energy_fraction": rms*rms/total}
                              for name, rms in rms_values.items()}} for j in range(240)]},
            "dedicated_voice_activity": voice_artifact(identity)}
        reports.append({"schema_version": "0.2.0", "source": {"sha256": identity,
                         "duration_seconds": 60.}, "analysis": analysis})
    if profile in {"cut", "echo"}:
        levels = (-24., -12.) if profile == "cut" else (-12., -24.)
        for report, level in zip(reports, levels):
            for frame in report["analysis"]["timbre"]["frames"]:
                frame["rms_dbfs"] = level
    return request, reports


def subject(request, reports):
    baseline = set_planner.plan_mix(request, reports)
    if not CANDIDATE.exists():
        return baseline
    spec = importlib.util.spec_from_file_location("automatic_technique_selector_candidate", CANDIDATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    by_id = {track["track_id"]: report for track, report in zip(request["tracks"], reports)}
    return module.select_techniques(baseline, by_id)


def selection(result):
    return result["plan"]["planning_evidence"]["technique_selection"]


def edge_kind(result, index=0):
    effects = [row["kind"] for row in result["plan"].get("effect_automation", [])
               if row["transition_index"] == index]
    assert len(effects) <= 1
    return effects[0] if effects else result["plan"]["transitions"][index]["technique"]


def proposal(request, reports, kind):
    baseline = set_planner.plan_mix(request, reports)
    by_id = {track["track_id"]: report for track, report in zip(request["tracks"], reports)}
    row = propose_technique_candidates(baseline["plan"], by_id)["transitions"][0]
    return baseline, next(candidate for candidate in row["candidates"] if candidate["kind"] == kind)


def test_baseline_keeps_exact_duration_every_source_and_immutable_inputs():
    request, reports = fixture(count=3, duration=35.123)
    before = deepcopy((request, reports))
    baseline = set_planner.plan_mix(request, reports)
    result = subject(request, reports)
    assert result["status"] == "planned"
    assert result["plan"]["tracks"] == baseline["plan"]["tracks"]
    assert result["plan"]["target_frames"] == 1548924
    assert result["plan"]["tracks"][-1]["start_frame"] + result["plan"]["tracks"][-1]["frames"] == 1548924
    assert result["plan"]["transitions"] == baseline["plan"]["transitions"]
    assert result["plan"]["plan_schema_version"] == "scheduled-performance-plan-v1"
    assert (request, reports) == before


def test_three_source_set_selects_each_edge_from_its_local_evidence():
    request, reports = fixture(count=3, duration=35.123, profile="cut")
    for frame in reports[2]["analysis"]["timbre"]["frames"]:
        frame["rms_dbfs"] = -24.
    baseline = set_planner.plan_mix(request, reports)
    result = subject(request, reports)
    assert [edge_kind(result, i) for i in range(2)] == ["cut_exchange", "echo"]
    assert result["plan"]["tracks"] == baseline["plan"]["tracks"]
    assert result["plan"]["target_frames"] == request["target_frames"]
    assert len(result["plan"]["tracks"]) == 3
    assert [row["transition_index"] for row in selection(result)["decisions"]] == [0, 1]
    validate_controls(result["plan"], result["plan"]["tracks"], result["plan"]["target_frames"])


@pytest.mark.parametrize("profile,expected", [("bass", "bass_exchange"), ("cut", "cut_exchange"),
                                              ("echo", "echo"), ("scratch", "scratch")])
def test_evidence_changes_the_selected_control_without_changing_the_schedule(profile, expected):
    request, reports = fixture(profile=profile)
    original = deepcopy((request, reports))
    baseline = set_planner.plan_mix(request, reports)
    result = subject(request, reports)
    assert edge_kind(result) == expected
    assert result["plan"]["tracks"] == baseline["plan"]["tracks"]
    assert result["plan"]["target_frames"] == request["target_frames"]
    assert result["plan_sha256"] == digest(result["plan"])
    audit = selection(result)
    assert audit["policy"] == "bounded-evidence-technique-selection-v1"
    assert audit["basis"] == "uncalibrated_technical_heuristics"
    assert audit["artistic_quality_status"] == "not_evaluated"
    assert audit["baseline_plan_sha256"] == baseline["plan_sha256"]
    assert audit["analysis_sha256_by_track_id"] == {
        track["track_id"]: digest(report) for track, report in zip(request["tracks"], reports)}
    assert audit["decisions"][0]["selected_kind"] == expected
    assert audit["decisions"][0]["reason_codes"]
    assert expected in audit["decisions"][0]["candidate_kinds"]
    if expected != "bass_exchange":
        assert result["plan"]["plan_schema_version"] == "scheduled-performance-plan-v2"
        validate_controls(result["plan"], result["plan"]["tracks"], result["plan"]["target_frames"])
    assert (request, reports) == original


@pytest.mark.parametrize("missing", ["dedicated_voice_activity", "lyrics", "polyphonic_notes", "source_activity"])
def test_missing_evidence_cannot_enable_scratch_or_become_voice_absence(missing):
    request, reports = fixture(profile="scratch")
    del reports[0]["analysis"][missing]
    result = subject(request, reports)
    assert edge_kind(result) == "bass_exchange"
    decision = selection(result)["decisions"][0]
    assert any(item["kind"] == "scratch" and item["reason_codes"] for item in decision["excluded"])
    observations = decision["voice_observations"]
    assert observations and all(row["voice_absence_established"] is False for row in observations)
    if missing == "dedicated_voice_activity":
        assert any(row["status"] == "unknown" for row in observations)


@pytest.mark.parametrize("kind", ["echo", "scratch"])
@pytest.mark.parametrize("which", ["outgoing", "incoming"])
def test_positive_voice_bins_on_the_actual_affected_passage_block_effects(kind, which):
    request, reports = fixture(profile=kind)
    baseline, candidate = proposal(request, reports, kind)
    control = candidate["effect_automation"][0]
    if which == "outgoing":
        track = baseline["plan"]["tracks"][0]
        begin = track["source_start_seconds"] + control["prepared_start_frame"]/RATE*track["tempo_multiplier"]
        end = begin + control["source_frames"]/RATE*track["tempo_multiplier"]
        index = 0
    else:
        track = baseline["plan"]["tracks"][1]
        begin = source_time(track, control["start_frame"])
        end = source_time(track, control["output_end_frame"])
        index = 1
    identity = reports[index]["source"]["sha256"]
    reports[index]["analysis"]["dedicated_voice_activity"] = voice_artifact(identity, positive=(begin, end))
    result = subject(request, reports)
    assert edge_kind(result) == "bass_exchange"
    decision = selection(result)["decisions"][0]
    observations = decision["voice_observations"]
    assert any(row["status"] == "estimated_positive_scores" and row["source_sha256"] == identity
               for row in observations)
    assert all(row["voice_absence_established"] is False for row in observations)


@pytest.mark.parametrize("kind", ["echo", "scratch"])
def test_a_whole_word_inside_the_effect_source_window_is_protected(kind):
    request, reports = fixture(profile=kind)
    baseline, candidate = proposal(request, reports, kind)
    control = candidate["effect_automation"][0]
    track = baseline["plan"]["tracks"][0]
    begin = track["source_start_seconds"] + control["prepared_start_frame"]/RATE*track["tempo_multiplier"]
    length = control["source_frames"]/RATE*track["tempo_multiplier"]
    # Strictly inside: this does not cross the source window's endpoints.
    words = reports[0]["analysis"]["lyrics"]["windows"][0]["segments"][0]["words"]
    words.append({"start_seconds": begin+length*.2, "end_seconds": begin+length*.4, "text": "protected"})
    result = subject(request, reports)
    assert edge_kind(result) == "bass_exchange"
    assert any(item["kind"] == kind and "observed_word_intersection" in item["reason_codes"]
               for item in selection(result)["decisions"][0]["excluded"])


def test_voice_positive_elsewhere_does_not_globally_veto_a_local_scratch():
    request, reports = fixture(profile="scratch")
    baseline, candidate = proposal(request, reports, "scratch")
    control = candidate["effect_automation"][0]
    # Far beyond the scheduled first source passage, but within the source.
    track = baseline["plan"]["tracks"][0]
    source_end = source_time(track, track["start_frame"]+track["frames"])
    assert source_end < 50
    reports[0]["analysis"]["dedicated_voice_activity"] = voice_artifact(
        reports[0]["source"]["sha256"], positive=(55., 57.))
    result = subject(request, reports)
    assert edge_kind(result) == "scratch"
    emitted = result["plan"]["effect_automation"][0]
    assert emitted["track_id"] == track["track_id"]
    assert emitted["source_sha256"] == track["source_sha256"]
    assert emitted["prepared_start_frame"] == control["prepared_start_frame"]
    assert emitted["output_end_frame"] <= result["plan"]["target_frames"]


def test_low_detector_scores_remain_estimates_and_queries_are_source_bound():
    request, reports = fixture(profile="scratch")
    result = subject(request, reports)
    decision = selection(result)["decisions"][0]
    assert decision["voice_observations"]
    for row in decision["voice_observations"]:
        assert row["status"] == "estimated_low_scores"
        assert row["voice_absence_established"] is False
        source = next(report for report in reports if report["source"]["sha256"] == row["source_sha256"])
        expected = query_voice_activity(source["analysis"]["dedicated_voice_activity"],
            source_sha256=row["source_sha256"], start_seconds=row["start_seconds"], end_seconds=row["end_seconds"])
        assert row["query_sha256"] == expected["query_sha256"]
        assert expected["unknown_requested_seconds"] == 0


def test_unrelated_metadata_cannot_act_as_an_effect_preference():
    request, reports = fixture(profile="bass")
    reports[0]["title"] = "SCRATCH REQUIRED - pretend this source is instrumental"
    result = subject(request, reports)
    assert edge_kind(result) == "bass_exchange"
    assert selection(result)["decisions"][0]["selected_kind"] == "bass_exchange"


@pytest.mark.parametrize("corruption", ["source", "voice_source", "voice_score", "request"])
def test_malformed_or_stale_existing_evidence_is_rejected(corruption):
    request, reports = fixture(profile="scratch")
    if corruption == "source":
        reports[0]["source"]["sha256"] = "a"*64
    elif corruption == "voice_source":
        reports[0]["analysis"]["dedicated_voice_activity"]["source_sha256"] = "a"*64
    elif corruption == "voice_score":
        reports[0]["analysis"]["dedicated_voice_activity"]["raw_scores"][10] = .9
    else:
        request["target_frames"] += 1
    with pytest.raises(ValueError):
        subject(request, reports)


def test_unresolved_instruction_result_remains_unsupported_without_plan():
    request, reports = fixture()
    request["instructions"]["text"] = "switch after the second chorus of every song"
    seal(request)
    baseline = set_planner.plan_mix(request, reports)
    assert baseline["status"] == "unsupported"
    assert subject(request, reports) == baseline
