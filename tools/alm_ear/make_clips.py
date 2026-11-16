#!/usr/bin/env python3
"""Cut the blind clip set of the audio-language-model ear test (docs/hear/ALM-TEST.md, DJAI-310). Runs once, locally,
on the research audio under /home/user/research (never committed, never customer audio).

Every clip: CLIP_S seconds, 16 kHz mono (what the models' Whisper-style audio front end hears anyway), one gain so the
integrated loudness is TARGET_LUFS (sample peak capped at -1 dBFS), 16-bit FLAC. The clips are shuffled with a secret
seed and named clip_01..clip_NN; the key (clip -> source) and the seed stay in OUT/private/KEY.json on this machine.
Its SHA-256 is written to tools/alm_ear/manifest.json, so the key can be checked after the run without being known
before it. Three clips appear twice under different names (the consistency check).

    python tools/alm_ear/make_clips.py /home/user/research /home/user/research/alm-ear-test

Writes OUT/clips/clip_XX.flac, OUT/private/KEY.json, OUT/alm-ear-clips-v1.tar (the release asset), and
tools/alm_ear/manifest.json + tools/alm_ear/pairs.json (committed: ids, hashes and pairings only).
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import secrets
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CLIP_S = 18.0
SR = 16000
TARGET_LUFS = -23.0
PEAK_DBFS = -1.0
TAR_NAME = "alm-ear-clips-v1.tar"

# Bridge clips: "ride" = 4 s before bar 0 (A stops, the ride starts) to 14 s after it; "land" = 12 s before B's 1 to
# 6 s after it. t_bar0 / t_land from each pair's summary.json (identical for v1 and v2).
BRIDGE_T = {"pair1_15bpm": (19.2058, 53.0505), "pair2_31bpm": (14.8826, 52.1940)}
# DJ Blakey's 16 joins (scratching/reference/work/blakey_transitions.json, entries from 30 s on): 12 s before the
# entry to 6 s after it. Joins with a scratch-in (ANALYSIS.md section 4, blakey_cases.json) are marked.
BLAKEY = [30.105, 42.33, 60.987, 79.308, 94.169, 108.379, 147.47, 162.4, 180.384, 206.727, 219.533, 231.747,
          245.574, 263.488, 279.371, 298.945]
BLAKEY_SCRATCH = {60.987, 94.169, 206.727, 219.533, 245.574, 263.488, 279.371, 298.945}
VIKTOR = [8.0, 60.0]          # start seconds: one excerpt of the intro (0-33 s), one of the main part


def sources(root: Path) -> list[dict]:
    """Every clip of the protocol before shuffling: source file, start second, category."""
    out = []
    for ver in ("v2", "v1"):
        files = ["pair1_15bpm_bridge_noscratch", "pair2_31bpm_bridge_noscratch"] + (["pair2_31bpm_bridge"] if ver == "v1" else [])
        for f in files:
            pair = f[:11]
            t0, land = BRIDGE_T[pair]
            for win, start in (("ride", t0 - 4.0), ("land", land - 12.0)):
                out.append({"src": f"bridge/demos-{ver}/{f}.mp3", "start": round(start, 3), "category": f"bridge_{ver}",
                            "label": "below", "what": f"{f} {win}"})
    for ver, d, names in (("v7", "scratching/demos-v7", ["pair1_v7_B", "pair1_v7_C", "pair1_v7_D", "pair2_v7_B", "pair2_v7_C", "pair2_v7_D"]),
                          ("v6", "scratching/demos-v6-kick", ["pair1_blend_scratch_B", "pair1_blend_scratch_C", "pair1_blend_scratch_stabs",
                                                             "pair2_blend_scratch_A", "pair2_blend_scratch_B", "pair2_blend_scratch_stabs"])):
        for n in names:
            dur = duration(root / d / f"{n}.mp3")
            out.append({"src": f"{d}/{n}.mp3", "start": round(dur - CLIP_S, 3), "category": f"scratch_{ver}",
                        "label": "below", "what": n})
    for e in BLAKEY:
        out.append({"src": "scratching/reference/dj_blakey_90s_16_songs.mp3", "start": round(e - 12.0, 3), "category": "blakey",
                    "label": "reference", "what": f"join {e}", "join_s": e, "scratch_in": e in BLAKEY_SCRATCH})
    for s in VIKTOR:
        out.append({"src": "scratching/reference/mr_viktor_daily_thrill.mp3", "start": s, "category": "viktor",
                    "label": "reference", "what": f"freestyle {s:.0f}-{s + CLIP_S:.0f} s", "scratch_in": True})
    return out


DUPLICATES = ("pair1_15bpm_bridge_noscratch land", "pair1_v7_C", "join 94.169")   # each asked twice, blind


def duration(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def cut(src: Path, start: float) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{CLIP_S:.3f}", "-i", str(src), "-ac", "1",
                        "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, dtype=np.float32).copy()
    n = int(round(CLIP_S * SR))
    if len(x) < n - SR // 10:
        raise SystemExit(f"{src}: only {len(x) / SR:.2f} s from {start}")
    return np.pad(x, (0, max(0, n - len(x))))[:n]


def lufs(x: np.ndarray) -> float:
    """Integrated loudness by ffmpeg's ebur128 filter (EBU R128) on the 16 kHz mono clip."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", "ebur128",
                        "-f", "null", "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr.decode())
    return float(m[-1])


