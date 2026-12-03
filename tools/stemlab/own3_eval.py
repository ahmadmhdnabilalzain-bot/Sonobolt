#!/usr/bin/env python3
"""Score a stem system (drums, bass, vocals, melody, and rhythm = drums + bass) on the 15 held-out licence-safe tracks, paired against R0.

Sonobolt (code name DJAI), design docs/stems/OWN-3STEM-MODEL.md (branch claude/own3stem-design-20261203). Nothing here
spends money or starts a pod; the RunPod jobs `own3-baseline` and `own3-eval` (tools/runpod/jobs.json) call it.

The owner's stems (3 Dec 2026; the same day he allowed the bass or 808 as its own stem): **drums** and **bass**, whose
sum is **rhythm**, **vocals**, and **melody** = mix - drums - bass - vocals. Truth, from the licence-safe index's roles:
drums, bass, vocals, each as its own role, rhythm = drums + bass, melody = the
`melody` role (everything else); the mix is the sum of the stems. A track without a vocals role has no vocals SDR (that
stem is left out of its paired differences, never scored against silence). One 30 s window per track (the best window of
`licence_safe.windows`), tracks of the held-out half of `tools/qa/stems_split.py` (15 of 30, fixed before any number).

    python tools/stemlab/own3_eval.py tracks [--side held-out|tune]       # the track ids of a half (no network, no audio)
    python tools/stemlab/own3_eval.py reach --out reachability.json       # can the hosts be reached? (small GETs, no audio)
    python tools/stemlab/own3_eval.py heads [--out heads.json]            # does Mega53's config have the heads R0c needs? (4 kB)
    python tools/stemlab/own3_eval.py run   --system r0|r0c|DIR|CKPT --root LS_ROOT --out OUT [--baseline R0.json]
    python tools/stemlab/own3_eval.py compare CAND.json BASE.json --out OUT   # paired table + gates, no model, CPU

Systems: `r0` = today's cascade (stems_local `cascade`: SYH vocals, ep_17 drums on mix minus vocals, Mega53 bass;
rhythm = drums + bass); `r0c` = Mega53 alone in one pass (drums head, bass head, vocal head; the percussion head is left out
because it may overlap the drums head, see `system_r0c`);
`r0c-perc` = the same plus its percussion head; a directory = pre-computed stems `DIR/<track>/{drums,bass,vocals,melody}.wav` (rhythm.wav optional) (any system run elsewhere); anything else =
a checkpoint file, loaded through `djai.lean.stems_sonobolt.load(ckpt, device)` -> f(mix (n, 2)) -> {drums, bass, rhythm, vocals,
melody} (the module is built by another session; this tool only names the contract).

Method and limits. SDR = 10 log10(sum ref^2 / sum (ref - est)^2) per stem over the window (plain SDR, as
tools/qa/stems_heldout.py). Paired difference per track = candidate - R0 on the tracks both scored; the 95 % interval is
a percentile bootstrap of the mean over tracks (2000 resamples, fixed seed). 15 tracks give a wide interval; a
difference is called only when the interval excludes zero. The judge (`ears.stemcheck`, a 0-10 heuristic, not a
probability) is reported per track when the module loads, with the rhythm stem passed as "drums"; it is not a gate.
Measured on these tracks only; **not listening** (G3 is the owner's ears).

Gates (design section 4, G1/G2; the numbers are the design's):
  G1 parity (after F1): melody and vocals mean paired SDR >= -0.2 dB, rhythm (drums + bass) and bass >= -0.5 dB against R0.
     Drums alone is reported, not gated.
  G2 gain (after F2), all four must hold: (1) the mean over tracks of (rhythm diff + melody diff) / 2 >= +0.5 dB (the
     per-stem SDR gains' paired mean; `G2_COMBINE`), (2) its bootstrap lower bound > 0, (3) the melody-in-rhythm leak
     (`ears.stemcheck_full.check_full`, pair `melody_in_drums` of the 3-stem layout with rhythm as "drums") is not worse
     than R0 by more than 2 dB: mean paired difference candidate - R0 <= +2.0 on both readings (`re_stem_db`, the scored
     one, and `loop_safe_db`), overall and, where the held-out half has tracks of them, for EDM and indie/folk
     separately. Leak levels are dB relative to the destination stem: lower is cleaner, so "worse" is a higher number.
     (4) bass guard: the bass stem's mean paired SDR difference is >= -0.5 dB (a model that gains rhythm by giving up bass
     does not pass). R0's bass is Mega53's bass head of the cascade; R0c's is the same head.
"""
from __future__ import annotations

