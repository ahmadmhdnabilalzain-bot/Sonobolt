"""Actual current bootstrap admission and mocked discovery; no network or qualification."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import pytest

ROOT = Path(__file__).resolve().parents[2]
IDENTITY = json.loads((Path(__file__).parent / "SOURCE-IDENTITIES.json").read_text())
HEAD_AT_EXECUTION = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()

def subject():
    path = ROOT / IDENTITY["changed_live_file"]["path"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == IDENTITY["changed_live_file"]["sha256"]
    spec = importlib.util.spec_from_file_location("current_bootstrap_controls", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.POLICY_SHA == IDENTITY["policy_sha256"]
    assert module.ORIGINAL_SHA == IDENTITY["original_qualifier_sha256"]
    return module

def row(module, identifier=17, **overrides):
    value = {"id": identifier, "created_at": "2026-10-14T01:00:00Z", "run_attempt": 1,
             "head_sha": HEAD_AT_EXECUTION, "path": module.VERIFY_PATH,
             "event": "workflow_dispatch", "repository": {"full_name": module.REPO},
             "status": "completed", "conclusion": "success"}
    value.update(overrides)
    return value

def test_actual_git_blob_admission_and_recheck():
    m = subject(); sha = HEAD_AT_EXECUTION
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip() == sha
    retained = m.bind_sources(sha)
    assert set(retained) == {m.WRAPPER_PATH, m.ORIGINAL_PATH, m.POLICY_PATH, m.QUALIFY_PATH}
    m.recheck_sources(sha, retained)

def test_wrong_checkout_sha_refused():
    m = subject()
    with pytest.raises(ValueError, match="checkout SHA differs"):
        m.bind_sources(IDENTITY["published_predecessor"])

@pytest.mark.parametrize("field", ["POLICY_SHA", "ORIGINAL_SHA"])
def test_stale_review_pin_refused(monkeypatch, field):
    m = subject(); monkeypatch.setattr(m, field, "0" * 64)
    with pytest.raises(ValueError, match="Reviewed original qualifier or policy changed"):
        m.bind_sources(HEAD_AT_EXECUTION)

def test_retained_buffer_mutation_refused():
    m = subject(); sha = HEAD_AT_EXECUTION; retained = m.bind_sources(sha)
    raw, stamp = retained[m.POLICY_PATH]; retained[m.POLICY_PATH] = (raw + b" ", stamp)
    with pytest.raises(ValueError, match="Retained bootstrap authority changed"):
        m.recheck_sources(sha, retained)

def test_same_size_foreign_committed_buffer_refused(tmp_path):
    m = subject(); path = tmp_path / "authority.py"; path.write_bytes(b"changed!")
    with pytest.raises(ValueError, match="differs from committed original"):
        m.admit_file(path.resolve(), b"original")

def test_symlink_authority_refused(tmp_path):
    m = subject(); path = tmp_path / "authority.py"; path.write_bytes(b"original")
    alias = tmp_path / "alias.py"; alias.symlink_to(path)
    with pytest.raises(ValueError, match="aliased"):
        m.admit_file(alias.absolute(), b"original")

@pytest.mark.parametrize("damage", ["missing", "wrong_sha", "wrong_path", "wrong_event"])
def test_missing_exact_selected_run_never_falls_back(damage):
    m = subject(); value = row(m)
    if damage == "missing":
        values = []
    else:
        key, replacement = {"wrong_sha": ("head_sha", "b" * 40), "wrong_path": ("path", ".github/workflows/other.yml"), "wrong_event": ("event", "push")}[damage]
        value[key] = replacement; values = [value]
    with pytest.raises(ValueError, match="No exact-head"):
        m.select_latest({"total_count": len(values), "workflow_runs": values}, HEAD_AT_EXECUTION)

@pytest.mark.parametrize("status,conclusion", [("completed", "failure"), ("in_progress", None)])
def test_latest_failed_or_running_blocks_older_success(status, conclusion):
    m = subject(); older = row(m); newer = row(m, 18, created_at="2026-10-14T02:00:00Z", status=status, conclusion=conclusion)
    with pytest.raises(ValueError, match="older success cannot qualify"):
        m.select_latest({"total_count": 2, "workflow_runs": [older, newer]}, HEAD_AT_EXECUTION)

def test_truncated_page_refused():
    m = subject()
    with pytest.raises(ValueError, match="truncated"):
        m.select_latest({"total_count": 101, "workflow_runs": [row(m)]}, HEAD_AT_EXECUTION)

def test_duplicate_run_ids_refused():
    m = subject(); value = row(m)
    with pytest.raises(ValueError, match="duplicate"):
        m.select_latest({"total_count": 2, "workflow_runs": [value, copy.deepcopy(value)]}, HEAD_AT_EXECUTION)

def test_boolean_attempt_refused():
    m = subject(); value = row(m, run_attempt=True)
    with pytest.raises(ValueError, match="attempt is invalid"):
        m.select_latest({"total_count": 1, "workflow_runs": [value]}, HEAD_AT_EXECUTION)

class FakeAPI:
    def __init__(self, selected, detail):
        self.selected, self.detail = selected, detail
    def json(self, path):
        return {"total_count": 1, "workflow_runs": [self.selected]} if "?" in path else self.detail

def test_detail_attempt_mismatch_refused():
    m = subject(); value = row(m); detail = {**value, "run_attempt": 2}
    with pytest.raises(ValueError, match="differs from original run detail"):
        m.discovery(FakeAPI(value, detail), HEAD_AT_EXECUTION)

def test_valid_discovery_is_only_mocked_metadata():
    m = subject(); value = row(m)
    assert m.discovery(FakeAPI(value, copy.deepcopy(value)), HEAD_AT_EXECUTION) == value


def qualifier_subject():
    path = ROOT / "development/pyin-production-ci-candidate/qualify.py"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == IDENTITY["original_qualifier_sha256"]
    spec = importlib.util.spec_from_file_location("unchanged_original_qualifier_local_readers", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_complete_original_committed_source_reference_reader():
    m = qualifier_subject()
    sources = m.sources_from_git(HEAD_AT_EXECUTION)
    expected = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (ROOT / "src/djai").rglob("*.py")}
    for name in ["scripts/verify_native_mix.py", "scripts/verify_autonomous_mix.py"]:
        expected[name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    assert len(expected) == 123 and sources == expected


def test_complete_original_committed_adjacent_reader():
    m = qualifier_subject(); sources = m.sources_from_git(HEAD_AT_EXECUTION)
    policy = m.decode((ROOT / "development/pyin-production-ci-candidate/POLICY.json").read_bytes())
    manifest = m.committed_adjacent_packet(HEAD_AT_EXECUTION, policy, sources)
    assert manifest["current_closure_count"] == 587
    assert len(manifest["production_members"]) == 121
    assert len(manifest["permanent_test_members"]) == 134
    assert manifest["historical_original_closure_count"] == 341


def test_original_committed_reader_rejects_other_head():
    m = qualifier_subject()
    with pytest.raises(ValueError, match="Qualification checkout SHA differs"):
        m.sources_from_git(IDENTITY["published_predecessor"])


@pytest.mark.parametrize("field", [
    "pyin_ci", "pyin_setup", "arabic_origin", "connected_origin", "selector_origin"
])
def test_each_current_policy_reference_tampering_refused(monkeypatch, field):
    m = qualifier_subject(); original = m.decode
    def damaged(raw):
        value = original(raw)
        if value.get("schema") == "pyin-production-selected-software-policy-v1":
            if field == "pyin_ci":
                target = value["pyin_production"]["current_source_association_reference"]
            elif field == "pyin_setup":
                target = value["pyin_production"]["setup_current_source_association_reference"]
            else:
                index = {"arabic_origin": 0, "connected_origin": 2, "selector_origin": 7}[field]
                target = value["current_fixture_source_admissions"]["references"][index]
            target["sha256"] = "0" * 64
        return value
    monkeypatch.setattr(m, "decode", damaged)
    with pytest.raises(ValueError, match="Current pYIN committed source/test association differs"):
        m.sources_from_git(HEAD_AT_EXECUTION)
