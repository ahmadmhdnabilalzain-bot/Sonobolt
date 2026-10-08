"""Staged bounded technical choices; no musical-quality or voice-absence claim."""
from copy import deepcopy
import hashlib
import json
import math

from djai.candidate_proposals import propose_technique_candidates, source_time
from djai.contracts import validate_report
from djai.cut_boundaries import prepare_cut_evidence
from djai.passage_activity import summarize_activity
from djai.technique_controls import RATE, validate_controls
from djai.voice_activity_query import query_voice_activity


POLICY = "bounded-evidence-technique-selection-v1"
LIMITATIONS = [
    "Selection thresholds are uncalibrated technical trial rules, not musical-quality probabilities.",
    "Low dedicated detector scores and low separated-vocal energy do not establish voice absence.",
    "Protection covers observed timed words and voice display bins on the queried regions; estimates can be wrong.",
    "Source order, cues, tempo, duration and master fades remain those of the baseline regular-pulse planner.",
    "No style, phrase, chorus, harmonic compatibility or expert DJ artistic judgment is established.",
]


def _digest(value, limit=32*1024**2):
    digest = hashlib.sha256()
    size = 0
    encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    for piece in encoder.iterencode(value):
        encoded = piece.encode("utf-8")
        size += len(encoded)
        if size > limit:
            raise ValueError("Technique selection input exceeds its bounded JSON budget.")
        digest.update(encoded)
    return digest.hexdigest()


def _validate_features(report):
    frames = report["analysis"]["timbre"]["frames"]
    if not isinstance(frames, list) or len(frames) > 100000:
        raise ValueError("Invalid bounded technique feature frames.")
    for row in frames:
        for key, low, high in (("rms_dbfs", -10000, 10000), ("low_band_ratio", 0, 1),
                               ("onset_strength", 0, 1)):
            value = row.get(key)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or not low <= value <= high):
                raise ValueError("Invalid technique feature: "+key)


def _features(report, start, end):
    rows = [row for row in report["analysis"]["timbre"]["frames"]
            if start <= row["time_seconds"] < end]
    return {key: sum(row[key] for row in rows)/len(rows) if rows else None
            for key in ("rms_dbfs", "low_band_ratio", "onset_strength")}


def _region(track, start_frame, end_frame):
    return {"track_id": track["track_id"], "source_sha256": track["source_sha256"],
            "start_seconds": source_time(track, start_frame), "end_seconds": source_time(track, end_frame)}


def _regions(plan, index, candidate=None):
    outgoing, incoming = plan["tracks"][index:index+2]
    edge = plan["transitions"][index]
    if candidate is None or candidate["kind"] == "bass_exchange":
        return [_region(track, edge["start_frame"], edge["start_frame"]+edge["frames"])
                for track in (outgoing, incoming)]
    if candidate["kind"] == "cut_exchange":
        edge = candidate["transition"]
        # The renderer also silences incoming audio before the ramp and outgoing
        # audio after it. Protect the full affected overlap, not just the ramp.
        return [_region(track, edge["start_frame"], edge["start_frame"]+edge["frames"])
                for track in (outgoing, incoming)]
    control = candidate["effect_automation"][0]
    source_start = outgoing["start_frame"]+control["prepared_start_frame"]
    return [_region(outgoing, source_start, source_start+control["source_frames"]),
            _region(incoming, control["start_frame"], control["output_end_frame"])]


def _voice(report, region):
    result = {**region, "status": "unknown", "voice_absence_established": False}
    artifact = report["analysis"].get("dedicated_voice_activity")
    if artifact is None:
        return {**result, "reason_codes": ["dedicated_voice_activity_unknown"]}
    query = query_voice_activity(artifact, source_sha256=region["source_sha256"],
        start_seconds=region["start_seconds"], end_seconds=region["end_seconds"])
    values = query["observations"]
    positive = any(values[kind]["positive_duration_bin_count"] > 0 for kind in ("raw", "author_smoothed"))
    unknown = query["unknown_requested_seconds"] > 0 or any(
        values[kind]["max_on_intersected_display_bins"] is None for kind in ("raw", "author_smoothed"))
    status = "unknown" if unknown else "estimated_positive_scores" if positive else "estimated_low_scores"
    reasons = (["dedicated_voice_coverage_unknown"] if unknown else [])
    if positive:
        reasons.append("observed_positive_voice_bins")
    return {**result, "status": status, "query_sha256": query["query_sha256"],
            "artifact_semantic_sha256": query["artifact_semantic_sha256"],
            "covered_display_bin_seconds": query["covered_display_bin_seconds"],
            "unknown_requested_seconds": query["unknown_requested_seconds"],
            "observations": values, "reason_codes": reasons}