import argparse
import functools
import importlib
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
QA = HERE.parent / "qa"
sys.path[:0] = [str(QA), str(QA / "stembench"), str(HERE.parent.parent / "src")]

STEMS = ("rhythm", "drums", "bass", "vocals", "melody")      # scored per track; rhythm = drums + bass
PARTS = ("drums", "bass", "vocals", "melody")                  # what a system outputs; they sum to the mix
RATE = 44100
SECONDS = 30
BOOT = 2000
SEED = 20261203
G1_BARS = {"melody": -0.2, "vocals": -0.2, "rhythm": -0.5, "bass": -0.5}      # mean paired dB the candidate may be below R0
BASS_GUARD_DB = -0.5          # G2: the bass stem may not be worse than R0 by more than this
G2_BAR_DB = 0.5
LEAK_MAX_WORSE_DB = 2.0
LEAK_READINGS = ("re_stem_db", "loop_safe_db")
LEAK_GENRES = ("Electronic/EDM", "Indie/folk")
G2_COMBINE = "mean"          # "mean" | "sum" of the rhythm and melody paired differences
MIN_TRACKS = 15


# ------------------------------------------------------------------ truth and scores
def sdr(ref: np.ndarray, est: np.ndarray) -> float:
    return float(10 * np.log10(np.sum(ref ** 2) / (np.sum((ref - est) ** 2) + 1e-12) + 1e-12))


def targets(stems: dict) -> tuple[np.ndarray, dict]:
    """(mixture, truth) from a track's role stems: drums, bass, vocals as their own roles (None when the track has none),
    rhythm = drums + bass (None when it has neither), melody = the `melody` role, or the remainder when there is none."""
    mix = sum(stems.values())
    have = [stems[r] for r in ("drums", "bass") if r in stems]
    rhythm = sum(have[1:], have[0]) if have else None
    melody = stems["melody"] if "melody" in stems else mix - (rhythm if rhythm is not None else 0) - (stems.get("vocals") if "vocals" in stems else 0)
    return mix, {"rhythm": rhythm, "drums": stems.get("drums"), "bass": stems.get("bass"), "vocals": stems.get("vocals"), "melody": melody}


def score(truth: dict, est: dict) -> dict:
    """SDR in dB per stem; a stem the track does not have is None."""
    return {k: (None if truth.get(k) is None or est.get(k) is None else sdr(truth[k], est[k])) for k in STEMS}


def parts_to_stems(drums, bass, vocals, mix) -> dict:
    """A system's four outputs as the five stems: rhythm = drums + bass, melody the remainder (so the four sum to the mix)."""
    return {"drums": drums, "bass": bass, "rhythm": drums + bass, "vocals": vocals, "melody": mix - drums - bass - vocals}


# ------------------------------------------------------------------ paired statistics
def bootstrap_mean(diffs, boot: int = BOOT, seed: int = SEED) -> dict:
    """Mean of per-track differences with a 95 % percentile bootstrap interval over tracks. n < 2: no interval."""
    d = np.asarray(diffs, dtype=float)
    if d.size == 0:
        return {"n": 0, "mean": None, "lo": None, "hi": None}
    if d.size < 2:
        return {"n": 1, "mean": float(d[0]), "lo": None, "hi": None}
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, d.size, (boot, d.size))].mean(axis=1)
    return {"n": int(d.size), "mean": float(d.mean()), "lo": float(np.percentile(means, 2.5)),
            "hi": float(np.percentile(means, 97.5))}


