"""The DJAI-241 stems table: every public model of PR #204, the product cascade and the Sonobolt parts, by genre and
by stem (vocals, drums, bass, melody), on the same songs, with n and a 95 % interval.

usage: python tools/qa/stems_scoreboard.py INPUT... --out PREFIX [--boot 2000] [--seed 0]

INPUT is any mix of:
- a ``tools/stemlab/pod.py`` results file (``stemlab_results.json``): per model, per clip, per stem SDR and SI-SDR
  against true stems, and the judge per drums|vocals recipe;
- a rows file (``*.jsonl``), one score per line: {"model", "clip", "track", "genre", "set", "stem", "metric", "value"}
  (``tools/stemtrain/eval_parts.py`` writes these for the product cascade and the fine-tuned parts).

Writes PREFIX.md (the one table, then the Sonobolt verdicts and the method) and PREFIX.json (every cell, every verdict).

Method, stated with every table:
- A cell is the mean over clips of one metric. SDR (dB, MDX global SDR) where true stems exist; the stemcheck judge
  (0 to 10, a heuristic score, not a probability) only for a genre and stem with no true stems at all. The column header
  says which.
- 95 % interval: percentile bootstrap of the mean, resampling **tracks** (clips of one track move together, so windows
  of one song do not count as independent), ``--boot`` draws, fixed seed. n is clips, with the number of tracks.
  Fewer than 2 tracks: no interval.
- MUSDB "other" is the melody stem (everything not vocals, drums or bass), as is the licence-safe set's melody role.
- A part is **named Sonobolt only if it beats the original**: on every clip where both have a true stem, the mean
  paired difference (part minus base, same pipeline, only the model swapped) has a 95 % track-bootstrap interval above
  zero. Otherwise the row is shown under its working name with "not named". The owner's listening (FINETUNE-RUN.md,
  Gate 2) still decides promotion; this table does not.
- MUSDB18-HQ is research-only: its rows are evaluation, never training (DJAI-240). The licence-safe rows are CC0/CC BY.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

STEMS = ("vocals", "drums", "bass", "melody")
ALIAS = {"other": "melody", "vocal": "vocals"}
# A fine-tuned part: (stem, the model it must beat, the name it earns). Melody is the remainder of the other three.
PARTS = {"ft-vocals": ("vocals", "cascade", "Sonobolt Vocals"),
         "ft-drums": ("drums", "cascade", "Sonobolt Drums"),
         "ft-bass": ("bass", "cascade", "Sonobolt Bass"),
         "ft-melody": ("melody", "cascade", "Sonobolt Melody")}
BASE_DRUMS, BASE_VOCALS = "msst-bsroformer-4stem-ep17", "msst-mega53-bsroformer"     # stemlab's judge partners
EDM = ("opticalnoise-mirage", "deadrobot-orion", "deadrobot-web-crawler", "pascoe-file-bomb",     # = gates.EDM
       "wainwright-under-the-over", "wainwright-hardcore-1", "wainwright-death-of-ase", "wainwright-trance-17",
       "wainwright-zopiclone", "wainwright-sizzle", "wainwright-fdt-y", "arteshtorm-out-of-control", "arteshtorm-baussea")
METAL = ("arteshtorm-welcome-to-paradtise", "arteshtorm-dull-jungle", "arteshtorm-mirage-or-quantum")
SETS = {"ref": "licence-safe", "musdb": "musdb", "song": "owner-window"}     # stemlab clip kinds
GENRES = ("Electronic/EDM", "Rock/metal", "Hip-hop/rap", "Pop/ballad", "Indie/folk", "World/funk", "Reggae", "Other")


def genre_of(label: str, track: str = "") -> str:
    """One canonical genre for a clip, from MUSDB's clips.py groups or the licence-safe index's own words (the track id
    decides for the pre-registered EDM and metal sets of tools/stemtrain/gates.py)."""
    if track in EDM:
        return "Electronic/EDM"
    if track in METAL:
        return "Rock/metal"
    g = (label or "").lower()
    rules = (("Pop/ballad", r"ballad"), ("Rock/metal", r"metal|rock(?!.*folk)"), ("Hip-hop/rap", r"hip-hop|rap"), ("World/funk", r"world|funk|soul"),
             ("Reggae", r"reggae"), ("Indie/folk", r"folk|indie"), ("Pop/ballad", r"pop|ballad"),
             ("Electronic/EDM", r"edm|electronic|house|trance|drum and bass|jungle|hardcore|dubstep|dance"))
    return next((name for name, pat in rules if re.search(pat, g)), "Other")


# --------------------------------------------------------------------------- inputs
def rows_from_stemlab(res: dict, combos: bool = False) -> list[dict]:
    """pod.py's numbers as rows. Its averaging, band-mix, cascade and post-model combinations (ids with a colon) are
    left out unless ``combos``: the table is the models themselves, the product cascade and our parts (DJAI-241)."""
    clips = {c["id"]: c for c in res.get("clips", [])}
    out = []
    for model, per in (res.get("sdr") or {}).items():
        if ":" in model and not combos:
            continue
        for cid, stems in per.items():
            c = clips.get(cid, {})
            for k, (s, si) in stems.items():
                stem = ALIAS.get(k, k)
                if stem not in STEMS:
                    continue
                base = {"model": model, "clip": cid, "track": c.get("track", cid), "genre": c.get("genre", ""),
                        "set": SETS.get(c.get("kind", "musdb"), c.get("kind")), "stem": stem}
                out += [{**base, "metric": "sdr", "value": s}, {**base, "metric": "si_sdr", "value": si}]
    for key, per in (res.get("judge") or {}).items():
        d, v = key.split("|", 1)
        roles = [("drums", d)] if v == BASE_VOCALS and d != v else []
        roles += [("vocals", v)] if d == BASE_DRUMS and d != v else []
        roles += [("drums", d), ("vocals", v), ("melody", d)] if d == v else []
        for cid, row in per.items():
            if "score" not in row:
                continue
            c = clips.get(cid, {})
            for stem, model in roles:
                out.append({"model": model, "clip": cid, "track": c.get("track", cid), "genre": c.get("genre", ""),
                            "set": SETS.get(c.get("kind", ""), c.get("kind")), "stem": stem, "metric": "judge",
                            "value": row["score"]})
    return out


def load(paths: list[Path], combos: bool = False) -> list[dict]:
    rows = []
    for p in paths:
        if p.suffix == ".jsonl":
            rows += [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        else:
            rows += rows_from_stemlab(json.loads(p.read_text(encoding="utf-8")), combos)
    for r in rows:
        r["stem"] = ALIAS.get(r["stem"], r["stem"])
        r["genre_canonical"] = genre_of(r.get("genre", ""), r.get("track", ""))
    return [r for r in rows if r["stem"] in STEMS and r.get("value") is not None and np.isfinite(r["value"])]


# --------------------------------------------------------------------------- statistics
def cluster_boot(values: list[float], tracks: list[str], boot: int, rng: np.random.Generator) -> tuple[float, float] | None:
    """95 % percentile interval of the mean, resampling tracks with their clips."""
    groups: dict[str, list[float]] = {}
    for v, t in zip(values, tracks):
        groups.setdefault(t, []).append(v)
    if len(groups) < 2:
        return None
    sums = np.array([sum(g) for g in groups.values()])
    counts = np.array([len(g) for g in groups.values()])
    idx = rng.integers(0, len(groups), size=(boot, len(groups)))
    means = sums[idx].sum(1) / counts[idx].sum(1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


def cell(rows: list[dict], boot: int, rng) -> dict:
    v = [r["value"] for r in rows]
    t = [r["track"] for r in rows]
    ci = cluster_boot(v, t, boot, rng)
    return {"mean": round(float(np.mean(v)), 2), "ci95": [round(ci[0], 2), round(ci[1], 2)] if ci else None,
            "n": len(v), "tracks": len(set(t))}


def metric_for(rows: list[dict], genre: str, stem: str) -> str | None:
    """SDR where any clip of this genre has a true stem for it; else the judge; else nothing."""
    have = {r["metric"] for r in rows if r["genre_canonical"] == genre and r["stem"] == stem}
    return "sdr" if "sdr" in have else ("judge" if "judge" in have else None)


def verdicts(rows: list[dict], boot: int, rng) -> dict:
    """Each fine-tuned part against its base: paired by clip, SDR, track bootstrap of the mean difference."""
    out = {}
    for part, (stem, base, name) in PARTS.items():
        a = {r["clip"]: r for r in rows if r["model"] == part and r["stem"] == stem and r["metric"] == "sdr"}
        b = {r["clip"]: r for r in rows if r["model"] == base and r["stem"] == stem and r["metric"] == "sdr"}
        both = sorted(set(a) & set(b))
        if not both:
            if a:
                out[part] = {"stem": stem, "base": base, "n": 0, "named": False, "why": "no clip scored for both"}
            continue
        d = [a[c]["value"] - b[c]["value"] for c in both]
        ci = cluster_boot(d, [a[c]["track"] for c in both], boot, rng)
        named = ci is not None and ci[0] > 0
        out[part] = {"stem": stem, "base": base, "name": name if named else None, "named": named,
                     "mean_diff_db": round(float(np.mean(d)), 2), "ci95": [round(x, 2) for x in ci] if ci else None,
                     "n": len(d), "tracks": len({a[c]["track"] for c in both}), "better_clips": int(sum(x > 0 for x in d)),
                     "why": "interval above zero" if named else ("fewer than 2 tracks" if ci is None else "interval reaches zero or below")}
    return out


def display_name(model: str, v: dict) -> str:
    if model in v:
        return v[model]["name"] if v[model]["named"] else f"{model} (not named: does not beat {v[model]['base']})"
    return model


def build(rows: list[dict], boot: int = 2000, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    genres = [g for g in GENRES if any(r["genre_canonical"] == g for r in rows)]
    cols = [(g, s, m) for g in genres for s in STEMS if (m := metric_for(rows, g, s))]
    models = sorted({r["model"] for r in rows}, key=lambda m: (m not in PARTS, m != "cascade", m))
    table = {}
    for m in models:
        for g, s, met in cols:
            sel = [r for r in rows if r["model"] == m and r["genre_canonical"] == g and r["stem"] == s and r["metric"] == met]
            if sel:
                table.setdefault(m, {})[f"{g}|{s}"] = {"metric": met, **cell(sel, boot, rng)}
        for s in STEMS:      # all genres together, SDR only (the judge is not averaged with SDR)
            sel = [r for r in rows if r["model"] == m and r["stem"] == s and r["metric"] == "sdr"]
            if sel:
                table.setdefault(m, {})[f"All|{s}"] = {"metric": "sdr", **cell(sel, boot, rng)}
    v = verdicts(rows, boot, rng)
    songs = sorted({(r["set"], r["clip"], r["track"], r["genre_canonical"]) for r in rows})
    return {"columns": [{"genre": g, "stem": s, "metric": m} for g, s, m in cols], "models": models, "table": table,
            "verdicts": v, "names": {m: display_name(m, v) for m in models},
            "songs": [{"set": a, "clip": b, "track": c, "genre": d} for a, b, c, d in songs],
            "method": {"interval": "95 % percentile bootstrap of the mean, resampling tracks", "boot": boot, "seed": seed,
                       "sdr": "MDX global SDR in dB against true stems", "judge": "stemcheck score, 0 to 10, heuristic",
                       "named_rule": "Sonobolt name only if the paired SDR difference to its base has a 95 % interval above zero"}}


def fmt(c: dict | None) -> str:
    if not c:
        return ""
    ci = f" [{c['ci95'][0]:.1f}, {c['ci95'][1]:.1f}]" if c["ci95"] else ""
    return f"{c['mean']:.1f}{ci} n{c['n']}"


def markdown(doc: dict) -> str:
    cols = doc["columns"]
    stems_all = [s for s in STEMS if any(f"All|{s}" in t for t in doc["table"].values())]
    head = ["Model"] + [f"{c['genre']} {c['stem']} ({'SDR' if c['metric'] == 'sdr' else 'judge'})" for c in cols] + \
           [f"All {s} (SDR)" for s in stems_all]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for m in doc["models"]:
        t = doc["table"].get(m, {})
        cells = [fmt(t.get(f"{c['genre']}|{c['stem']}")) for c in cols] + [fmt(t.get(f"All|{s}")) for s in stems_all]
        lines.append("| " + " | ".join([doc["names"][m]] + cells) + " |")
    n_songs = len({(s["set"], s["clip"]) for s in doc["songs"]})
    sets = sorted({s["set"] for s in doc["songs"]})
    out = ["# Stems scoreboard (DJAI-241)", "",
           f"{n_songs} clips ({', '.join(sets)}), {len(doc['models'])} models. Cell: mean [95 % interval] n clips. "
           "SDR in dB against true stems; judge = stemcheck score 0 to 10 (heuristic, not a probability), only where a "
           "genre has no true stems. Intervals: bootstrap over tracks. Measured on these clips only; not listening.", "",
           *lines, "", "## Sonobolt names", ""]
    if not doc["verdicts"]:
        out.append("No fine-tuned part was scored, so no part carries the Sonobolt name.")
    for p, v in doc["verdicts"].items():
        if v["n"]:
            out.append(f"- `{p}` ({v['stem']}) against `{v['base']}`: {v['mean_diff_db']:+.2f} dB, interval "
                       f"{v['ci95']}, n {v['n']} clips / {v['tracks']} tracks, better on {v['better_clips']}: "
                       + (f"**named {v['name']}**" if v["named"] else f"not named ({v['why']})"))
        else:
            out.append(f"- `{p}`: not named ({v['why']})")
    out += ["", "## Method", "", *(f"- {k}: {x}" for k, x in doc["method"].items())]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--with-combos", action="store_true", help="also pod.py's averaging/band/cascade combinations")
    a = ap.parse_args(argv)
    rows = load([p for p in a.inputs if p.exists()], a.with_combos)
    if not rows:
        print("no scores in the inputs")
        return 1
    doc = build(rows, a.boot, a.seed)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    Path(str(a.out) + ".json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    Path(str(a.out) + ".md").write_text(markdown(doc), encoding="utf-8")
    print(f"{len(rows)} scores, {len(doc['models'])} models, {len(doc['columns'])} genre x stem columns -> {a.out}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
