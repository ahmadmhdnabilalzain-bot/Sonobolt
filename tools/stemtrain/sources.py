"""The external training material for the drums fine-tune, and its licences (``sources.json`` in Git, audio not).

usage: python tools/stemtrain/sources.py build [--packs DIR]   # write sources.json from the download logs
       python tools/stemtrain/sources.py check ROOT              # verify every file's sha256 under ROOT

Only files whose licence allows commercial use and training without conditions beyond credit: CC0 1.0 and CC BY 4.0.
Never a file of a track in the licence-safe evaluation index (licence_safe_index.json), never a producer of the
evaluation windows, never a file whose role is unclear (a "mix" loop, a drum loop with bass in it, beatbox).
Freesound files are the login-free 128 kbps previews (lossy). The uploaders' AI preferences were not checked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qa" / "stembench"))
from licence_safe import refuse_restricted  # noqa: E402  (MUSDB and other research-only sets: DJAI-212)

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "sources.json"
DEFAULT_PACKS = Path(r"C:\Users\Opera\Projects\DJAI-lean\datasets\licence-safe\genre-packs")
OK_LICENCES = ("CC0 1.0", "CC BY 4.0")
# pack -> (role in synth.Pool, file names allowed or None for all, bpm of loops or None)
ALLOW = {
    "fs-kit-808-oneshots": ("eight08", None, None),
    "fs-vocalwarehouse-should-have-known-better": ("vocals", ("vocals_698355_Should-Have-Known-Better-AdLibs-wav.mp3",), None),
    "fs-kit-vocals": ("vocals", ("vocals_623055_Gated-vocal-sample.mp3",), None),
    "ia-donnie-ozone-powerful-acapella-128bpm": ("vocals", None, None),
    "fs-doctor-dreamchip-novation-techno-128bpm-fm": ("synth_loops", None, 128),
}
GROOVE = {"file": "groove/groove-v1.0.0-midionly.zip", "role": "grooves",
          "url": "https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0-midionly.zip",
          "page_url": "https://magenta.tensorflow.org/datasets/groove", "licence_id": "CC BY 4.0",
          "licence_url": "https://creativecommons.org/licenses/by/4.0/", "author": "Google LLC (Magenta)",
          "title": "Groove MIDI Dataset v1.0.0 (MIDI only)", "fetched": "2026-11-10",
          "sha256": "651cbc524ffb891be1a3e46d89dc82a1cecb09a57c748c7b45b844c4841dcc1e",
          "attribution": "Groove MIDI Dataset, Google LLC, CC BY 4.0 (Gillick et al., 2019)"}


def build(packs: Path) -> list[dict]:
    """Manifest rows from the download logs of the licence-safe search (licence read on each item's page)."""
    rows = [json.loads(x) for name in ("_fs_log.jsonl", "_ia_log.jsonl") for x in
            (packs / name).read_text(encoding="utf-8").splitlines() if x.strip()]
    out = []
    for r in rows:
        role, names, bpm = ALLOW.get(r["pack_id"], (None, None, None))
        if role is None or (names and r["file"] not in names) or r["stem_role"] == "mix":
            continue
        if r["licence_id"] not in OK_LICENCES:
            raise SystemExit(f"{r['file']}: {r['licence_id']} is not allowed")
        out.append({"file": f"{r['pack_id']}/{r['file']}", "role": role, "bpm": bpm,
                    **{k: r[k] for k in ("url", "page_url", "licence_id", "licence_url", "author", "title", "sha256", "fetched")},
                    "ai_preference": "not checked"})
    return sorted(out, key=lambda r: r["file"]) + [GROOVE]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def check(root: Path, rows: list[dict] | None = None) -> list[dict]:
    """Every manifest file under ``root`` with its pinned hash; a missing or changed file stops the run."""
    rows = rows if rows is not None else json.loads(MANIFEST.read_text(encoding="utf-8"))
    for r in rows:
        refuse_restricted(root, r["file"], r.get("url", ""))
        if sha256(root / r["file"]) != r["sha256"]:
            raise SystemExit(f"{r['file']}: sha256 differs from sources.json")
    return rows


# --------------------------------------------------------------------------- Groove MIDI
def _varlen(data: bytes, i: int) -> tuple[int, int]:
    value = 0
    while True:
        b = data[i]
        i += 1
        value = (value << 7) | (b & 0x7F)
        if b < 0x80:
            return value, i


def read_midi(data: bytes) -> list[tuple[float, int, int]]:
    """Note-ons of a standard MIDI file as (beat, note, velocity), beats from the file's own PPQ division.
    Tempo changes are ignored on purpose: the renderer plays the pattern at its own tempo."""
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    _, tracks, division = struct.unpack(">HHH", data[8:14])
    i, notes = 14, []
    for _ in range(tracks):
        length = struct.unpack(">I", data[i + 4:i + 8])[0]
        j, end, tick, status = i + 8, i + 8 + length, 0, 0
        while j < end:
            delta, j = _varlen(data, j)
            tick += delta
            if data[j] & 0x80:
                status, j = data[j], j + 1
            kind = status & 0xF0
            if status == 0xFF:                               # meta: type, length, data
                n, j = _varlen(data, j + 1)
                j += n
            elif status in (0xF0, 0xF7):                     # sysex
                n, j = _varlen(data, j)
                j += n
            elif kind in (0xC0, 0xD0):
                j += 1
            else:
                if kind == 0x90 and data[j + 1] > 0:
                    notes.append((tick / division, data[j], data[j + 1]))
                j += 2
        i = end
    return sorted(notes)


def load_grooves(zip_path: Path, split: str = "train") -> list[list[tuple[float, int, int]]]:
    """The dataset's own ``split`` of 4/4 beats (not fills), each as note-ons in beats."""
    with zipfile.ZipFile(zip_path) as z:
        info = z.read("groove/info.csv").decode().splitlines()
        head = info[0].split(",")
        rows = [dict(zip(head, r.split(","))) for r in info[1:]]
        files = [r["midi_filename"] for r in rows if r["split"] == split and r["beat_type"] == "beat" and r["time_signature"] == "4-4"]
        return [g for g in (read_midi(z.read(f"groove/{f}")) for f in files) if g]


def load_pool(root: Path):
    """``synth.Pool`` from the manifest's files under ``root``, hashes checked."""
    import soundfile as sf

    from synth import SR, Pool
    pool = Pool()
    for r in check(root):
        if r["role"] == "grooves":
            continue
        x, rate = sf.read(str(root / r["file"]), dtype="float32", always_2d=True)
        if rate != SR:
            raise SystemExit(f"{r['file']}: {rate} Hz, expected {SR}")
        x = np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x[:, :2]
        if r["role"] == "synth_loops":
            pool.synth_loops.setdefault(r["bpm"], []).append(x)
        else:
            getattr(pool, r["role"]).append(x)
    return pool


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "check"])
    ap.add_argument("root", nargs="?", type=Path)
    ap.add_argument("--packs", type=Path, default=DEFAULT_PACKS)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        rows = build(a.packs)
        MANIFEST.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
        print(f"{len(rows)} files -> {MANIFEST}")
    else:
        print(f"{len(check(a.root))} files verified")


if __name__ == "__main__":
    main()