def _tracks(doc: dict) -> dict:
    return doc["tracks"]


def paired_diffs(cand: dict, base: dict, stem: str) -> dict[str, float]:
    """{track: candidate - base} for the tracks both scored on this stem."""
    out = {}
    for t, row in _tracks(cand).items():
        b = _tracks(base).get(t)
        if b and row.get(stem) is not None and b.get(stem) is not None:
            out[t] = row[stem] - b[stem]
    return out


def paired_table(cand: dict, base: dict, boot: int = BOOT) -> dict:
    """Per stem and for judge: the paired mean difference with its interval (judge only where both have it)."""
    table = {s: bootstrap_mean(list(paired_diffs(cand, base, s).values()), boot) for s in STEMS}
    table["judge"] = bootstrap_mean(list(paired_diffs(cand, base, "judge").values()), boot)
    return table


def g1(table: dict) -> dict:
    """Parity with R0. Passes when every stem's mean paired difference is at or above its bar."""
    got = {s: table[s]["mean"] for s in STEMS}
    ok = {s: (got[s] is not None and got[s] >= G1_BARS[s]) for s in G1_BARS}
    return {"gate": "G1 parity", "bars_db": G1_BARS, "mean_db": got, "stem_ok": ok, "pass": all(ok.values())}


def leak_diffs(cand: dict, base: dict, reading: str) -> dict[str, float]:
    """{track: candidate - base} of the melody-in-rhythm leak (dB) for the tracks both have it."""
    out = {}
    for t, row in _tracks(cand).items():
        b = _tracks(base).get(t)
        x, y = (row.get("leak") or {}).get(reading), ((b or {}).get("leak") or {}).get(reading)
        if x is not None and y is not None:
            out[t] = x - y
    return out


def g2(cand: dict, base: dict, boot: int = BOOT) -> dict:
    """Gain over R0 on rhythm + melody (per track, with the bootstrap lower bound) and the leak condition. `pass` needs
    all three conditions; `pass_core` is the first two (the gain), `leak_ok` the third (None when no leak was measured)."""
    r, m = paired_diffs(cand, base, "rhythm"), paired_diffs(cand, base, "melody")
    both = sorted(set(r) & set(m))
    comb = [(r[t] + m[t]) / 2 if G2_COMBINE == "mean" else r[t] + m[t] for t in both]
    stat = bootstrap_mean(comb, boot)
    core = stat["mean"] is not None and stat["lo"] is not None and stat["mean"] >= G2_BAR_DB and stat["lo"] > 0
    leak = {}
    for rd in LEAK_READINGS:
        d = leak_diffs(cand, base, rd)
        leak[rd] = {**bootstrap_mean(list(d.values()), boot), "by_genre": {}}
        for g in sorted({_genre(t) for t in d}):
            v = [x for t, x in d.items() if _genre(t) == g]
            leak[rd]["by_genre"][g] = {"n": len(v), "mean_db": float(np.mean(v))}
    measured = all(leak[rd]["mean"] is not None for rd in LEAK_READINGS)
    leak_ok = None
    if measured:
        leak_ok = all(leak[rd]["mean"] <= LEAK_MAX_WORSE_DB for rd in LEAK_READINGS) and all(
            leak[rd]["by_genre"].get(g, {"mean_db": 0.0})["mean_db"] <= LEAK_MAX_WORSE_DB
            for rd in LEAK_READINGS for g in LEAK_GENRES)
    bass = bootstrap_mean(list(paired_diffs(cand, base, "bass").values()), boot)
    bass_ok = bass["mean"] is not None and bass["mean"] >= BASS_GUARD_DB
    genre = {}
    for g in sorted({_genre(t) for t in both}):
        ts = [t for t in both if _genre(t) == g]
        genre[g] = {"n": len(ts), "mean_db": float(np.mean([(r[t] + m[t]) / 2 for t in ts]))}
    return {"gate": "G2 gain", "combine": G2_COMBINE, "bar_db": G2_BAR_DB, **stat, "pass_core": bool(core),
            "leak_checked": measured, "leak_max_worse_db": LEAK_MAX_WORSE_DB, "leak_diff_db": leak, "leak_ok": leak_ok,
            "bass_guard_db": BASS_GUARD_DB, "bass_diff": bass, "bass_ok": bool(bass_ok),
            "pass": bool(core and leak_ok and bass_ok), "by_genre": genre,
            "note": "pass = gain >= bar, lower bound > 0, the melody-in-rhythm leak not worse than R0 by more than the limit, "
                    "and the bass stem not worse than R0 by more than the guard; a leak or bass that was not measured fails the gate"}


