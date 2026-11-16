"""Fitting and measuring the calibration from audio (DJAI-311): ``python -m djai.lean.hear.calibfit extract|fit ...``.

    python -m djai.lean.hear.calibfit extract --manifest M.json --kit KIT.json --cache DIR
    python -m djai.lean.hear.calibfit fit --cache DIR --out-dir src/djai/lean/hear --report REPORT.json

The audio is private research data (his playlist songs, the two DJ references, our own renders, a CC0 sound kit) and
stays outside Git. ``extract`` embeds every window once with CLAP and writes ``DIR/embeddings.npz`` (resumable);
``fit`` reads only that file, writes ``calibration.json`` and ``realness_clap.json`` (numbers, no audio) and a report.

Splits are fixed before any fitting: songs 03, 06, ..., 30 are held out (10 of 30) and never touch a bias, a threshold
or a coefficient; the same is true of every second kit sample of each role and of the Mr Viktor mix.
Labels come from construction (a probe is the thing we made it into, a kit sample is its role) or from the title of a
reference (the freestyle is scratching all the way). Nobody listened. See docs/hear/PARITY.md for what that limits.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import clap, probes
from .audio import load_clip

log = logging.getLogger(__name__)

HELD_SONGS = {f"song{n:02d}" for n in range(3, 31, 3)}
PROBE_WINDOWS_HELD = (1, 4)         # which of the six even windows of a held-out song get the probes
PROBE_WINDOWS_TUNE = (2,)           # and of a calibration-split song (used only to tune thresholds)
KIT_KEYS = {"kick": "kick", "kick.boom_bap": "kick", "kick.arabic_pop": "kick", "snare": "snare",
            "snare.boom_bap": "snare", "clap": "clap", "hat": "hihat_closed", "ohat": "hihat_open",
            "shaker": "shaker", "tom_lo": "tom", "tom_hi": "tom", "dum": "darbuka_dum", "tak": "darbuka_tak",
            "ka": "darbuka_tak", "perc_hi": "bongo", "perc_lo": "conga", "crash": "crash"}
BASICS = {"sine_tone": lambda sr: probes.sine(sr, 10.0, 440.0), "sine_tone_low": lambda sr: probes.sine(sr, 10.0, 80.0),
          "white_noise": lambda sr: probes.white_noise(sr, 10.0, 0), "clicks": lambda sr: probes.click_track(sr, 10.0, 120.0)}


def _split(group: str) -> str:
    return "held" if group in HELD_SONGS else "cal"


def build_corpus(manifest: Path, kit_json: Path | None) -> list[dict]:
    """Every window the fits need, as dicts: id, recipe (file | probe | basic | kit), label, group, split, truth."""
    from .tastefit import spans_of
    items = json.loads(manifest.read_text(encoding="utf-8"))["items"]
    out: list[dict] = []
    songs = {}
    for it in items:
        if it["label"] == "aux":
            continue
        sp = spans_of(it)["windows"]
        for k, (a, b) in enumerate(sp):
            row = {"id": f"{it['group']}|{hashlib.sha1(it['path'].encode()).hexdigest()[:8]}|{a:.2f}|{b:.2f}", "recipe": "file", "path": it["path"], "span": [a, b],
                   "kind": it["kind"], "label": it["label"], "group": it["group"],
                   "split": "held" if it["kind"] == "ref" and it["group"] == "ref-viktor" else _split(it["group"]),
                   "truth": "scratching" if it["group"] == "ref-viktor" else None}
            if it["label"] == "bad":
                row["split"] = "render"
            out.append(row)
        if it["kind"] == "song":
            songs[it["group"]] = (it["path"], sp)
    order = sorted(songs)
    for i, g in enumerate(order):
        path, sp = songs[g]
        held = g in HELD_SONGS
        pick = PROBE_WINDOWS_HELD if held else PROBE_WINDOWS_TUNE
        for w in pick:
            if w >= len(sp):
                continue
            a, b = sp[w]
            partner_path, psp = songs[order[(i + 1) % len(order)]]
            pa, pb = psp[min(w, len(psp) - 1)]
            names = {**{k: v[1] for k, v in probes.FAULTS.items()}, **{k: v[1] for k, v in probes.TECHNIQUES.items()},
                     "crossfade": "crossfade", "plain": None}
            for pname, truth in names.items():
                out.append({"id": f"probe|{g}|{w}|{pname}", "recipe": "probe", "path": path, "span": [a, b],
                            "partner": [partner_path, pa, pb], "probe": pname, "kind": "probe", "label": None,
                            "group": g, "split": "held" if held else "tune", "truth": truth})
    for name in BASICS:
        out.append({"id": f"basic|{name}", "recipe": "basic", "basic": name, "kind": "basic", "label": None,
                    "group": "basic", "split": "held", "truth": name})
    if kit_json and kit_json.is_file():
        kit = json.loads(kit_json.read_text(encoding="utf-8"))
        for role, files in kit["roles"].items():
            for i, f in enumerate(files):
                out.append({"id": f"kit|{role}|{f['name']}", "recipe": "kit", "path": str(kit_json.parent / f["file"]),
                            "span": None, "kind": "kit", "label": None, "group": f"kit-{role}",
                            "split": "held" if i % 2 else "cal", "truth": KIT_KEYS.get(role), "role": role})
    return out


def _mono48(path: str, cache: dict) -> np.ndarray:
    if path not in cache:
        if len(cache) > 3:
            cache.pop(next(iter(cache)))
        cache[path] = load_clip(path).at(clap.RATE).astype(np.float64)
    return cache[path]


def _array(item: dict, store: dict) -> np.ndarray:
    sr = clap.RATE
    if item["recipe"] == "basic":
        return BASICS[item["basic"]](sr).astype(np.float64)
    if item["recipe"] in ("file", "kit"):
        x = _mono48(item["path"], store)
        if item["span"] is None:
            return x
        a, b = item["span"]
        return x[int(a * sr):int(b * sr)]
    a, b = item["span"]
    x = _mono48(item["path"], store)[int(a * sr):int(b * sr)]
    name = item["probe"]
    if name == "plain":
        return x
    if name == "crossfade":
        p, pa, pb = item["partner"]
        y = _mono48(p, store)[int(pa * sr):int(pb * sr)]
        n = min(len(x), len(y))
        return probes.crossfade(x[:n], y[:n], sr).astype(np.float64)
    fn = {**{k: v[0] for k, v in probes.FAULTS.items()}, **{k: v[0] for k, v in probes.TECHNIQUES.items()}}[name]
    return fn(x, sr).astype(np.float64)


def extract(corpus: list[dict], cache_dir: Path, model=None) -> None:
    """Embed every corpus window (resumable); ``cache_dir/embeddings.npz`` holds ids, embeddings and the corpus rows."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    npz = cache_dir / "embeddings.npz"
    model = model or clap.get_model()
    ids, emb = [], []
    if npz.is_file():
        z = np.load(npz, allow_pickle=False)
        ids, emb = list(z["ids"]), list(z["emb"])
    done = set(ids)
    todo = [c for c in corpus if c["id"] not in done]
    by_path = defaultdict(list)
    for c in todo:
        by_path[c.get("path", "")].append(c)
    log.info("embedding %d windows (%d cached)", len(todo), len(done))
    store: dict = {}
    n_new = 0
    for path, rows in by_path.items():
        for c in rows:
            x = _array(c, store)
            if len(x) < 480:
                continue
            emb.append(model.embed_arrays([x[:int(clap.WINDOW_S * clap.RATE)]])[0])
            ids.append(c["id"])
            n_new += 1
            if n_new % 25 == 0:
                _save(npz, ids, emb)
                log.info("%d / %d", n_new, len(todo))
    _save(npz, ids, emb)
    (cache_dir / "corpus.json").write_text(json.dumps(corpus), encoding="utf-8")


