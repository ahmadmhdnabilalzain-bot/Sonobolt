"""Old vs new stem recipe on licence-safe tracks that no recipe was ever chosen on (DJAI-212: MUSDB18 is research-only
and is no longer used for any stems scoring). CPU, no network, no audio leaves the machine, nothing is paid.

usage: PYTHONPATH=src python tools/qa/stems_heldout.py OUT_DIR [--root LICENCE_SAFE_DIR] [--every 2] [--seconds 20]

Clips: every ``--every``-th track of ``tools/qa/stembench/licence_safe_index.json`` in id order, cut to the window whose
quietest present true stem is loudest (the rule fixed before any model runs). The reference mix is the sum of the true
stems. The earlier recipe choice (PR #204: 7 song windows and 20 MUSDB test clips) never saw these tracks. Arms, all
through the real ``stems_local.separate`` with its clean-up: ``launch`` (4 Nov recipe); the two candidates the
research's held-out judge put on top, ep_17 drums with SYH Mel-Band Big v1 vocals or with unwa BS-Roformer Revive v1
vocals, each as the vocals-first cascade (``cascade``, ``cascade_revive``) and with drums on the plain mix
(``plain_syh``, ``plain_revive``); and ``syh_blend`` (``plain_syh`` with launch's 25% BS-Roformer vocal blend). Each
model pass is computed once per clip and shared between arms, so six arms cost six passes.

Scores: global SDR, 10*log10(sum s^2 / sum (s - est)^2) over both channels (MDX "uSDR"), melody against bass + other;
a stem a track does not have (vocals in an instrumental, bass in a song with none) gets no SDR and is left out of that
mean (n is printed); and ``ears.stemcheck`` without word timings. Speed: seconds per chunk of each pass, and the
full-song rate that implies, plus each model's load. This tool scores the separators only on CC0 and CC BY music. The
clips stay in OUT_DIR and are never committed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent / "stembench"))
import licence_safe as LS  # noqa: E402

from djai.lean import stems_local as L  # noqa: E402
from djai.lean.ears.stemcheck import check_files  # noqa: E402

TRUTH = ("vocals", "drums", "bass", "melody")        # the licence-safe index's roles; melody = everything else
REVIVE = "https://huggingface.co/pcunwa/BS-Roformer-Revive/resolve/3f912884cdf9cbe8549297ce465f86a38572236c/"
L.MODELS.setdefault("revive", {"heads": ("vocals",), "chunk": 485100,       # licence: none found (research doc)
                               "ckpt": (REVIVE + "bs_roformer_revive.ckpt",
                                        "f1d7e4bfdfef07c6b2bc1d65283a7d03c3c38f8c7dbc8d729b785f93c8b8699a"),
                               "yaml": (REVIVE + "config.yaml",
                                        "6b9d5fb6aeda6b0941f937e4e4883643e3187331ff403fb820c7aa6af4b02dbb")})
ARMS = {
    "launch": L.RECIPES["launch"],
    "cascade": L.RECIPES["cascade"],
    "cascade_revive": {"passes": (("revive", None), ("bsr4", "revive.vocals"), ("mega", None)),
                       "vocals": {"revive.vocals": 1.0}, "drums": "bsr4.drums", "bass": "mega.bass"},
    "plain_syh": {"passes": (("syh", None), ("bsr4", None), ("mega", None)),
                  "vocals": {"syh.vocals": 1.0}, "drums": "bsr4.drums", "bass": "mega.bass"},
    "plain_revive": {"passes": (("revive", None), ("bsr4", None), ("mega", None)),
                     "vocals": {"revive.vocals": 1.0}, "drums": "bsr4.drums", "bass": "mega.bass"},
    "syh_blend": {"passes": (("syh", None), ("bsr4", None), ("mega", None)),
                  "vocals": {"syh.vocals": 0.75, "bsr4.vocals": 0.25}, "drums": "bsr4.drums", "bass": "mega.bass"},
}


def best_window(stems: dict, seconds: int, sr: int = 44100) -> int:
    n = min(len(x) for x in stems.values()) // sr
    win = lambda b: np.convolve(b, np.ones(seconds), "valid")
    mixb = win((sum(stems.values())[:n * sr] ** 2).sum(1).reshape(n, -1).sum(1))
    lv = [10 * np.log10(win((x[:n * sr] ** 2).sum(1).reshape(n, -1).sum(1)) / (mixb + 1e-12) + 1e-12) for x in stems.values()]
    return int(np.argmax(np.min(np.stack(lv), 0)))


def cut_clips(root: Path, out: Path, every: int, seconds: int) -> list[dict]:
    tracks = sorted(LS.load_index(), key=lambda t: t["id"])
    clips = []
    for i, t in enumerate(tracks[::every]):
        d = out / "clips" / f"u{i:02d}"
        meta = d / "track.json"
        if not meta.exists():
            st = LS.read_track(t, root)
            s = best_window(st, seconds) * LS.RATE
            d.mkdir(parents=True, exist_ok=True)
            for k, x in {**st, "mixture": sum(st.values())}.items():
                sf.write(str(d / f"{k}.wav"), x[s:s + seconds * LS.RATE], LS.RATE, subtype="FLOAT")
            meta.write_text(json.dumps({"track": t["id"], "has": sorted(st)}), encoding="utf-8")
        clips.append({"id": d.name, "track": t["id"], "dir": d, "has": json.loads(meta.read_text(encoding="utf-8"))["has"]})
    return clips


class Cached:
    """``load_model`` whose outputs are kept per (model, chunk bytes); a model loads only on its first miss."""

    def __init__(self):
        self.out, self.models, self.load_s, self.chunk_s = {}, {}, {}, {}

    def __call__(self, name, settings):
        def run(chunks):
            key = (name, hashlib.sha1(chunks.tobytes()).hexdigest())
            if key not in self.out:
                if name not in self.models:
                    self.models.clear()     # one model in RAM at a time, as in separate
                    t = time.perf_counter()
                    self.models[name] = L.load_model(name, settings)
                    self.load_s[name] = time.perf_counter() - t
                t = time.perf_counter()
                self.out[key] = self.models[name](chunks)
                self.chunk_s.setdefault(name, []).append((time.perf_counter() - t) / len(chunks))
            return self.out[key]
        return run


def sdr(ref: np.ndarray, est: np.ndarray) -> float:
    return float(10 * np.log10(np.sum(ref ** 2) / (np.sum((ref - est) ** 2) + 1e-12) + 1e-12))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--root", default=None, help="licence-safe folder (default $DJAI_LICENCE_SAFE)")
    ap.add_argument("--every", type=int, default=2)
    ap.add_argument("--seconds", type=int, default=20)
    ap.add_argument("legacy", nargs="*", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    LS.refuse_restricted(a.out, a.root or "", *a.legacy)       # a MUSDB zip or folder is refused with a clear message
    if a.legacy or str(a.out).lower().endswith(".zip"):
        raise SystemExit("usage: stems_heldout.py OUT_DIR [--root LICENCE_SAFE_DIR]: the zip argument is gone (DJAI-212)")
    os.environ.setdefault("DJAI_STEM_CPU_RATE", "1000")     # a shared CPU must not trip the per-song time limit
    out = Path(a.out)
    clips = cut_clips(LS.root_dir(a.root), out, a.every, a.seconds)
    L.RECIPES.update({k: v for k, v in ARMS.items() if k not in L.RECIPES})
    rows = []
    for c in clips:
        loader = Cached()          # per clip, so the cache never outgrows one clip's chunks
        truth = {k: sf.read(str(c["dir"] / f"{k}.wav"), dtype="float32", always_2d=True)[0] for k in TRUTH if k in c["has"]}
        silent = np.zeros_like(truth["drums"])
        for arm in ARMS:
            o = out / "stems" / c["id"] / arm
            r = L.separate(c["dir"] / "mixture.wav", o, {"recipe": arm}, model_loader=loader)
            est = {k: sf.read(str(r[k]), dtype="float32", always_2d=True)[0] for k in ("drums", "vocals", "melody", "bass")}
            judge = check_files(str(c["dir"] / "mixture.wav"), str(r["drums"]), str(r["vocals"]), [str(r["melody"])])
            row = {"clip": c["id"], "track": c["track"], "arm": arm, "judge": judge["score"], "verdict": judge["verdict"],
                   "sdr": {"drums": sdr(truth["drums"], est["drums"]),
                           "vocals": sdr(truth["vocals"], est["vocals"]) if "vocals" in truth else None,
                           "melody": sdr(truth.get("bass", silent) + truth["melody"], est["melody"]),
                           "bass": sdr(truth["bass"], est["bass"]) if "bass" in truth else None}}
            rows.append(row)
            print(json.dumps(row), flush=True)
        rows.append({"clip": c["id"], "speed": {"load_s": loader.load_s, "chunk_s": loader.chunk_s}})
        (out / "results.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    summarize(rows)


def summarize(rows: list[dict]) -> None:
    scored = [r for r in rows if "arm" in r]
    for arm in ARMS:
        rs = [r for r in scored if r["arm"] == arm]
        mean = lambda f: np.mean([f(r) for r in rs])
        part = lambda k: [r["sdr"][k] for r in rs if r["sdr"][k] is not None]
        print(f"{arm:10s} judge {mean(lambda r: r['judge']):.2f}  " + "  ".join(
            f"{k} {np.mean(part(k)):.2f} (n={len(part(k))})" for k in ("drums", "vocals", "melody", "bass")) + f"  (clips={len(rs)})")
    chunk = {}
    for r in rows:
        for name, ts in r.get("speed", {}).get("chunk_s", {}).items():
            chunk.setdefault(name, []).extend(ts)
    per = {n: float(np.median(ts)) for n, ts in chunk.items()}
    full = {n: per[n] * 60 / (L.MODELS[n]["chunk"] / 2 / L.SAMPLE_RATE) / 60 for n in per}    # min per audio min
    print("median s per chunk", {n: round(v, 1) for n, v in per.items()})
    for arm in ("launch", "cascade", "cascade_revive"):
        print(f"{arm}: {sum(full[n] for n, _ in ARMS[arm]['passes']):.1f} min of inference per audio minute, full song")


if __name__ == "__main__":
    main()