@functools.lru_cache(maxsize=1)
def _labels() -> dict:
    import licence_safe as LS
    return {t["id"]: t["genre"] for t in LS.load_index()}


def _genre(track: str) -> str:
    """The scoreboard's genre column for a track (a label for the table only; "all" when the index is unreadable)."""
    try:
        import stems_scoreboard as SB
        return SB.genre_of(_labels().get(track, ""), track)
    except Exception:          # noqa: BLE001
        return "all"


# ------------------------------------------------------------------ the held-out tracks and their windows
def ids_of(side: str = "held-out") -> list[str]:
    """The tracks of one half of tools/qa/stems_split.py ("held-out", 15 tracks, or "tune"), sorted."""
    import stems_split as SP
    assign = SP.assign(SP.licence_safe_clips())
    return sorted(t for t, s in assign.items() if s == side)


def held_out_ids() -> list[str]:
    return ids_of("held-out")


def clips(root: Path, ids: list[str], seconds: int = SECONDS) -> list[dict]:
    """One window per track: {track, mix, truth}. A track whose files are missing is skipped and listed by the caller."""
    import licence_safe as LS
    index = {t["id"]: t for t in LS.load_index()}
    out = []
    for tid in ids:
        try:
            w = LS.clips(index[tid], root, count=1, seconds=seconds)
        except (OSError, FileNotFoundError, KeyError, ValueError, RuntimeError) as e:
            out.append({"track": tid, "error": f"{type(e).__name__}: {e}"[:200]})
            continue
        if not w:
            out.append({"track": tid, "error": "no window with every stem playing"})
            continue
        mix, truth = targets(w[0])
        out.append({"track": tid, "mix": mix, "truth": truth})
    return out


# ------------------------------------------------------------------ systems
def system_from_dir(d: Path):
    """Pre-computed stems: d/<track>/{rhythm,vocals,melody}.wav, same window as `clips` (the caller's job)."""
    import soundfile as sf

    def run(mix: np.ndarray, track: str) -> dict:
        est = {k: sf.read(str(Path(d) / track / f"{k}.wav"), dtype="float32", always_2d=True)[0][:len(mix)] for k in PARTS}
        return {**est, "rhythm": est["drums"] + est["bass"]}
    return run


def system_r0(settings: dict | None = None):
    """Today's cascade through stems_local.separate (CPU or GPU as torch finds it); rhythm = drums + bass."""
    import tempfile

    import soundfile as sf

    from djai.lean import stems_local as L

    def run(mix: np.ndarray, track: str) -> dict:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "mix.wav"
            sf.write(str(p), mix.astype(np.float32), RATE, subtype="FLOAT")
            r = L.separate(p, Path(d) / "o", {"recipe": "cascade", "bass": True, **(settings or {})})
            est = {k: sf.read(str(r[k]), dtype="float32", always_2d=True)[0] for k in ("drums", "bass", "vocals")}
        return parts_to_stems(est["drums"], est["bass"], est["vocals"], mix)
    return run


R0C_HEADS = ("drums", "percussion", "bass", "vocal")     # indices 15, 32, 4, 49 of the 53 in the v1.0.21 yaml (read 3 Dec 2026)