def _events(context, region, kind):
    evidence = getattr(context, kind)
    if evidence is None:
        return {"status": "unknown", "intersection_count": None}
    start, end = region["start_seconds"], region["end_seconds"]
    cursor = start
    for begin, finish in sorted(evidence["coverage"].tolist()):
        if begin > cursor+1e-9:
            break
        if finish >= cursor:
            cursor = max(cursor, finish)
        if cursor >= end:
            break
    if cursor < end:
        return {"status": "unknown", "intersection_count": None}
    count = sum(begin < end and finish > start for begin, finish in evidence["intervals"].tolist())
    return {"status": "estimated", "intersection_count": count}


def _protect(plan, index, candidate, reports, contexts):
    voices, observations, reasons = [], [], []
    for region in _regions(plan, index, candidate):
        report = reports[region["track_id"]]
        voice = _voice(report, region)
        voices.append(voice)
        reasons.extend(voice["reason_codes"])
        note = _events(contexts[region["track_id"]], region, "notes")
        word = _events(contexts[region["track_id"]], region, "words")
        if note["status"] == "unknown" or word["status"] == "unknown":
            reasons.append("note_or_word_coverage_unknown")
        if word["intersection_count"]:
            reasons.append("observed_word_intersection")
        if candidate["kind"] == "cut_exchange" and note["intersection_count"]:
            reasons.append("observed_note_ramp_intersection")
        activity = summarize_activity(report, region["start_seconds"], region["end_seconds"])
        vocal = activity["stems"]["vocals"]["sum_stem_energy_fraction"] if activity else None
        if vocal is None:
            reasons.append("separated_vocal_energy_unknown")
        elif vocal > .1:
            reasons.append("observed_vocal_energy_above_trial_limit")
        observations.append({**region, "notes": note, "words": word, "source_activity": activity})
    if candidate["kind"] == "scratch":
        actual = observations[0]
        activity = actual["source_activity"]
        drums = activity["stems"]["drums"]["sum_stem_energy_fraction"] if activity else None
        features = _features(reports[actual["track_id"]], actual["start_seconds"], actual["end_seconds"])
        if drums is None or drums < .8:
            reasons.append("actual_scratch_region_not_percussion_heavy")
        if features["onset_strength"] is None or features["onset_strength"] < .6:
            reasons.append("actual_scratch_region_onset_evidence_insufficient")
    return voices, observations, sorted(set(reasons))


def _preference(plan, index, reports):
    regions = _regions(plan, index)
    features = [_features(reports[region["track_id"]], region["start_seconds"], region["end_seconds"])
                for region in regions]
    observations = [{**region, "features": feature} for region, feature in zip(regions, features)]
    first, second = features
    if first["low_band_ratio"] is None or second["low_band_ratio"] is None:
        return "bass_exchange", ["low_band_evidence_unknown"], observations
    if first["low_band_ratio"] >= .35 and second["low_band_ratio"] >= .35:
        return "bass_exchange", ["both_passages_have_high_low_band_activity"], observations
    if first["rms_dbfs"] is None or second["rms_dbfs"] is None:
        return "bass_exchange", ["passage_level_evidence_unknown"], observations
    difference = second["rms_dbfs"]-first["rms_dbfs"]
    if difference >= 6:
        return "cut_exchange", ["incoming_level_rise_short_overlap_trial"], observations
    if difference <= -6:
        return "echo", ["incoming_level_fall_finite_echo_trial"], observations
    source = regions[0]
    activity = summarize_activity(reports[source["track_id"]], source["start_seconds"], source["end_seconds"])
    drums = activity["stems"]["drums"]["sum_stem_energy_fraction"] if activity else None
    observations[0]["source_activity"] = activity
    if (abs(difference) <= 3 and first["onset_strength"] is not None and first["onset_strength"] >= .6
            and drums is not None and drums >= .8):
        return "scratch", ["level_matched_onset_rich_percussive_trial"], observations
    return "bass_exchange", ["no_supported_nonbaseline_trial_condition"], observations


