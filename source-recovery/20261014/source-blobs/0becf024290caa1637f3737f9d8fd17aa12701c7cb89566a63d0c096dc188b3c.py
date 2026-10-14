"""Independent read-only delivery PCM review; writes only its own report."""
import hashlib
import json
from pathlib import Path
import struct

import numpy as np


ROOT = Path(r"C:\Users\Opera\Projects\DJAI")
DELIVERY = ROOT / "demo-output/right-now-neutral-intro-v3"
REPORT = ROOT / ".runtime/right-now-intro-v3-20261013/FINAL-REVIEW.json"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1048576), b""):
            h.update(data)
    return h.hexdigest()


def wav_header(path):
    with path.open("rb") as stream:
        tag, size, kind = struct.unpack("<4sI4s", stream.read(12))
        assert tag == b"RIFF" and kind == b"WAVE"
        assert size + 8 == path.stat().st_size
        chunks = {}
        while stream.tell() < size + 8:
            tag, length = struct.unpack("<4sI", stream.read(8))
            start = stream.tell()
            if tag == b"fmt ":
                chunks["format"] = struct.unpack("<HHIIHH", stream.read(16))
            if tag == b"data":
                chunks["data_offset"] = start
                chunks["data_bytes"] = length
            stream.seek(start + length + length % 2)
    codec, channels, rate, byte_rate, alignment, bits = chunks["format"]
    assert (codec, channels, rate, bits) == (3, 2, 44100, 32)
    assert alignment == 8 and byte_rate == rate * alignment
    assert chunks["data_bytes"] % alignment == 0
    return {"codec_tag": codec, "channels": channels, "sample_rate_hz": rate,
            "bits_per_sample": bits, "frames": chunks["data_bytes"] // alignment,
            "data_offset": chunks["data_offset"]}


def pcm(path, header):
    data = np.memmap(path, mode="r", dtype="<f4", offset=header["data_offset"],
                     shape=(header["frames"], header["channels"]))
    assert np.isfinite(data).all()
    return data


def mp3_header(path):
    with path.open("rb") as stream:
        beginning = stream.read(10)
        if beginning[:3] == b"ID3":
            assert all(x < 128 for x in beginning[6:10])
            size = sum(x << shift for x, shift in zip(beginning[6:10], (21, 14, 7, 0)))
            stream.seek(10 + size)
        else:
            stream.seek(0)
        raw = int.from_bytes(stream.read(4), "big")
    assert (raw >> 21) == 0x7FF
    assert (raw >> 19) & 3 == 3  # MPEG1
    assert (raw >> 17) & 3 == 1  # Layer III
    bitrate = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320][(raw >> 12) & 15]
    rate = [44100, 48000, 32000][(raw >> 10) & 3]
    assert bitrate == 320 and rate == 44100 and ((raw >> 6) & 3) != 3
    return {"first_mpeg_frame_bitrate_kbps": bitrate, "sample_rate_hz": rate,
            "channels": 2, "full_decode_performed_by_this_review": False}


def main():
    receipt_path = DELIVERY / "RECEIPT.json"
    receipt_hash = digest(receipt_path)
    receipt = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
    observed = []
    waves = {}
    for row in receipt["exports"]:
        for kind in ("wav", "mp3"):
            expected = row[kind]
            path = DELIVERY / Path(expected["path"]).name
            assert path.stat().st_size == expected["bytes"]
            actual_hash = digest(path)
            assert actual_hash == expected["sha256"]
            header = wav_header(path) if kind == "wav" else mp3_header(path)
            if kind == "wav":
                assert header["frames"] == row["frames"]
                waves[path.name] = (path, header)
            observed.append({"name": path.name, "bytes": path.stat().st_size,
                             "sha256": actual_hash, "header": header})
    previous = receipt["previous_opening_comparison"]
    path = DELIVERY / Path(previous["path"]).name
    assert path.stat().st_size == previous["bytes"] and digest(path) == previous["sha256"]
    observed.append({"name": path.name, "bytes": path.stat().st_size,
                     "sha256": digest(path), "header": mp3_header(path)})
    actual_files = {p.name for p in DELIVERY.iterdir() if p.suffix.lower() in (".mp3", ".wav")}
    assert actual_files == {row["name"] for row in observed}
    base_path, base_header = next(v for k, v in waves.items() if "Repeated Intro Base" in k)
    cue_path, cue_header = next(v for k, v in waves.items() if "Final Bar Cue" in k)
    kick_path, kick_header = next(v for k, v in waves.items() if "Kick Audit Layer" in k)
    base, cue, kick = pcm(base_path, base_header), pcm(cue_path, cue_header), pcm(kick_path, kick_header)
    assert len(base) == len(cue) == receipt["intro_frames"] and len(base) % 2 == 0
    half = len(base) // 2
    assert np.array_equal(base[:half], base[half:])
    cue_start = round(receipt["cue_start_seconds"] * base_header["sample_rate_hz"])
    assert 0 < cue_start < len(base)
    assert np.array_equal(base[:cue_start], cue[:cue_start])
    after_error = float(np.max(np.abs(cue[cue_start:] - base[cue_start:])))
    assert after_error > 0
    pulses = receipt["kick_audit"]["pulses"]
    indices = [row["frame"] for row in pulses]
    assert indices == sorted(set(indices)) and len(indices) == receipt["kick_audit"]["pulse_count"] == 585
    assert indices[0] == 0 and indices[-1] < len(kick)
    threshold = receipt["kick_audit"]["required_post_master_peak"]
    assert threshold >= 0.28
    peaks = [float(np.max(np.abs(kick[i:min(len(kick), i + 2205)]))) for i in indices]
    assert all(value >= threshold for value in peaks)
    assert all(abs(value - row["post_master_peak"]) < 1e-7 for value, row in zip(peaks, pulses))
    assert len(kick) - indices[-1] < 1.5 * float(np.median(np.diff(indices)))
    assert digest(receipt_path) == receipt_hash
    report = {"schema": "independent-local-pcm-review-v3", "status": "passed", "exit_code": 0,
              "receipt_sha256": receipt_hash, "checker_sha256": digest(Path(__file__)),
              "all_audio_files_hashes_and_headers": observed, "audio_file_count": len(observed),
              "base_halves_sample_identical": True, "base_half_frames": half,
              "cue_start_frame": cue_start, "cue_prefix_matches_base_exactly": True,
              "cue_region_maximum_difference": after_error, "kick_pulses_checked": len(indices),
              "kick_attack_window_frames": 2205, "required_kick_attack_peak": threshold,
              "minimum_actual_kick_attack_peak": min(peaks), "first_kick_frame": indices[0],
              "last_kick_frame": indices[-1], "kick_layer_frames": len(kick),
              "unverified": ["Subjective audibility, musical quality and listening acceptance.",
                             "Exact musical phase, chord suitability and vocal leakage.",
                             "This review did not rerun model inference, rendering or MP3 decoding.",
                             "MPEG checks inspect the first audio frame; full decoding outcomes remain recorded export evidence.",
                             "Pulse coverage checks use the declared schedule and do not establish its musical correctness."]}
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "passed", "exit_code": 0, "audio_files": len(observed),
                      "pulses": len(indices), "min_kick_peak": min(peaks), "report": str(REPORT)}))


if __name__ == "__main__":
    main()
