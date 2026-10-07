"""New RED: cut suppression extends beyond the short gain-change ramp.

The existing 24-test suite and selector are frozen while these four cases run.
Fixtures carry real current report/plan/proposal contracts. No audio executes.
"""
import importlib.util
from pathlib import Path

import pytest

from djai.candidate_proposals import source_time
from djai.voice_activity_query import query_voice_activity


@pytest.fixture
def contract():
    path = Path(__file__).with_name("test_selection.py")
    spec = importlib.util.spec_from_file_location("selection_contract_fixture", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("side", ["outgoing", "incoming"])
@pytest.mark.parametrize("evidence", ["word", "voice"])
def test_cut_preserves_evidenced_content_suppressed_outside_its_clear_ramp(contract, side, evidence):
    request, reports = contract.fixture(profile="cut")
    baseline, candidate = contract.proposal(request, reports, "cut_exchange")
    edge = candidate["transition"]
    ramp_start = edge["cut_start_frame"]
    ramp_end = ramp_start + edge["cut_frames"]
    index = 0 if side == "outgoing" else 1
    track = baseline["plan"]["tracks"][index]
    if side == "outgoing":
        # The actual renderer gives the outgoing deck zero gain after its ramp.
        suppressed_start, suppressed_end = ramp_end, edge["start_frame"] + edge["frames"]
        first, last = .6, .8
    else:
        # The actual renderer gives the incoming deck zero gain before its ramp.
        suppressed_start, suppressed_end = edge["start_frame"], ramp_start
        first, last = .2, .4
    span = suppressed_end - suppressed_start
    assert span > contract.RATE//2, "Fixture must include a real suppressed region outside the cut ramp."
    begin = source_time(track, suppressed_start + round(first*span))
    end = source_time(track, suppressed_start + round(last*span))
    ramp_source_start = source_time(track, ramp_start)
    ramp_source_end = source_time(track, ramp_end)
    assert end < ramp_source_start if side == "incoming" else begin > ramp_source_end
    report = reports[index]
    identity = report["source"]["sha256"]
    if evidence == "word":
        words = report["analysis"]["lyrics"]["windows"][0]["segments"][0]["words"]
        words.append({"start_seconds": begin, "end_seconds": end, "text": "preserve this"})
    else:
        report["analysis"]["dedicated_voice_activity"] = contract.voice_artifact(
            identity, positive=(begin, end))

    # Neither the word nor raw/smoothed positive bins touch the short ramp.
    # The real proposal generator therefore still offers the cut. This avoids
    # a false pass caused by unrelated proposal rejection or malformed evidence.
    _, still_viable = contract.proposal(request, reports, "cut_exchange")
    assert still_viable["transition"] == edge
    ramp_query = query_voice_activity(report["analysis"]["dedicated_voice_activity"],
        source_sha256=identity, start_seconds=ramp_source_start, end_seconds=ramp_source_end)
    assert all(row["positive_duration_bin_count"] == 0 for row in ramp_query["observations"].values())

    result = contract.subject(request, reports)
    assert contract.edge_kind(result) == "bass_exchange", (
        f"Cut suppressed observed {side} {evidence} outside its clear ramp.")
    assert result["plan"]["tracks"] == baseline["plan"]["tracks"]
    assert result["plan"]["target_frames"] == request["target_frames"]
    decision = contract.selection(result)["decisions"][0]
    # A full-overlap query or an exact suppression-plus-ramp query is valid;
    # either must actually include the source interval being protected.
    queried = [row for row in decision["voice_observations"]
               if row["source_sha256"] == identity and row["start_seconds"] <= begin
               and row["end_seconds"] >= end]
    assert queried, "Decision provenance omitted the affected source interval outside the cut ramp."
    for row in queried:
        query = query_voice_activity(report["analysis"]["dedicated_voice_activity"],
            source_sha256=identity, start_seconds=row["start_seconds"], end_seconds=row["end_seconds"])
        assert row["query_sha256"] == query["query_sha256"]
        assert row["voice_absence_established"] is False
    reason = "observed_word_intersection" if evidence == "word" else "observed_positive_voice_bins"
    assert any(row["kind"] == "cut_exchange" and reason in row["reason_codes"]
               for row in decision["excluded"])