def head_check(yaml_path: Path | None = None, want=R0C_HEADS) -> dict:
    """Read Mega53's own config (the pinned file of stems_local, sha256-checked on download) and say which of the heads
    this tool needs exist and at what index. Raises SystemExit naming the missing ones. This is the first step of the
    own3-baseline job, before any weights are fetched."""
    import yaml

    from djai.lean import stems_local as L
    if yaml_path is None:
        spec = L.MODELS["mega"]
        yaml_path = L.fetch(*spec["yaml"], L._weights_dir({**L.SETTINGS, "weights_dir": None}) / L.file_name("mega", spec["yaml"][0]))

    class Loader(yaml.SafeLoader):
        pass
    Loader.add_constructor("tag:yaml.org,2002:python/tuple", lambda ld, n: tuple(ld.construct_sequence(n)))
    conf = yaml.load(Path(yaml_path).read_text(encoding="utf-8"), Loader=Loader)     # noqa: S506 -- SafeLoader subclass
    names = [conf["training"]["target_instrument"]] if conf["training"].get("target_instrument") else list(conf["training"]["instruments"])
    missing = [h for h in want if h not in names]
    rep = {"config": str(yaml_path), "heads_in_config": len(names), "wanted": {h: (names.index(h) if h in names else None) for h in want},
           "all_heads": names}
    print(json.dumps({k: v for k, v in rep.items() if k != "all_heads"}))
    if missing:
        raise SystemExit(f"Mega53 config has no head named {missing}; heads are: {', '.join(names)}. R0c is not run.")
    return rep


def system_r0c(settings: dict | None = None, percussion: bool = False):
    """Mega53 alone, one pass: drums = its drums head, bass = its bass head (rhythm = their sum), vocals = its vocal head,
    melody = the rest.
    Not the cascade: no SYH, no ep_17, no tonal cut or de-echo.

    **The percussion head is left out unless `percussion=True` (system `r0c-perc`).** The config (read 3 Dec 2026)
    lists both `drums` and `percussion` among 53 independently masked heads, plus kick, snare, hh, toms, congas,
    tambourine, timpani and triangle. Its training data and the labelling rule are undisclosed, so the config cannot say
    whether `drums` already contains the percussion hits (a drums stem that is the sum of kit and percussion) or not,
    and two heads that each estimate from the same mix can claim the same energy. Summing them could count shared
    energy twice, which costs SDR; leaving percussion out could lose hand percussion from rhythm. Neither is known, so
    the default is the one that cannot double count, and `r0c-perc` is there to be measured against it."""
    from djai.lean import stems_local as L
    cfg = {**L.SETTINGS, **(settings or {})}
    L.MODELS.setdefault("mega_r0c", {**L.MODELS["mega"], "heads": R0C_HEADS})      # same files, 4 heads kept
    spec = L.MODELS["mega_r0c"]
    holder: dict = {}

    def run(mix: np.ndarray, track: str) -> dict:
        model = holder.get("m") or holder.setdefault("m", L.load_model("mega_r0c", cfg))
        y = L.augmented(model, mix.T, spec["chunk"], cfg["overlap"], len(spec["heads"]), cfg["tta"], batch=getattr(model, "batch", 1))
        h = {n: y[i].T for i, n in enumerate(spec["heads"])}
        drums = h["drums"] + (h["percussion"] if percussion else 0)
        return parts_to_stems(drums, h["bass"], h["vocal"], mix)
    return run


def system_checkpoint(ckpt: str, device: str | None = None):
    """A Sonobolt checkpoint through `djai.lean.stems_sonobolt.load` (T1a, PR #329). Stops with a message that names the
    problem: the module missing from this tree, or the checkpoint file not being there."""
    try:
        S = importlib.import_module("djai.lean.stems_sonobolt")          # honours sys.modules, unlike `from djai.lean import ...`
    except ImportError as e:
        raise SystemExit(f"{ckpt}: djai.lean.stems_sonobolt is not in this tree ({e}); run the checkpoint elsewhere and "
                         "pass its stems as a directory (--system DIR)") from None
    if not Path(ckpt).is_file():
        raise SystemExit(f"{ckpt}: checkpoint file not found (--system takes r0, r0c, r0c-perc, a directory of stems or a "
                         "checkpoint file)")
    f = S.load(ckpt, device)
    return lambda mix, track: f(mix)


