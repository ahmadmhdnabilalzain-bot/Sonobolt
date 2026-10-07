"""RED integrity regressions for the actual public experiment driver.

No subprocess, model, decoder or audio rendering runs. Only their expensive
boundaries are replaced. Disk bytes, receipt parsing, file hashes, driver main
publication, and cleanup logic remain real. A clean main control must pass.

Proposed driver-owned addition: every completed worker case retains an
``artifact_identities`` map of absolute path -> {sha256, bytes}. It includes
output, core/controller/launch/request/map/planning/dependency receipts and
stdout/stderr. The parent retains those identities through final publication.
These fields describe verifier observations, not new application contracts.
"""
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
DRIVER = ROOT / "scripts" / "verify_autonomous_mix.py"


@pytest.fixture
def driver():
    spec = importlib.util.spec_from_file_location("public_driver_integrity_subject", DRIVER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, allow_nan=False, sort_keys=True), encoding="utf-8")


def test_read_receipt_returns_hash_of_the_exact_parsed_buffer(driver, tmp_path, monkeypatch):
    path = tmp_path / "receipt.json"
    original = b'{"status":"old"}'
    substituted = b'{"status":"new"}'
    path.write_bytes(original)
    original_open = Path.open
    opens = 0

    def swap_only_payload_read(self, *args, **kwargs):
        nonlocal opens
        if self == path:
            opens += 1
            # Both file_hash reads see the original bytes. The JSON read sees
            # another same-size valid document: deterministic A -> B -> A.
            if opens == 2:
                return io.BytesIO(substituted)
        return original_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", swap_only_payload_read)
    try:
        parsed, identity = driver.read_receipt(path)
    except ValueError as error:
        assert "receipt" in str(error).lower() or "identity" in str(error).lower()
    else:
        expected = digest(substituted if parsed["status"] == "new" else original)
        assert identity == expected, "Returned identity did not describe the bytes actually parsed."


