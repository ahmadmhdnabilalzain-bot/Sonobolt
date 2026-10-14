"""Prepare bounded, blind reviewer stimuli; no network or musical acceptance.

Natural clips receive only PCM16 transport quantization, never normalization.
Ground truth stays separate and must not be supplied to the reviewer model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path

import numpy as np
import soundfile as sf


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def valid_audio(audio):
    audio = np.asarray(audio)
    if audio.ndim != 2 or audio.shape[1] != 2 or not len(audio):
        raise ValueError("Expected nonempty stereo PCM")
    if not np.isfinite(audio).all() or np.max(np.abs(audio)) >= 1:
        raise ValueError("PCM must be finite and below full scale")
    return audio


def interval(audio, start, length):
    if not isinstance(start, int) or not isinstance(length, int):
        raise ValueError("Frame boundaries must be integers")
    if start < 0 or length <= 0 or start + length > len(audio):
        raise ValueError("Control interval outside clip")


def insert_gap(audio, start_frame, length_frames):
    audio = valid_audio(audio)
    interval(audio, start_frame, length_frames)
    result = np.concatenate((audio[:start_frame], np.zeros((length_frames, 2)), audio[start_frame:]))
    return result[:len(audio)].astype(audio.dtype)


def gain_dip(audio, start_frame, length_frames, db=-12):
    audio = valid_audio(audio)
    interval(audio, start_frame, length_frames)
    if not math.isfinite(db) or db >= 0:
        raise ValueError("Dip must have a finite negative gain")
    result = audio.copy()
    result[start_frame:start_frame + length_frames] *= 10 ** (db / 20)
    return result


def duplicate_segment(audio, source_start, target_start, length_frames, gain=.5):
    audio = valid_audio(audio)
    interval(audio, source_start, length_frames)
    interval(audio, target_start, length_frames)
    if not math.isfinite(gain) or not 0 < gain <= 1:
        raise ValueError("Duplicate gain outside bounded range")
    result = audio.copy()
    result[target_start:target_start + length_frames] += audio[source_start:source_start + length_frames] * gain
    return valid_audio(result)


def prepare(sources, output, duration_seconds=24, cue_seconds=13.92, seed=7319):
    """Verify sources and write a new immutable stimulus folder.

    sources maps v5/v6/original to path, trusted SHA256 and receipt SHA256.
    Relative clip paths are resolved against this output folder by the runner.
    """
    output = Path(output)
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    if set(sources) != {"v5", "v6", "original"}:
        raise ValueError("Exactly v5, v6 and original references required")
    if not math.isfinite(duration_seconds) or not 16 <= duration_seconds <= 30:
        raise ValueError("Clip duration must be bounded to 16..30 seconds")
    if not math.isfinite(cue_seconds) or not 0 < cue_seconds < duration_seconds - 1:
        raise ValueError("Cue outside bounded clip")
    loaded = {}
    rates = set()
    for version, reference in sources.items():
        path = Path(reference["path"])
        if file_hash(path) != reference["sha256"]:
            raise ValueError(f"Source hash mismatch: {version}")
        info = sf.info(path)
        count = min(round(duration_seconds * info.samplerate), info.frames)
        audio, rate = sf.read(path, frames=count, dtype="float32", always_2d=True)
        valid_audio(audio)
        if version != "original" and count != round(duration_seconds * rate):
            raise ValueError("Natural stimulus shorter than requested duration")
        if version == "original" and count < round(4 * rate):
            raise ValueError("Original opening reference is too short")
        loaded[version] = audio
        rates.add(rate)
    if len(rates) != 1:
        raise ValueError("Source sample rates differ; no implicit resampling")
    rate = rates.pop()
    cue = round(cue_seconds * rate)
    gap_length = round(.250 * rate)
    dip_length = round(1 * rate)
    delay = round(.2175 * rate)
    duplicate_length = round(.100 * rate)
    base = loaded["v6"]
    loaded["gap"] = insert_gap(base, cue, gap_length)
    loaded["dip"] = gain_dip(base, cue, dip_length)
    loaded["duplicate"] = duplicate_segment(base, cue, cue + delay, duplicate_length, .5)
    rng = random.Random(seed)
    keys = ["v5", "v6", "original", "gap", "dip", "duplicate"]
    ids = {key: f"{rng.getrandbits(64):016x}" for key in keys}
    if len(set(ids.values())) != len(ids):
        raise ValueError("Opaque identifier collision")
    rng.shuffle(keys)
    output.mkdir(parents=True, exist_ok=False)
    clips = []
    for key in keys:
        audio = loaded[key]
        path = output / f"{ids[key]}.wav"
        sf.write(path, audio, rate, subtype="PCM_16")
        exported, exported_rate = sf.read(path, dtype="float64", always_2d=True)
        if exported_rate != rate or exported.shape != audio.shape:
            raise ValueError("Export shape changed")
        if np.max(np.abs(exported - audio.astype("float64"))) > 1 / 32768 + 1e-12:
            raise ValueError("PCM16 transport exceeded one LSB quantization error")
        parent = key if key in sources else "v6"
        clips.append({
            "id": ids[key], "path": path.name, "sha256": file_hash(path),
            "frames": len(audio), "duration_seconds": len(audio) / rate,
            "source_reference": dict(sources[parent]), "source_start_seconds": 0,
        })
    comparisons = [
        {"id": "pair-01", "a": ids["v5"], "b": ids["v6"]},
        {"id": "pair-02", "a": ids["v6"], "b": ids["v5"]},
    ]
    for index, key in enumerate(["gap", "dip", "duplicate"], start=3):
        pair = [ids["v6"], ids[key]]
        rng.shuffle(pair)
        comparisons.append({"id": f"pair-{index:02d}", "a": pair[0], "b": pair[1]})
    manifest = {
        "schema": "djai.audio-reviewer-pilot.clips.v1", "sample_rate_hz": rate,
        "recording_family": "right-now-user-recording", "clips": clips,
        "comparisons": comparisons,
        "transport": {"format": "WAV", "subtype": "PCM_16", "normalization": False,
                      "maximum_quantization_error": 1 / 32768},
    }
    controls = [
        {"clip_id": ids["gap"], "kind": "synthetic", "issue_type": "inserted_silence",
         "start_seconds": cue / rate, "end_seconds": (cue + gap_length) / rate,
         "start_frame": cue, "end_frame": cue + gap_length,
         "operation": "insert zero frames, delay suffix and trim tail to fixed length",
         "affected_tail_end_seconds": len(base) / rate},
        {"clip_id": ids["dip"], "kind": "synthetic", "issue_type": "abrupt_level_dip",
         "start_seconds": cue / rate, "end_seconds": (cue + dip_length) / rate,
         "start_frame": cue, "end_frame": cue + dip_length, "gain_db": -12},
        {"clip_id": ids["duplicate"], "kind": "synthetic", "issue_type": "delayed_waveform_duplication",
         "start_seconds": (cue + delay) / rate, "end_seconds": (cue + delay + duplicate_length) / rate,
         "start_frame": cue + delay, "end_frame": cue + delay + duplicate_length,
         "source_start_frame": cue, "gain": .5,
         "note": "Copied mixed waveform, not an isolated kick or certified musical defect"},
    ]
    truth = {
        "schema": "djai.audio-reviewer-pilot.ground-truth.v1",
        "withhold_from_reviewer": True, "controls": controls,
        "natural": [{"clip_id": ids[key], "version": key, "no_expert_label": True} for key in ["v5", "v6"]],
        "original_reference_clip_id": ids["original"],
        "limits": ["One recording family only", "Natural versions have no expert acceptance label",
                   "Synthetic detection is not professional production qualification"],
    }
    # Recheck original identities before publishing either manifest.
    for reference in sources.values():
        if file_hash(Path(reference["path"])) != reference["sha256"]:
            raise ValueError("Source hash changed during preparation")
    for filename, data in [("GROUND-TRUTH.json", truth), ("MANIFEST.json", manifest)]:
        with (output / filename).open("x", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
    return manifest


def receipt_sources(repo):
    """Resolve exact local delivered WAV by basename AND receipt SHA256."""
    repo = Path(repo)
    sources = {}
    for version, folder in [("v5", "right-now-intro-original-v5"), ("v6", "right-now-cue-aligned-v6")]:
        delivery = repo / "demo-output" / folder
        receipt_path = delivery / "RECEIPT.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        exported = max(receipt["exports"], key=lambda row: row["frames"])["wav"]
        basename = exported["path"].replace("\\", "/").rsplit("/", 1)[-1]
        sources[version] = {"path": str(delivery / basename), "sha256": exported["sha256"],
                            "receipt_path": str(receipt_path), "receipt_sha256": file_hash(receipt_path)}
    opening = repo / ".runtime" / "right-now-intro-v6-20261013" / "opening"
    receipt_path = opening / "OPENING.json"
    row = json.loads(receipt_path.read_text(encoding="utf-8"))["sources"]["original"]
    basename = row["reference_path"].replace("\\", "/").rsplit("/", 1)[-1]
    sources["original"] = {"path": str(opening / basename), "sha256": row["sha256"],
                           "receipt_path": str(receipt_path), "receipt_sha256": file_hash(receipt_path),
                           "canonical_source_reference": row["source"]}
    return sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or args.repo_root / ".runtime" / "audio-reviewer-pilot-20261013" / "clips"
    result = prepare(receipt_sources(args.repo_root), output)
    print(json.dumps({"output": str(output), "clips": len(result["clips"]),
                      "comparisons": len(result["comparisons"]), "api_calls": 0}))


if __name__ == "__main__":
    main()
