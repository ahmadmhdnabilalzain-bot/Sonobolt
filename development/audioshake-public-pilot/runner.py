"""Inactive, fixed public two-case AudioShake pilot; guarded cloud execution only."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
API = "https://api.audioshake.ai"
CASES = ("ORION", "WEB_CRAWLER")
FRAMES = 1323000


def pin():
    return json.loads((HERE / "SOURCE.json").read_bytes())


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if len(raw) > 4 * 1024**2:
        raise ValueError("metadata_leaf_bound")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def exact(relative, name):
    path = ROOT / relative
    expected = pin()["helpers"][relative]
    if path.stat().st_size != expected["bytes"] or sha(path) != expected["sha256"]:
        raise ValueError("published_helper_identity_changed")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if Path(module.__file__).resolve() != path.resolve():
        raise ValueError("helper_import_origin_changed")
    return module


def helpers(scoring=False):
    P = exact("development/coherent-five-group/provider.py", "_audioshake_raw_admission")
    F = exact("development/coherent-cc0-preview-candidate/fixture.py", "_audioshake_fixture")
    K = exact("development/coherent-bass-comparison/runner.py", "_audioshake_case_observation")
    for name in ("development/coherent-five-group/SOURCE.json", "development/coherent-bass-comparison/SOURCE.json"):
        expected = pin()["helpers"][name]
        if (ROOT / name).stat().st_size != expected["bytes"] or sha(ROOT / name) != expected["sha256"]:
            raise ValueError("published_association_identity_changed")
    T = None
    if scoring:
        # Original teacher imports its own runner by a generic name. Bind that
        # exact module for this import, then restore unrelated interpreter state.
        C = exact("development/kit-stem-separation-candidate/runner.py", "_audioshake_teacher_kernel")
        old = sys.modules.get("runner")
        sys.modules["runner"] = C
        try:
            T = exact("development/kit-stem-separation-candidate/teacher.py", "_audioshake_original_metrics")
        finally:
            if old is None:
                sys.modules.pop("runner", None)
            else:
                sys.modules["runner"] = old
    return P, F, K, T


def remaining(started):
    value = 600 - (time.monotonic() - started)
    if not math.isfinite(value) or value <= 0:
        raise TimeoutError("original_operation600_exhausted")
    return value


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("unexpected_HTTP_redirect")


class Client:
    def __init__(self, started, key):
        if not key or "\r" in key or "\n" in key:
            raise ValueError("missing_or_invalid_API_key")
        self.started = started
        self.key = key
        self.opener = urllib.request.build_opener(NoRedirect())

    def api(self, method, path, *, payload=None, upload=None):
        if not re.fullmatch(r"/(?:models|assets|tasks(?:/[A-Za-z0-9_-]{1,200})?)", path):
            raise ValueError("unapproved_API_endpoint")
        headers = {"x-api-key": self.key, "Accept": "application/json"}
        body = None
        if upload is not None:
            if method != "POST" or path != "/assets":
                raise ValueError("upload_endpoint_mismatch")
            boundary = "djai-" + uuid.uuid4().hex
            data = Path(upload).read_bytes()
            if len(data) > 12 * 1024**2:
                raise ValueError("upload_byte_bound")
            body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="fixture.wav"\r\n'
                    'Content-Type: audio/wav\r\n\r\n').encode() + data + f"\r\n--{boundary}--\r\n".encode()
            headers["Content-Type"] = "multipart/form-data; boundary=" + boundary
        elif payload is not None:
            body = json.dumps(payload, allow_nan=False).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(API + path, data=body, headers=headers, method=method)
        # POST is attempted exactly once. Exceptions are never retried here.
        with self.opener.open(request, timeout=min(60, remaining(self.started))) as response:
            if response.status != 200:
                raise ValueError("unexpected_API_status")
            raw = response.read(1024**2 + 1)
        if len(raw) > 1024**2:
            raise ValueError("API_JSON_bound")
        return json.loads(raw)

    def download(self, url, path):
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").lower()
        storage_host = (host == "storage.googleapis.com" or host.endswith(".storage.googleapis.com")
                        or host == "api.audioshake.ai" or host.endswith(".audioshake.ai")
                        or re.fullmatch(r"[a-z0-9.-]+\.s3(?:[.-][a-z0-9-]+)?\.amazonaws\.com", host))
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                or parsed.port not in (None, 443) or parsed.fragment or not storage_host):
            raise ValueError("invalid_output_capability_URL")
        # Separate unauthenticated request: never forward x-api-key to storage.
        request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
        total = 0
        with self.opener.open(request, timeout=min(60, remaining(self.started))) as response:
            if response.status != 200 or response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("invalid_output_download_response")
            with path.open("xb") as stream:
                while True:
                    remaining(self.started)
                    data = response.read(1024**2)
                    if not data:
                        break
                    total += len(data)
                    if total > 12 * 1024**2:
                        raise ValueError("output_WAV_byte_bound")
                    stream.write(data)


def identifier(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", value):
        raise ValueError("invalid_provider_identifier")
    return value


def model_rates(value):
    models = value.get("models")
    if type(models) is not list:
        raise ValueError("model_envelope_missing")
    found = {}
    for model in models:
        if model.get("id") not in ("bass", "drums"):
            continue
        name = model["id"]
        if name in found or model.get("access") != "enabled" or "wav" not in model.get("outputFormats", []):
            raise ValueError("model_unavailable_or_duplicate")
        price = model.get("creditsPerMinute")
        if type(price) not in (int, float) or not math.isfinite(price) or price < 0:
            raise ValueError("model_price_unknown")
        if not any("wav" in row.get("formats", {}).get("audio", [])
                   and "assetId" in row.get("taskFields", []) for row in model.get("inputs", [])):
            raise ValueError("model_WAV_asset_input_unavailable")
        found[name] = price
    if found != pin()["published_rates"]:
        raise ValueError("fixed_unit_rates_required_before_POST")
    return found


def preflight(work, confirmed_credits, client):
    if type(confirmed_credits) not in (int, float) or not math.isfinite(confirmed_credits) or confirmed_credits < 4:
        raise ValueError("root_confirmed_balance_below_four")
    rates = model_rates(client.api("GET", "/models"))
    work.mkdir(parents=True, exist_ok=False)
    value = {"status": "reserved_before_any_POST", "cases": list(CASES), "rates": rates,
             "reserved_credits": 4, "account_balance_confirmed_by_root": confirmed_credits,
             "account_balance_API_verified": False, "case_max_credits": 2,
             "fixed_minutes_each_stage": 1, "parallel_case_execution_allowed": False,
             "format_policy": "PCM24_gain1_no_dither_no_clipping"}
    record(work / "RESERVATION.json", value)
    return value


def restore(archive, work):
    recovery = pin()["recovery"]
    expected = recovery["compact"]
    if archive.stat().st_size != expected["bytes"] or sha(archive) != expected["sha256"]:
        raise ValueError("original_compact_identity_differs")
    work.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist()) != len(set(z.namelist())) or z.testzip() is not None:
            raise ValueError("original_compact_duplicate_or_CRC_failure")
        for name, row in recovery["original_member_rows"].items():
            body = z.read(name)
            if len(body) != row["bytes"] or hashlib.sha256(body).hexdigest() != row["sha256"]:
                raise ValueError("original_recovery_receipt_differs")
            relative = name.removeprefix(recovery["old_prefix"])
            if relative.startswith("ledger/"):
                destination = work / relative.removeprefix("ledger/")
            else:
                destination = work / "ORIGINAL-FAILED-HISTORY" / Path(relative).name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(body)
    reservation = json.loads((work / "RESERVATION.json").read_bytes())
    if reservation["reserved_credits"] != 4 or reservation["case_max_credits"] != 2:
        raise ValueError("original_four_credit_reservation_differs")
    for label, endpoint, wanted in (("broad-task", "/tasks", recovery["task_id"]),
                                     ("original-upload", "/assets", recovery["asset_id"])):
        accepted = json.loads((work / "ORION" / (label + "-POST-ACCEPTED.json")).read_bytes())
        if accepted != {"endpoint": endpoint, "id": wanted}:
            raise ValueError("original_accepted_provider_identity_differs")
    record(work / "RECOVERY-LIFETIME.json", {"status": "original_reservation_imported_not_recreated",
        "original_compact": expected, "already_spent_ORION": 2, "new_WEB_max": 2,
        "lifetime_max": 4, "ORION_GET_only": True, "original_failure_preserved": True})
    return {"status": "original_reservation_imported_not_recreated"}


def native(path):
    import numpy as np
    import soundfile as sf
    info = sf.info(path)
    if (info.samplerate != 44100 or info.channels != 2 or info.frames != FRAMES
            or info.format not in ("WAV", "WAVEX") or info.subtype not in ("PCM_16", "PCM_24", "PCM_32", "FLOAT")):
        raise ValueError("native_WAV_clock_or_encoding_differs")
    values, rate = sf.read(path, dtype="float32", always_2d=True)
    if rate != 44100 or values.shape != (FRAMES, 2) or not np.isfinite(values).all():
        raise ValueError("nonfinite_or_invalid_native_PCM")
    pcm = hashlib.sha256(values.astype("<f4", copy=False).tobytes(order="C")).hexdigest()
    return values, {"bytes": path.stat().st_size, "sha256": sha(path), "decoded_pcm_sha256": pcm,
                    "sample_rate_hz": 44100, "channels": 2, "frames": FRAMES, "subtype": info.subtype}


def pcm24(source, target):
    import numpy as np
    import soundfile as sf
    values, original = native(source)
    peak = float(np.max(np.abs(values)))
    if peak >= 1:
        raise ValueError("PCM24_conversion_would_clip_refuse_before_POST")
    sf.write(target, values, 44100, format="WAV", subtype="PCM_24")
    saved, converted = native(target)
    difference = saved.astype("float64") - values.astype("float64")
    error = float(np.max(np.abs(difference)))
    if error > 2**-23:
        raise ValueError("PCM24_quantization_loss_exceeds_one_LSB")
    return {"policy": "PCM24_gain1_no_dither_no_clipping", "gain": 1,
            "original": original, "converted": converted, "original_sample_peak": peak,
            "max_abs_quantization_error": error, "quantization_error_energy": float(np.sum(difference**2)),
            "threshold_waiver_or_rescale": False}


def single_post(client, ledger, label, path, *, payload=None, upload=None):
    attempt = ledger / (label + "-POST-ATTEMPT.json")
    record(attempt, {"status": "attempt_recorded_before_network", "endpoint": path,
                     "method": "POST", "automatic_retry_allowed": False,
                     "body_sha256": sha(upload) if upload else hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()})
    response = client.api("POST", path, payload=payload, upload=upload)
    result_id = identifier(response.get("id"))
    record(ledger / (label + "-POST-ACCEPTED.json"), {"id": result_id, "endpoint": path})
    return result_id


def wait_task(client, task_id, asset_id, models, work, label, started):
    expected = set(models)
    def number(value):
        if type(value) is int:
            return value if value.bit_length() <= 128 else None
        return value if type(value) is float and math.isfinite(value) else None
    while True:
        remaining(started)
        task = client.api("GET", "/tasks/" + identifier(task_id))
        if task.get("id") != task_id or task.get("assetId") != asset_id:
            raise ValueError("task_source_or_id_changed")
        targets = task.get("targets")
        if type(targets) is not list or len(targets) != len(expected) or {t.get("model") for t in targets} != expected:
            raise ValueError("task_target_set_changed")
        statuses = [t.get("status") for t in targets]
        if any(s not in ("processing", "completed", "error") for s in statuses):
            raise ValueError("unknown_target_status")
        public = {"task_id": task_id, "asset_id": asset_id, "targets": [
            {"id": identifier(t.get("id")), "model": t["model"], "status": t["status"],
             "cost": number(t.get("cost")), "duration": number(t.get("duration")),
             "error_code": number(t.get("error", {}).get("code")) if type(t.get("error")) is dict else None}
            for t in targets], "task_cost": number(task.get("cost"))}
        public["task_cost_kind"] = ("missing" if "cost" not in task else "null" if task["cost"] is None
            else "numeric" if public["task_cost"] is not None else "invalid_non_numeric_or_nonfinite")
        if all(s in ("completed", "error") for s in statuses):
            rates = pin()["published_rates"]
            numeric_valid = all(t["cost"] is not None and 0 <= t["cost"] <= rates[t["model"]]
                and t["duration"] is not None and 0 < t["duration"] <= 60
                for t in public["targets"] if t["status"] == "completed")
            target_cost = sum(t["cost"] for t in public["targets"]) if numeric_valid and "error" not in statuses else None
            cost = public["task_cost"]
            numeric_valid = numeric_valid and (cost is None or 0 <= cost <= sum(rates[m] for m in expected))
            public["effective_cost"] = target_cost
            public["effective_cost_source"] = "validated_completed_target_cost_sum" if target_cost is not None else "unavailable"
            public["completed_numeric_fields_valid"] = numeric_valid
            public["invalid_numeric_fields_projected_to_null"] = True
            record(work / (label + "-TERMINAL.json"), public)
            if "error" in statuses:
                raise ValueError("provider_target_error_no_retry")
            if not numeric_valid:
                raise ValueError("provider_cost_or_duration_outside_reserved_budget")
            return targets
        time.sleep(min(5, remaining(started)))


def save_outputs(client, targets, work):
    rows = {}
    for target in targets:
        outputs = target.get("output")
        if target.get("formats") != ["wav"] or type(outputs) is not list or len(outputs) != 1:
            raise ValueError("output_count_or_format_changed")
        for output in outputs:
            if output.get("format") != "wav" or type(output.get("name")) is not str:
                raise ValueError("invalid_WAV_output_descriptor")
            name = target["model"]
            if name not in ("bass", "drums"):
                raise ValueError("unrequested_output_role")
            if name in rows:
                raise ValueError("duplicate_output_role")
            path = work / (name + ".wav")
            client.download(output["link"], path)
            _, identity = native(path)
            rows[name] = {"relative_path": path.name, **identity}
    if set(rows) != {"bass", "drums"}:
        raise ValueError("output_roles_incomplete")
    return rows


def save_combined(work):
    import numpy as np
    import soundfile as sf
    bass, bass_row = native(work / "bass.wav")
    drums, drums_row = native(work / "drums.wav")
    summed = bass.astype("float64") + drums.astype("float64")
    rounded = summed.astype("float32")
    if not np.isfinite(rounded).all():
        raise ValueError("combined_rhythm_nonfinite")
    path = work / "combined-rhythm.wav"
    if path.exists():
        raise FileExistsError("combined_output_already_exists")
    sf.write(path, rounded, 44100, format="WAV", subtype="FLOAT")
    actual, row = native(path)
    if not np.array_equal(actual, rounded):
        raise ValueError("saved_combined_PCM_changed")
    return {"relative_path": path.name, **row, "sum_source_pcm_sha256": {
        "bass": bass_row["decoded_pcm_sha256"], "drums": drums_row["decoded_pcm_sha256"]},
        "max_float32_sum_roundoff": float(np.max(np.abs(actual.astype("float64") - summed))),
        "raw_sample_peak": float(np.max(np.abs(actual))), "gain": 1,
        "clipping_normalization_EQ_or_delay_fit": False}


def case_run(case, extracted, archive, ledger, work, client, started, *, resume=False):
    if case not in CASES:
        raise ValueError("fixed_case_required")
    if (case == "ORION") != resume:
        raise ValueError("ORION_existing_task_resume_only_WEB_new_task_only")
    recovery = pin()["recovery"]
    lifetime = json.loads((ledger / "RECOVERY-LIFETIME.json").read_bytes())
    if (lifetime["original_compact"] != recovery["compact"] or lifetime["already_spent_ORION"] != 2
            or lifetime["new_WEB_max"] != 2 or lifetime["lifetime_max"] != 4 or lifetime["ORION_GET_only"] is not True):
        raise ValueError("original_lifetime_budget_not_bound")
    for name, expected in recovery["original_member_rows"].items():
        prefix = recovery["old_prefix"] + "ledger/"
        if name.startswith(prefix):
            path = ledger / name.removeprefix(prefix)
            if path.stat().st_size != expected["bytes"] or sha(path) != expected["sha256"]:
                raise ValueError("imported_original_ledger_receipt_changed")
    if not resume:
        prior_seal = work.parent / "ORION/OUTPUTS-SEALED.json"
        prior_terminal = json.loads((ledger / "ORION/TERMINAL.json").read_bytes())
        if prior_terminal["seal_sha256"] != sha(prior_seal):
            raise ValueError("recovered_ORION_seal_required_before_WEB_POST")
        prior = json.loads(prior_seal.read_bytes())
        if prior["task_ids"] != [recovery["task_id"]] or prior["case"] != "ORION" or prior["status"] != "all_three_outputs_sealed_before_gold":
            raise ValueError("recovered_ORION_task_seal_binding_differs")
    reservation = json.loads((ledger / "RESERVATION.json").read_bytes())
    if (reservation["status"] != "reserved_before_any_POST" or reservation["cases"] != list(CASES)
            or reservation["reserved_credits"] != 4 or reservation["case_max_credits"] != 2):
        raise ValueError("fixed_global_reservation_missing")
    if model_rates(client.api("GET", "/models")) != reservation["rates"]:
        raise ValueError("account_rates_changed_after_reservation")
    attempt = ledger / case
    if resume:
        record(attempt / "GET-ONLY-RESUME-ATTEMPT.json", {"task_id": recovery["task_id"], "new_POSTs_allowed": 0})
    else:
        attempt.mkdir(exist_ok=False)
    work.mkdir(parents=True, exist_ok=False)
    P, F, K, _ = helpers()
    data = P.admit_raw(extracted, archive, case, F, K, started)
    for proof in data["proofs"]:
        F.reprove(proof)
    original_path = P.local(data["root"], data["rows"]["constructed_input"]["path"])
    conversion = pcm24(original_path, work / "upload-original-PCM24.wav")
    record(work / "UPLOAD-INPUT-IDENTITY.json", conversion)
    if resume:
        old_conversion = json.loads((ledger / "ORIGINAL-FAILED-HISTORY/UPLOAD-INPUT-IDENTITY.json").read_bytes())
        if conversion != old_conversion:
            raise ValueError("original_ORION_upload_conversion_identity_differs")
        accepted = json.loads((attempt / "original-upload-POST-ACCEPTED.json").read_bytes())
        accepted_task = json.loads((attempt / "broad-task-POST-ACCEPTED.json").read_bytes())
        if accepted != {"endpoint": "/assets", "id": recovery["asset_id"]} or accepted_task != {"endpoint": "/tasks", "id": recovery["task_id"]}:
            raise ValueError("original_ORION_accepted_task_binding_differs")
        asset, task = recovery["asset_id"], recovery["task_id"]
    else:
        asset = single_post(client, attempt, "original-upload", "/assets", upload=work / "upload-original-PCM24.wav")
        task = single_post(client, attempt, "broad-task", "/tasks", payload={"assetId": asset, "targets": [
            {"model": "bass", "formats": ["wav"]}, {"model": "drums", "formats": ["wav"]}],
            "metadata": json.dumps({"case": case, "input_sha256": conversion["converted"]["sha256"]})})
    stage1 = save_outputs(client, wait_task(client, task, asset, ("bass", "drums"), work, "broad", started), work)
    combined = save_combined(work)
    for proof in data["proofs"]:
        F.reprove(proof)
    result = {"status": "all_three_outputs_sealed_before_gold", "case": case,
              "input_archive": data["archive"], "outputs": {**stage1, "combined_rhythm": combined},
              "input_conversion": conversion,
              "rates": reservation["rates"], "maximum_charged_credits_reserved": 2,
              "task_ids": [task], "GT_numerical_loading_before_seal": False,
              "new_model_targets": {"bass": 0 if resume else 1, "drums": 0 if resume else 1},
              "reused_completed_model_targets": {"bass": 1 if resume else 0, "drums": 1 if resume else 0},
              "lifetime_credit_accounting": {"prior_ORION": 2, "maximum_new_WEB": 2, "maximum_lifetime": 4},
              "quality_accepted": False, "queue_fit_original600_established": False}
    remaining(started)
    record(work / "OUTPUTS-SEALED.json", result)
    record(attempt / "TERMINAL.json", {"status": result["status"], "seal_sha256": sha(work / "OUTPUTS-SEALED.json")})
    return result


def score(case, extracted, archive, both_work, work, started):
    import numpy as np
    P, F, K, T = helpers(scoring=True)
    # Both terminal predictions must exist before any GT arrays are read.
    for name in CASES:
        seal = json.loads((both_work / name / "OUTPUTS-SEALED.json").read_bytes())
        if seal["case"] != name or seal["status"] != "all_three_outputs_sealed_before_gold":
            raise ValueError("both_fixed_prediction_seals_required_before_gold")
    sealed = json.loads((both_work / case / "OUTPUTS-SEALED.json").read_bytes())
    data = P.admit_raw(extracted, archive, case, F, K, started)
    arrays = {}
    output_proofs = []
    for name, row in sealed["outputs"].items():
        path = both_work / case / row["relative_path"]
        value, actual = native(path)
        if actual != {k: row[k] for k in actual}:
            raise ValueError("sealed_output_changed")
        output_proofs.append(F.hold(path))
        arrays[name] = value
    references = {name: P.load(data["rows"]["GT_" + name], data["root"], F) for name in ("bass", "kick", "nonkick_percussion")}
    drums_reference = references["kick"].astype("float64") + references["nonkick_percussion"].astype("float64")
    combined_reference = references["bass"].astype("float64") + drums_reference
    support = data["freeze"]["group_support"]
    combined_support = sorted({tuple(r) for name in references for r in support[name]})
    drum_support = sorted({tuple(r) for name in ("kick", "nonkick_percussion") for r in support[name]})
    metrics = {
        "combined_rhythm": T.measure_named(combined_reference, arrays["combined_rhythm"], combined_support, rate=44100),
        "bass_diagnostic": T.measure_named(references["bass"], arrays["bass"], support["bass"], rate=44100),
        "drums_diagnostic": T.measure_named(drums_reference, arrays["drums"], drum_support, rate=44100)}
    if metrics["bass_diagnostic"]["reference_energy"] != data["freeze"]["group_references"]["bass"]["energy"]:
        raise ValueError("original_bass_reference_energy_changed")
    old_bass = P.load(data["rows"]["raw_SW_bass"], data["root"], F)
    old_drums = P.load(data["rows"]["raw_SW_drums"], data["root"], F)
    old_combined = old_bass.astype("float64") + old_drums.astype("float64")
    old_metric = T.measure_named(combined_reference, old_combined, combined_support, rate=44100)
    criteria = data["freeze"]["criteria"]["value"]
    metric = metrics["combined_rhythm"]
    if metric["reference_energy"] <= 0:
        raise ValueError("positive_combined_reference_required")
    checks = {"combined_rhythm_snr": metric["snr_status"] == "exact_zero_error" or
              metric["snr_status"] == "finite" and metric["snr_db"] >= criteria["positive_group_raw_snr_db_min"]}
    old_result = json.loads(P.local(data["root"], "metadata/measurement/COHERENT-BASS-COMPARISON-RESULT.json").read_bytes())
    for proof in [*data["proofs"], *output_proofs]:
        F.reprove(proof)
    remaining(started)
    work.mkdir(parents=True, exist_ok=False)
    result = {"status": "measured", "case": case, "fixed_denominator": 2, "metrics": metrics,
              "prior_saved_SW_combined_rhythm_metric": old_metric,
              "prior_bass_metrics": old_result["metrics"],
              "checks": checks, "applicable_screen_passed": all(checks.values()),
              "full_original_screen_evaluated": False, "off_support_vacuous_not_passed": True,
              "individual_hat_attack_and_vocal_quality_evaluated": False, "professional_quality_accepted": False,
              "acceptance_scope": "User-approved combined bass+full-kit rhythm bed; original individual bass/kick failures remain separate, not solved.",
              "per_head_kick_or_three_dB_improvement_evaluated": False,
              "gain_fit_delay_fit_EQ_filter_or_provider_selection": False,
              "source_output_seal_sha256": sha(both_work / case / "OUTPUTS-SEALED.json")}
    record(work / "AUDIOSHAKE-PILOT-RESULT.json", result)
    return result


OWN_REFUSALS = frozenset(('API_JSON_bound', 'ORION_existing_task_resume_only_WEB_new_task_only', 'PCM24_conversion_would_clip_refuse_before_POST', 'PCM24_quantization_loss_exceeds_one_LSB', 'account_rates_changed_after_reservation', 'both_fixed_prediction_seals_required_before_gold', 'combined_rhythm_nonfinite', 'duplicate_output_role', 'fixed_case_required', 'fixed_global_reservation_missing', 'fixed_unit_rates_required_before_POST', 'helper_import_origin_changed', 'imported_original_ledger_receipt_changed', 'invalid_WAV_output_descriptor', 'invalid_output_capability_URL', 'invalid_output_download_response', 'invalid_provider_identifier', 'metadata_leaf_bound', 'missing_or_invalid_API_key', 'model_WAV_asset_input_unavailable', 'model_envelope_missing', 'model_price_unknown', 'model_unavailable_or_duplicate', 'native_WAV_clock_or_encoding_differs', 'nonfinite_or_invalid_native_PCM', 'original_ORION_accepted_task_binding_differs', 'original_ORION_upload_conversion_identity_differs', 'original_accepted_provider_identity_differs', 'original_bass_reference_energy_changed', 'original_compact_duplicate_or_CRC_failure', 'original_compact_identity_differs', 'original_four_credit_reservation_differs', 'original_lifetime_budget_not_bound', 'original_recovery_receipt_differs', 'output_WAV_byte_bound', 'output_count_or_format_changed', 'output_roles_incomplete', 'positive_combined_reference_required', 'provider_cost_or_duration_outside_reserved_budget', 'provider_target_error_no_retry', 'published_association_identity_changed', 'published_helper_identity_changed', 'recovered_ORION_seal_required_before_WEB_POST', 'recovered_ORION_task_seal_binding_differs', 'root_confirmed_balance_below_four', 'saved_combined_PCM_changed', 'sealed_output_changed', 'task_source_or_id_changed', 'task_target_set_changed', 'unapproved_API_endpoint', 'unexpected_API_status', 'unexpected_HTTP_redirect', 'unknown_target_status', 'unrequested_output_role', 'upload_byte_bound', 'upload_endpoint_mismatch'))

def own_refusal(error):
    return str(error) if type(error) is ValueError and str(error) in OWN_REFUSALS else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("restore", "resume", "case", "score"), required=True)
    parser.add_argument("--work-root", type=Path, required=True)
    parser.add_argument("--confirmed-credits", type=float)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--case", choices=CASES)
    parser.add_argument("--extracted-root", type=Path)
    parser.add_argument("--original-zip", type=Path)
    parser.add_argument("--original-compact", type=Path)
    parser.add_argument("--both-case-work", type=Path)
    args = parser.parse_args()
    started = time.monotonic()
    try:
        client = None if args.mode in ("score", "restore") else Client(started, os.environ.get("AUDIOSHAKE_PILOT_API_KEY"))
        if args.mode == "restore":
            result = restore(args.original_compact, args.work_root)
        elif args.mode in ("case", "resume"):
            result = case_run(args.case, args.extracted_root, args.original_zip, args.ledger, args.work_root, client, started, resume=args.mode == "resume")
        else:
            result = score(args.case, args.extracted_root, args.original_zip, args.both_case_work, args.work_root, started)
        print(json.dumps({"status": result["status"], "case": args.case, "quality_accepted": False}))
        return 0
    except Exception as error:
        # No raw exception strings, keys, response bodies or signed URLs.
        if args.work_root.is_dir() and not (args.work_root / "FAILED.json").exists():
            record(args.work_root / "FAILED.json", {"status": "refused_or_failed_no_retry", "case": args.case,
                "mode": args.mode, "exception_type": type(error).__name__,
                "own_refusal": own_refusal(error),
                "HTTP_status": error.code if isinstance(error, urllib.error.HTTPError) else None,
                "quality_measured": False, "automatic_POST_retry_allowed": False})
        print(json.dumps({"status": "refused_or_failed_no_retry", "case": args.case, "exception_type": type(error).__name__,
                          "own_refusal": own_refusal(error), "HTTP_status": error.code if isinstance(error, urllib.error.HTTPError) else None}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
