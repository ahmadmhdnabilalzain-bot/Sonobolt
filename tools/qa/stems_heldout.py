"""Old vs new stem recipe on MUSDB18-HQ **test** tracks that PR #204 never used: the recipe was chosen on our 7
windows and 20 test clips (``USED_BY_PR204``), and ep_17-class and Mel-Band models were trained on the train split,
which flatters every recipe. CPU, no network, no audio leaves the machine.

usage: PYTHONPATH=src python tools/qa/stems_heldout.py MUSDB18HQ.ZIP OUT_DIR [--every 3] [--seconds 20]

Clips: every ``--every``-th unused test track in name order, cut to the window whose quietest true stem is loudest
(the rule of tools/stemlab/clips.py, fixed before any model runs). Arms, all through the real ``stems_local.separate``
with its clean-up: ``launch`` (4 Nov recipe); the two candidates the research's held-out MUSDB test judge put on top,
ep_17 drums with SYH Mel-Band Big v1 vocals (8.44) or with unwa BS-Roformer Revive v1 vocals (8.41), each as the
vocals-first cascade (``cascade``, ``cascade_revive``) and with drums on the plain mix (``plain_syh``,
``plain_revive``); and ``syh_blend`` (``plain_syh`` with launch's 25% BS-Roformer vocal blend). Each model pass is
computed once per clip and shared between arms, so six arms cost six passes.

Scores: global SDR, 10*log10(sum s^2 / sum (s - est)^2) over both channels (MDX "uSDR", as the research), melody
against bass + other; and ``ears.stemcheck`` without word timings. Speed: seconds per chunk of each pass, and the
full-song rate that implies (a chunk every half chunk), plus each model's load. The MUSDB18-HQ licence is research
only: the clips stay in OUT_DIR and are never committed.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import time
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf

from djai.lean import stems_local as L
from djai.lean.ears.stemcheck import check_files

TRUTH = ("vocals", "drums", "bass", "other")
USED_BY_PR204 = {   # docs/stems-lab/s11/clips.json on claude/stem-models-research-20261105
    "Girls Under Glass - We Feel Alright", "PR - Happy Daze", "PR - Oh No", "Skelpolu - Resurrection",
    "Hollow Ground - Ill Fate", "James Elder & Mark M Thompson - The English Actor", "Timboz - Pony",
    "We Fell From The Sky - Not You", "Angels In Amplifiers - I'm Alright", "Little Chicago's Finest - My Own",
    "M.E.R.C. Music - Knockout", "Side Effects Project - Sing With Me", "Arise - Run Run Run",
    "The Sunshine Garcia Band - For I Am The Moon", "Sambasevam Shanmugam - Kaathaadi",
    "Enda Reilly - Cur An Long Ag Seol", "Moosmusic - Big Dummy Shake", "Motor Tapes - Shore",
    "Triviul feat. The Fiend - Widow", "Secretariat - Borderline"}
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


def cut_clips(zip_path: str, out: Path, every: int, seconds: int) -> list[dict]:
    z = zipfile.ZipFile(zip_path)
    tracks = sorted({p.split("/")[1] for p in z.namelist() if p.startswith("test/") and p.endswith("/mixture.wav")})
    unused = [t for t in tracks if t not in USED_BY_PR204]
    assert len(tracks) == 50 and len(unused) == 30, (len(tracks), len(unused))
    read = lambda t, k: sf.read(io.BytesIO(z.read(f"test/{t}/{k}.wav")), dtype="float32", always_2d=True)[0]
    clips = []
    for i, t in enumerate(unused[::every]):
        d = out / "clips" / f"u{i:02d}"
        if not (d / "mixture.wav").exists():
            st = {k: read(t, k) for k in TRUTH}
            s = best_window(st, seconds) * 44100
            d.mkdir(parents=True, exist_ok=True)
            for k, x in {**st, "mixture": read(t, "mixture")}.items():
                sf.write(str(d / f"{k}.wav"), x[s:s + seconds * 44100], 44100, subtype="FLOAT")
        clips.append({"id": d.name, "track": t, "dir": d})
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
    ap.add_argument("zip")
    ap.add_argument("out")
    ap.add_argument("--every", type=int, default=3)
    ap.add_argument("--seconds", type=int, default=20)
    a = ap.parse_args(argv)
    os.environ.setdefault("DJAI_STEM_CPU_RATE", "1000")     # a shared CPU must not trip the per-song time limit
    out = Path(a.out)
    clips = cut_clips(a.zip, out, a.every, a.seconds)
    L.RECIPES.update({k: v for k, v in ARMS.items() if k not in L.RECIPES})
    rows = []
    for c in clips:
        loader = Cached()          # per clip, so the cache never outgrows one clip's chunks
        truth = {k: sf.read(str(c["dir"] / f"{k}.wav"), dtype="float32", always_2d=True)[0] for k in TRUTH}
        for arm in ARMS:
            o = out / "stems" / c["id"] / arm
            r = L.separate(c["dir"] / "mixture.wav", o, {"recipe": arm}, model_loader=loader)
            est = {k: sf.read(str(r[k]), dtype="float32", always_2d=True)[0] for k in ("drums", "vocals", "melody", "bass")}
            judge = check_files(str(c["dir"] / "mixture.wav"), str(r["drums"]), str(r["vocals"]), [str(r["melody"])])
            row = {"clip": c["id"], "track": c["track"], "arm": arm, "judge": judge["score"], "verdict": judge["verdict"],
                   "sdr": {"drums": sdr(truth["drums"], est["drums"]), "vocals": sdr(truth["vocals"], est["vocals"]),
                           "melody": sdr(truth["bass"] + truth["other"], est["melody"]), "bass": sdr(truth["bass"], est["bass"])}}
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
        print(f"{arm:10s} judge {mean(lambda r: r['judge']):.2f}  " + "  ".join(
            f"{k} {mean(lambda r, k=k: r['sdr'][k]):.2f}" for k in ("drums", "vocals", "melody", "bass")) + f"  (n={len(rs)})")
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
