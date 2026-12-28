"""The owner's songs split by our splitter into Vocals, Drums, Bass and Melody as FLAC, one zip per song (jobs stems-batch
and resplit-mega in tools/runpod/jobs.json; groove-batch uses it too).

usage: PYTHONPATH=src python tools/stemtrain/listen_render.py IN_DIR OUT_DIR --batch --index intro-inputs.json --zip-dir DIR
           [--songs all|6,7,30] [--recipe mega] [--seconds N] [--deadline EPOCH]

The splitter is the service's own code (``splitter_service``, Mega53). IN_DIR holds the songs of an index (DJAI-386:
``intro-inputs.json`` of the private release djai-private-intro-test-inputs, uploaded by tools/stemtrain/intro_inputs.py).
Each file is checked against the index's sha256. Output: ``NN-song.zip`` in ``--zip-dir`` (melody = the remainder without
the bass), plus ``batch.json`` (per-song audio and wall seconds, an upper-bound cost, what is left when ``--deadline``
stopped it). A song whose zip exists is skipped, so a rerun resumes; songs that did not finish come back as ``remaining``
and go into the next dispatch's `songs` input. The run log and file lists are public, so a song is its number only, never
its title. The audio goes to the owner's private draft release only; never Git (DJAI-037).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf

INDEX = "intro-inputs.json"
STEMS = ("vocals", "drums", "bass", "melody")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "song"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_index(in_dir: Path, index: str = INDEX) -> dict:
    path = in_dir / index
    if not path.exists():
        raise SystemExit(f"{index} is not in the inputs: no songs to split")
    return json.loads(path.read_text(encoding="utf-8"))


def batch_songs(in_dir: Path, spec: str, index: str = INDEX) -> tuple:
    """(order, role, hint) for `all` or a comma list of order numbers of the index; unknown numbers raise."""
    idx = load_index(in_dir, index)
    have = sorted(f["order"] for f in idx["files"])
    want = have if spec.strip() in ("", "all") else [int(x) for x in spec.split(",") if x.strip()]
    absent = [o for o in want if o not in have]
    if absent:
        raise SystemExit(f"song(s) {absent} are not in {index}")
    if not have:
        raise SystemExit(f"{index} lists no songs")
    return tuple((o, "batch", "") for o in dict.fromkeys(want))


def pick(in_dir: Path, wanted: tuple, index: str = INDEX) -> list[dict]:
    """The wanted songs from the index: order, title, file (sha256-checked). Raises if one is absent or altered."""
    idx = load_index(in_dir, index)
    by_order = {f["order"]: f for f in idx["files"]}
    out = []
    for order, role, hint in wanted:
        f = by_order.get(order)
        if f is None:
            raise SystemExit(f"song {order} is not in {index}")
        path = in_dir / f["asset"]["name"]
        if not path.exists():
            raise SystemExit(f"{f['asset']['name']} is not in the inputs")
        if sha256(path) != f["sha256"]:
            raise SystemExit(f"{path.name}: sha256 differs from the index")
        title = re.sub(r"^\d+\.\s*", "", Path(f["filename"]).stem)
        out.append({"order": order, "title": title, "role": role, "hint": hint, "path": path})
    return out


PEAK = 0.98      # the loudest stem sample after the common gain


def headroom_gain(stems: dict[str, np.ndarray]) -> float:
    """1, or the one gain that brings the loudest sample of the four stems to PEAK. A separated stem can peak above the
    mix (song 30's drums did: 3862 samples clipped in the first baseline set, 16 Nov 2026); the same gain on all four
    keeps their balance and their sum relation to the mix."""
    peak = max(float(np.max(np.abs(v))) for v in stems.values())
    return PEAK / peak if peak > PEAK else 1.0


def residual_db(mix: np.ndarray, stems: dict[str, np.ndarray]) -> float:
    """10 log10 of the energy of mix - (sum of the four stems) over the mix's energy. More negative is better; the
    cascade's stems sum to the mix by construction, so this shows the 24-bit FLAC rounding, not a separation quality."""
    n = min(len(mix), *(len(s) for s in stems.values()))
    err = mix[:n] - sum(s[:n] for s in stems.values())
    return float(10 * np.log10((np.sum(err ** 2) + 1e-20) / (np.sum(mix[:n] ** 2) + 1e-20)))


def render(in_dir: Path, out_dir: Path, seconds: float | None, separate, wanted: tuple, zip_dir: Path, batch: dict,
           deadline: float | None = None, index: str = INDEX, titles: bool = False) -> list[dict]:
    """``separate(src, out)`` -> the four parts' paths (melody with the bass in it), ``rate`` and ``seconds``. ``titles``:
    folders and zips named after the song, for a private work folder only."""
    import tempfile

    rows = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for s in pick(in_dir, wanted, index):
        src = s["path"]
        d = out_dir / f"{s['order']:02d}-{slug(s['title']) if titles else 'song'}"
        z = zip_dir / f"{d.name}.zip"
        if z.exists():                                  # finished in an earlier pass: resume
            print(f"{d.name}: zip exists, skipped", flush=True)
            batch["skipped"].append(s["order"])
            continue
        if deadline and time.time() + batch["next_song_s"] > deadline:      # not enough time left for one more song
            batch["remaining"].append(s["order"])
            continue
        t0 = time.time()
        with tempfile.TemporaryDirectory() as tmp:
            if seconds:
                from djai.lean import SAMPLE_RATE
                from djai.lean.audio_io import load
                short = Path(tmp) / "short.wav"
                sf.write(str(short), load(src, SAMPLE_RATE)[: int(seconds * SAMPLE_RATE)], SAMPLE_RATE, subtype="FLOAT")
                src = short
            r = separate(src, Path(tmp) / "st")
            est = {k: sf.read(str(r[k]), dtype="float32", always_2d=True)[0] for k in ("drums", "vocals", "bass", "melody")}
            est["melody"] = est["melody"] - est["bass"]
            if "mix" in r:                                  # a test double hands the mix over
                mix = sf.read(str(r["mix"]), dtype="float32", always_2d=True)[0]
            else:
                from djai.lean.audio_io import load
                mix = load(src, int(r["rate"]))
            d.mkdir(parents=True, exist_ok=True)
            g = headroom_gain(est)                   # one gain for all four: 24-bit FLAC clips above full scale
            back = {}
            for k in STEMS:
                sf.write(str(d / f"{k}.flac"), est[k] * g, int(r["rate"]), subtype="PCM_24")
                back[k] = sf.read(str(d / f"{k}.flac"), dtype="float32", always_2d=True)[0]
            rows.append({"order": s["order"], "seconds": float(r["seconds"]), "rate": int(r["rate"]), "dir": d.name,
                         "gain_db": round(20 * np.log10(g), 2), "residual_db": round(residual_db(mix * g, back), 2)})
        zip_dir.mkdir(parents=True, exist_ok=True)
        tmp_zip = zip_dir / f"{d.name}.zip.part"
        with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_STORED) as zf:            # FLAC does not compress further
            for k in STEMS:
                zf.write(d / f"{k}.flac", f"{d.name}/{k}.flac")
        tmp_zip.replace(z)
        for k in STEMS:                                  # the zip is the product; free the pod's disk
            (d / f"{k}.flac").unlink()
        wall = time.time() - t0
        rows[-1]["wall_s"] = round(wall, 1)
        batch["next_song_s"] = max(batch["next_song_s"], 1.5 * wall)      # a later song may be longer than this one
        print(rows[-1] if titles else {k: v for k, v in rows[-1].items() if k != "dir"}, flush=True)
    return rows


