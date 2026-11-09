"""Render a TEST set, let the listener score every join, optionally repair the weak ones, cut before/after clips.

    python tools/listener/run_set.py OUT 34 36 37 --work tracks [--repair] [--flag-below 6.5] [--clips DIR]

Run from the work folder (``inputs/NN.mp3``, ``tracks/NN``) with the engine on PYTHONPATH. Test songs only
(31-40, Jamendo): customer audio never goes through this. The render is the engine's own (``cli.render_songs``,
chooser on). The decks and shapes it played are kept in memory, so ``--repair`` can re-render single joins.

Writes into OUT only: the mix, critique.json, listener.json, repair.json, mix_repaired.* and listener_timing.json.
With ``--clips``, also DIR/<OUT name>_jNN_before.mp3 and _after.mp3 for each repaired join, each covering the
whole spliced window plus 2 s either side.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path


def render_keeping_decks(out: Path, songs: list[str], work: Path) -> dict:
    """``cli.render_songs`` on ``inputs/<song>.mp3``; returns the decks and join shapes it handed to ``mix.plan``."""
    from djai.lean import cli
    seen = {}
    real_plan = cli.plan

    def plan(decks, *args, **kw):
        seen.update(decks=list(decks), shapes=kw.get("techniques"))
        return real_plan(decks, *args, **kw)
    cli.plan = plan
    try:
        cli.render_songs(argparse.Namespace(songs=[Path(f"inputs/{s}.mp3") for s in songs], work=work, out=out,
                                            style="djedit", overlap=8, fixed_joins=False, bridges=False))
    finally:
        cli.plan = real_plan
    return seen


def write_before_after(out: Path, heard: list[dict], repaired: dict, dest: Path) -> list[str]:
    """Before and after clips of each kept repair, at the same music in both mixes."""
    from djai.lean import SAMPLE_RATE as rate
    from djai.lean.audio_io import load
    from djai.lean.listener import listen
    dest.mkdir(parents=True, exist_ok=True)
    before, after = load(out / "mix.wav"), load(out / "mix_repaired.wav")
    names, moved = [], 0.0            # how far earlier repairs moved this part of the repaired mix
    for r in repaired["joins"]:
        if not r.get("kept"):
            continue
        j = next(x for x in heard if x["seam"] == r["seam"])
        sp = r["splice"]                # its times are in the mix as it stood, earlier repairs included
        c0, c1 = listen.clip_bounds(j["a"], j["b"])
        c0, c1 = min(c0, sp["in_s"] - moved - 2.0), max(c1, sp["out_s"] - moved + 2.0)
        for tag, x, t0, t1 in (("before", before, c0, c1), ("after", after, c0 + moved, c1 + moved + sp["shift_s"])):
            name = f"{out.name}_j{r['seam']:02d}_{tag}.mp3"
            listen.write_clip(dest / name, x[int(t0 * rate):int(t1 * rate)], rate)
            names.append(name)
        moved += sp["shift_s"]
    return names


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("songs", nargs="+")
    ap.add_argument("--work", type=Path, default=Path("tracks"))
    ap.add_argument("--repair", action="store_true")
    ap.add_argument("--flag-below", type=float, default=None, help="listener score that counts as weak (default 6.5)")
    ap.add_argument("--clips", type=Path)
    a = ap.parse_args()
    from djai.lean import ears
    from djai.lean.audio_io import write_json
    from djai.lean.listener import listen, repair
    if a.flag_below is not None:
        listen.WEAK = a.flag_below
    t0 = time.time()
    timing = {}
    played = render_keeping_decks(a.out, a.songs, a.work)
    timing["render_s"] = time.time() - t0
    ears.critique(a.out, work_dirs=[str(a.work)])
    timing["critic_s"] = time.time() - t0 - timing["render_s"]
    rep = listen.listen(a.out)
    write_json(a.out / "listener.json", rep)
    for j in rep["joins"]:
        print(f"{j['seam']} {j['name']} listener {j['score']} critic {j['critic']} {'WEAK' if j['weak'] else ''} "
              f"{'; '.join(j['reasons'])}", flush=True)
    print(rep["note"], flush=True)
    if a.repair and rep["weak"]:
        if not played.get("shapes"):
            sys.exit("no chooser shapes: this set played fixed joins, nothing to re-render")
        t1 = time.time()
        out = repair.repair_mix(played["decks"], played["shapes"], a.out, rep["weak"], a.work, keep_renders=True)
        timing["repair_s"] = time.time() - t1
        print(repair.summary(out), flush=True)
        if a.clips and out["repaired"]:
            print("clips:", ", ".join(write_before_after(a.out, rep["joins"], out, a.clips)))
    timing["total_s"] = time.time() - t0
    write_json(a.out / "listener_timing.json", {k: round(v, 1) for k, v in timing.items()})
    print(json.dumps({k: round(v, 1) for k, v in timing.items()}))


if __name__ == "__main__":
    main()