@pytest.mark.parametrize("payload", [b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}'])
def test_nonfinite_receipts_remain_rejected(driver, tmp_path, payload):
    path = tmp_path / "bad.json"
    path.write_bytes(payload)
    with pytest.raises(ValueError, match="Nonfinite"):
        driver.read_receipt(path)


@pytest.fixture
def main_harness(driver, tmp_path, monkeypatch):
    """A completed child supplies real, initially intact authority files."""
    state = SimpleNamespace(now=100.0, artifacts={}, cleanup_calls=0, terminal_writes=0,
                            before_parent=None, on_cleanup=None, on_terminal=None)
    monkeypatch.setattr(driver, "ROOT", tmp_path)
    monkeypatch.setattr(driver.sys, "argv", [str(DRIVER)])
    monkeypatch.setattr(driver.uuid, "uuid4", lambda: SimpleNamespace(hex="regression"))
    monkeypatch.setattr(driver.time, "monotonic", lambda: state.now)
    monkeypatch.setattr(driver.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(driver.psutil, "virtual_memory", lambda: SimpleNamespace(available=8*1024**3))
    # Keep fixture construction two samples long; no audio file is decoded.
    real_arange = driver.np.arange
    monkeypatch.setattr(driver.np, "arange", lambda *args, **kwargs: real_arange(2))
    monkeypatch.setattr(driver.sf, "write", lambda path, *args, **kwargs: path.write_bytes(path.name.encode()))
    monkeypatch.setattr(driver, "inventory", lambda: {str(DRIVER): digest(DRIVER.read_bytes())})
    monkeypatch.setattr(driver, "_hidden", lambda: {})
    state.folder = tmp_path / "benchmarks" / "autonomous-mix" / "evaluation-regression"
    roles = ("output.wav", "core.json", "controller-result.json", "worker-launch.json",
             "request.json", "copied-map.json", "planning.json", "dependency.json",
             "public-stdout.json", "public-stderr.log")

    class FinishedChild:
        pid = 7654321
        returncode = 0

        def __init__(self, *args, **kwargs):
            protocol = json.loads((state.folder / "protocol.json").read_text(encoding="utf-8"))
            rows = []
            for case in protocol["cases"]:
                identities = {}
                for role in roles:
                    path = state.folder / "cli-cases" / case["case"] / role
                    write_json(path, {"case": case["case"], "role": role, "version": 1})
                    identities[str(path)] = {"sha256": digest(path.read_bytes()), "bytes": path.stat().st_size}
                    state.artifacts[(case["case"], role)] = path
                rows.append({"case": case["case"], "status": "complete", "validation_status": "complete",
                             "manifest_path": str(state.artifacts[(case["case"], "core.json")]),
                             "manifest_sha256": identities[str(state.artifacts[(case["case"], "core.json")])]["sha256"],
                             "artifact_identities": identities})
            state.original_summary = {"driver_policy": driver.DRIVER_POLICY, "cases": rows}
            write_json(state.folder / "worker-results.json", state.original_summary)
            if state.before_parent:
                state.before_parent()

        def poll(self):
            return 0

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(driver.subprocess, "Popen", FinishedChild)

    def cleanup(process, remembered):
        state.cleanup_calls += 1
        if state.on_cleanup:
            state.on_cleanup()
        return {"observed_process_count": 0, "alive_before_cleanup": [],
                "remaining_observed_pids": [], "errors": [], "cleanup_complete": True}

    monkeypatch.setattr(driver, "cleanup_owned", cleanup)

    def writer(path, data):
        write_json(path, data)
        if path.name == "results.json" and data.get("status") != "running":
            state.terminal_writes += 1
            if state.on_terminal:
                hook, state.on_terminal = state.on_terminal, None
                hook(path)

    monkeypatch.setattr(driver, "atomic_json", writer)

    def run():
        error = None
        try:
            driver.main()
        except (AssertionError, ValueError, OSError) as caught:
            error = caught
        result = json.loads((state.folder / "results.json").read_text(encoding="utf-8"))
        return result, error

    state.run = run
    return state


def assert_failure(result, error, *, reason):
    assert result["status"] == "failed", reason
    assert error is not None or result.get("error"), "Failure must retain a diagnostic."


def test_clean_completed_child_publishes_success(main_harness):
    result, error = main_harness.run()
    assert error is None
    assert result["status"] == "complete"
    assert main_harness.cleanup_calls == 1
    assert len(result["cases"]) == 3


def test_summary_identity_cannot_be_replaced_after_verified_read(driver, main_harness, monkeypatch):
    original_read = driver.read_receipt

    def replace_after_read(path):
        parsed, identity = original_read(path)
        if Path(path).name == "worker-results.json":
            replacement = deepcopy(parsed)
            replacement["cases"][0]["status"] = "failed"
            write_json(Path(path), replacement)
        return parsed, identity

    monkeypatch.setattr(driver, "read_receipt", replace_after_read)
    result, error = main_harness.run()
    assert_failure(result, error, reason="A later rehash must not certify a different summary than the parsed result.")


@pytest.mark.parametrize("role", ["output.wav", "core.json", "controller-result.json", "worker-launch.json",
                                  "request.json", "copied-map.json", "planning.json", "dependency.json",
                                  "public-stdout.json", "public-stderr.log"])
def test_earlier_case_authority_cannot_change_while_later_cases_finish(main_harness, role):
    def mutate():
        path = main_harness.artifacts[("2-source", role)]
        path.write_bytes(path.read_bytes().replace(b'"version": 1', b'"version": 2'))

    main_harness.before_parent = mutate
    result, error = main_harness.run()
    assert_failure(result, error, reason=f"Earlier case {role} changed after its worker validation.")


@pytest.mark.parametrize("callback", ["cleanup", "terminal_writer"])
@pytest.mark.parametrize("target", ["authority", "source", "protocol", "summary"])
def test_post_validation_callbacks_cannot_mutate_frozen_evidence(main_harness, callback, target):
    def mutate(*args):
        if target == "authority":
            path = main_harness.artifacts[("2-source", "output.wav")]
        elif target == "source":
            path = next((main_harness.folder / "sources").glob("*.wav"))
        else:
            path = main_harness.folder / ("protocol.json" if target == "protocol" else "worker-results.json")
        path.write_bytes(path.read_bytes() + b" ")

    if callback == "cleanup":
        main_harness.on_cleanup = mutate
    else:
        main_harness.on_terminal = mutate
    result, error = main_harness.run()
    assert_failure(result, error, reason=f"{callback} mutated {target} after ordinary validation.")


def test_terminal_writer_cannot_replace_the_published_result(main_harness):
    def mutate(path):
        result = json.loads(path.read_text(encoding="utf-8"))
        result["cases"][0]["manifest_sha256"] = "0" * 64
        write_json(path, result)

    main_harness.on_terminal = mutate
    result, error = main_harness.run()
    assert_failure(result, error, reason="Terminal on-disk success must equal the intended verified document.")


@pytest.mark.parametrize("callback", ["cleanup", "terminal_writer"])
def test_final_callbacks_cannot_cross_the_experiment_deadline(main_harness, callback):
    def advance(*args):
        main_harness.now = 700.001

    if callback == "cleanup":
        main_harness.on_cleanup = advance
    else:
        main_harness.on_terminal = advance
    result, error = main_harness.run()
    assert_failure(result, error, reason="The final result completed after the 600-second experiment limit.")


@pytest.mark.parametrize("failure", ["identity_changed", "access_denied"])
def test_discovery_failure_still_kills_remembered_matching_processes(driver, monkeypatch, failure):
    killed = []
    remembered = {11: 1.5, 22: 2.5, 33: 3.5}
    births = {11: 1.5, 22: 2.5, 33: 99.5}  # PID 33 has been reused: never kill it.

    class Process:
        def __init__(self, pid):
            self.pid = pid

        def create_time(self):
            return births[self.pid]

        def is_running(self):
            return self.pid not in killed

        def status(self):
            return "running"

        def memory_info(self):
            return SimpleNamespace(rss=0)

        def kill(self):
            killed.append(self.pid)

    def broken_discovery(process, identities):
        if failure == "access_denied":
            raise driver.psutil.AccessDenied(11)
        raise ValueError("Experiment worker identity changed during child discovery.")

    monkeypatch.setattr(driver.psutil, "Process", Process)
    monkeypatch.setattr(driver, "observe_owned", broken_discovery)
    child = SimpleNamespace(poll=lambda: 0)
    result = None
    try:
        result = driver.cleanup_owned(child, remembered)
    except (ValueError, driver.psutil.AccessDenied):
        pass
    assert set(killed) == {11, 22}, "Discovery failure skipped known matching owned processes."
    assert 33 not in killed, "A reused PID must never be killed."
    if result is not None:
        assert result["cleanup_complete"] is False
        assert result["errors"], "The discovery failure must remain visible even after remembered cleanup."
