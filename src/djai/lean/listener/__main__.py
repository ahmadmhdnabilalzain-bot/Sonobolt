"""``python -m djai.lean.listener``: listen | clips | fit. Local only: no audio, title or file name leaves the machine.

* ``listen OUT [--model M] [--write]``  score each join of a render (``--write``: OUT/listener.json).
* ``clips OUT... --dest DIR``            cut each join to DIR/<mix>_jNN.mp3 + DIR/clips.json for the rating page
                                          (test mixes only: ``tools/listener/rate.py``).
* ``fit RATINGS --clips DIR --out M``     fit the listener on the owner's ratings (keep M outside Git).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import listen


def export_clips(out_dirs: list[Path], dest: Path) -> list[dict]:
    """Every join of each render as an MP3 in ``dest``, indexed with its features in clips.json; clips already there
    are kept, so ratings made on them stay valid."""
    dest.mkdir(parents=True, exist_ok=True)
    index = dest / "clips.json"
    rows = json.loads(index.read_text()) if index.exists() else []
    have = {r["id"] for r in rows}
    for out in out_dirs:
        audio, rate = listen.open_mix(out)
        for j in listen.joins_of(out):
            cid = f"{out.name}_j{j['seam']:02d}"
            if cid in have:
                continue
            x, a, b, c0 = listen.read_clip(audio, rate, j["a"], j["b"])
            listen.write_clip(dest / f"{cid}.mp3", x, rate)
            rows.append({"id": cid, "file": f"{cid}.mp3", "mix": out.name, "seam": j["seam"], "join": j["name"],
                         "clip_start_s": round(c0, 3), "a": round(a, 3), "b": round(b, 3),
                         "features": listen.features(x, rate, a, b)})
    index.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return rows


def fit_from(ratings: Path, clips: Path) -> dict:
    """The listener fitted on the owner's latest rating of each clip, with the features stored when it was cut."""
    feats = {r["id"]: r["features"] for r in json.loads((clips / "clips.json").read_text())}
    latest = {}
    for r in json.loads(ratings.read_text()).get("ratings", []):
        if r.get("rating") and r["clip"] in feats:
            latest[r["clip"]] = r           # a re-rating replaces the earlier one
    rows = [{"features": feats[c], "rating": r["rating"]} for c, r in latest.items()]
    if len(rows) < 10:
        raise SystemExit(f"{len(rows)} rated clips: at least 10 are needed (20 or more to mean anything)")
    return listen.fit(rows)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.listener")
    sub = ap.add_subparsers(dest="cmd", required=True)
    li = sub.add_parser("listen")
    li.add_argument("out", type=Path)
    li.add_argument("--model", type=Path)
    li.add_argument("--write", action="store_true")
    cl = sub.add_parser("clips")
    cl.add_argument("outs", nargs="+", type=Path)
    cl.add_argument("--dest", type=Path, required=True)
    ft = sub.add_parser("fit")
    ft.add_argument("ratings", type=Path)
    ft.add_argument("--clips", type=Path, required=True)
    ft.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "listen":
        model = json.loads(a.model.read_text()) if a.model else None
        rep = listen.listen(a.out, model)
        for j in rep["joins"]:
            print(f"{j['seam']:>2} {j['name']:<12} listener {j['score']:>4} {'WEAK' if j['weak'] else '    '} "
                  f"critic {j['critic'] if j['critic'] is not None else '-':>4}  {'; '.join(j['reasons'])}")
        print(rep["note"] or "")
        if a.write:
            (a.out / "listener.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    elif a.cmd == "clips":
        print(f"{len(export_clips(a.outs, a.dest))} clips in {a.dest}")
    else:
        m = fit_from(a.ratings, a.clips)
        a.out.write_text(json.dumps(m, indent=1), encoding="utf-8")
        print(f"fitted on {m['n']}: leave-one-out MAE {m['loo_mae']:.2f} against {m['mean_guess_mae']:.2f} for always "
              "guessing the mean rating" + ("" if m["loo_mae"] < m["mean_guess_mae"] else " -- it learned nothing yet"))


if __name__ == "__main__":
    main()
