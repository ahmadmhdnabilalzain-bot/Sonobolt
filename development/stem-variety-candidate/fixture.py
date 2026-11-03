"""Frozen recorded-source fixtures. Run acquisition and DSP only on Ubicloud."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import stat
import time
import urllib.parse
import urllib.request
import zipfile

SOURCE_FILE = Path(__file__).with_name("SOURCES.json")
GROUPS = ("drums", "bass", "other", "vocals")
FIVE_GROUPS = ("vocals", "melodic", "bass", "kick", "nonkick_percussion")
CC0_LICENSE_SHA256 = "a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def record(path, value):
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")
    os.replace(temporary, path)


def require_identity(data, row):
    if len(data) != row["bytes"]:
        raise ValueError("source byte count differs")
    if row.get("git_blob_sha1") and git_blob(data) != row["git_blob_sha1"]:
        raise ValueError("source Git blob differs")
    if row.get("md5") and hashlib.md5(data).hexdigest() != row["md5"]:
        raise ValueError("source publisher MD5 differs")
    if row.get("sha256") and digest(data) != row["sha256"]:
        raise ValueError("source SHA256 differs")


def fetch(url, destination, cap, *, total_deadline, request_seconds):
    """One bounded HTTPS GET; no retries or permission-bypass mirrors."""
    allowed = {"raw.githubusercontent.com", "zenodo.org"}
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in allowed:
        raise ValueError("URL outside fixed publishers")
    if type(request_seconds) is not int or not 0 < request_seconds <= 240:
        raise ValueError("invalid explicit request budget")
    started = time.monotonic()
    deadline = min(total_deadline, started + request_seconds)
    partial = destination.with_name(destination.name + ".partial")
    if destination.exists() or partial.exists():
        raise FileExistsError("refuse overwriting acquisition history")
    request = urllib.request.Request(url, headers={"User-Agent": "DJAI-fixed-stem-fixture/1"})
    received = 0
    try:
        if time.monotonic() >= deadline:
            raise TimeoutError("fixed acquisition deadline before request")
        with urllib.request.urlopen(request, timeout=10) as response, partial.open("xb") as handle:
            final = urllib.parse.urlsplit(response.geturl())
            if response.status != 200 or final.scheme != "https" or final.hostname not in allowed:
                raise ValueError("unexpected HTTP origin/status")
            length = response.headers.get("Content-Length")
            expected = int(length) if length is not None else None
            if expected is not None and not 0 <= expected <= cap:
                raise ValueError("HTTP size outside bound")
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError("fixed acquisition deadline")
                block = response.read1(min(65536, cap + 1 - received))
                if not block:
                    break
                received += len(block)
                if received > cap:
                    raise ValueError("HTTP body outside bound")
                handle.write(block)
            if expected is not None and received != expected:
                raise ValueError("truncated HTTP body")
    except BaseException as error:
        # Keep the original exception and partial bytes. This bounded sidecar
        # is download progress, never an admission or permission to retry.
        try:
            record(destination.with_name(destination.name + ".FETCH-FAILURE.json"), {
                "status": "failed_download_not_admitted", "url": url,
                "error_type": type(error).__name__, "received_bytes": received,
                "partial_file_bytes": partial.stat().st_size if partial.exists() else 0,
                "elapsed_seconds": time.monotonic() - started,
                "request_budget_seconds": request_seconds, "byte_cap": cap,
                "retry_count": 0})
        except Exception:
            pass  # Failure to write diagnostics never turns download failure into success.
        raise
    os.replace(partial, destination)
    return destination.read_bytes()


def zip_members(archive, requested, limits):
    """Inspect every header; read only two exact allowlisted audio members."""
    with zipfile.ZipFile(archive) as bundle:
        infos = bundle.infolist()
        if len(infos) > limits["archive_members"]:
            raise ValueError("too many ZIP members")
        total = 0
        names = set()
        for item in infos:
            name = item.filename
            path = PurePosixPath(name)
            mode = item.external_attr >> 16
            if (name in names or len(name) > 240 or "\\" in name or
                    path.is_absolute() or ".." in path.parts or
                    any(":" in part for part in path.parts) or
                    stat.S_ISLNK(mode) or item.flag_bits & 1):
                raise ValueError("unsafe or duplicate ZIP member")
            names.add(name)
            total += item.file_size
            if item.file_size > limits["sample_bytes"] or total > limits["archive_uncompressed_bytes"]:
                raise ValueError("ZIP expanded byte bound")
            if item.file_size and item.file_size / max(1, item.compress_size) > limits["zip_ratio"]:
                raise ValueError("ZIP expansion ratio")
        selected = {}
        for row in requested:
            permitted = {row["member"], "vocadito/" + row["member"]}
            found = [item for item in infos if item.filename in permitted and not item.is_dir()]
            if len(found) != 1:
                raise ValueError("requested audio has no unique fixed ZIP member")
            item = found[0]
            with bundle.open(item) as handle:
                data = handle.read(limits["sample_bytes"] + 1)
            if len(data) != item.file_size or hashlib.md5(data).hexdigest() != row["md5"]:
                raise ValueError("audio member identity differs")
            selected[row["id"]] = (data, item.filename)
        return selected


def native_header(path):
    import soundfile as sf
    header = sf.info(path)
    if header.channels not in (1, 2) or header.frames <= 0 or header.samplerate <= 0:
        raise ValueError("unsupported native audio geometry")
    return {"rate": header.samplerate, "channels": header.channels,
            "frames": header.frames, "format": header.format, "subtype": header.subtype}


def catalog_assets(sources):
    rows = sources["assets"] + sources["vocal_archive"]["members"]
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("source catalog has duplicate identifiers")
    return {row["id"]: row for row in rows}


def case_recipe(sources, case_id):
    rows = [row for row in sources["cases"] if row["id"] == case_id]
    if len(rows) != 1 or "events" not in rows[0]:
        raise ValueError("external baseline or unknown fixed case")
    return rows[0]


def required_source_ids(sources, case_id):
    assets = catalog_assets(sources)
    required = set(assets) if case_id is None else {event["source"] for event in case_recipe(sources, case_id)["events"]}
    if not required or not required <= set(assets):
        raise ValueError("fixed recipe references unknown or empty sources")
    return sorted(required)


def case_duration(sources, case_id):
    duration = case_recipe(sources, case_id).get("duration_seconds", sources["duration_seconds"])
    maximum = sources.get("maximum_fixture_duration_seconds", sources["duration_seconds"])
    if type(duration) is not int or not 0 < duration <= maximum:
        raise ValueError("invalid declared case duration")
    return duration


def admitted_assets(sources, frozen, acquisition_path, case_id):
    """Exact caller/case/source-label closure, before any source decoding."""
    if "selected_case_id" not in frozen or "required_source_ids" not in frozen:
        raise ValueError("acquisition lacks its declared case scope")
    scope = frozen["selected_case_id"]
    if scope is not None and scope != case_id:
        raise ValueError("acquisition case scope differs from requested case")
    required = required_source_ids(sources, scope)
    if frozen["required_source_ids"] != required:
        raise ValueError("acquisition declared required source IDs differ")
    expected_assets = catalog_assets(sources)
    rows = frozen["assets"]
    if len(rows) != len(required) or {row["id"] for row in rows} != set(required):
        raise ValueError("acquired source membership differs")
    for row in rows:
        expected = expected_assets[row["id"]]
        path = acquisition_path.parent / "raw" / (row["id"] + ".wav")
        if (Path(row["path"]).resolve() != path.resolve() or row["role"] != expected["role"] or
                row.get("instrument") != expected.get("instrument")):
            raise ValueError("acquired source owner/group/instrument differs")
        data = path.read_bytes()
        require_identity(data, {**expected, "bytes": expected.get("bytes", row["bytes"])})
        if "native" in expected and any(row["native"].get(k) != v for k, v in expected["native"].items()):
            raise ValueError("acquired source native clock differs from frozen source metadata")
    return rows


def acquire(destination, case_id=None):
    sources = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    destination.mkdir(parents=True, exist_ok=False)
    limits = sources["limits"]
    required = required_source_ids(sources, case_id)
    selected_assets = [row for row in sources["assets"] if row["id"] in required]
    selected_voice = [row for row in sources["vocal_archive"]["members"] if row["id"] in required]
    deadline = time.monotonic() + limits["acquisition_total_seconds"]
    raw = destination / "raw"
    raw.mkdir()
    witnesses = []
    # One exact CC0 declaration per repository; retain literal license bytes.
    for number, url in enumerate(sorted({row["license_url"] for row in selected_assets})):
        path = destination / ("cc0-license-%02d.txt" % number)
        data = fetch(url, path, 65536, total_deadline=deadline, request_seconds=limits["request_seconds"])
        if digest(data) != CC0_LICENSE_SHA256:
            raise ValueError("CC0 declaration differs")
        witnesses.append({"url": url, "path": str(path), "sha256": digest(data)})
    admitted = []
    for row in selected_assets:
        path = raw / (row["id"] + ".wav")
        data = fetch(row["url"], path, limits["sample_bytes"], total_deadline=deadline,
                     request_seconds=limits["request_seconds"])
        require_identity(data, row)
        admitted.append({**row, "path": str(path.resolve()), "sha256": digest(data), "native": native_header(path)})
    archive_sha256 = None
    author_record_sha256 = None
    if selected_voice:
        archive_sha256, author_record_sha256, voice_rows = acquire_voice(sources, selected_voice, destination, raw, deadline)
        admitted.extend(voice_rows)
    frozen = {"schema": "native-recorded-source-freeze-before-derivatives-v2",
              "sources_json_sha256": digest(SOURCE_FILE.read_bytes()), "assets": admitted,
              "selected_case_id": case_id, "required_source_ids": required,
              "archive_sha256": archive_sha256,
              "archive_md5": sources["vocal_archive"]["md5"] if selected_voice else None,
              "rights_witnesses": witnesses, "vocadito_author_record_sha256": author_record_sha256,
              "attribution": sources["vocal_archive"]["attribution"] if selected_voice else None,
              "model_inference_performed": False}
    record(destination / "ACQUISITION.json", frozen)
    return frozen


def acquire_voice(sources, selected_voice, destination, raw, deadline):
    limits = sources["limits"]
    voice = sources["vocal_archive"]
    meta_path = destination / "vocadito-author-record.json"
    meta_bytes = fetch(voice["publisher_record"], meta_path, 4194304, total_deadline=deadline,
                       request_seconds=limits["request_seconds"])
    meta = json.loads(meta_bytes)
    if meta["metadata"]["license"]["id"] != "cc-by-4.0" or meta["metadata"]["access_right"] != "open":
        raise ValueError("Vocadito rights declaration differs")
    files = [row for row in meta["files"] if row["key"] == "vocadito.zip"]
    if len(files) != 1 or files[0]["size"] != voice["bytes"] or files[0]["checksum"] != "md5:" + voice["md5"]:
        raise ValueError("Vocadito author archive identity differs")
    index_bytes = fetch(voice["index_url"], destination / "vocadito-index.json", 4194304, total_deadline=deadline,
                        request_seconds=limits["request_seconds"])
    if digest(index_bytes) != voice["index_sha256"] or hashlib.md5(index_bytes).hexdigest() != voice["index_md5"]:
        raise ValueError("Vocadito producer index differs")
    index = json.loads(index_bytes)
    for row in selected_voice:
        key = row["id"][1:]
        if index["tracks"][key]["audio"] != [row["member"], row["md5"]]:
            raise ValueError("Vocadito audio index binding differs")
    archive_path = destination / "vocadito.zip"
    archive = fetch(voice["url"], archive_path, limits["archive_bytes"], total_deadline=deadline,
                    request_seconds=limits["archive_request_seconds"])
    require_identity(archive, voice)
    selected_members = zip_members(archive_path, selected_voice, limits)
    admitted = []
    for row in selected_voice:
        data, member = selected_members[row["id"]]
        path = raw / (row["id"] + ".wav")
        with path.open("xb") as handle:
            handle.write(data)
        require_identity(data, row)
        native = native_header(path)
        if any(native.get(k) != v for k, v in row["native"].items()):
            raise ValueError("pinned original singing native geometry differs")
        admitted.append({**row, "path": str(path.resolve()), "sha256": digest(data), "bytes": len(data),
                         "actual_archive_member": member, "native": native})
    return digest(archive), digest(meta_bytes), admitted


def sample_at_target(path, native, rate):
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    if native_header(path) != native:
        raise ValueError("native header changed")
    sample, actual_rate = sf.read(path, dtype="float64", always_2d=True)
    if (not np.isfinite(sample).all() or actual_rate != native["rate"] or
            sample.shape != (native["frames"], native["channels"]) or not np.any(sample)):
        raise ValueError("invalid decoded source")
    if sample.shape[1] == 1:
        sample = np.repeat(sample, 2, axis=1)
    ratio = math.gcd(actual_rate, rate)
    if actual_rate != rate:
        sample = resample_poly(sample, rate // ratio, actual_rate // ratio, axis=0,
                               window=("kaiser", 5.0), padtype="constant")
    return sample, {"native_rate": actual_rate, "target_rate": rate,
                    "resample_up": rate // ratio, "resample_down": actual_rate // ratio,
                    "mono_duplicated": native["channels"] == 1,
                    "frames_after_explicit_resampling": len(sample)}


def place(sample, starts, *, frames, gain):
    import numpy as np
    if (sample.ndim != 2 or sample.shape[1] != 2 or not np.isfinite(sample).all() or
            not math.isfinite(gain) or gain <= 0):
        raise ValueError("invalid event source/gain")
    lane = np.zeros((frames, 2), dtype="float64")
    support = []
    for start in starts:
        if type(start) is not int or start < 0 or start + len(sample) > frames:
            raise ValueError("whole recorded tail does not fit; no trimming or replacement")
        lane[start:start + len(sample)] += sample * gain
        support.append([start, start + len(sample)])
    return lane.astype("float32"), support


def pcm_hash(value):
    import numpy as np
    return digest(np.asarray(value, dtype="<f4", order="C").tobytes())


def physical(path):
    value = Path(path).stat()
    return [value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns, value.st_nlink, value.st_mode]


def energy(value):
    import numpy as np
    return float(np.sum(value.astype("float64") ** 2))


def group_partition(placed_arrays, assets, broad_refs):
    """Partition known recorded lanes; never derive truth from an estimate/residual."""
    import numpy as np
    shape = broad_refs["drums"].shape
    exact = {name: np.zeros(shape, dtype="float64") for name in ("kick", "nonkick_percussion")}
    membership = {name: [] for name in FIVE_GROUPS}
    for ident, lane in placed_arrays.items():
        row = assets[ident]
        if row["role"] == "drums":
            name = "kick" if row["instrument"] == "kick" else "nonkick_percussion"
            exact[name] += lane.astype("float64")
        else:
            name = "melodic" if row["role"] == "other" else row["role"]
        membership[name].append(ident)
    arrays = {"vocals": broad_refs["vocals"], "melodic": broad_refs["other"], "bass": broad_refs["bass"],
              **{name: lane.astype("float32") for name, lane in exact.items()}}
    # Float32 rounding is per sample, not an amplitude-relative promise near cancellation.
    # The broad target and two groups independently round their exact source sums.
    reconstructed = arrays["kick"].astype("float64") + arrays["nonkick_percussion"].astype("float64")
    exact_combined = exact["kick"] + exact["nonkick_percussion"]
    error = np.abs(reconstructed - broad_refs["drums"].astype("float64"))
    bound = (np.abs(arrays["kick"].astype("float64") - exact["kick"]) +
             np.abs(arrays["nonkick_percussion"].astype("float64") - exact["nonkick_percussion"]) +
             np.abs(broad_refs["drums"].astype("float64") - exact_combined))
    if not np.all(error <= bound + np.finfo("float64").eps * np.maximum(1., np.abs(exact_combined))):
        raise ValueError("recorded drum group reconstruction exceeds declared rounding bound")
    proof = {"method": "independent float32 rounding of exact recorded-source group sums; triangle-inequality bound per sample",
             "drums_vs_group_sum_max_abs_delta": float(np.max(error)),
             "per_sample_rounding_bound_max": float(np.max(bound)),
             "near_zero_broad_relative_one_ulp_claim": False,
             "group_targets_from_model_outputs_or_residuals": False}
    return arrays, membership, proof


def save_wave(path, value, rate):
    import numpy as np
    import soundfile as sf
    sf.write(path, value, rate, subtype="FLOAT", format="WAV")
    saved_identity = physical(path)
    readback, actual_rate = sf.read(path, dtype="float32", always_2d=True)
    if actual_rate != rate or not np.array_equal(value, readback):
        raise ValueError("saved FLOAT waveform differs")
    file_sha = digest(path.read_bytes())
    if physical(path) != saved_identity:
        raise ValueError("saved waveform physical owner changed during readback")
    return {"path": str(path.resolve()), "sha256": file_sha, "physical": saved_identity,
            "decoded_pcm_sha256": pcm_hash(readback), "energy": energy(readback),
            "reference_energy_status": "POSITIVE" if energy(readback) > 0 else "EXACT_ZERO_NO_SNR_DENOMINATOR",
            "frames": len(readback), "rate": rate, "sample_rate_hz": rate, "channels": 2}


def build(acquisition_path, case_id, destination):
    import numpy as np
    sources = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    acquisition_bytes = acquisition_path.read_bytes()
    frozen = json.loads(acquisition_bytes)
    if frozen["sources_json_sha256"] != digest(SOURCE_FILE.read_bytes()):
        raise ValueError("source/recipe freeze differs")
    rows = admitted_assets(sources, frozen, acquisition_path, case_id)
    before = {row["id"]: digest(Path(row["path"]).read_bytes()) for row in rows}
    if len(before) != len(rows) or any(before[row["id"]] != row["sha256"] for row in rows):
        raise ValueError("raw source inventory changed")
    cases = [row for row in sources["cases"] if row["id"] == case_id]
    if len(cases) != 1 or "events" not in cases[0]:
        raise ValueError("external baseline or unknown case; retain original baseline helper")
    destination.mkdir(parents=True, exist_ok=False)
    rate = sources["rate"]
    duration = case_duration(sources, case_id)
    frames = rate * duration
    asset_map = {row["id"]: row for row in rows}
    broad = {name: np.zeros((frames, 2), dtype="float64") for name in GROUPS}
    placed = {}
    placed_arrays = {}
    mappings = {}
    for event in cases[0]["events"]:
        ident = event["source"]
        row = asset_map[ident]
        sample, mapping = sample_at_target(Path(row["path"]), row["native"], rate)
        starts = [int(round(t * rate)) for t in event["starts_seconds"]]
        if any(abs(t * rate - n) > 1e-9 for t, n in zip(event["starts_seconds"], starts)):
            raise ValueError("placement is not an exact target-frame time")
        lane, support = place(sample, starts, frames=frames, gain=event["gain"])
        broad[row["role"]] += lane.astype("float64")
        placed_arrays[ident] = lane
        placed[ident] = {**save_wave(destination / (ident + ".wav"), lane, rate), "support_frames": support}
        mappings[ident] = {**mapping, "source_sha256": row["sha256"], "gain": event["gain"], "source_offset_frames": 0}
    refs = {name: lane.astype("float32") for name, lane in broad.items()}
    mixture = sum((lane.astype("float64") for lane in refs.values()), np.zeros((frames, 2), dtype="float64")).astype("float32")
    if not np.isfinite(mixture).all() or np.max(np.abs(mixture)) >= 1:
        raise ValueError("fixed recipe clips; no fitted normalization")
    references = {name: save_wave(destination / (name + ".wav"), lane, rate) for name, lane in refs.items()}
    mix_record = save_wave(destination / "mixture.wav", mixture, rate)
    group_arrays, membership, rounding = group_partition(placed_arrays, asset_map, refs)
    group_records = {"vocals": references["vocals"], "melodic": references["other"], "bass": references["bass"],
                     **{name: save_wave(destination / (name + ".wav"), group_arrays[name], rate)
                        for name in ("kick", "nonkick_percussion")}}
    group_support = {name: sorted(interval for ident in membership[name] for interval in placed[ident]["support_frames"])
                     for name in FIVE_GROUPS}
    after = {row["id"]: digest(Path(row["path"]).read_bytes()) for row in rows}
    if before != after or digest(acquisition_path.read_bytes()) != digest(acquisition_bytes):
        raise ValueError("raw source/acquisition inventory changed during construction")
    result = {"schema": "fixed-recorded-stem-fixture-before-inference-v1", "case": cases[0],
              "duration_seconds": duration, "acquisition_case_scope": frozen["selected_case_id"],
              "sources_json_sha256": digest(SOURCE_FILE.read_bytes()), "acquisition_sha256": digest(acquisition_bytes),
              "source_inventory_before": before, "source_inventory_after": after,
              "original": mix_record, "references": references, "placed_source_references": placed,
              "group_references": group_records, "group_support": group_support,
              "group_source_membership": membership, "group_rounding_reconstruction": rounding,
              "native_frame_mapping": mappings, "input_mix_energy": mix_record["energy"],
              "rounding": "native decode float64; explicit resample; gain/events float64 then each source float32; broad sums float64 then float32; actual mixture float64 sum of saved broad float32 then float32",
              "vocal_source_zero_time": "Each full Vocadito file begins at declared placement; no phonation/lexical onset inferred.",
              "model_inference_performed": False, "qualified_for_production": False}
    record(destination / "FIXTURE-FREEZE.json", result)
    return result


def build_fixture(work, case_id, *, acquisition_path=None):
    """Saved-array interface for the separately supervised inference caller.

    Acquire once into work/source-acquisition before calling. This function
    returns original physical proofs retained at construction, never recaptured.
    """
    import numpy as np
    import soundfile as sf
    work = Path(work)
    acquisition_path = Path(acquisition_path) if acquisition_path is not None else work / "source-acquisition" / "ACQUISITION.json"
    case_root = work / "cases" / case_id
    frozen = build(acquisition_path, case_id, case_root)
    original_record = frozen["original"]
    all_records = list({row["path"]: row for row in [original_record, *frozen["references"].values(),
                        *frozen["group_references"].values(), *frozen["placed_source_references"].values()]}.values())
    proofs = [(Path(row["path"]), row["physical"], row["sha256"]) for row in all_records]
    arrays = {}
    for key, row in {"original": original_record, **frozen["references"]}.items():
        path = Path(row["path"])
        if physical(path) != row["physical"] or digest(path.read_bytes()) != row["sha256"]:
            raise ValueError("saved fixture owner changed before model handoff")
        value, rate = sf.read(path, dtype="float32", always_2d=True)
        if rate != row["sample_rate_hz"] or value.shape != (row["frames"], 2) or pcm_hash(value) != row["decoded_pcm_sha256"]:
            raise ValueError("saved fixture PCM changed before model handoff")
        arrays[key] = value
    support = {name: [] for name in GROUPS}
    roles = {row["id"]: row["role"] for row in json.loads(SOURCE_FILE.read_text(encoding="utf-8"))["assets"]}
    roles.update({"V1": "vocals", "V2": "vocals"})
    for ident, row in frozen["placed_source_references"].items():
        support[roles[ident]].extend(row["support_frames"])
    for intervals in support.values():
        intervals.sort()
    group_arrays = {"vocals": arrays["vocals"], "melodic": arrays["other"], "bass": arrays["bass"]}
    for name in ("kick", "nonkick_percussion"):
        row = frozen["group_references"][name]
        value, rate = sf.read(row["path"], dtype="float32", always_2d=True)
        if rate != row["sample_rate_hz"] or value.shape != (row["frames"], 2) or pcm_hash(value) != row["decoded_pcm_sha256"]:
            raise ValueError("saved five-group reference PCM changed before model handoff")
        group_arrays[name] = value
    for path, identity, sha in proofs:
        if physical(path) != identity or digest(path.read_bytes()) != sha:
            raise ValueError("fixture file owner changed during handoff")
    return {"original": arrays.pop("original"), "references": arrays, "support": support,
            "group_references": group_arrays, "group_support": frozen["group_support"],
            "input_record": original_record, "input_proof": proofs[0],
            "frozen_file_proofs": proofs, "freeze": frozen,
            "freeze_path": case_root / "FIXTURE-FREEZE.json"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("acquire", "build"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--acquisition", type=Path)
    parser.add_argument("--case")
    args = parser.parse_args()
    if args.mode == "acquire":
        acquire(args.output, args.case)
    else:
        if args.acquisition is None or args.case is None:
            parser.error("build requires --acquisition and --case")
        build(args.acquisition, args.case, args.output)


if __name__ == "__main__":
    main()