def extract_snippets(cache_dir: Path, per_song: int = 6, model=None) -> int:
    """Embed 0.8 s snippets around the strongest onsets of the calibration songs (the reference for event-tag damping)."""
    from . import events
    model = model or clap.get_model()
    out = cache_dir / "snippets.npz"
    rows, _, _ = load_cache(cache_dir)
    songs = sorted({r["path"] for r in rows if r["kind"] == "song" and r["split"] == "cal"})
    emb = []
    for path in songs:
        clip = load_clip(path)
        ev = events.describe_events(clip, tags=False)["events"]
        ev = sorted(ev, key=lambda e: -e["rise_db"])
        picked: list[float] = []
        for e in ev:
            if all(abs(e["t"] - t) >= 2.0 for t in picked) and e["t"] + events.SNIPPET[1] < clip.duration:
                picked.append(e["t"])
            if len(picked) >= per_song:
                break
        x = clip.at(clap.RATE).astype(np.float64)
        arrays = [x[max(0, int((t + events.SNIPPET[0]) * clap.RATE)):int((t + events.SNIPPET[1]) * clap.RATE)] for t in picked]
        if arrays:
            emb.append(model.embed_arrays(arrays))
        log.info("snippets from %d songs", len(emb))
    np.savez(out, emb=np.vstack(emb).astype(np.float32))
    return int(sum(len(e) for e in emb))


def _save(npz: Path, ids, emb) -> None:
    tmp = npz.with_suffix(".tmp.npz")
    np.savez(tmp, ids=np.array(ids), emb=np.vstack(emb).astype(np.float32))
    tmp.replace(npz)


def load_cache(cache_dir: Path) -> tuple[list[dict], np.ndarray, dict[str, int]]:
    z = np.load(cache_dir / "embeddings.npz", allow_pickle=False)
    corpus = json.loads((cache_dir / "corpus.json").read_text(encoding="utf-8"))
    idx = {str(i): k for k, i in enumerate(z["ids"])}
    rows = [c for c in corpus if c["id"] in idx]
    return rows, z["emb"].astype(np.float64), idx


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.hear.calibfit")
    sub = ap.add_subparsers(dest="op", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--manifest", required=True, type=Path)
    e.add_argument("--kit", type=Path)
    e.add_argument("--cache", required=True, type=Path)
    e.add_argument("--snippets", action="store_true", help="also embed onset snippets of the calibration songs")
    f = sub.add_parser("fit")
    f.add_argument("--cache", required=True, type=Path)
    f.add_argument("--out-dir", required=True, type=Path)
    f.add_argument("--report", type=Path)
    f.add_argument("--measure-cache", type=Path, help="the taste fit's feature cache (for the measurement head's score)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    if a.op == "extract":
        extract(build_corpus(a.manifest, a.kit), a.cache)
        if a.snippets:
            extract_snippets(a.cache)
        return 0
    from . import calib
    calib.fit_all(a.cache, a.out_dir, a.report, a.measure_cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