def select_techniques(planning, reports_by_track_id):
    """Add evidence choices to a genuine baseline envelope; do not alter timing.

    Missing optional evidence keeps the baseline. Malformed supplied evidence is
    rejected. Full source media/header validation remains a renderer obligation.
    """
    if not isinstance(planning, dict):
        raise ValueError("Technique selection requires a planning envelope.")
    _digest(planning, 2*1024**2)
    if planning.get("status") != "planned":
        return deepcopy(planning)
    plan = planning.get("plan")
    if (not isinstance(plan, dict) or plan.get("plan_schema_version") != "scheduled-performance-plan-v1"
            or _digest(plan, 2*1024**2) != planning.get("plan_sha256")
            or plan.get("request_sha256") != planning.get("request_sha256")):
        raise ValueError("Technique selection requires an unchanged source-bound baseline plan identity.")
    if not isinstance(reports_by_track_id, dict) or not 2 <= len(reports_by_track_id) <= 20:
        raise ValueError("Technique selection requires two to twenty source-bound reports.")
    saved_evidence = plan.get("planning_evidence")
    if not isinstance(saved_evidence, dict) or "technique_selection" in saved_evidence:
        raise ValueError("Technique selection requires original baseline planning evidence.")
    reports, identities, contexts = reports_by_track_id, {}, {}
    for track_id, report in reports.items():
        identities[track_id] = _digest(report)
        validate_report(report)
        _validate_features(report)
        contexts[track_id] = prepare_cut_evidence(report)
    recorded = saved_evidence.get("tracks")
    if not isinstance(recorded, list) or {row["track_id"]: row["analysis_sha256"] for row in recorded} != identities:
        raise ValueError("Baseline planning evidence does not match the supplied complete reports.")
    # This genuine proposal path validates source identities, complete baseline
    # geometry, rhythm, note/word provenance, and stem measurement contracts.
    proposals = propose_technique_candidates(plan, reports)
    result = deepcopy(planning)
    output = result["plan"]
    decisions, effects = [], []
    for index, proposed in enumerate(proposals["transitions"]):
        candidates = {row["kind"]: row for row in proposed["candidates"]}
        preferred, reasons, passage_observations = _preference(plan, index, reports)
        excluded = [{"kind": row["kind"], "reason_codes": ["proposal_unavailable"],
                     "proposal_reason": row["reason"]} for row in proposed["excluded"]]
        selected = "bass_exchange"
        observations = []
        if preferred != "bass_exchange" and preferred in candidates:
            candidate = candidates[preferred]
            voices, observations, blocked = _protect(plan, index, candidate, reports, contexts)
            if blocked:
                excluded.append({"kind": preferred, "reason_codes": blocked})
                reasons = ["preferred_candidate_blocked", *blocked]
            else:
                selected = preferred
                if "transition" in candidate:
                    output["transitions"][index] = deepcopy(candidate["transition"])
                effects.extend(deepcopy(candidate.get("effect_automation", [])))
        else:
            voices = [_voice(reports[region["track_id"]], region) for region in _regions(plan, index)]
            if preferred != "bass_exchange":
                reasons = ["preferred_candidate_unavailable"]
        decisions.append({"transition_index": index, "selected_kind": selected,
            "candidate_kinds": list(candidates), "reason_codes": reasons,
            "voice_observations": voices, "control_observations": observations,
            "passage_observations": passage_observations, "excluded": excluded})
    if effects or any(edge["technique"] != "bass_exchange" for edge in output["transitions"]):
        output["plan_schema_version"] = "scheduled-performance-plan-v2"
        output["effect_automation"] = effects
    validate_controls(output, output["tracks"], output["target_frames"])
    immutable = ("tracks", "target_frames", "sample_rate_hz", "request_sha256",
                 "master_fade_in_frames", "master_fade_out_frames")
    if any(output.get(key) != plan.get(key) for key in immutable):
        raise ValueError("Technique selection changed immutable schedule geometry.")
    output["planning_evidence"]["technique_selection"] = {
        "policy": POLICY, "basis": "uncalibrated_technical_heuristics",
        "artistic_quality_status": "not_evaluated", "baseline_plan_sha256": planning["plan_sha256"],
        "analysis_sha256_by_track_id": identities, "decisions": decisions,
        "limits": {"maximum_candidates_per_transition": 4, "maximum_selected_returns_per_transition": 1,
                   "low_band_ratio_trial_threshold": .35, "level_change_trial_db": 6,
                   "scratch_level_match_trial_db": 3, "scratch_onset_trial_threshold": .6,
                   "scratch_drum_fraction_trial_threshold": .8, "vocal_fraction_trial_limit": .1},
        "limitations": LIMITATIONS}
    for holder in (output, result):
        holder["limitations"] = [*holder.get("limitations", []), *LIMITATIONS]
    result["plan_sha256"] = _digest(output, 2*1024**2)
    _digest(result, 2*1024**2)
    return result
