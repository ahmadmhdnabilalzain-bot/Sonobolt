"""Synthetic test songs whose ground truth is known exactly, because we generated them.

    python -m tools.analysis.synth_testset --out /path/outside/git [--n 120] [--seed 20261203] [--ci] [--words 20]

Writes, under --out (never commit it: AGENTS.md, DJAI-037):

    audio/<id>.wav          stereo 44.1 kHz 16-bit
    labels/                 owner format read by tools/analysis/labels.py (PR-11): tracks.csv, sections.csv, explicit.csv,
                            beats.csv, lyrics/<id>.txt          ->  run_eval.py --labels <out>/labels
    jams/<id>.jams          JAMS (tempo, key_mode, beat, segment_open) ->  run_eval.py --dataset-labels <out>/jams
    truth/<id>.json         everything known about the track (tempo curve, kick times, chords, section keys, words)
    manifest.json           the run: seed, options, one line per track, TTS engine and licence

Everything is numpy synthesis (sample-free drums, bass, pads, leads, risers) plus a small realism layer (reverb, EQ, a
mastering limiter, room tone). All randomness is seeded: the same arguments give the same labels, and the same audio on the
same numpy/scipy build. Words, when asked for, are made by the local espeak-ng program (no network); the words come from
the PR-8 word list file, not from strings in this code.

What this is not: synthetic music is far cleaner and more regular than a recorded song. A good score here means the
analysis is not broken; it does not predict how it does on real songs. Genre in particular is only the drum pattern,
tempo range and bass style of genre_rules.json, so a genre score on this set is a very weak test.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import maximum_filter1d, uniform_filter1d

SR = 44100
SCHEMA = "synth_testset/1"
ROOT = Path(__file__).resolve().parents[2]
GENRE_RULES = ROOT / "src" / "djai" / "lean" / "genre_rules.json"
DEFAULT_WORDLIST = ROOT / "src" / "djai" / "lean" / "analysis" / "wordlists" / "en.txt"

NOTE_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
SHARP_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# ---------------------------------------------------------------------------------------------- patterns
# 16-step bars (one step = a sixteenth). low = kick, mid = snare/clap, high = hats. x strong, o weak, . none.
# The seven named rhythms come from genre_rules.json; the three below are ours (genre_rules has none for them).
EXTRA_RHYTHMS = {
    # drum and bass, half-time feel: kick on 1 and the "and" of 3, one snare on 3, sixteenth hats. Tempo 170-176.
    "dnb_halftime": {"low": "x.........x.....", "mid": "........x.......", "high": "o.o.o.o.o.o.o.o."},
    # dubstep, 140: one kick, one snare on 3 (a 70-BPM backbeat), eighth hats.
    "dubstep": {"low": "x.......x.......", "mid": "........x.......", "high": "o.o.o.o.o.o.o.o."},
    # trap, 140: half_time_trap from genre_rules with sixteenth hats and rolls added in render.
    # Arabic rhythms, written from the usual dum / tek darbuka notation in eighths (low = dum, mid = tek). maqsoum is in
    # genre_rules.json. These four are our approximations in 4/4 and were not checked by a musician; khaleeji and malfuf are
    # in reality felt in 6/8 or 2/4 and are only roughly captured here.
    "baladi": {"low": "x.x.....x.......", "mid": "....x.......x...", "high": "..o...o...o...o."},
    "saidi": {"low": "x.....x.x.......", "mid": "....x.......x...", "high": "..o...o...o...o."},
    "khaleeji": {"low": "x.....x...x.....", "mid": "....x.......x.x.", "high": "o.o.o.o.o.o.o.o."},
    "malfuf": {"low": "x...............", "mid": "......x.....x...", "high": "..o...o...o...o."},
}
ARABIC_RHYTHMS = ["maqsoum", "baladi", "saidi", "khaleeji", "malfuf"]
# maqam scales as semitone offsets from the tonic; halves (x.5) are quarter tones, which the 12-tone key fields cannot hold,
# so every maqam track is labelled key_out_of_scope (the maqam name and tonic go in truth/ and the notes column).
MAQAMS = {"hijaz": [0, 1, 4, 5, 7, 8, 10], "kurd": [0, 1, 3, 5, 7, 8, 10], "nahawand": [0, 2, 3, 5, 7, 8, 10],
          "rast": [0, 2, 3.5, 5, 7, 9, 10.5], "bayati": [0, 1.5, 3, 5, 7, 8, 10], "sikah": [0, 1.5, 3.5, 5, 7, 8.5, 10.5]}
MAQAM_ORDER = ["hijaz", "rast", "bayati", "kurd", "sikah", "nahawand"]
SPARSE = {"low": "x.......x.......", "mid": "................", "high": "................"}

# genre -> (genre_rules family, rhythm name or None = choose by the family's rhythm weights, structure kind, style)
GENRES = {
    "house": ("house", None, "club", "club"),
    "techno": ("techno", None, "club", "club"),
    "edm": ("edm", None, "club", "club"),
    "dnb": ("edm", "dnb_halftime", "club", "club"),
    "dubstep": ("edm", "dubstep", "club", "wobble"),
    "trap": ("trap", "half_time_trap", "song", "808"),
    "hip_hop": ("hip_hop", None, "song", "808"),
    "rnb": ("rnb", None, "song", "soft"),
    "pop": ("pop", None, "song", "pop"),
    "rock": ("rock", None, "song", "band"),
    "metal": ("metal", None, "song", "band"),
    "reggaeton": ("reggaeton", None, "song", "latin"),
    "afrobeats": ("afrobeats", None, "song", "latin"),
    "amapiano": ("amapiano", None, "song", "log"),
    "arabic": ("arabic", None, "song", "latin"),
    "latin": ("latin", None, "song", "latin"),
    "ballad": ("ballad", None, "song", "soft"),
}
STYLES = {
    #        kick f0, f1, decay    bass kind  snare kind hat tone  sidechain  lead kind
    "club":   dict(kf0=150, kf1=48, kdec=0.22, bass="saw", snare="clap", hat=9000, sidechain=0.45, lead="saw"),
    "wobble": dict(kf0=140, kf1=45, kdec=0.28, bass="wobble", snare="snare", hat=8000, sidechain=0.0, lead="saw"),
    "808":    dict(kf0=120, kf1=40, kdec=0.45, bass="808", snare="clap", hat=9500, sidechain=0.0, lead="square"),
    "soft":   dict(kf0=100, kf1=50, kdec=0.28, bass="sine", snare="snare", hat=7000, sidechain=0.0, lead="square"),
    "pop":    dict(kf0=130, kf1=50, kdec=0.25, bass="saw", snare="snare", hat=8500, sidechain=0.15, lead="square"),
    "band":   dict(kf0=110, kf1=55, kdec=0.20, bass="drive", snare="snare", hat=7500, sidechain=0.0, lead="saw"),
    "latin":  dict(kf0=125, kf1=50, kdec=0.24, bass="sine", snare="clap", hat=9000, sidechain=0.0, lead="square"),
    "log":    dict(kf0=125, kf1=50, kdec=0.30, bass="log", snare="clap", hat=9500, sidechain=0.0, lead="square"),
}

# ---------------------------------------------------------------------------------------------- structure
CLUB_TEMPLATES = [
    [("intro", 1), ("build", 1), ("drop", 2), ("breakdown", 1), ("build", 1), ("drop", 2), ("outro", 1)],
    [("intro", 1), ("drop", 2), ("breakdown", 1), ("build", 1), ("drop", 2), ("outro", 1)],
    [("intro", 2), ("build", 1), ("drop", 2), ("breakdown", 1), ("build", 1), ("drop", 3), ("outro", 1)],
    [("intro", 1), ("build", 1), ("drop", 2), ("outro", 1)],
]
SONG_TEMPLATES = [
    [("intro", 1), ("verse", 2), ("pre_chorus", 1), ("chorus", 2), ("verse", 2), ("pre_chorus", 1), ("chorus", 2),
     ("bridge", 1), ("chorus", 2), ("outro", 1)],
    [("intro", 1), ("verse", 2), ("chorus", 2), ("verse", 2), ("chorus", 2), ("outro", 1)],
    [("intro", 1), ("verse", 2), ("pre_chorus", 1), ("chorus", 2), ("breakdown", 1), ("chorus", 2), ("outro", 1)],
]
LEVELS = {  # per-section loudness of each layer (0 = absent)
    "intro": dict(kick=.7, snare=0, hat=.5, bass=0, pad=.9, lead=0, vocal=0),
    "verse": dict(kick=1, snare=1, hat=.8, bass=1, pad=.5, lead=0, vocal=1),
    "pre_chorus": dict(kick=1, snare=1, hat=1, bass=1, pad=.8, lead=.3, vocal=1),
    "chorus": dict(kick=1, snare=1, hat=1, bass=1, pad=.9, lead=1, vocal=1),
    "bridge": dict(kick=.5, snare=0, hat=.3, bass=.8, pad=1, lead=.5, vocal=.7),
    "breakdown": dict(kick=0, snare=0, hat=0, bass=0, pad=1, lead=.6, vocal=.7),
    "build": dict(kick=1, snare=0, hat=.6, bass=0, pad=.9, lead=0, vocal=0),
    "drop": dict(kick=1, snare=1, hat=1, bass=1.2, pad=.7, lead=1, vocal=.6),
    "outro": dict(kick=.7, snare=.5, hat=.5, bass=.6, pad=.8, lead=0, vocal=0),
}
VOCAL_SECTIONS = ("verse", "pre_chorus", "chorus", "bridge", "breakdown", "drop")

# chords as (root semitone from the tonic, quality)
MAJOR_PROGS = {"A": [(0, "maj"), (5, "maj"), (0, "maj"), (7, "maj")],
               "B": [(0, "maj"), (7, "maj"), (9, "min"), (5, "maj")],
               "P": [(5, "maj"), (7, "maj"), (5, "maj"), (7, "maj")]}
MINOR_PROGS = {"A": [(0, "min"), (5, "min"), (0, "min"), (7, "maj")],
               "B": [(0, "min"), (10, "maj"), (8, "maj"), (7, "maj")],
               "P": [(5, "min"), (7, "maj"), (5, "min"), (7, "maj")]}
MAQAM_PROG = [(0, "fifth")] * 4          # maqam tracks: tonic and fifth drone, no third, so no major/minor claim
SCALES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10]}
TRIAD = {"maj": (0, 4, 7), "min": (0, 3, 7), "fifth": (0, 7)}

NEUTRAL_WORDS = ["river", "mountain", "window", "silver", "morning", "garden", "engine", "paper", "orange", "bridge",
                 "summer", "candle", "ocean", "violin", "market", "island"]


def key_name(tonic: int, mode: str) -> str:
    return f"{NOTE_NAMES[tonic % 12]} {mode}"


def midi_hz(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=np.float64) - 69.0) / 12.0)


# ---------------------------------------------------------------------------------------------- timeline
class Timeline:
    """Maps beat position (0 = bar 1, beat 1; float) to seconds for any tempo curve, exactly (integral of 60/bpm)."""

    def __init__(self, bpm_fn, total_beats: float, offset_s: float):
        self.dbeat = 1.0 / 64.0
        n = int(math.ceil((total_beats + 8) / self.dbeat))
        self.grid = np.arange(n + 1) * self.dbeat
        mid = self.grid[:-1] + self.dbeat / 2.0
        spb = 60.0 / bpm_fn(mid)
        self.t = offset_s + np.concatenate([[0.0], np.cumsum(spb * self.dbeat)])
        self.bpm_fn = bpm_fn

    def time(self, beat):
        return np.interp(beat, self.grid, self.t)

    def bpm_at(self, beat):
        return self.bpm_fn(np.asarray(beat, dtype=np.float64))


def make_bpm_fn(tempo: dict, total_beats: float):
    kind = tempo["kind"]
    if kind == "constant":
        b = float(tempo["bpm"])
        return lambda x: np.full_like(np.asarray(x, dtype=np.float64), b)
    if kind == "ramp":
        a, b = float(tempo["from"]), float(tempo["to"])
        return lambda x: a + (b - a) * np.clip(np.asarray(x, dtype=np.float64) / total_beats, 0.0, 1.0)
    if kind == "step":
        pts = tempo["steps"]  # [[beat_from, bpm], ...] starting at beat 0

        def f(x):
            x = np.asarray(x, dtype=np.float64)
            out = np.full_like(x, pts[0][1])
            for beat, bpm in pts[1:]:
                out = np.where(x >= beat, bpm, out)
            return out
        return f
    if kind == "rubato":
        base, amp, period, phase = tempo["bpm"], tempo["amp"], tempo["period_beats"], tempo["phase"]
        return lambda x: base * (1.0 + amp * np.sin(2 * np.pi * np.asarray(x, dtype=np.float64) / period + phase)
                                 + 0.4 * amp * np.sin(2 * np.pi * np.asarray(x, dtype=np.float64) / (period * 0.37) + 2 * phase))
    raise ValueError(kind)


def swing_warp(frac: float, r: float) -> float:
    """Eighth-note swing: the offbeat eighth sits at r of the beat (0.5 straight, 0.667 triplet)."""
    if r == 0.5:
        return frac
    return frac * r / 0.5 if frac < 0.5 else r + (frac - 0.5) * (1 - r) / 0.5


# ---------------------------------------------------------------------------------------------- planning
def load_rules() -> dict:
    return json.loads(GENRE_RULES.read_text(encoding="utf-8"))


def family_bpm_range(rules: dict, genre: str) -> tuple[float, float]:
    if genre == "dnb":
        return 170.0, 176.0
    if genre == "dubstep":
        return 140.0, 140.0
    lo, hi = rules["families"][GENRES[genre][0]]["bpm"]
    return max(70.0, float(lo)), min(180.0, float(hi))


def pattern_for(rules: dict, genre: str, rng) -> tuple[str, dict]:
    fam, rhythm, _, _ = GENRES[genre]
    if rhythm is None:
        weights = rules["families"][fam]["rhythm"]
        names = sorted(weights)
        p = np.array([weights[n] for n in names], dtype=float)
        rhythm = names[int(rng.choice(len(names), p=p / p.sum()))]
    if rhythm in EXTRA_RHYTHMS:
        return rhythm, dict(EXTRA_RHYTHMS[rhythm])
    if rhythm == "sparse":
        return rhythm, dict(SPARSE)
    r = rules["rhythms"][rhythm]
    return rhythm, {k: r[k] for k in ("low", "mid", "high")}


def plan_sections(rng, kind: str, mean_bpm: float, dmin: float, dmax: float, need_two_peaks: bool, ci: bool):
    """Pick a template and a bar unit so the song lasts between dmin and dmax seconds (closest if none does)."""
    templates = CLUB_TEMPLATES if kind == "club" else SONG_TEMPLATES
    cands = []
    for ti, tpl in enumerate(templates):
        peaks = sum(1 for lab, _ in tpl if lab in ("chorus", "drop"))
        if need_two_peaks and peaks < 2:
            continue
        for u in (1, 2, 4, 8):
            bars = sum(n for _, n in tpl) * u
            dur = bars * 4 * 60.0 / mean_bpm
            cands.append((ti, u, bars, dur))
    ok = [c for c in cands if dmin <= c[3] <= dmax]
    if ok:
        ti, u, bars, dur = ok[int(rng.integers(len(ok)))]
    else:
        mid = 0.5 * (dmin + dmax)
        ti, u, bars, dur = min(cands, key=lambda c: abs(c[3] - mid))
    return [(lab, n * u) for lab, n in templates[ti]]


def balanced_pick(rng, options: list[str], used: dict) -> str:
    best = min(used.get(o, 0) for o in options)
    pool = [o for o in options if used.get(o, 0) == best]
    pick = pool[int(rng.integers(len(pool)))]
    used[pick] = used.get(pick, 0) + 1
    return pick


def make_recipes(n: int, rules: dict, seed: int, ci: bool) -> list[dict]:
    """The mix of cases. Default (n=120): 56 constant tempo stratified over 70-180, 12 half-time-prone (4 DnB, 4 dubstep,
    4 trap), 12 ramps, 8 step changes, 10 rubato, 10 swing, 8 modulating, 4 more constant. Keys cycle through all 24."""
    rng = np.random.default_rng([seed, 7])
    if ci:
        base = [("constant", "house"), ("halftime", "dnb"), ("ramp", "pop"), ("swing", "rnb"), ("modulating", "pop"),
                ("constant", "rock")]
        recipes = [dict(group=g, genre=ge) for g, ge in base[:n]]
    else:
        weights = {"constant": 54, "arabic": 6, "halftime": 12, "ramp": 12, "step": 8, "rubato": 10, "swing": 10, "modulating": 8}
        raw = {g: w * n / sum(weights.values()) for g, w in weights.items()}
        cnt = {g: int(v) for g, v in raw.items()}
        for g in sorted(raw, key=lambda g: raw[g] - cnt[g], reverse=True)[: n - sum(cnt.values())]:
            cnt[g] += 1
        recipes = []
        used: dict = {}
        const_n = cnt["constant"]
        for i in range(const_n):
            tempo = 70.0 + (i + 0.5) / const_n * 110.0
            elig = [g for g in GENRES if g not in ("dnb", "dubstep") and family_bpm_range(rules, g)[0] - 2 <= tempo <= family_bpm_range(rules, g)[1] + 2]
            if not elig:
                elig = [g for g in GENRES if g not in ("dnb", "dubstep")]
            recipes.append(dict(group="constant", genre=balanced_pick(rng, sorted(elig), used), tempo=round(tempo, 1)))
        hts = ["dnb", "dubstep", "trap"]
        for i in range(cnt["halftime"]):
            recipes.append(dict(group="halftime", genre=hts[i % 3]))
        for i in range(cnt["arabic"]):
            recipes.append(dict(group="arabic", genre="arabic", rhythm=ARABIC_RHYTHMS[i % 5], maqam=MAQAM_ORDER[i % 6]))
        for g, pool in (("ramp", ["pop", "house", "edm", "hip_hop", "rock", "techno"]),
                        ("step", ["pop", "house", "edm", "rock", "latin"]),
                        ("rubato", ["rnb", "ballad", "rock", "pop", "arabic", "latin"]),
                        ("swing", ["pop", "rnb", "hip_hop", "rock", "latin", "afrobeats"]),
                        ("modulating", ["pop", "rock", "edm", "house", "rnb"])):
            for i in range(cnt[g]):
                recipes.append(dict(group=g, genre=pool[i % len(pool)]))
    order = rng.permutation(len(recipes))
    recipes = [recipes[i] for i in order]
    keys = []
    while len(keys) < len(recipes):
        perm = rng.permutation(24)
        keys.extend(int(k) for k in perm)
    for i, r in enumerate(recipes):
        r["index"] = i
        r["key_code"] = keys[i]                      # 0-11 major, 12-23 minor of the same tonic
    return recipes


def plan_track(recipe: dict, rules: dict, opts: dict) -> dict:
    """Everything decided before any audio: tempo curve, key schedule, sections, pattern, word list. Pure and seeded."""
    seed, idx = opts["seed"], recipe["index"]
    rng = np.random.default_rng([seed, idx, 1])
    genre, group = recipe["genre"], recipe["group"]
    fam, _, kind, style_name = GENRES[genre]
    lo, hi = family_bpm_range(rules, genre)
    ci = opts["ci"]
    if "tempo" in recipe:
        bpm0 = recipe["tempo"]
    elif genre == "dnb":
        bpm0 = float(rng.integers(170, 177))
    elif genre == "dubstep":
        bpm0 = 140.0
    elif genre == "trap" and group == "halftime":
        bpm0 = 140.0
    elif group == "swing":
        lo, hi = max(lo, 80.0), min(hi, 120.0)
        bpm0 = round(float(rng.uniform(lo, hi)), 1)
    else:
        lo2, hi2 = (lo + 0.15 * (hi - lo), hi - 0.15 * (hi - lo)) if hi - lo > 20 else (lo, hi)
        bpm0 = round(float(rng.uniform(lo2, hi2)), 1)
        if group in ("ramp", "step"):
            bpm0 = round(float(np.clip(bpm0, 85, 150)), 1)
    rhythm, pat = pattern_for(rules, genre, rng)
    if recipe.get("rhythm"):
        rhythm = recipe["rhythm"]
        pat = dict(EXTRA_RHYTHMS[rhythm]) if rhythm in EXTRA_RHYTHMS else {k: rules["rhythms"][rhythm][k] for k in ("low", "mid", "high")}
    # Structure.
    dmin, dmax = (opts["min_dur"], opts["max_dur"])
    mean_bpm = bpm0
    ramp_to = None
    if group == "ramp":
        ratio = float(rng.choice([-1, 1])) * float(rng.uniform(0.12, 0.24))
        ramp_to = round(float(np.clip(bpm0 * (1 + ratio), 72, 178)), 1)
        mean_bpm = 0.5 * (bpm0 + ramp_to)
    sections = plan_sections(rng, kind, mean_bpm, dmin, dmax, group == "modulating", ci)
    total_bars = sum(n for _, n in sections)
    total_beats = total_bars * 4
    # Tempo.
    if group == "ramp":
        tempo = {"kind": "ramp", "from": bpm0, "to": ramp_to}
    elif group == "step":
        starts, b = [], 0
        for lab, n in sections:
            starts.append(b)
            b += n
        cand = starts[1:-1] or starts[1:]
        k = 1 if len(cand) < 4 else int(rng.integers(1, 3))
        picks = sorted(rng.choice(len(cand), size=min(k, len(cand)), replace=False))
        steps, cur = [[0.0, bpm0]], bpm0
        for p in picks:
            cur = round(float(np.clip(cur * float(rng.choice([0.88, 0.92, 1.08, 1.14, 1.2])), 72, 178)), 1)
            steps.append([float(cand[p] * 4), cur])
        tempo = {"kind": "step", "steps": steps}
    elif group == "rubato":
        tempo = {"kind": "rubato", "bpm": bpm0, "amp": round(float(rng.uniform(0.03, 0.045)), 4),
                 "period_beats": float(rng.integers(20, 41)), "phase": round(float(rng.uniform(0, 2 * np.pi)), 3)}
    else:
        tempo = {"kind": "constant", "bpm": bpm0}
    swing = round(float(rng.uniform(0.57, 0.66)), 3) if group == "swing" else 0.5
    # Keys: key_code 0-11 major, 12-23 minor.
    tonic = recipe["key_code"] % 12
    mode = "major" if recipe["key_code"] < 12 else "minor"
    maqam = recipe.get("maqam")
    if maqam:
        mode = "maqam:" + maqam
    keys = [(tonic, mode)] * len(sections)
    if group == "modulating":
        peaks = [i for i, (lab, _) in enumerate(sections) if lab in ("chorus", "drop")]
        change = [int(p) for p in peaks][1]          # from the second chorus/drop on
        choice = int(rng.integers(3))
        if choice == 0:
            new = ((tonic + 2) % 12, mode)
        elif choice == 1:
            new = ((tonic + 1) % 12, mode)
        else:
            new = ((tonic + 3) % 12, "major") if mode == "minor" else ((tonic - 3) % 12, "minor")
        keys = [(tonic, mode) if i < change else new for i in range(len(sections))]
    offset = round(float(rng.uniform(0.05, 0.45)), 3)
    plan = dict(schema=SCHEMA, id=f"{idx + 1:03d}", index=idx, seed=seed, group=group, genre=genre, family=fam,
                style=style_name, rhythm=rhythm, pattern=pat, tempo=tempo, swing=swing, offset_s=offset,
                sections=[dict(label=l, bars=n, key_tonic=keys[i][0], key_mode=keys[i][1]) for i, (l, n) in enumerate(sections)],
                total_bars=total_bars, half_time_prone=(group == "halftime"), ci=ci, words=[], maqam=maqam,
                tail_s=2.0)
    if opts.get("word_seq") and recipe.get("words"):
        plan["words"] = opts["word_seq"](rng)
    return plan


# ---------------------------------------------------------------------------------------------- word list and TTS
def read_wordlist(path: Path) -> list[dict]:
    """Terms of the PR-8 list file (`term | category | flags`) that are single plain words with no context flags."""
    out = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        parts = [p.strip() for p in ln.split("|")]
        term, cat = parts[0].lower(), (parts[1] if len(parts) > 1 else "")
        flags = parts[2] if len(parts) > 2 else ""
        if not re.fullmatch(r"[a-z]{3,}", term) or "needs:" in flags or "unless:" in flags:
            continue
        out.append({"term": term, "category": cat})
    return out


def tts_info() -> dict | None:
    exe = shutil.which("espeak-ng")
    if not exe:
        return None
    ver = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.strip().split("\n")[0]
    lic = None
    for p in ("/usr/share/doc/espeak-ng/copyright", "/usr/share/doc/espeak-ng-data/copyright"):
        if Path(p).exists():
            lic = p
            break
    return {"engine": "espeak-ng", "executable": exe, "version": ver, "voice": "en-us (formant synthesis, no recorded speaker)",
            "licence": "GPL-3.0-or-later (program and its voice/rule data; see the Debian copyright file or "
                       "https://github.com/espeak-ng/espeak-ng/blob/master/COPYING). Run only as an external process, "
                       "nothing linked or bundled; its output audio is never committed.",
            "licence_file": lic, "permissive": False,
            "piper": "not used: the Piper voice host (huggingface.co) was not reachable from the session that wrote this, so no "
                     "voice licence could be checked. A CC0 / CC BY voice can be added later."}


_TTS_CACHE: dict = {}


def tts_word(word: str, speed: int, pitch: int) -> np.ndarray:
    """One word, mono float32 at 44.1 kHz, leading and trailing silence trimmed (peak-relative -30 dB), 2 ms fade-in."""
    key = (word, speed, pitch)
    if key in _TTS_CACHE:
        return _TTS_CACHE[key]
    exe = shutil.which("espeak-ng")
    if not exe:
        raise RuntimeError("espeak-ng not found")
    raw = subprocess.run([exe, "--stdout", "-v", "en-us", "-s", str(speed), "-p", str(pitch), "--", word],
                         capture_output=True, check=True).stdout
    x, sr = sf.read(BytesIO(raw), dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        g = math.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g).astype(np.float32)
    pk = float(np.abs(x).max()) or 1.0
    idx = np.nonzero(np.abs(x) > 0.03 * pk)[0]
    x = x[idx[0]: idx[-1] + 1] / pk * 0.8
    fade = int(0.002 * SR)
    x[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    _TTS_CACHE[key] = x.astype(np.float32)
    return _TTS_CACHE[key]


# ---------------------------------------------------------------------------------------------- one-shot sounds
def _noise(rng, n):
    return rng.standard_normal(n).astype(np.float32)


def make_kick(f0, f1, decay):
    n = int(SR * (decay * 2.2 + 0.05))
    t = np.arange(n) / SR
    freq = f1 + (f0 - f1) * np.exp(-t / 0.03)
    ph = 2 * np.pi * np.cumsum(freq) / SR
    env = np.exp(-t / decay) * (1 - np.exp(-t / 0.0006))
    x = np.sin(ph) * env
    x[: int(0.002 * SR)] += 0.35 * np.sin(2 * np.pi * 1800 * t[: int(0.002 * SR)])   # click
    return (x * 0.95).astype(np.float32)


def make_snare(rng, kind):
    n = int(SR * 0.35)
    t = np.arange(n) / SR
    hp = signal.butter(2, 1200, "hp", fs=SR, output="sos")
    if kind == "clap":
        x = np.zeros(n)
        for off in (0.0, 0.011, 0.023):
            seg = n - int(off * SR)
            e = np.exp(-np.arange(seg) / SR / 0.012)
            x[int(off * SR):] += _noise(rng, seg) * e
        x += _noise(rng, n) * np.exp(-t / 0.09) * 0.5
        x = signal.sosfilt(signal.butter(2, [900, 6000], "bp", fs=SR, output="sos"), x)
        return (x / np.abs(x).max() * 0.8).astype(np.float32)
    nz = signal.sosfilt(hp, _noise(rng, n)) * np.exp(-t / 0.11)
    tone = np.sin(2 * np.pi * (185 + 40 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.07)
    x = nz * 0.7 + tone * 0.6
    return (x / np.abs(x).max() * 0.85).astype(np.float32)


def make_hat(rng, open_, tone):
    n = int(SR * (0.30 if open_ else 0.06))
    t = np.arange(n) / SR
    x = signal.sosfilt(signal.butter(4, tone * 0.6, "hp", fs=SR, output="sos"), _noise(rng, n))
    x = x * np.exp(-t / (0.10 if open_ else 0.014)) * (1 - np.exp(-t / 0.0004))
    return (x / np.abs(x).max() * 0.6).astype(np.float32)


def make_crash(rng):
    n = int(SR * 1.8)
    t = np.arange(n) / SR
    x = signal.sosfilt(signal.butter(3, 3500, "hp", fs=SR, output="sos"), _noise(rng, n)) * np.exp(-t / 0.55)
    return (x / np.abs(x).max() * 0.7).astype(np.float32)


def bass_note(f, dur, kind, wobble_hz=0.0):
    n = int(dur * SR) + int(0.03 * SR)
    t = np.arange(n) / SR
    att = 1 - np.exp(-t / 0.004)
    rel = np.ones(n)
    r = int(0.03 * SR)
    rel[-r:] = np.linspace(1, 0, r)
    if kind in ("sine", "log"):
        glide = 1.0 + (0.5 if kind == "log" else 0.0) * np.exp(-t / 0.05)
        x = np.sin(2 * np.pi * np.cumsum(f * glide) / SR) * np.exp(-t / (0.6 if kind == "log" else 1.2))
    elif kind == "808":
        glide = 1.0 + 0.6 * np.exp(-t / 0.04)
        x = np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(f * glide) / SR)) * np.exp(-t / 0.9)
    else:
        k = int(max(1, min(20, 2500 // f)))
        h = np.arange(1, k + 1)[:, None]
        ph = 2 * np.pi * f * t[None, :]
        x = (np.sin(h * ph) / h).sum(axis=0) * 0.6 + np.sin(ph[0] * 0.5) * 0.5
        if kind == "drive":
            x = np.tanh(2.5 * x) * 0.7
        if kind == "wobble" and wobble_hz > 0:
            x = x * (0.55 + 0.45 * np.sin(2 * np.pi * wobble_hz * t))
        x *= np.exp(-t / 1.5)
    return (x * att * rel * 0.7).astype(np.float32)


def pad_chord(midis, dur, rng_phase):
    """Three slightly detuned voices per note, four partials, slow attack, returns (2, n) for a little width."""
    n = int((dur + 0.3) * SR)
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    for ch in range(2):
        for m in midis:
            for det in ((-0.12, 0.0, 0.12) if ch == 0 else (-0.07, 0.05, 0.14)):
                f = float(midi_hz(m + det * 0.5))
                for h in range(1, 5):
                    out[ch] += np.sin(2 * np.pi * f * h * t + rng_phase.uniform(0, 6.28)) / (h * h)
    env = np.minimum(1, t / 0.15) * np.minimum(1, np.maximum(0, (dur + 0.3 - t)) / 0.3)
    out *= env / (len(midis) * 3)
    return out.astype(np.float32)


def lead_note(f, dur, kind, rng_phase):
    n = int((dur + 0.06) * SR)
    t = np.arange(n) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / 0.2)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    harm = (1, 3, 5, 7) if kind == "square" else (1, 2, 3, 4, 5)
    x = sum(np.sin(h * ph + rng_phase.uniform(0, 6.28)) / h for h in harm)
    env = np.minimum(1, t / 0.008) * np.exp(-t / max(0.15, dur * 0.8)) * np.minimum(1, np.maximum(0, dur + 0.06 - t) / 0.05)
    return (x * env * 0.5).astype(np.float32)


def make_riser(rng, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    nz = signal.sosfilt(signal.butter(2, 2500, "hp", fs=SR, output="sos"), _noise(rng, n))
    sweep = np.sin(2 * np.pi * np.cumsum(250 * (14 ** u)) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(500 * (14 ** u)) / SR)
    x = (nz * 0.5 + sweep * 0.5) * (u ** 2.2)
    return (x * 0.7).astype(np.float32)


# ---------------------------------------------------------------------------------------------- mixing helpers
class Bus:
    def __init__(self, n):
        self.n = n
        self.a = None

    def put(self, t_start, sig, gain=1.0, pan=0.0):
        if self.a is None:
            self.a = np.zeros((2, self.n), dtype=np.float32)
        i = int(round(t_start * SR))
        sig = np.asarray(sig, dtype=np.float32)
        j = min(i + sig.shape[-1], self.n)
        if i < 0 or j <= i:
            return
        seg = sig[..., : j - i] * gain
        if seg.ndim == 2:
            self.a[:, i:j] += seg
        else:
            self.a[0, i:j] += seg * math.cos((pan + 1) * math.pi / 4)
            self.a[1, i:j] += seg * math.sin((pan + 1) * math.pi / 4)

    def arr(self):
        return self.a if self.a is not None else np.zeros((2, self.n), dtype=np.float32)


def rbj(kind, f0, gain_db, q=0.707):
    A = 10 ** (gain_db / 40)
    w0 = 2 * math.pi * f0 / SR
    al, c = math.sin(w0) / (2 * q), math.cos(w0)
    sa = 2 * math.sqrt(A) * al
    if kind == "peak":
        b = [1 + al * A, -2 * c, 1 - al * A]
        a = [1 + al / A, -2 * c, 1 - al / A]
    elif kind == "low":
        b = [A * ((A + 1) - (A - 1) * c + sa), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - sa)]
        a = [(A + 1) + (A - 1) * c + sa, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - sa]
    else:
        b = [A * ((A + 1) + (A - 1) * c + sa), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - sa)]
        a = [(A + 1) - (A - 1) * c + sa, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - sa]
    return np.array([b[0] / a[0], b[1] / a[0], b[2] / a[0], 1.0, a[1] / a[0], a[2] / a[0]])


def reverb_ir(rng, rt60, bright):
    n = int(rt60 * SR)
    t = np.arange(n) / SR
    ir = np.zeros((2, n))
    lp = signal.butter(1, bright, "lp", fs=SR, output="sos")
    for ch in range(2):
        nz = signal.sosfilt(lp, rng.standard_normal(n))
        ir[ch] = nz * np.exp(-6.9 * t / rt60)
    pre = int(0.015 * SR)
    ir = np.pad(ir, ((0, 0), (pre, 0)))
    return (ir / np.sqrt((ir ** 2).sum(axis=1, keepdims=True)) * 0.5).astype(np.float32)


def limiter(x, ceiling_db=-1.0, lookahead_ms=5.0):
    ceil = 10 ** (ceiling_db / 20)
    la = max(3, int(lookahead_ms * SR / 1000))
    peak = np.abs(x).max(axis=0)
    env = maximum_filter1d(peak, size=la * 2 + 1)
    gain = np.minimum(1.0, ceil / np.maximum(env, 1e-9))
    gain = uniform_filter1d(gain, size=la * 2 + 1)
    gain = np.minimum(gain, np.minimum(1.0, ceil / np.maximum(peak, 1e-9)))
    return np.clip(x * gain, -ceil, ceil)


# ---------------------------------------------------------------------------------------------- render
def mix_down(arr: dict, sidechain: float, rng) -> np.ndarray:
    """The realism layer: buses (name -> (2, n), the eight of render_track) to the finished mix. Ducks bass, pad and lead in
    ``arr`` in place when ``sidechain`` > 0. Also used by synth_hard."""
    n = arr["kick"].shape[1]
    if sidechain:
        env = np.abs(arr["kick"]).max(axis=0)
        env = uniform_filter1d(env, size=int(0.01 * SR))
        a = math.exp(-1 / (0.12 * SR))
        env = signal.lfilter([1 - a], [1, -a], env)
        duck = 1.0 - sidechain * np.clip(env / max(float(env.max()), 1e-6), 0, 1)
        for k in ("bass", "pad", "lead"):
            arr[k] = arr[k] * duck.astype(np.float32)
    gains = dict(kick=0.9, snare=0.6, hats=0.45, bass=0.7, pad=0.45, lead=0.32, vocal=0.9, fx=0.4)
    dry = sum(arr[k] * gains[k] for k in arr)
    send = arr["pad"] * 0.5 + arr["lead"] * 0.4 + arr["vocal"] * 0.35 + arr["snare"] * 0.15 + arr["fx"] * 0.3
    ir = reverb_ir(rng, float(rng.uniform(1.0, 2.2)), float(rng.uniform(3500, 7000)))
    wet = np.stack([signal.oaconvolve(send[c].astype(np.float32), ir[c])[:n] for c in range(2)])
    mix = (dry + wet * 0.5).astype(np.float64)
    sos = [signal.butter(2, 28, "hp", fs=SR, output="sos")]
    for kind, f0, lo, hi in (("low", 90, -2, 3), ("peak", 350, -3, 2), ("peak", 3000, -2, 2.5), ("high", 9000, -4, 3)):
        sos.append(rbj(kind, f0, float(rng.uniform(lo, hi)))[None, :])
    mix = signal.sosfilt(np.vstack(sos), mix, axis=1)
    mix += rng.standard_normal(mix.shape) * 10 ** (-72 / 20)                     # room tone
    rms = math.sqrt(float((mix ** 2).mean())) or 1.0
    mix = mix * (10 ** (-16 / 20) / rms)
    mix = limiter(mix, -1.0, 5.0).astype(np.float32)
    return mix


def render_track(plan: dict, tts: bool = True, want_stems: bool = False):
    """Render one planned track. Returns (audio float32 (2, n), truth dict, stems dict or None)."""
    rng = np.random.default_rng([plan["seed"], plan["index"], 2])
    style = STYLES[plan["style"]]
    pat = plan["pattern"]
    secs = plan["sections"]
    total_bars = plan["total_bars"]
    total_beats = total_bars * 4
    tl = Timeline(make_bpm_fn(plan["tempo"], total_beats), total_beats, plan["offset_s"])
    end_song = float(tl.time(total_beats))
    n = int((end_song + plan["tail_s"]) * SR)
    sw = plan["swing"]
    is_four = plan["rhythm"] == "four_on_floor"

    def bt(bar, step):
        b, s = divmod(step, 4)
        return tl.time(bar * 4 + b + swing_warp(s / 4.0, sw))

    # section lookup
    bar_sec, bar_in = [], []
    start_bar = []
    c = 0
    for si, s in enumerate(secs):
        start_bar.append(c)
        for k in range(s["bars"]):
            bar_sec.append(si)
            bar_in.append(k)
        c += s["bars"]
    sec_t = [(float(tl.time(start_bar[i] * 4)), float(tl.time((start_bar[i] + s["bars"]) * 4))) for i, s in enumerate(secs)]

    buses = {k: Bus(n) for k in ("kick", "snare", "hats", "bass", "pad", "lead", "vocal", "fx")}
    kick_cache: dict = {}

    def kick_for(tonic):                 # kicks are tuned to the tonic of the section, as a producer would
        if tonic not in kick_cache:
            kick_cache[tonic] = make_kick(style["kf0"], float(midi_hz(28 + ((tonic - 28) % 12))), style["kdec"])
        return kick_cache[tonic]
    snare_s = make_snare(rng, style["snare"])
    hat_c, hat_o = make_hat(rng, False, style["hat"]), make_hat(rng, True, style["hat"])
    crash = make_crash(rng)
    kicks, chords, fx_events = [], [], []
    pad_cache: dict = {}
    bpm_mean = total_beats * 60.0 / (end_song - plan["offset_s"])
    lead_rng = np.random.default_rng([plan["seed"], plan["index"], 3])
    lead_midi = 72
    prev_key = None

    for bar in range(total_bars):
        si = bar_sec[bar]
        sec = secs[si]
        lab, lv = sec["label"], LEVELS[sec["label"]]
        tonic, mode = sec["key_tonic"], sec["key_mode"]
        progs = MAJOR_PROGS if mode == "major" else MINOR_PROGS
        prog = MAQAM_PROG if mode.startswith("maqam") else progs["P"] if lab == "pre_chorus" else progs["A"] if lab in ("verse", "intro", "outro", "bridge") else progs["B"]
        if mode.startswith("maqam"):
            prog = MAQAM_PROG
        root, qual = prog[bar_in[bar] % 4]
        t0, t1 = float(tl.time(bar * 4)), float(tl.time(bar * 4 + 4))
        bar_dur = t1 - t0
        chords.append({"start_s": round(t0, 4), "end_s": round(t1, 4), "symbol": SHARP_NAMES[(tonic + root) % 12] + {"min": "m", "fifth": "5"}.get(qual, ""),
                       "root_pc": (tonic + root) % 12, "quality": qual})
        last_bar_of_sec = bar_in[bar] == sec["bars"] - 1
        # ----- drums
        for step in range(16):
            tt = bt(bar, step)
            if lv["kick"] and pat["low"][step] != ".":
                v = (1.0 if pat["low"][step] == "x" else 0.55) * min(1.0, lv["kick"])
                buses["kick"].put(tt, kick_for(tonic), v * 0.9)
                kicks.append({"time_s": round(float(tt), 5), "vel": round(v, 3)})
            if lv["snare"] and pat["mid"][step] != ".":
                v = (1.0 if pat["mid"][step] == "x" else 0.5) * min(1.0, lv["snare"])
                buses["snare"].put(tt, snare_s, v * 0.8, pan=0.05)
            if lv["hat"] and pat["high"][step] != ".":
                v = (0.9 if pat["high"][step] == "x" else 0.5) * lv["hat"]
                if step % 4 == 2 and is_four and pat["high"][step] == "x":
                    buses["hats"].put(tt, hat_o, v * 0.55, pan=0.25)
                else:
                    buses["hats"].put(tt, hat_c, v * (0.5 + 0.25 * rng.random()), pan=-0.2 if step % 2 else 0.2)
            # fill on the last bar of a verse / pre-chorus
            if lab in ("verse", "pre_chorus") and last_bar_of_sec and step >= 12 and lv["snare"]:
                buses["snare"].put(tt, snare_s, 0.35 + 0.1 * (step - 12), pan=0.05)
        if plan["genre"] == "trap" and lv["hat"] and bar_in[bar] % 2 == 1:      # hat rolls: 32nd notes on the last beat
            for k in range(8):
                buses["hats"].put(tl.time(bar * 4 + 3 + k / 8.0), hat_c, 0.25 + 0.05 * k, pan=0.15)
        # ----- bass
        if lv["bass"]:
            base = 28 + ((tonic + root - 28) % 12)
            steps = [s for s in range(16) if (pat["high"][s] == "x" and s % 4 == 2)] if is_four else [s for s in range(16) if pat["low"][s] != "."]
            if plan["rhythm"] == "sparse" or not steps:
                steps = [0]
            if style["bass"] == "wobble":
                steps = [0]
            for k, s in enumerate(steps):
                nxt = steps[k + 1] if k + 1 < len(steps) else 16
                dur = float(bt(bar, nxt) - bt(bar, s)) * (0.9 if is_four else 0.95)
                if style["bass"] in ("808", "log", "sine"):
                    dur = min(dur, bar_dur * 0.5)
                wob = (bpm_mean / 60.0 * 2) if style["bass"] == "wobble" else 0.0
                buses["bass"].put(bt(bar, s), bass_note(float(midi_hz(base)), dur, style["bass"], wob), 0.8 * lv["bass"])
        if lv["bass"] or lv["pad"]:      # tonic pedal: keeps the key audible whatever the chord (low, quiet)
            buses["bass"].put(t0, bass_note(float(midi_hz(36 + ((tonic - 36) % 12))), bar_dur, "sine"), 0.55)
        # ----- pad
        if lv["pad"]:
            rt = 55 + ((tonic + root - 55) % 12)
            midis = tuple(rt + iv for iv in TRIAD[qual]) + (60 + ((tonic - 60) % 12) - 12,)     # chord plus the tonic held underneath
            ck = (midis, round(bar_dur, 3))
            if ck not in pad_cache:
                pad_cache[ck] = pad_chord(midis, bar_dur, np.random.default_rng([plan["seed"], plan["index"], len(pad_cache)]))
            buses["pad"].put(t0, pad_cache[ck], 0.5 * lv["pad"])
        # ----- lead
        if lv["lead"]:
            maq = mode.startswith("maqam")
            scale = [(tonic + d) % 12 for d in SCALES[mode]] if not maq else None
            rhy = [(0, 2), (2, 2), (4, 2), (6, 2)] if lead_rng.random() < 0.5 else [(0, 3), (3, 1), (4, 2), (6, 2)]
            for k, (s8, ln) in enumerate(rhy):
                if lead_rng.random() < 0.2:
                    continue
                if maq:       # maqam degrees, quarter tones included, as fractional midi notes
                    cands = [12 * o + tonic + d for o in range(5, 8) for d in MAQAMS[mode[6:]] if 66 <= 12 * o + tonic + d <= 85]
                    if k == 0:
                        cands = [m for m in cands if (m - tonic) % 12 in (0, 7)]
                else:
                    cands = [m for m in range(66, 85) if m % 12 in scale]
                    if k == 0:
                        cands = [m for m in range(66, 85) if m % 12 in [(tonic + root + iv) % 12 for iv in TRIAD[qual]]]
                lead_midi = min(cands, key=lambda m: abs(m - lead_midi) + lead_rng.random() * 3)
                tt = bt(bar, s8 * 2)
                buses["lead"].put(tt, lead_note(float(midi_hz(lead_midi)), float(tl.time(bar * 4 + (s8 + ln) / 2) - tl.time(bar * 4 + s8 / 2)) * 0.9,
                                                style["lead"], lead_rng), 0.6 * lv["lead"], pan=0.2 * (1 if k % 2 else -1))
        # ----- section-edge fx
        if bar_in[bar] == 0 and lab in ("chorus", "drop") and bar > 0:
            buses["fx"].put(t0, crash, 0.5)
            if lab == "drop":
                buses["kick"].put(t0, kick_for(tonic), 1.0)
                fx_events.append({"kind": "impact", "time_s": round(t0, 4)})
        if lab == "build" and bar_in[bar] == 0:
            rd = sec_t[si][1] - sec_t[si][0]
            buses["fx"].put(t0, make_riser(rng, rd + 0.05), 0.6)
            fx_events.append({"kind": "riser", "time_s": round(t0, 4), "end_s": round(sec_t[si][1], 4)})
        if lab == "build":
            # snare roll in the last 4 bars of the build: 1, 2, 4, 8 hits per beat, louder each bar (fewer bars: last bars only)
            from_end = sec["bars"] - 1 - bar_in[bar]
            if from_end < 4:
                per_beat = [8, 4, 2, 1][from_end]
                nbeat = 4 * per_beat
                for k in range(nbeat):
                    frac = (4 - from_end - 1 + k / nbeat) / 4.0
                    buses["snare"].put(tl.time(bar * 4 + k / per_beat), snare_s, 0.25 + 0.65 * frac, pan=0.0)
                if from_end == 3:
                    fx_events.append({"kind": "snare_roll", "time_s": round(t0, 4), "end_s": round(sec_t[si][1], 4)})

    # ----- vocals (planted words)
    words_truth = []
    if plan["words"] and tts:
        slots = []
        for bar in range(total_bars):
            lab = secs[bar_sec[bar]]["label"]
            if lab in VOCAL_SECTIONS and LEVELS[lab]["vocal"]:
                for b in (0, 2):
                    slots.append((bar, b, lab))
        wi, last_end = 0, -1.0
        vrng = np.random.default_rng([plan["seed"], plan["index"], 4])
        for bar, b, lab in slots:
            if wi >= len(plan["words"]):
                break
            w = plan["words"][wi]
            x = tts_word(w["word"], w["speed"], w["pitch"])
            st = float(tl.time(bar * 4 + b))
            if st < last_end + 0.12:
                continue
            if st + len(x) / SR > end_song:
                break
            buses["vocal"].put(st, x, 0.9 * LEVELS[lab]["vocal"], pan=float(vrng.uniform(-0.15, 0.15)))
            words_truth.append({"word": w["word"], "start_s": round(st, 4), "end_s": round(st + len(x) / SR, 4),
                                "explicit": w["explicit"], "category": w["category"], "section": lab})
            last_end = st + len(x) / SR
            wi += 1

    arr = {k: b.arr() for k, b in buses.items()}
    mix = mix_down(arr, style["sidechain"], rng)
    stems = {k: v for k, v in arr.items()} if want_stems else None

    # ----- truth
    nb = int(total_beats)
    beat_times = tl.time(np.arange(nb + 1))
    beats = [{"time_s": round(float(t), 5), "beat_in_bar": int(i % 4 + 1)} for i, t in enumerate(beat_times[:-1])]
    bpm_curve = [{"time_s": round(float(tl.time(b)), 3), "bpm": round(float(tl.bpm_at(b + 0.5)), 3)} for b in range(0, nb, 4)]
    kind = plan["tempo"]["kind"]
    label_bpm = round(bpm_mean, 3) if kind in ("constant", "rubato") else None
    section_keys, sections = [], []
    for i, s in enumerate(secs):
        sections.append({"start_s": round(sec_t[i][0], 4), "end_s": round(sec_t[i][1], 4), "label": s["label"], "bars": s["bars"], "start_bar": start_bar[i] + 1})
        section_keys.append({"start_s": round(sec_t[i][0], 4), "end_s": round(sec_t[i][1], 4),
                             "key": None if plan["maqam"] else key_name(s["key_tonic"], s["key_mode"])})
    merged = []
    for sk in section_keys:
        if merged and merged[-1]["key"] == sk["key"]:
            merged[-1]["end_s"] = sk["end_s"]
        else:
            merged.append(dict(sk))
    modulating = len(merged) > 1
    truth = {
        "schema": SCHEMA, "id": plan["id"], "seed": plan["seed"], "group": plan["group"], "genre": plan["genre"],
        "family": plan["family"], "rhythm": plan["rhythm"], "sample_rate": SR, "duration_s": round(n / SR, 4),
        "song_end_s": round(end_song, 4), "time_signature": [4, 4], "bar1_s": round(float(tl.time(0)), 4),
        "bpm": label_bpm, "bpm_kind": kind, "bpm_curve": bpm_curve, "tempo": plan["tempo"], "swing": sw,
        "half_time_prone": plan["half_time_prone"], "bpm_alt": round(bpm_mean / 2, 3) if plan["half_time_prone"] else None,
        "key": None if (modulating or plan["maqam"]) else merged[0]["key"], "modulating": modulating, "section_keys": merged,
        "key_out_of_scope": bool(plan["maqam"]), "maqam": plan["maqam"], "tonic_pc": secs[0]["key_tonic"] % 12,
        "sections": sections, "beats": beats, "kicks": kicks, "chords": chords, "fx": fx_events, "words": words_truth,
        "pattern": {"low": pat["low"], "mid": pat["mid"], "high": pat["high"]},
        "notes": _notes(plan, kind, modulating),
    }
    return mix, truth, stems


def _notes(plan, kind, modulating) -> str:
    n = []
    if kind == "ramp":
        n.append(f"tempo ramp {plan['tempo']['from']}->{plan['tempo']['to']} BPM, no single BPM")
    if kind == "step":
        n.append("tempo steps " + ">".join(str(s[1]) for s in plan["tempo"]["steps"]) + ", no single BPM")
    if kind == "rubato":
        n.append(f"rubato +-{plan['tempo']['amp'] * 100:.1f}% around {plan['tempo']['bpm']}, bpm is the mean")
    if plan["half_time_prone"]:
        n.append("half-time feel: snare on 3; labelled BPM is the grid tempo, half is also plausible")
    if plan["swing"] != 0.5:
        n.append(f"swing {plan['swing']}")
    if modulating:
        n.append("modulates; key is per section")
    if plan["maqam"]:
        n.append(f"key_out_of_scope: maqam {plan['maqam']} on {NOTE_NAMES[plan['sections'][0]['key_tonic'] % 12]}, "
                 + ("quarter tones" if any(d % 1 for d in MAQAMS[plan['maqam']]) else "12-tone scale, not major or minor"))
    return "; ".join(n)


# ---------------------------------------------------------------------------------------------- labels
def write_jams(path: Path, truth: dict):
    d = truth["duration_s"]

    def ann(ns, data):
        return {"namespace": ns, "data": data, "annotation_metadata": {"curator": {"name": "synth_testset", "email": ""},
                "annotator": {}, "version": SCHEMA, "corpus": "synthetic", "annotation_tools": "", "annotation_rules": "",
                "validation": "", "data_source": "generated"}, "sandbox": {}, "time": 0.0, "duration": d}
    anns = []
    if truth["bpm"]:
        anns.append(ann("tempo", [{"time": 0.0, "duration": d, "value": truth["bpm"], "confidence": 1.0}]))
    if not truth["key_out_of_scope"]:
        anns.append(ann("key_mode", [{"time": s["start_s"] if i else 0.0, "duration": round(s["end_s"] - (s["start_s"] if i else 0.0), 4),
                                      "value": s["key"].replace(" ", ":", 1), "confidence": 1.0}
                                     for i, s in enumerate(truth["section_keys"])]))
    anns.append(ann("beat", [{"time": b["time_s"], "duration": 0.0, "value": b["beat_in_bar"], "confidence": 1.0} for b in truth["beats"]]))
    anns.append(ann("segment_open", [{"time": s["start_s"], "duration": round(s["end_s"] - s["start_s"], 4), "value": s["label"], "confidence": 1.0}
                                     for s in truth["sections"]]))
    doc = {"file_metadata": {"title": f"synthetic {truth['id']} ({truth['genre']})", "artist": "synth_testset", "release": "", "duration": d,
                             "identifiers": {}, "jams_version": "0.3.4"}, "annotations": anns, "sandbox": {}}
    path.write_text(json.dumps(doc), encoding="utf-8")


def write_labels(labels_dir: Path, truths: list[dict]):
    labels_dir.mkdir(parents=True, exist_ok=True)
    (labels_dir / "lyrics").mkdir(exist_ok=True)

    def w(name, header, rows):
        with (labels_dir / name).open("w", newline="", encoding="utf-8") as fh:
            cw = csv.writer(fh)
            cw.writerow(header)
            cw.writerows(rows)
    w("tracks.csv", ["track_id", "bpm", "bar1_s", "key", "genre", "notes"],
      [[t["id"], t["bpm"] if t["bpm"] else "", t["bar1_s"], t["key"] or "", t["family"], t["notes"]] for t in truths])
    w("sections.csv", ["track_id", "start_s", "label"], [[t["id"], s["start_s"], s["label"]] for t in truths for s in t["sections"]])
    w("explicit.csv", ["track_id", "start_s", "end_s", "word"],
      [[t["id"], x["start_s"], x["end_s"], x["word"]] for t in truths for x in t["words"] if x["explicit"]])
    w("beats.csv", ["track_id", "time_s", "kind"],
      [[t["id"], b["time_s"], "downbeat" if b["beat_in_bar"] == 1 else "beat"] for t in truths for b in t["beats"]])
    for t in truths:
        if t["words"]:
            (labels_dir / "lyrics" / f"{t['id']}.txt").write_text(" ".join(x["word"] for x in t["words"]) + "\n", encoding="utf-8")


def _build_one(args):
    plan, out = args
    audio, truth, _ = render_track(plan, tts=True)
    sf.write(str(Path(out) / "audio" / f"{plan['id']}.wav"), audio.T, SR, subtype="PCM_16")
    return truth


def generate(out_dir, n=120, seed=20261203, ci=False, words=None, wordlist=None, min_dur=60.0, max_dur=120.0, jobs=2, log=print) -> dict:
    out = Path(out_dir)
    root = Path(__file__).resolve().parents[2]
    if out.resolve() == root or root in out.resolve().parents:
        raise SystemExit("--out must be outside the git repository (audio is never committed)")
    rules = load_rules()
    if ci:
        n, min_dur, max_dur = min(n, 6), 10.0, 20.0
    for sub in ("audio", "labels", "jams", "truth"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    tts = tts_info()
    wl_path = Path(wordlist) if wordlist else DEFAULT_WORDLIST
    n_words = words if words is not None else (2 if ci else 20)
    terms = []
    if n_words and tts and wl_path.exists():
        terms = read_wordlist(wl_path)
    if n_words and not terms:
        log(f"words skipped: need espeak-ng and a word list ({wl_path}); tts={'yes' if tts else 'no'}")
        n_words = 0
    recipes = make_recipes(n, rules, seed, ci)
    # which tracks carry words: spread evenly, skip half-time group (keeps their drums bare)
    elig = [r["index"] for r in recipes if r["group"] != "halftime"]
    chosen = set(elig[int(i)] for i in np.linspace(0, len(elig) - 1, n_words)) if n_words else set()
    explicit_pool = terms
    sample_rate_defaults = {"speed": (130, 160), "pitch": (30, 60)}

    def word_seq(rng):
        seq = []
        picks = [explicit_pool[int(i)] for i in rng.choice(len(explicit_pool), size=min(3, len(explicit_pool)), replace=False)]
        neutral = [NEUTRAL_WORDS[int(i)] for i in rng.choice(len(NEUTRAL_WORDS), size=8, replace=False)]
        order = list(neutral)
        for k, p in enumerate(picks):
            order.insert(2 + k * 3, p)
        for w in order:
            ex = isinstance(w, dict)
            seq.append({"word": w["term"] if ex else w, "explicit": ex, "category": w["category"] if ex else None,
                        "speed": int(rng.integers(*sample_rate_defaults["speed"])), "pitch": int(rng.integers(*sample_rate_defaults["pitch"]))})
        return seq
    opts = dict(seed=seed, ci=ci, min_dur=min_dur, max_dur=max_dur, word_seq=word_seq if n_words else None)
    plans = []
    for r in recipes:
        r = dict(r, words=r["index"] in chosen)
        plans.append(plan_track(r, rules, opts))
    jobs_args = [(p, str(out)) for p in plans]
    if jobs > 1 and len(plans) > 1:
        with ProcessPoolExecutor(max_workers=jobs) as ex:
            truths = list(ex.map(_build_one, jobs_args))
    else:
        truths = [_build_one(a) for a in jobs_args]
    for t in truths:
        (out / "truth" / f"{t['id']}.json").write_text(json.dumps(t), encoding="utf-8")
        write_jams(out / "jams" / f"{t['id']}.jams", t)
    write_labels(out / "labels", truths)
    manifest = {"schema": SCHEMA, "seed": seed, "n": len(truths), "ci": ci, "min_dur_s": min_dur, "max_dur_s": max_dur,
                "wordlist": str(wl_path) if terms else None, "tts": tts if terms else None, "sample_rate": SR,
                "numpy": np.__version__,
                "tracks": [{"id": t["id"], "group": t["group"], "genre": t["genre"], "bpm": t["bpm"], "bpm_kind": t["bpm_kind"],
                            "key": t["key"], "modulating": t["modulating"], "duration_s": t["duration_s"], "words": len(t["words"]),
                            "audio_sha256": hashlib.sha256((out / "audio" / f"{t['id']}.wav").read_bytes()).hexdigest()} for t in truths],
                "limits": __doc__.split("What this is not:")[1].strip()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    log(f"wrote {len(truths)} tracks to {out}")
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True, help="output directory, outside the git repository")
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--ci", action="store_true", help="6 short tracks (10-20 s) for tests")
    ap.add_argument("--words", type=int, default=None, help="tracks with planted TTS words (default 20; 2 in --ci; 0 = none)")
    ap.add_argument("--wordlist", default=None, help=f"PR-8 word list file (default {DEFAULT_WORDLIST.relative_to(ROOT)})")
    ap.add_argument("--min-dur", type=float, default=60.0)
    ap.add_argument("--max-dur", type=float, default=120.0)
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args(argv)
    generate(a.out, a.n, a.seed, a.ci, a.words, a.wordlist, a.min_dur, a.max_dur, a.jobs)


if __name__ == "__main__":
    main()