def make_system(name: str):
    if name == "r0":
        return system_r0()
    if name in ("r0c", "r0c-perc"):
        return system_r0c(percussion=name == "r0c-perc")
    return system_from_dir(Path(name)) if Path(name).is_dir() else system_checkpoint(name)


# ------------------------------------------------------------------ run, document, tables
def judge_of(mix: np.ndarray, est: dict, work: Path) -> float | None:
    """ears.stemcheck score (0-10 heuristic) with rhythm as "drums"; None when it cannot run. Writes temporary WAVs."""
    try:
        import soundfile as sf

        from djai.lean.ears.stemcheck import check_files
        work.mkdir(parents=True, exist_ok=True)
        for k, x in {"mix": mix, **est}.items():
            sf.write(str(work / f"{k}.wav"), x.astype(np.float32), RATE, subtype="FLOAT")
        return float(check_files(str(work / "mix.wav"), str(work / "rhythm.wav"), str(work / "vocals.wav"),
                                 [str(work / "melody.wav")])["score"])
    except Exception:          # noqa: BLE001 -- the judge is optional; a failure is a missing value, not a failed run
        return None


def leak_of(mix: np.ndarray, est: dict) -> dict | None:
    """Melody-in-rhythm leak (dB, lower is cleaner) from `ears.stemcheck_full.check_full` on the 3-stem layout with rhythm
    as "drums": both readings, tonal-safe `re_stem_db` (the scored one) and `loop_safe_db`. None when it cannot run."""
    try:
        from djai.lean.ears.stemcheck_full import check_full
        lk = check_full(mix, {"drums": est["rhythm"], "vocals": est["vocals"], "melody": est["melody"]})["leak"]["melody_in_drums"]
        return {rd: float(lk[rd]) for rd in LEAK_READINGS}
    except Exception:          # noqa: BLE001 -- recorded as a missing value; G2 then fails its leak condition
        return None


def evaluate(system, clip_list: list[dict], name: str, use_judge: bool = True, work: Path | None = None,
             leak_fn=leak_of) -> dict:
    tracks, skipped, t0 = {}, [], time.time()
    for c in clip_list:
        if "error" in c:
            skipped.append({"track": c["track"], "why": c["error"]})
            continue
        est = system(c["mix"], c["track"])
        row = score(c["truth"], est)
        row["judge"] = judge_of(c["mix"], est, (work or Path("judge-tmp")) / c["track"]) if use_judge else None
        row["leak"] = leak_fn(c["mix"], est) if leak_fn else None
        row["sum_error_db"] = float(10 * np.log10(np.sum((c["mix"] - sum(est[k] for k in PARTS)) ** 2) / (np.sum(c["mix"] ** 2) + 1e-12) + 1e-12))
        tracks[c["track"]] = row
    return {"system": name, "seconds_per_track": SECONDS, "tracks": tracks, "skipped": skipped,
            "wall_s": round(time.time() - t0, 1), "method": "plain SDR in dB per stem on one 30 s window per held-out track; "
            "measured on these tracks only, not listening"}


def means(doc: dict) -> dict:
    out = {}
    for s in (*STEMS, "judge"):
        v = [r[s] for r in _tracks(doc).values() if r.get(s) is not None]
        out[s] = {"n": len(v), "mean": float(np.mean(v)) if v else None}
    return out


def fmt(x, d=2) -> str:
    return "-" if x is None else f"{x:.{d}f}"


