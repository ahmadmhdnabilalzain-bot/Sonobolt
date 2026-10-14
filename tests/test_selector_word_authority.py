"""Reached selector authority negatives; genuine core and synthetic reports.

The original harness owns real source files and publication boundaries. Its
analyzer and default PCM writer are explicitly controlled; existing two real
DSP cases are collected separately without changes.
"""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "development/technique-integration-candidate/harness.py"
spec = importlib.util.spec_from_file_location("_ci_original_technique_harness", PATH)
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


@pytest.mark.parametrize("damage,expected", [
    ("stale-hash", "Selected complete plan identity changed"),
    ("forged-observation", "Selector returned a forged observed-word record"),
])
def test_selector_corruption_is_not_blessed_by_word_record_refresh(
        tmp_path, monkeypatch, damage, expected):
    job, paths, duration, context, calls = f.make_case(
        tmp_path, monkeypatch, profile="cut", count=3)
    genuine = job.select_techniques
    reached = []

    def select(planning, reports):
        result = genuine(planning, reports)
        assert f.kinds(result["plan"]) == ["cut_exchange", "echo"]
        reached.append(damage)
        if damage == "stale-hash":
            result["plan_sha256"] = "0" * 64
        else:
            result["plan"]["planning_evidence"]["observed_word_boundaries"][
                "protection_status"] = "caller_forged_record"
            result["plan_sha256"] = f.digest(result["plan"])
        return result

    monkeypatch.setattr(job, "select_techniques", select)
    result = job.create_mix(paths, duration_seconds=duration,
        instructions="keep upload order", output_root=tmp_path / "mix",
        execution_context=context)
    assert reached == [damage]
    assert result["status"] == "failed"
    assert expected in result["error"]["message"]
    assert calls["render"] == []
    assert result.get("render") is None


def test_original_planner_observation_cannot_be_rebaselined_by_selector_refresh(
        tmp_path, monkeypatch):
    job, paths, duration, context, calls = f.make_case(
        tmp_path, monkeypatch, profile="cut", count=3)
    genuine = job.plan_mix
    reached = []

    def planning(request, reports):
        result = genuine(request, reports)
        assert result["status"] == "planned"
        result["plan"]["planning_evidence"]["observed_word_boundaries"][
            "protection_status"] = "forged_before_selection"
        result["plan_sha256"] = f.digest(result["plan"])
        reached.append(True)
        return result

    monkeypatch.setattr(job, "plan_mix", planning)
    result = job.create_mix(paths, duration_seconds=duration,
        instructions="keep upload order", output_root=tmp_path / "mix",
        execution_context=context)
    assert reached == [True]
    assert result["status"] == "failed"
    assert "Original complete word observation differs" in result["error"]["message"]
    assert calls["render"] == []


def test_genuine_selected_cut_retains_explicit_unassessed_pair_and_full_publication(
        tmp_path, monkeypatch):
    job, paths, duration, context, calls = f.make_case(
        tmp_path, monkeypatch, profile="cut", count=3)
    result = job.create_mix(paths, duration_seconds=duration,
        instructions="keep upload order", output_root=tmp_path / "mix",
        execution_context=context)
    f.assert_selected_publication(result, calls, ["cut_exchange", "echo"])
    transitions = result["planning"]["plan"]["planning_evidence"][
        "observed_word_boundaries"]["paired_overlaps"]["transitions"]
    assert transitions[0]["status"] == "unassessed_technique"
    assert transitions[0]["technique"] == "cut_exchange"
    assert "paired_duration_frames" not in transitions[0]
    assert transitions[1]["technique"] == "bass_exchange"
