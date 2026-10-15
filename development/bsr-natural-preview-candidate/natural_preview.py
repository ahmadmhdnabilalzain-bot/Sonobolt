"""One public native thirty-second listening candidate, not isolation acceptance."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import inspect
import json
import math
from pathlib import Path
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PRIMARY = ("reference", "vocals", "melodic", "bass", "kick", "nonkick_percussion")
DIAGNOSTICS = ("snare", "hi_hat", "drum_residual", "broad_residual")
AUDIO_ORDER = PRIMARY + DIAGNOSTICS
RATE = 44100
FRAMES = 30 * RATE


def sha(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def source_pin():
    return json.loads((HERE / "SOURCE.json").read_bytes())


def load_reused():
    pin = source_pin()
    for name, expected in pin["reused_files"].items():
        path = REPO / name
        if path.stat().st_size != expected["bytes"] or sha(path) != expected["sha256"]:
            raise ValueError("Published natural-preview dependency differs")
    path = REPO / "development/bsr-reusable-candidate"
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
    module = importlib.import_module("reusable_inference")
    if Path(module.__file__).resolve() != path / "reusable_inference.py":
        raise ValueError("Actually imported reusable inference origin differs")
    R = module.frozen()
    C, T = R.helpers()
    if pin["profile"] != R.PROFILE or tuple(pin["delivery"]["primary"] + pin["delivery"]["diagnostic"]) != AUDIO_ORDER:
        raise ValueError("Published profile or listening manifest differs")
    if (C.SOURCE_URL != pin["recording"]["url"] or C.SOURCE_BYTES != pin["recording"]["bytes"] or
            C.SOURCE_SHA != pin["recording"]["sha256"]):
        raise ValueError("Original published recording constants differ")
    from djai.quality import loudness
    if Path(inspect.getfile(loudness)).resolve() != REPO / "src/djai/quality.py":
        raise ValueError("Actually imported complete-file meter origin differs")
    return module, R, C, T, loudness


def owned_record(R, T, path, value):
    actual, row = T._save_float(path, value)
    row["decoded_pcm_sha256"] = R.pcm_sha(actual)
    proof = R.hold(row)
    row["physical"] = list(proof[1])
    row["bytes"] = path.stat().st_size
    return actual, row, proof


def acquire_native_clip(R, C, T, work, started):
    """Full native decode; unchanged first30s, with source/decoder owners retained."""
    import numpy as np
    import soundfile as sf
    source = work / "source.mp3"
    C.acquire(C.SOURCE_URL, source, C.SOURCE_BYTES, C.SOURCE_SHA)
    source_proof = R.hold({"path": str(source), "sha256": C.SOURCE_SHA})
    R.require_budget(started, clock=time.monotonic)
    native = work / "native-source.wav"
    command = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", "-protocol_whitelist", "file,pipe",
               "-i", str(source), "-map", "0:a:0", "-vn", "-c:a", "pcm_f32le", str(native)]
    decoded = subprocess.run(command, check=False, capture_output=True, timeout=90)
    C.record(work / "NATIVE-DECODE.json", {
        "command": command, "returncode": decoded.returncode,
        "stdout_sha256": hashlib.sha256(decoded.stdout).hexdigest(),
        "stderr_sha256": hashlib.sha256(decoded.stderr).hexdigest(),
        "no_resampling_downmix_seek_normalization": True})
    if decoded.returncode:
        raise ValueError("Full native original decode failed")
    native_proof = R.hold({"path": str(native), "sha256": sha(native)})
    info = sf.info(native)
    if info.samplerate != RATE or info.channels != 2 or info.frames < FRAMES:
        raise ValueError("Selected native source must be44.1k stereo and at least30s")
    with sf.SoundFile(native) as reader:
        original = reader.read(FRAMES, dtype="float32", always_2d=True)
    if original.shape != (FRAMES, 2) or not np.isfinite(original).all() or not np.any(original):
        raise ValueError("Selected native thirty-second original is incomplete, nonfinite or silent")
    original, row, proof = owned_record(R, T, work / "native-30s.wav", original)
    for item in (source_proof, native_proof, proof):
        R.reprove(item)
    R.require_budget(started, clock=time.monotonic)
    mapping = {"original_recording": {"path": str(source), "sha256": C.SOURCE_SHA, "bytes": C.SOURCE_BYTES},
               "full_native_decode": {"path": str(native), "sha256": native_proof[2], "frames": info.frames,
                                      "sample_rate_hz": info.samplerate, "channels": info.channels,
                                      "format": info.format, "subtype": info.subtype},
               "excerpt": {"native_start_frame": 0, "native_end_frame": FRAMES,
                           "canonical_start_frame": 0, "canonical_end_frame": FRAMES,
                           "sample_rate_hz": RATE, "channels": 2, "frames": FRAMES,
                           "decoded_pcm_sha256": row["decoded_pcm_sha256"]},
               "clock_basis": "FFmpeg native decoded frame0; encoded packet-delay clock not established",
               "resampling_downmix_retime_padding_normalization_applied": False}
    C.record(work / "SOURCE-CLIP-FREEZE.json", {"schema": "public-native-thirty-second-clip-v1",
              "source": source_pin()["recording"], "mapping": mapping, "input_record": row,
              "retained_original_proofs": [dict(path=str(p), physical=list(s), sha256=h)
                                            for p, s, h in (source_proof, native_proof, proof)],
              "model_inference_performed": False})
    return original, row, proof, mapping, (source_proof, native_proof, proof)


def candidates(original, inference):
    import numpy as np
    groups = inference["kit"]["groups"]
    if set(groups) != set(PRIMARY[1:]):
        raise ValueError("Exactly five named requested raw groups required")
    arrays = {"reference": original, **groups,
              "snare": inference["kit"]["drum_heads"]["snare"],
              "hi_hat": inference["kit"]["drum_heads"]["hh"],
              "drum_residual": inference["kit"]["residuals"]["drum_separation"],
              "broad_residual": inference["kit"]["residuals"]["broad_separation"]}
    canonical = {}
    for name in AUDIO_ORDER:
        value = arrays[name]
        if (not isinstance(value, np.ndarray) or value.dtype not in (np.dtype("float32"), np.dtype("float64")) or
                value.shape != (FRAMES, 2) or not np.isfinite(value).all()):
            raise ValueError("Raw candidate must match finite native float geometry")
        # The frozen reusable writer saved each raw group/residual as FLOAT32.
        # Cast exactly once to that representation BEFORE applying common gain;
        # meter_saved additionally requires identity with the actual saved PCM.
        canonical[name] = value.astype("float32", copy=False)
        if not np.isfinite(canonical[name]).all():
            raise ValueError("Raw saved FLOAT32 candidate cast is nonfinite")
    return canonical


def candidate_records(input_record, inference):
    records = inference["output_records"]
    return {"reference": input_record,
            **{name: records["group-" + name] for name in PRIMARY[1:]},
            "snare": records["head-snare"], "hi_hat": records["head-hh"],
            "drum_residual": records["residual-drum_separation"],
            "broad_residual": records["residual-broad_separation"]}


def measured_peak(sample_peak, report, *, duration):
    if type(sample_peak) not in (int, float) or not math.isfinite(sample_peak) or sample_peak < 0:
        raise ValueError("Invalid measured sample peak")
    if sample_peak == 0:
        if report.get("status") != "exact_digital_silence":
            raise ValueError("Digital-zero evidence differs")
        return None
    peak = report.get("true_peak_dbfs")
    covered = report.get("complete_source_duration_seconds")
    if (type(peak) not in (int, float) or not math.isfinite(peak) or
            type(covered) not in (int, float) or not math.isfinite(covered) or abs(covered - duration) > 1 / RATE):
        raise ValueError("Nonzero saved file lacks its complete-file finite true-peak report")
    return float(peak)


def meter_saved(R, path, value, record, proof, loudness):
    import numpy as np
    import soundfile as sf
    if (Path(record["path"]) != path or Path(proof[0]) != path or record["sha256"] != proof[2] or
            record["physical"] != list(proof[1])):
        raise ValueError("Saved listening record/original proof association differs")
    R.reprove(proof)
    actual, rate = sf.read(path, dtype="float32", always_2d=True)
    if (rate != RATE or actual.shape != (FRAMES, 2) or not np.isfinite(actual).all() or
            R.pcm_sha(actual) != record["decoded_pcm_sha256"] or R.pcm_sha(value) != record["decoded_pcm_sha256"]):
        raise ValueError("Saved listening waveform differs from original exact candidate PCM")
    sample_peak = float(np.max(np.abs(actual)))
    duration = FRAMES / RATE
    level = loudness(path, duration) if sample_peak else {
        "status": "exact_digital_silence", "true_peak_dbfs": None,
        "complete_source_duration_seconds": duration, "measurement_performed": False}
    peak = measured_peak(sample_peak, level, duration=duration)
    R.reprove(proof)
    return {"sample_peak": sample_peak, "true_peak_dbfs": peak,
            "rms": float(np.sqrt(np.mean(actual.astype("float64") ** 2))), "complete_file_meter": level}


def common_gain(meters):
    peaks = []
    for item in meters.values():
        peak = measured_peak(item["sample_peak"], item["complete_file_meter"], duration=FRAMES / RATE)
        if peak is not None:
            peaks.append(peak)
    if not peaks:
        raise ValueError("A nonzero reference must determine the common listening gain")
    gain_db = min(0., -3.2 - max(peaks))
    return 10 ** (gain_db / 20), gain_db


def validate_delivery(meter):
    peak = measured_peak(meter["sample_peak"], meter["complete_file_meter"], duration=FRAMES / RATE)
    if meter["sample_peak"] > 10 ** (-3 / 20) or (peak is not None and peak > -3):
        raise ValueError("Saved listening file exceeds user minus3dB ceiling")


def export_common(R, C, T, arrays, records, proofs, work, loudness, started):
    import numpy as np
    if tuple(arrays) != AUDIO_ORDER or set(records) != set(AUDIO_ORDER):
        raise ValueError("Exact ten-file listening manifest required")
    for name, value in arrays.items():
        if value.dtype != np.dtype("float32") or value.shape != (FRAMES, 2) or not np.isfinite(value).all():
            raise ValueError("Raw listening candidate geometry differs")
    proof_map = {str(p[0]): p for p in proofs}
    raw_meters = {}
    for name, value in arrays.items():
        R.require_budget(started, clock=time.monotonic)
        row = records[name]
        raw_meters[name] = meter_saved(R, Path(row["path"]), value, row, proof_map[row["path"]], loudness)
    gain, gain_db = common_gain(raw_meters)
    destination = work / "export"
    destination.mkdir(exist_ok=False)
    outputs, output_proofs = {}, []
    for name, value in arrays.items():
        R.require_budget(started, clock=time.monotonic)
        target = (value.astype("float64") * gain).astype("float32")
        actual, row, proof = owned_record(R, T, destination / (name + ".wav"), target)
        meter = meter_saved(R, Path(row["path"]), target, row, proof, loudness)
        validate_delivery(meter)
        outputs[name] = {**row, "file": name + ".wav", "meter": meter,
                         "common_gain_linear": gain, "common_gain_db": gain_db,
                         "every_saved_sample_matches_float32_float64_raw_times_common_gain": True}
        output_proofs.append(proof)
    for proof in (*proofs, *output_proofs):
        R.reprove(proof)
    return outputs, tuple(output_proofs), raw_meters, gain_db


def run(work_root, asset_work_root):
    started = time.monotonic()
    module, R, C, T, loudness = load_reused()
    work = Path(work_root).resolve()
    work.mkdir(parents=True, exist_ok=False)
    pin = source_pin()
    code_proofs = tuple(R.hold({"path": str(path), "sha256": sha(path)})
                        for path in (Path(__file__), HERE / "SOURCE.json", REPO / "src/djai/quality.py"))
    admitted = module.load_admission(Path(asset_work_root).resolve())
    original, input_record, input_proof, mapping, source_proofs = acquire_native_clip(R, C, T, work, started)
    inference = module.run_inference(original, input_record=input_record, input_proof=input_proof,
                                     admitted=admitted, work_root=work, started=started)
    retained = (*code_proofs, *source_proofs, *inference["original_proofs"])
    arrays = candidates(original, inference)
    records = candidate_records(input_record, inference)
    outputs, output_proofs, raw_meters, gain_db = export_common(
        R, C, T, arrays, records, retained, work, loudness, started)
    attribution = ("Rxbyn - Bad Side. Original: https://www.jamendo.com/track/1556580/bad-side\n"
                   "License: CC BY3.0 https://creativecommons.org/licenses/by/3.0/\n"
                   "DJAI modifications: native decoded first30seconds, published BS-RoFormer/MDX separation, "
                   "one common nonboosting linear delivery gain. No compression, EQ or limiting.\n"
                   "Isolated instrument purity and professional listening quality are UNQUALIFIED. "
                   "Research checkpoint commercial eligibility remains unestablished.\n")
    attribution_path = work / "export/ATTRIBUTION.txt"
    with attribution_path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(attribution)
    attribution_proof = R.hold({"path": str(attribution_path), "sha256": sha(attribution_path)})
    all_proofs = (*retained, *output_proofs, attribution_proof)
    for proof in all_proofs:
        R.reprove(proof)
    R.require_budget(started, clock=time.monotonic)
    result = {"schema": "natural-bsr-mdx-listening-candidate-v1",
              "status": "listening_candidate_created_quality_unqualified",
              "published_reuse_parent": pin["parent"], "source": pin["recording"],
              "source_clip_mapping": mapping, "profile": pin["profile"],
              "elapsed_seconds": time.monotonic() - started,
              "audio_order": list(AUDIO_ORDER), "primary_audio": list(PRIMARY),
              "exports": outputs, "raw_complete_file_meters": raw_meters,
              "common_nonboosting_gain_db": gain_db,
              "inference_provenance": {"path": str(inference["provenance_path"]),
                                       "sha256": sha(inference["provenance_path"])},
              "inference": inference["provenance"],
              "baseline_control_preserved": pin["baseline_control"],
              "retained_original_proofs": [module.proof_row(proof) for proof in all_proofs],
              "isolation_quality_qualified": False, "professional_listening_qualified": False,
              "natural_ground_truth_available": False, "engineering_screen_pass_claimed": False,
              "hdemucs_calls": 0, "additional_EQ_compression_limiting_per_stem_normalization": False,
              "voices_or_grid_analysis": False,
              "limits": ["One known public recording and native30-second excerpt, not a whole-song test.",
                         "Five labels are candidate allocations, not proven isolated instruments.",
                         "Melodic is the broad other allocation, not a pure melody line; no dedicated clap head.",
                         "Passing file/peak/ownership checks does not pass natural extraction quality.",
                         "Prior controlled kick-improvement failure remains; this preview cannot repair or qualify it."]}
    result_path = work / "export/RESULT.json"
    C.record(result_path, result)
    result_proof = R.hold({"path": str(result_path), "sha256": sha(result_path)})
    try:
        print(json.dumps({"status": result["status"], "result": str(result_path),
                          "audio_count": len(outputs), "common_gain_db": gain_db}))
        for proof in (*all_proofs, result_proof):
            R.reprove(proof)
        R.require_budget(started, clock=time.monotonic)
    except BaseException:
        if result_path.exists() and R.physical(result_path) == result_proof[1]:
            result_path.unlink()
        raise
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-root", required=True, type=Path)
    parser.add_argument("--asset-work-root", required=True, type=Path)
    args = parser.parse_args()
    run(args.work_root, args.asset_work_root)


if __name__ == "__main__":
    main()