def mega_separate():
    """``render``'s ``separate``: the splitter service's own code, the model loaded once, on the first song that needs
    it. ``melody`` is the song less drums and vocals (``render`` takes the bass back out)."""
    held: list = []

    def separate(src, out):
        from djai.lean import SAMPLE_RATE
        from djai.lean.audio_io import load
        from djai.lean.splitter_service import model, pipeline
        if not held:
            held.append(model.Separator())
        mix = load(src, SAMPLE_RATE)
        got = pipeline.split_span(held[0], mix)
        got["melody"] = got["melody"] + got["bass"]
        out.mkdir(parents=True, exist_ok=True)
        paths = {k: out / f"{k}.wav" for k in ("drums", "vocals", "bass", "melody")}
        for k, p in paths.items():
            sf.write(str(p), got[k], SAMPLE_RATE, subtype="FLOAT")
        return paths | {"rate": SAMPLE_RATE, "seconds": len(mix) / SAMPLE_RATE}
    return separate


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("in_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--batch", action="store_true", required=True, help="see the docstring")
    ap.add_argument("--index", default=INDEX, help="the index json in IN_DIR")
    ap.add_argument("--songs", default="all", help="`all` or order numbers, e.g. 6,7,30")
    ap.add_argument("--recipe", choices=("mega",), default="mega", help="our splitter; there is no other")
    ap.add_argument("--zip-dir", type=Path, required=True, help="where the per-song zips go")
    ap.add_argument("--deadline", type=float, default=None, help="epoch second after which no new song is started")
    ap.add_argument("--usd-per-hr", type=float, default=0.82, help="rate for the upper-bound cost in batch.json")
    ap.add_argument("--seconds", type=float, default=None, help="cut each song to this many seconds (rehearsal)")
    a = ap.parse_args(argv)
    t0 = time.time()
    wanted = batch_songs(a.in_dir, a.songs, a.index)
    batch = {"skipped": [], "remaining": [], "next_song_s": 300.0}          # 5 minutes until the first song has been timed
    failed, rows = [], []
    separate = mega_separate()
    for w in wanted:                       # one song at a time: a failing song is recorded and the rest still run
        try:
            rows += render(a.in_dir, a.out_dir, a.seconds, separate, (w,), a.zip_dir, batch, a.deadline, a.index)
        except Exception as e:             # noqa: BLE001 -- recorded in batch.json; the exit code says so
            failed.append({"order": w[0], "error": f"{type(e).__name__}: {str(e)[:200]}"})
            print(f"song {w[0]} failed: {e}", flush=True)
    wall = time.time() - t0
    rep = {"recipe": a.recipe, "songs_asked": [w[0] for w in wanted], "done": [r["order"] for r in rows], "skipped_existing": batch["skipped"],
           "remaining": batch["remaining"], "failed": failed,
           "per_song": [{k: r.get(k) for k in ("order", "seconds", "wall_s", "residual_db", "gain_db")} for r in rows],
           "wall_s": round(wall, 1), "audio_s": round(sum(r["seconds"] for r in rows), 1),
           "est_usd_upper_bound": round(wall / 3600 * a.usd_per_hr, 4),
           "est_usd_per_song_upper_bound": round(wall / 3600 * a.usd_per_hr / max(1, len(rows)), 4),
           "note": "upper bound: wall time of this script x the jobs' price ceiling plus disk; the runner's record has the pod's own cost"}
    a.zip_dir.mkdir(parents=True, exist_ok=True)
    (a.zip_dir / "batch.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