def markdown(cand: dict, base: dict | None = None, table: dict | None = None, gates: dict | None = None) -> str:
    L = [f"# own3 evaluation: {cand['system']}", "",
         f"{len(cand['tracks'])} held-out tracks scored, {len(cand['skipped'])} skipped. SDR in dB, plain SDR on one "
         f"{SECONDS} s window per track; judge is `ears.stemcheck` (0-10 heuristic, rhythm passed as drums). "
         "Measured on these tracks only; not listening.", "",
         "| Track | Rhythm | Drums | Bass | Vocals | Melody | Judge |", "|---|---|---|---|---|---|---|"]
    for t, r in sorted(_tracks(cand).items()):
        L.append(f"| {t} | {fmt(r['rhythm'])} | {fmt(r.get('drums'))} | {fmt(r.get('bass'))} | {fmt(r['vocals'])} | {fmt(r['melody'])} | {fmt(r.get('judge'), 1)} |")
    m = means(cand)
    L.append(f"| **mean** | {fmt(m['rhythm']['mean'])} | {fmt(m.get('drums', {}).get('mean'))} | {fmt(m.get('bass', {}).get('mean'))} | {fmt(m['vocals']['mean'])} | {fmt(m['melody']['mean'])} | {fmt(m['judge']['mean'], 1)} |")
    for s in cand["skipped"]:
        L.append(f"\nSkipped `{s['track']}`: {s['why']}")
    if base is not None and table is not None:
        L += ["", f"## Paired against {base['system']} (candidate minus baseline, 95 % track bootstrap)", "",
              "| Stem | n | Mean diff dB | 95 % interval |", "|---|---|---|---|"]
        for s in (*STEMS, "judge"):
            t = table[s]
            iv = "-" if t["lo"] is None else f"{fmt(t['lo'])} to {fmt(t['hi'])}"
            L.append(f"| {s} | {t['n']} | {fmt(t['mean'])} | {iv} |")
    if gates:
        g1r, g2r = gates["g1"], gates["g2"]
        lk = g2r["leak_diff_db"]
        L += ["", "## Gates", "",
              f"- **G1 parity: {'PASS' if g1r['pass'] else 'FAIL'}** (bars {g1r['bars_db']}; means {{{', '.join(f'{k}: {fmt(v)}' for k, v in g1r['mean_db'].items())}}})",
              f"- **G2 gain: {'PASS' if g2r['pass'] else 'FAIL'}**",
              f"  - gain: paired mean of (rhythm, melody) per-stem SDR gains {fmt(g2r['mean'])} dB (interval {fmt(g2r['lo'])} to {fmt(g2r['hi'])}, "
              f"n {g2r['n']}); bar +{G2_BAR_DB} dB and lower bound > 0: {'ok' if g2r['pass_core'] else 'not met'}",
              f"  - bass guard: paired mean bass diff {fmt(g2r['bass_diff']['mean'])} dB (n {g2r['bass_diff']['n']}); not worse than {g2r['bass_guard_db']}: "
              f"{'ok' if g2r['bass_ok'] else 'NOT ok'}",
              f"  - melody-in-rhythm leak, candidate minus R0 (dB, higher = more leak; limit +{LEAK_MAX_WORSE_DB}): "
              + (", ".join(f"{rd} {fmt(lk[rd]['mean'])}" for rd in LEAK_READINGS) + f": {'ok' if g2r['leak_ok'] else 'NOT ok'}"
                 if g2r["leak_checked"] else "NOT MEASURED (the gate fails)")]
        for g, v in g2r["by_genre"].items():
            L.append(f"  - SDR gain, {g}: n {v['n']}, mean {fmt(v['mean_db'])} dB")
        for rd in LEAK_READINGS:
            for g, v in lk[rd]["by_genre"].items():
                L.append(f"  - leak {rd}, {g}: n {v['n']}, mean {fmt(v['mean_db'])} dB")
    return "\n".join(L) + "\n"


def compare(cand: dict, base: dict, boot: int = BOOT) -> dict:
    table = paired_table(cand, base, boot)
    return {"candidate": cand["system"], "baseline": base["system"], "paired": table, "g1": g1(table), "g2": g2(cand, base, boot)}


