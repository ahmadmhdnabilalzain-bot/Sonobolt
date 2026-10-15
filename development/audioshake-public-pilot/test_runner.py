"""Prospective HTTP/native/billing controls; execute only in reviewed cloud CI."""
import importlib.util
import json
from pathlib import Path
import time
import copy
import hashlib
import zipfile
from types import SimpleNamespace

import pytest

SPEC = importlib.util.spec_from_file_location("_audioshake_pilot_test_subject", Path(__file__).with_name("runner.py"))
D = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(D)


def models():
    return {"models": [{"id": name, "access": "enabled", "creditsPerMinute": 1,
        "outputFormats": ["wav"], "inputs": [{"taskFields": ["assetId"], "formats": {"audio": ["wav"]}}]}
        for name in ("bass", "drums")]}


class FakeClient:
    def __init__(self, response=None, error=None):
        self.calls = []
        self.response = response
        self.error = error

    def api(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        if self.error:
            raise self.error
        return self.response


def task(status="completed", **changes):
    value = {"id": "task-id", "assetId": "asset-id", "cost": 2,
        "targets": [{"id": "target-" + name, "model": name, "formats": ["wav"],
                     "status": status, "cost": 1, "duration": 30} for name in ("bass", "drums")]}
    value.update(changes)
    return value


def test_fixed_parent_case_format_and_budget_source():
    source = D.pin()
    assert source["parent"] == "5edda3ee3be500c25f90038ef6a70705eedabeff"
    assert source["cases"] == ["ORION", "WEB_CRAWLER"]
    assert source["global_credit_ceiling"] == 4
    assert source["input_format_policy"] == "PCM24_gain1_no_dither_no_clipping"
    assert source["published_rates"] == {"bass": 1, "drums": 1}


def test_models_accept_exact_enabled_rates_and_no_other_target():
    assert D.model_rates(models()) == {"bass": 1, "drums": 1}
    value = models()
    value["models"].append({"id": "vocals", "access": "enabled", "creditsPerMinute": 1})
    assert D.model_rates(value) == {"bass": 1, "drums": 1}


def test_models_reject_gating_prices_duplicates_and_missing_native_format():
    for field, wrong in (("access", "requestAccess"), ("access", "request_access"),
                         ("creditsPerMinute", float("nan")), ("creditsPerMinute", 2),
                         ("outputFormats", ["mp3"]), ("inputs", [])):
        value = models()
        value["models"][0][field] = wrong
        with pytest.raises(ValueError):
            D.model_rates(value)
    value = models()
    value["models"].append(value["models"][0])
    with pytest.raises(ValueError):
        D.model_rates(value)
    value = models()
    for model, price in zip(value["models"], (2, 0)):
        model["creditsPerMinute"] = price
    with pytest.raises(ValueError, match="fixed_unit_rates_required_before_POST"):
        D.model_rates(value)


def test_preflight_reserves_one_global_four_before_any_POST(tmp_path):
    client = FakeClient(models())
    path = tmp_path / "ledger"
    result = D.preflight(path, 10, client)
    assert [c[:2] for c in client.calls] == [("GET", "/models")]
    assert result["reserved_credits"] == 4 and result["account_balance_API_verified"] is False
    assert json.loads((path / "RESERVATION.json").read_bytes()) == result
    with pytest.raises(FileExistsError):
        D.preflight(path, 10, client)


def test_preflight_unknown_or_low_balance_makes_no_API_call(tmp_path):
    client = FakeClient(models())
    for value in (None, True, float("nan"), 3):
        with pytest.raises(ValueError):
            D.preflight(tmp_path / "not-created", value, client)
    assert client.calls == []


def test_uncertain_POST_is_durably_attempted_once_not_retried(tmp_path):
    client = FakeClient(error=TimeoutError("controlled unknown POST response"))
    with pytest.raises(TimeoutError):
        D.single_post(client, tmp_path, "broad-task", "/tasks", payload={"assetId": "a", "targets": []})
    assert (tmp_path / "broad-task-POST-ATTEMPT.json").is_file()
    with pytest.raises(FileExistsError):
        D.single_post(client, tmp_path, "broad-task", "/tasks", payload={"assetId": "a", "targets": []})
    assert len(client.calls) == 1 and not (tmp_path / "broad-task-POST-ACCEPTED.json").exists()


def test_POST_receipt_records_only_identifier_and_endpoint(tmp_path):
    client = FakeClient({"id": "asset-id", "url": "https://private-capability.example/value"})
    assert D.single_post(client, tmp_path, "original-upload", "/assets", payload={}) == "asset-id"
    row = json.loads((tmp_path / "original-upload-POST-ACCEPTED.json").read_bytes())
    assert row == {"id": "asset-id", "endpoint": "/assets"}
    for wrong in ("../path", "id?secret=value", "", None):
        with pytest.raises(ValueError):
            D.identifier(wrong)


def test_wait_task_joins_exact_task_asset_models_cost_and_duration(tmp_path):
    client = FakeClient(task())
    targets = D.wait_task(client, "task-id", "asset-id", ("bass", "drums"), tmp_path, "broad", time.monotonic())
    assert len(targets) == 2 and client.calls[0][:2] == ("GET", "/tasks/task-id")
    row = json.loads((tmp_path / "broad-TERMINAL.json").read_bytes())
    assert row["task_cost"] == 2 and "output" not in row["targets"][0]


def test_wait_task_refuses_wrong_source_or_target_before_return(tmp_path):
    for index, value in enumerate((task(assetId="different"), task(id="different"), task(targets=[]))):
        with pytest.raises(ValueError):
            D.wait_task(FakeClient(value), "task-id", "asset-id", ("bass", "drums"), tmp_path, str(index), time.monotonic())


def test_provider_errors_unknown_cost_and_overlong_duration_preserved(tmp_path):
    values = [task("error"), task(cost=3), task(cost=-1)]
    bad = task()
    bad["targets"][0]["duration"] = 61
    values.append(bad)
    for index, value in enumerate(values):
        with pytest.raises(ValueError):
            D.wait_task(FakeClient(value), "task-id", "asset-id", ("bass", "drums"), tmp_path, str(index), time.monotonic())
        assert (tmp_path / (str(index) + "-TERMINAL.json")).is_file()


def test_terminal_untrusted_strings_never_enter_metadata(tmp_path):
    secret = "https://storage.googleapis.com/private.wav?token=DO_NOT_PERSIST"
    for index, status in enumerate(("completed", "error")):
        value = task(status, cost=secret)
        for target in value["targets"]:
            target.update(cost=secret, duration=secret, error={"code": secret, "message": secret})
        with pytest.raises(ValueError, match="provider_target_error_no_retry" if status == "error" else "provider_cost_or_duration_outside_reserved_budget"):
            D.wait_task(FakeClient(value), "task-id", "asset-id", ("bass", "drums"), tmp_path, str(index), time.monotonic())
        raw = (tmp_path / (str(index) + "-TERMINAL.json")).read_bytes()
        assert b"DO_NOT_PERSIST" not in raw and b"https://" not in raw
        public = json.loads(raw)
        assert public["task_cost"] is None and public["completed_numeric_fields_valid"] is (status == "error")
        if status == "error":
            assert public["effective_cost"] is None and public["effective_cost_source"] == "unavailable"
        assert all(t["cost"] is None and t["duration"] is None and t["error_code"] is None for t in public["targets"])
    assert D.own_refusal(ValueError(secret)) is None
    assert D.own_refusal(RuntimeError("native_WAV_clock_or_encoding_differs")) is None
    assert D.own_refusal(ValueError("native_WAV_clock_or_encoding_differs")) == "native_WAV_clock_or_encoding_differs"


def test_output_roles_require_only_bass_drums_and_exact_WAV_descriptors(tmp_path, monkeypatch):
    client = SimpleNamespace(download=lambda url, path: path.write_bytes(b"controlled"))
    monkeypatch.setattr(D, "native", lambda path: (None, {"sha256": "controlled"}))
    targets = [{"model": name, "formats": ["wav"], "output": [
        {"name": name + ".wav", "format": "wav", "link": "https://storage.googleapis.com/test"}]} for name in ("bass", "drums")]
    assert set(D.save_outputs(client, targets, tmp_path)) == {"bass", "drums"}
    targets[0]["output"][0]["format"] = "mp3"
    with pytest.raises(ValueError):
        D.save_outputs(client, targets, tmp_path)


def test_native_and_PCM24_real_saved_geometry_and_quantization(tmp_path):
    import numpy as np
    import soundfile as sf
    original = tmp_path / "original.wav"
    target = tmp_path / "upload.wav"
    values = np.full((D.FRAMES, 2), .12345678, dtype=np.float32)
    values[0, 1] = -.23456789
    sf.write(original, values, 44100, subtype="FLOAT")
    result = D.pcm24(original, target)
    assert result["gain"] == 1 and result["converted"]["subtype"] == "PCM_24"
    assert result["max_abs_quantization_error"] <= 2**-23
    assert result["original"]["decoded_pcm_sha256"] != result["converted"]["decoded_pcm_sha256"]
    assert result["threshold_waiver_or_rescale"] is False
    raw = np.full((D.FRAMES, 2), .75, dtype=np.float32)
    sf.write(tmp_path / "bass.wav", raw, 44100, subtype="FLOAT")
    sf.write(tmp_path / "drums.wav", raw, 44100, subtype="FLOAT")
    combined = D.save_combined(tmp_path)
    summed, row = D.native(tmp_path / "combined-rhythm.wav")
    assert np.array_equal(summed, raw.astype("float64") * 2)
    assert combined["raw_sample_peak"] == 1.5 and combined["gain"] == 1
    assert combined["clipping_normalization_EQ_or_delay_fit"] is False


def test_native_wrong_clock_nonfinite_and_clipping_refuse_before_upload(tmp_path):
    import numpy as np
    import soundfile as sf
    source = tmp_path / "source.wav"
    target = tmp_path / "never-upload.wav"
    for value in (1.0, -1.0, float("nan")):
        sf.write(source, np.full((D.FRAMES, 2), value, dtype=np.float32), 44100, subtype="FLOAT")
        with pytest.raises(ValueError):
            D.pcm24(source, target)
        assert not target.exists()
    sf.write(source, np.zeros((D.FRAMES, 2), dtype=np.float32), 48000, subtype="FLOAT")
    with pytest.raises(ValueError):
        D.native(source)


def test_saved_WAVEX_PCM24_preserves_native_PCM_gain_and_refuses_wrong_clock(tmp_path):
    import numpy as np
    import soundfile as sf
    values = np.empty((D.FRAMES, 2), dtype=np.float32)
    values[:, 0] = .25
    values[:, 1] = -.5
    path = tmp_path / "provider-WAVEX.wav"
    sf.write(path, values, 44100, format="WAVEX", subtype="PCM_24")
    assert sf.info(path).format == "WAVEX"
    actual, row = D.native(path)
    assert np.array_equal(actual, values)
    assert row["sample_rate_hz"] == 44100 and row["channels"] == 2 and row["frames"] == D.FRAMES
    assert row["subtype"] == "PCM_24" and np.max(np.abs(actual)) == .5
    wrong = tmp_path / "wrong-clock-WAVEX.wav"
    sf.write(wrong, values, 48000, format="WAVEX", subtype="PCM_24")
    with pytest.raises(ValueError, match="native_WAV_clock_or_encoding_differs"):
        D.native(wrong)


def test_case_second_attempt_refuses_before_paid_POST(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger"
    client = FakeClient(models())
    D.preflight(ledger, 6, client)
    (ledger / "ORION").mkdir()
    monkeypatch.setattr(D, "helpers", lambda *args, **kwargs: pytest.fail("must not import helpers after duplicate attempt"))
    with pytest.raises(ValueError, match="ORION_existing_task_resume_only_WEB_new_task_only"):
        D.case_run("ORION", None, None, ledger, tmp_path / "case", client, time.monotonic())
    with pytest.raises(FileNotFoundError):
        D.case_run("WEB_CRAWLER", None, None, ledger, tmp_path / "web", client, time.monotonic())
    assert all(c[0] == "GET" for c in client.calls)


def test_optional_aggregate_uses_valid_completed_target_sum(tmp_path):
    for index, kind in enumerate(("missing", "null", "invalid_non_numeric_or_nonfinite")):
        value = task(cost=None)
        if kind == "missing":
            value.pop("cost")
        elif kind == "invalid_non_numeric_or_nonfinite":
            value["cost"] = "https://private.example/?token=DO_NOT_RETAIN"
        targets = D.wait_task(FakeClient(value), "task-id", "asset-id", ("bass", "drums"), tmp_path, str(index), time.monotonic())
        assert len(targets) == 2
        raw = (tmp_path / (str(index) + "-TERMINAL.json")).read_bytes()
        public = json.loads(raw)
        assert public["effective_cost"] == 2 and public["effective_cost_source"] == "validated_completed_target_cost_sum"
        assert public["task_cost"] is None and public["task_cost_kind"] == kind
        assert b"DO_NOT_RETAIN" not in raw


def test_bound_restore_resume_GET_only_and_input_mismatch_before_task_GET(tmp_path, monkeypatch):
    source = copy.deepcopy(D.pin())
    recovery = source["recovery"]
    prefix = recovery["old_prefix"]
    conversion = {"converted": {"sha256": "controlled-synthetic-input"}, "gain": 1}
    reservation = {"status": "reserved_before_any_POST", "cases": list(D.CASES),
                   "rates": {"bass": 1, "drums": 1}, "reserved_credits": 4, "case_max_credits": 2}
    values = {"ledger/RESERVATION.json": reservation,
        "ledger/ORION/broad-task-POST-ACCEPTED.json": {"endpoint": "/tasks", "id": recovery["task_id"]},
        "ledger/ORION/original-upload-POST-ACCEPTED.json": {"endpoint": "/assets", "id": recovery["asset_id"]},
        "ledger/ORION/broad-task-POST-ATTEMPT.json": {"synthetic": "attempt-before-POST"},
        "ledger/ORION/original-upload-POST-ATTEMPT.json": {"synthetic": "attempt-before-POST"},
        "predictions/ORION/UPLOAD-INPUT-IDENTITY.json": conversion,
        "predictions/ORION/FAILED.json": {"status": "original_failed_preserved"},
        "predictions/ORION/broad-TERMINAL.json": {"status": "original_optional_cost_refused"}}
    archive = tmp_path / "synthetic-old-original.zip"
    recovery["original_member_rows"] = {}
    with zipfile.ZipFile(archive, "w") as z:
        for relative, value in values.items():
            body = (json.dumps(value, sort_keys=True) + "\n").encode()
            z.writestr(prefix + relative, body)
            recovery["original_member_rows"][prefix + relative] = {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
    recovery["compact"] = {"id": 1, "bytes": archive.stat().st_size, "sha256": D.sha(archive)}
    monkeypatch.setattr(D, "pin", lambda: source)
    class GETOnly:
        def __init__(self): self.calls = []
        def api(self, method, path, **kwargs):
            self.calls.append((method, path))
            assert method == "GET", "Recovery must never POST"
            if path == "/models": return models()
            assert path == "/tasks/" + recovery["task_id"]
            response = task(id=recovery["task_id"], assetId=recovery["asset_id"])
            response.pop("cost")
            return response
    P = SimpleNamespace(admit_raw=lambda *args: {"root": tmp_path, "rows": {"constructed_input": {"path": "unused"}}, "proofs": [], "archive": {"synthetic": True}},
                        local=lambda root, relative: root / relative)
    monkeypatch.setattr(D, "helpers", lambda **kwargs: (P, SimpleNamespace(reprove=lambda proof: None), None, None))
    monkeypatch.setattr(D, "pcm24", lambda *args: copy.deepcopy(conversion))
    monkeypatch.setattr(D, "save_outputs", lambda *args: {"bass": {}, "drums": {}})
    monkeypatch.setattr(D, "save_combined", lambda *args: {"controlled_sum_seam": True})
    ledger = tmp_path / "ledger"
    D.restore(archive, ledger)
    client = GETOnly()
    result = D.case_run("ORION", tmp_path, archive, ledger, tmp_path / "outputs/ORION", client, time.monotonic(), resume=True)
    assert result["new_model_targets"] == {"bass": 0, "drums": 0}
    assert result["reused_completed_model_targets"] == {"bass": 1, "drums": 1}
    assert result["task_ids"] == [recovery["task_id"]]
    assert json.loads((ledger / "ORIGINAL-FAILED-HISTORY/FAILED.json").read_bytes())["status"] == "original_failed_preserved"
    ledger2 = tmp_path / "ledger2"
    D.restore(archive, ledger2)
    monkeypatch.setattr(D, "pcm24", lambda *args: {"different": "input"})
    second = GETOnly()
    with pytest.raises(ValueError, match="original_ORION_upload_conversion_identity_differs"):
        D.case_run("ORION", tmp_path, archive, ledger2, tmp_path / "different/ORION", second, time.monotonic(), resume=True)
    assert second.calls == [("GET", "/models")]


def test_missing_second_case_seal_blocks_numerical_gold_loading(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "helpers", lambda **kwargs: (None, None, None, None))
    (tmp_path / "ORION").mkdir()
    D.record(tmp_path / "ORION/OUTPUTS-SEALED.json", {"case": "ORION", "status": "all_three_outputs_sealed_before_gold"})
    with pytest.raises(FileNotFoundError):
        D.score("ORION", None, None, tmp_path, tmp_path / "scores", time.monotonic())


def test_client_keeps_API_key_off_storage_and_refuses_unsafe_hosts(tmp_path):
    client = D.Client(time.monotonic(), "controlled-test-key")
    calls = []
    class Response:
        status = 200
        headers = {}
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, *args): return b""
    client.opener = SimpleNamespace(open=lambda request, **kwargs: (calls.append(request) or Response()))
    client.download("https://storage.googleapis.com/fixed-public-output.wav?capability=value", tmp_path / "download.wav")
    assert not any(k.lower() == "x-api-key" for k, _ in calls[0].header_items())
    for url in ("http://storage.googleapis.com/a", "https://127.0.0.1/a", "https://evil.example/a",
                "https://user:password@storage.googleapis.com/a"):
        with pytest.raises(ValueError):
            client.download(url, tmp_path / "blocked.wav")