def write_flac(x: np.ndarray, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-map_metadata", "-1",
                    "-fflags", "+bitexact", "-flags:a", "+bitexact", "-sample_fmt", "s16", "-c:a", "flac", str(dest)],
                   input=x.astype(np.float32).tobytes(), check=True)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(root: Path, out: Path) -> None:
    rows = sources(root)
    for d in DUPLICATES:
        orig = next(r for r in rows if r["what"] == d)
        rows.append({**orig, "duplicate_of_what": d})
    seed = secrets.randbits(64)
    rng = random.Random(seed)
    rng.shuffle(rows)
    manifest, key = [], {"seed": seed, "salt": secrets.token_hex(16), "clips": {}}
    for i, r in enumerate(rows, 1):
        cid = f"clip_{i:02d}"
        x = cut(root / r["src"], r["start"])
        before = lufs(x)
        gain_db = TARGET_LUFS - before
        peak = float(np.max(np.abs(x))) or 1e-9
        gain_db = min(gain_db, PEAK_DBFS - 20 * np.log10(peak))
        y = x * 10 ** (gain_db / 20)
        dest = out / "clips" / f"{cid}.flac"
        write_flac(y, dest)
        key["clips"][cid] = {**r, "lufs_before": round(before, 2), "gain_db": round(float(gain_db), 2)}
        manifest.append({"id": cid, "file": f"clips/{cid}.flac", "sha256": sha256(dest), "seconds": CLIP_S, "sr": SR})
        print(cid, r["category"], r["what"], f"{before:.1f} LUFS, gain {gain_db:+.1f} dB", flush=True)
    # pairs: each of our clips (duplicates excluded) against one reference DJ join; scratch clips against a Blakey
    # scratch-in; both orders are asked on the pod, so which one is listed first does not matter
    ids = {cid: v for cid, v in key["clips"].items()}
    ref_all = [c for c, v in ids.items() if v["category"] == "blakey" and "duplicate_of_what" not in v]
    ref_scr = [c for c, v in ids.items() if v["category"] == "blakey" and v.get("scratch_in") and "duplicate_of_what" not in v]
    pools = {"bridge": rng.sample(ref_all, len(ref_all)), "scratch": rng.sample(ref_scr, len(ref_scr))}
    used = {"bridge": 0, "scratch": 0}
    pairs = []
    for cat in ("bridge_v2", "scratch_v7", "bridge_v1", "scratch_v6"):
        for cid in sorted(c for c, v in ids.items() if v["category"] == cat and "duplicate_of_what" not in v):
            kind = cat.split("_")[0]
            ref = pools[kind][used[kind] % len(pools[kind])]
            used[kind] += 1
            pairs.append([cid, ref] if rng.random() < 0.5 else [ref, cid])
    rng.shuffle(pairs)
    pairs = [{"id": f"pair_{i:02d}", "a": a, "b": b} for i, (a, b) in enumerate(pairs, 1)]
    key["pairs"] = pairs
    kp = out / "private" / "KEY.json"
    kp.parent.mkdir(parents=True, exist_ok=True)
    kp.write_text(json.dumps(key, indent=1, sort_keys=True))
    with tarfile.open(out / TAR_NAME, "w") as t:
        for m in manifest:
            info = t.gettarinfo(out / m["file"], arcname=m["file"])
            info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
            with open(out / m["file"], "rb") as fh:
                t.addfile(info, fh)
    (HERE / "manifest.json").write_text(json.dumps({
        "about": "Blind clips of docs/hear/ALM-TEST.md. Audio is not in Git: the tar is a private draft release asset.",
        "tar": TAR_NAME, "tar_sha256": sha256(out / TAR_NAME), "key_sha256": sha256(kp),
        "clip_seconds": CLIP_S, "sr": SR, "target_lufs": TARGET_LUFS, "clips": manifest}, indent=1) + "\n")
    (HERE / "pairs.json").write_text(json.dumps({"about": "Each pair is asked in both orders (a then b, b then a).",
                                                 "pairs": pairs}, indent=1) + "\n")
    print(f"{len(manifest)} clips, {len(pairs)} pairs; key {kp}; tar {out / TAR_NAME}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]))