def write(out: Path, cand: dict, base: dict | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    res = compare(cand, base) if base else None
    (out / f"own3_{cand['system']}.json").write_text(json.dumps({**cand, **({"vs": res} if res else {})}, indent=1))
    md = markdown(cand, base, res and res["paired"], res and {"g1": res["g1"], "g2": res["g2"]})
    (out / f"own3_{cand['system']}.md").write_text(md)
    print(md)
    return res or {}


# ------------------------------------------------------------------ reachability (no audio, small requests)
def hosts_to_probe() -> list[dict]:
    """One probe per host of the held-out tracks: the URL the fetch reads first for that host (no network here)."""
    import licence_safe as LS
    import licence_safe_fetch as F
    ids = set(held_out_ids())
    seen, out = set(), []
    for t in LS.load_index():
        if t["id"] not in ids:
            continue
        kind, key = F.host_of(t["source_page"])
        url = {"ia": F.IA_META + key, "zenodo": F.ZENODO_API + key, "freesound": t["source_page"]}[kind]
        if url not in seen:
            seen.add(url)
            out.append({"host": kind, "url": url, "tracks": [t["id"]]})
        else:
            next(p for p in out if p["url"] == url)["tracks"].append(t["id"])
    return out


def reach(opener=None) -> dict:
    """GET each host's entry URL once (a file list or a page, not audio). Says which answered. The runner's network is
    not the pod's (Zenodo answered 403 to a pod and 206 to the agent's session, RUNS.md 16 Nov), so this is a cheap
    early warning, and the pod repeats it before it installs anything."""
    op = opener or (lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "sonobolt-own3-eval/1"}), timeout=30))
    rows = []
    for p in hosts_to_probe():
        try:
            with op(p["url"]) as r:
                r.read(1024)
                status = getattr(r, "status", 200)
            rows.append({**p, "ok": True, "status": status})
        except Exception as e:          # noqa: BLE001 -- recorded, never raised
            rows.append({**p, "ok": False, "status": getattr(e, "code", None), "error": f"{type(e).__name__}: {e}"[:160]})
    return {"probes": rows, "ok": all(r["ok"] for r in rows), "tracks": len(held_out_ids()),
            "hosts_down": sorted({r["host"] for r in rows if not r["ok"]})}


# ------------------------------------------------------------------ command line
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["tracks", "reach", "heads", "run", "compare"])
    ap.add_argument("paths", nargs="*", type=Path, help="compare: CANDIDATE.json BASELINE.json")
    ap.add_argument("--system", default="r0")
    ap.add_argument("--name", default=None, help="label in the outputs (default: the system's name)")
    ap.add_argument("--root", default=None, help="licence-safe folder (default $DJAI_LICENCE_SAFE)")
    ap.add_argument("--baseline", type=Path, default=None, help="R0's own3_*.json: adds the paired table and the gates")
    ap.add_argument("--out", type=Path, default=Path("own3-out"))
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--side", choices=["held-out", "tune"], default="held-out", help="tracks: which half to list")
    ap.add_argument("--min-tracks", type=int, default=MIN_TRACKS)
    a = ap.parse_args(argv)
    if a.cmd == "tracks":
        print("\n".join(ids_of(a.side)))
        return 0
    if a.cmd == "heads":
        rep = head_check()
        if a.out.suffix == ".json":
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(json.dumps(rep, indent=1))
        return 0
    if a.cmd == "reach":
        rep = reach()
        if a.out.suffix == ".json":
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(json.dumps(rep, indent=1))
        print(json.dumps(rep, indent=1))
        return 0 if rep["ok"] else 1
    if a.cmd == "compare":
        cand, base = (json.loads(p.read_text()) for p in a.paths[:2])
        write(a.out, cand, base)
        return 0
    import licence_safe as LS
    root = LS.root_dir(a.root)
    system = make_system(a.system)
    cl = clips(root, held_out_ids())
    doc = evaluate(system, cl, a.name or (Path(a.system).name if Path(a.system).exists() else a.system), not a.no_judge, a.out / "judge-tmp")
    base = json.loads(a.baseline.read_text()) if a.baseline else None
    write(a.out, doc, base)
    return 0 if len(doc["tracks"]) >= a.min_tracks else 1


if __name__ == "__main__":
    sys.exit(main())
