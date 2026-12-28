"""The owner's listening set (DJAI-275): Vocals, Drums, Bass and Melody of three fixed songs, as FLAC, plus the
sum-residual per song and a listening sheet. The same three songs for every version, so baseline and best compare.

usage: PYTHONPATH=src python tools/stemtrain/listen_render.py IN_DIR OUT_DIR --version baseline|best
           [--part HEAD CKPT YAML ARCH]... [--seconds N]

- ``baseline``: the production cascade, ``stems_local.separate(..., recipe="cascade")``, bass on.
- ``best``: the same recipe with each ``--part`` head swapped for its fine-tuned model (tools/stemtrain/eval_parts.py's
  ``register``/``recipe``). Needs at least one part; without one it refuses (a "best" that is the baseline is not "best").

Batch mode (``--batch``, job stems-batch in tools/runpod/jobs.json): any songs of an index (``--index``; the owner's songs, DJAI-386:
``intro-inputs.json`` of the private release djai-private-intro-test-inputs, uploaded by tools/stemtrain/intro_inputs.py) (``--songs all`` or
``6,7,30``) with any recipe of stems_local.RECIPES (``--recipe``, default the production cascade): one zip of the four FLACs per
song (``NN-slug.zip``, no audio in Git) in ``--zip-dir``, plus ``batch.json`` (per-song audio and wall seconds, an upper-bound cost,
what is left when ``--deadline`` stopped it). A song whose zip exists is skipped, so a rerun resumes; songs that did not finish
come back as ``remaining`` and go into the next dispatch's `songs` input.

IN_DIR holds the three songs from the private draft release djai-private-playlist24-inputs-20261015 (assets
``NN-<sha256>.mp3``) and its ``playlist24-inputs.json``. Each file is checked against that index's sha256. Output:
OUT_DIR/<NN>-<slug>/{vocals,drums,bass,melody}.flac (24-bit, melody = the remainder without the bass), OUT_DIR/residual.json
and OUT_DIR/LISTENING-SHEET.md. The audio goes to the owner's private draft release only; never Git (DJAI-037).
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

HERE = Path(__file__).resolve().parent
INDEX = "playlist24-inputs.json"          # the listening set's index; batch mode takes --index (the owner's intro-test songs)
sys.path.insert(0, str(HERE))

# Fixed here so baseline and best use the same songs: order numbers of the playlist24 index (10 Nov 2026 reading).
SONGS = (
    (6, "vocal-led", "a lead voice over a full band: does the voice come out clean, and what is left in the other stems"),
    (30, "dense drums and electronic", "hard drums, bass and synths together: does a kick or snare smear into the bass or melody"),
    (7, "Arabic acoustic", "acoustic strings, hand percussion and voice: what does the drums stem do with hand percussion"),
)
STEMS = ("vocals", "drums", "bass", "melody")
LOOK_FOR = {
    "vocals": "Only the voice, whole phrases, no drum or synth in the gaps; no chopped breaths or word endings.",
    "drums": "Kick, snare and hats with their attacks; no bass note, chord or voice riding along; no hollow, watery tails.",
    "bass": "The bass line alone, steady and full; no kick thump copied in, no high chord or voice leaking in.",
    "melody": "Everything that is not voice, drums or bass (chords, guitars, synths, strings); no kick or voice left in it.",
}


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


def pick(in_dir: Path, wanted=SONGS, index: str = INDEX) -> list[dict]:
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


def sheet(version: str, rows: list[dict], model_note: str) -> str:
    """The listening sheet: what to listen for per stem and a 1-5 score table. Private to the owner (model names allowed)."""
    L = [f"# Listening sheet: stems, version `{version}`", "",
         f"Models: {model_note}. Heuristic numbers below are not scores of quality; your ear decides (DJAI-275).", "",
         "Nothing that uses stems (intros, transitions) may use these stems until you accept them by ear.", "",
         "## What to listen for", ""]
    L += [f"- **{k.capitalize()}**: {v}" for k, v in LOOK_FOR.items()]
    L += ["", "Listen to each stem alone, then to the stems of one song at once (do they rebuild the song?). Score 1 (unusable) to",
          "5 (I would ship it): 3 = audible faults but fine under a mix; 4 = faults only when soloed.", "",
          "## Songs", ""]
    for r in rows:
        L += [f"### {r['order']}. {r['title']} ({r['role']})", "", f"Listen for: {r['hint']}.", "",
              f"Sum of the four stems against the mix: residual {r['residual_db']:.1f} dB (rounding only); length {r['seconds']:.0f} s."
              + (f" All four stems lowered together by {-r['gain_db']:.1f} dB so none clips (their balance is unchanged)."
                 if r.get("gain_db", 0) < 0 else ""),
              "", "| Stem | File | Score 1-5 | What I heard |", "|---|---|---|---|"]
        L += [f"| {k.capitalize()} | `{r['dir']}/{k}.flac` |  |  |" for k in STEMS]
        L += [""]
    L += ["## Verdict", "", "Accept / reject this version: ______   (accept only if every stem is at least 3 on every song, then",
          "tell the session; the baseline set is `djai-private-stems-listen-baseline-*`, this one is the version above).", ""]
    return "\n".join(L)


def render(in_dir: Path, out_dir: Path, version: str, parts: list, seconds: float | None = None, separate=None,
           wanted=SONGS, recipe: str = "cascade", zip_dir: Path | None = None, deadline: float | None = None, batch: dict | None = None,
           index: str = INDEX) -> list[dict]:
    import tempfile

    from djai.lean import stems_local as L
    import eval_parts as E

    separate = separate or L.separate
    if version == "best" and not parts:
        raise SystemExit("version best needs at least one --part (a fine-tuned head); none was given")
    if version == "baseline" and parts:
        raise SystemExit("version baseline is the production cascade; --part is for best")
    names = {h: E.register(h, Path(c), Path(y), a) for h, c, y, a in parts}
    if names:
        recipe = "listen-best"
        L.RECIPES[recipe] = E.recipe(names)
    rows = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for s in pick(in_dir, wanted, index):
        src = s["path"]
        # recipe mega (resplit-mega): the run log and file lists are public, so a song is its number only, never its title
        d = out_dir / f"{s['order']:02d}-{'song' if recipe == 'mega' else slug(s['title'])}"
        if zip_dir is not None:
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
            r = separate(src, Path(tmp) / "st", {"recipe": recipe, "bass": True})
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
            rows.append({"order": s["order"], "title": s["title"], "role": s["role"], "hint": s["hint"], "dir": d.name,
                         "seconds": float(r["seconds"]), "rate": int(r["rate"]), "gain_db": round(20 * np.log10(g), 2),
                         "residual_db": round(residual_db(mix * g, back), 2)})
        if zip_dir is not None:
            zip_dir.mkdir(parents=True, exist_ok=True)
            tmp_zip = zip_dir / f"{d.name}.zip.part"
            with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_STORED) as zf:            # FLAC does not compress further
                for k in STEMS:
                    zf.write(d / f"{k}.flac", f"{d.name}/{k}.flac")
            tmp_zip.replace(zip_dir / f"{d.name}.zip")
            for k in STEMS:                                  # the zip is the product; free the pod's disk
                (d / f"{k}.flac").unlink()
            wall = time.time() - t0
            rows[-1]["wall_s"] = round(wall, 1)
            batch["next_song_s"] = max(batch["next_song_s"], 1.5 * wall)      # a later song may be longer than this one
        print({k: v for k, v in rows[-1].items() if recipe != "mega" or k not in ("title", "hint")}, flush=True)
    return rows


def mega_separate():
    """``render``'s ``separate`` for recipe ``mega``: the splitter service's own code (Mega53 alone), model loaded once.
    ``melody`` is the song less drums and vocals, as stems_local writes it (render takes the bass back out)."""
    from djai.lean import SAMPLE_RATE
    from djai.lean.audio_io import load
    from djai.lean.splitter_service import model, pipeline
    sep = model.Separator()

    def separate(src, out, settings):
        mix = load(src, SAMPLE_RATE)
        got = pipeline.split_span(sep, mix)
        got["melody"] = got["melody"] + got["bass"]
        out.mkdir(parents=True, exist_ok=True)
        paths = {k: out / f"{k}.wav" for k in ("drums", "vocals", "bass", "melody")}
        for k, p in paths.items():
            sf.write(str(p), got[k], SAMPLE_RATE, subtype="FLOAT")
        return paths | {"rate": SAMPLE_RATE, "seconds": len(mix) / SAMPLE_RATE}
    return separate


def main_batch(a) -> int:
    from djai.lean import stems_local as L
    if a.recipe != "mega" and (a.recipe not in L.RECIPES or a.recipe == "sonobolt"):
        raise SystemExit(f"recipe {a.recipe!r} is not a stems_local recipe with fixed weights: {', '.join(sorted(L.RECIPES))}")
    if a.zip_dir is None:
        raise SystemExit("--batch needs --zip-dir")
    t0 = time.time()
    wanted = batch_songs(a.in_dir, a.songs, a.index)
    batch = {"skipped": [], "remaining": [], "next_song_s": 300.0}          # 5 minutes until the first song has been timed
    failed, rows = [], []
    separate = mega_separate() if a.recipe == "mega" else None
    for w in wanted:                       # one song at a time: a failing song is recorded and the rest still run
        try:
            rows += render(a.in_dir, a.out_dir, "baseline", [], a.seconds, wanted=(w,), recipe=a.recipe, zip_dir=a.zip_dir,
                           deadline=a.deadline, batch=batch, index=a.index, separate=separate)
        except Exception as e:             # noqa: BLE001 -- recorded in batch.json; the exit code says so
            failed.append({"order": w[0], "error": f"{type(e).__name__}: {str(e)[:200]}"})
            print(f"song {w[0]} failed: {e}", flush=True)
    wall = time.time() - t0
    rep = {"recipe": a.recipe, "songs_asked": [w[0] for w in wanted], "done": [r["order"] for r in rows], "skipped_existing": batch["skipped"],
           "remaining": batch["remaining"], "failed": failed,
           "per_song": [{k: r.get(k) for k in ("order", *([] if a.recipe == "mega" else ["title"]), "seconds", "wall_s", "residual_db", "gain_db")} for r in rows],
           "wall_s": round(wall, 1), "audio_s": round(sum(r["seconds"] for r in rows), 1),
           "est_usd_upper_bound": round(wall / 3600 * a.usd_per_hr, 4),
           "est_usd_per_song_upper_bound": round(wall / 3600 * a.usd_per_hr / max(1, len(rows)), 4),
           "note": "upper bound: wall time of this script x the jobs' price ceiling plus disk; the runner's record has the pod's own cost"}
    a.zip_dir.mkdir(parents=True, exist_ok=True)
    (a.zip_dir / "batch.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return 1 if failed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("in_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--version", choices=("baseline", "best"), default="baseline")
    ap.add_argument("--batch", action="store_true", help="batch mode: see the docstring (needs --zip-dir)")
    ap.add_argument("--index", default=INDEX, help="batch: the index json in IN_DIR (default the playlist; the owner's songs: intro-inputs.json)")
    ap.add_argument("--songs", default="all", help="batch: `all` or order numbers, e.g. 6,7,30")
    ap.add_argument("--recipe", default="cascade", help="batch: a key of stems_local.RECIPES")
    ap.add_argument("--zip-dir", type=Path, default=None, help="batch: where the per-song zips go")
    ap.add_argument("--deadline", type=float, default=None, help="batch: epoch second after which no new song is started")
    ap.add_argument("--usd-per-hr", type=float, default=0.82, help="batch: rate for the upper-bound cost in batch.json")
    ap.add_argument("--part", nargs=4, action="append", default=[], metavar=("HEAD", "CKPT", "YAML", "ARCH"))
    ap.add_argument("--seconds", type=float, default=None, help="cut each song to this many seconds (rehearsal)")
    a = ap.parse_args(argv)
    if a.batch:
        return main_batch(a)
    rows = render(a.in_dir, a.out_dir, a.version, a.part, a.seconds)
    note = ("the production cascade (stems_local recipe `cascade`)" if a.version == "baseline"
            else "the cascade with fine-tuned " + ", ".join(h for h, *_ in a.part) + " (tools/stemtrain)")
    (a.out_dir / "residual.json").write_text(json.dumps(
        {"version": a.version, "songs": [{k: r.get(k) for k in ("order", "title", "role", "seconds", "gain_db", "residual_db")} for r in rows]}, indent=1))
    (a.out_dir / "LISTENING-SHEET.md").write_text(sheet(a.version, rows, note), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
