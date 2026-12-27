"""A finished groove file against ONE straight grid, by two readings that do not share a method (DJAI-523).

    PYTHONPATH=src python tools/qa/grid_proof.py BUILD_DIR [BUILD_DIR ...] [--originals DIR]

``BUILD_DIR`` holds the MP3 and ``<NN>_qa.json`` of ``groove_build.build_song``. The grid is what a DJ program would draw
from the file's facts: beat 1 at ``beat1_s``, one beat every 60 / bpm.

1. Drums: the attack STARTS in the finished file, low band (kick) and high band (hat) apart, each with the bias this
   reading has on synthetic hits taken off. Median and spread per sixth, the share within 25 ms of a line, and the share
   of grid beats that have an attack at all. This reading alone judges the grid's offset.
2. Tracker: beat_this hears every beat. Its offsets and the bar starts not on a "1" are printed as they are. It can be
   late or early by a constant on a song, so where drums exist its lateness against their attacks is measured and taken off
   before it may speak for a stretch without drums. The builder's own ``tracker_offset_ms`` is not used: the builder
   would be vouching for itself.

GRID OK: the drum attacks hold in every sixth that has them, and every stretch without them ("not provable by drums",
named in seconds) has the tracker on the grid; near silence is named and not judged. GRID OFF: every band with hits
there is off. NOT PROVEN: anything else, so also one band off while the other is on. Attacks that scatter around the
lines (voices, chords) count as no hits. Both readings are always printed. ``--originals`` adds ``DIR/<NN>.mp3`` against the best single tempo through its beats.

Limits: all thresholds are judgement, not probabilities. The drums are read from the full mix, so a sharp bass note or a
consonant can be taken for a hit. A grid off by a whole beat or a sixteenth of a steady hat pattern is not seen here (see
``bar_proof.py``). beat_this answers in steps of 20 ms and also helped to build the file. This is not rekordbox, which
was not run.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, find_peaks, sosfiltfilt

SR = 44100
NEAR_MS, SIXTHS = 35.0, 6                       # the tracker
MIN_NEAR, MAX_SPREAD_MS, MAX_OFFSET_MS = 0.97, 15.0, 15.0     # judgement, set on two songs and synthetic beats
KINDS = {"kick": ("low", 150, 0.012), "hat": ("high", 3000, 0.003)}       # filter, corner Hz, peak hold s
HIT_REACH_S, HIT_REACH_BEATS = 0.12, 0.2        # an attack this near a line belongs to that beat
HIT_NEAR_MS, MIN_HIT_SHARE = 25.0, 0.6          # a sixth holds: median within MAX_OFFSET_MS, this share within 25 ms
MIN_HITS = 8                                    # fewer attacks in a sixth say nothing
GAP_BEATS = 8                                   # beats without an attack that make a stretch "not provable by drums"
BLOCK_BEATS, BLOCK_HITS, BLOCK_OFF_MS = 32, 12, 25.0      # 8 bars this far off are off, whatever the sixth says
MIN_DRUMMED = 0.33                              # less of the song with drum hits than this proves nothing
SCATTER_BEATS, SCATTER_MS = 16, 35.0            # attacks spread wider than this are not a beat (voices, chords)
QUIET_DB = -20.0                                # a stretch this far under the whole file has nothing to prove


# ------------------------------------------------------------------ attacks
def attack_starts(x: np.ndarray, kind: str, sr: int = SR) -> np.ndarray:
    """Start (20 % of the way up) of every clear attack of one band, in seconds, without the bias correction."""
    band, corner, hold = KINDS[kind]
    y = np.abs(sosfiltfilt(butter(4, corner, band, fs=sr, output="sos"), x.astype(float)))
    width = int(sr * hold)
    env = uniform_filter1d(maximum_filter1d(y, width), int(sr * 0.002))     # a centred peak hold opens half early
    if not len(env) or env.max() <= 0:
        return np.zeros(0)
    peaks, _ = find_peaks(env, height=0.3 * np.percentile(env, 99.5), distance=int(sr * 0.12))
    out = []
    for p in peaks:
        a = max(p - int(sr * 0.08), 0)
        part = env[a:p + 1]
        base = part.min()
        below = np.flatnonzero(part < base + 0.2 * (env[p] - base))
        if env[p] - base >= 0.5 * env[p] and len(below):        # else: no clear onset (a sustained bass note)
            out.append((a + below[-1] + width // 2) / sr)
    return np.array(out)


@lru_cache
def bias(kind: str) -> float:
    """Seconds this reading is off on synthetic hits whose start is known."""
    x, truth, rng = np.zeros(SR * 12), np.arange(1.0, 11.0, 0.5), np.random.default_rng(0)
    n = np.arange(int(SR * 0.2)) / SR
    for t in truth:
        hit = np.sin(2 * np.pi * 55 * n) * np.exp(-n / 0.08) if kind == "kick" else rng.standard_normal(len(n)) * np.exp(-n / 0.02)
        x[int(t * SR):int(t * SR) + len(n)] += hit
    got = attack_starts(x, kind)
    return float(np.median([g - truth[np.argmin(abs(truth - g))] for g in got]))


def drum_attacks(x: np.ndarray) -> dict[str, np.ndarray]:
    return {kind: attack_starts(x, kind) - bias(kind) for kind in KINDS}


def on_lines(starts: np.ndarray, bpm: float, beat1_s: float, duration: float) -> tuple[np.ndarray, np.ndarray]:
    """Per grid beat the offset (ms) of the attack nearest its line; ``nan`` without one. Returns (line times, offsets)."""
    per = 60.0 / bpm
    lines = beat1_s + per * np.arange(int(max(duration - beat1_s, 0) / per) + 1)
    off = np.full(len(lines), np.nan)
    reach = min(HIT_REACH_S, HIT_REACH_BEATS * per)
    for i, t in enumerate(lines):
        d = starts[np.abs(starts - t) <= reach] - t
        if len(d):
            off[i] = 1000 * d[np.argmin(np.abs(d))]
    return lines, off


def clear(off: np.ndarray) -> np.ndarray:
    """``off`` without the 4-bar windows whose attacks agree with no line: they are not drum hits keeping time."""
    out = off.copy()
    for a in range(0, len(out), SCATTER_BEATS):
        v = out[a:a + SCATTER_BEATS]
        v = v[~np.isnan(v)]
        if len(v) >= 4 and np.subtract(*np.percentile(v, [75, 25])) > SCATTER_MS:
            out[a:a + SCATTER_BEATS] = np.nan
    return out


def stats(off: np.ndarray) -> tuple[int, float | None, float | None, float | None]:
    """``(hits, median ms, interquartile spread ms, share within 25 ms)``."""
    v = off[~np.isnan(off)]
    if not len(v):
        return 0, None, None, None
    q1, med, q3 = np.percentile(v, [25, 50, 75])
    return len(v), float(med), float(q3 - q1), float(np.mean(np.abs(v) <= HIT_NEAR_MS))


def holds(part: np.ndarray, hits: int, limit: float, share_floor: float) -> bool | None:
    """Do the attacks of one band in one part keep the grid? ``None``: too few to say."""
    n, med, _, share = stats(part)
    return None if n < hits else abs(med) <= limit and share >= share_floor


def drum_reading(attacks: dict, bpm: float, beat1_s: float, duration: float) -> dict:
    """Both bands against the grid: per sixth and per 8 bars, what is off, where the bands disagree, and where neither
    has hits. A part is off when every band with enough hits there is off; one band off and the other on is a
    disagreement, never a pass."""
    per = 60.0 / bpm
    out = {"kinds": {}, "off": [], "split": []}
    for kind, starts in attacks.items():
        lines, raw = on_lines(starts, bpm, beat1_s, duration)
        off = clear(raw)
        out["kinds"][kind] = {"all": stats(off), "sixths": [stats(p) for p in np.array_split(off, SIXTHS)], "offsets": off}
    offs = {kind: k["offsets"] for kind, k in out["kinds"].items()}
    seen = np.any([~np.isnan(o) for o in offs.values()], axis=0)
    parts = [(f"sixth {i + 1}", idx, MIN_HITS, MAX_OFFSET_MS, MIN_HIT_SHARE)
             for i, idx in enumerate(np.array_split(np.arange(len(seen)), SIXTHS))]
    parts += [(f"{lines[a]:.0f}-{min(lines[a] + BLOCK_BEATS * per, duration):.0f} s",
               np.arange(a, min(a + BLOCK_BEATS, len(seen))), BLOCK_HITS, BLOCK_OFF_MS, 0.0)
              for a in range(0, len(seen), BLOCK_BEATS)]
    for where, idx, hits, limit, floor in parts:
        got = {kind: holds(o[idx], hits, limit, floor) for kind, o in offs.items()}
        bad = [f"{kind} {where}: median {stats(offs[kind][idx])[1]:+.1f} ms, {stats(offs[kind][idx])[3]:.0%} within "
               f"{HIT_NEAR_MS:g}" for kind, ok in got.items() if ok is False]
        if bad:
            out["split" if True in got.values() else "off"] += bad
    # kicks that sit between the lines: half a beat off (hats on eighths cannot tell)
    kicks = attacks["kick"]
    place = ((kicks - beat1_s) / per) % 1
    reach = HIT_NEAR_MS / 1000 / per
    at_line, at_half = int(np.sum(np.minimum(place, 1 - place) <= reach)), int(np.sum(np.abs(place - 0.5) <= reach))
    if at_half >= MIN_HITS and at_half > 2 * at_line:
        out["off"].append(f"kicks sit half a beat off: {at_half} between the lines, {at_line} on them")
    gaps, start = [], None
    for i, hit in enumerate(np.r_[seen, True]):
        if not hit and start is None:
            start = i
        elif hit and start is not None:
            if i - start >= GAP_BEATS:
                gaps.append((float(lines[start]), float(min(lines[start] + (i - start) * per, duration))))
            start = None
    out.update(gaps=gaps, drummed=float(np.mean(seen)) if len(seen) else 0.0)
    return out


# ------------------------------------------------------------------ tracker
def against_grid(beats, downbeats, bpm: float, beat1_s: float) -> dict:
    """Offsets of heard ``beats`` from the grid, in ms, and the ``downbeats`` that are not on a bar line."""
    beats, downbeats, per = np.asarray(beats, float), np.asarray(downbeats, float), 60.0 / bpm
    place = (beats - beat1_s) / per
    off = (place - np.round(place)) * per * 1000
    parts = [float(np.median(x)) for x in np.array_split(off, SIXTHS)]
    bars = np.round((downbeats - beat1_s) / per).astype(int)
    wrong = [(int(b // 4) + 1, int(b % 4) + 1) for b in bars if b % 4]
    near = float(np.mean(np.abs(off) <= NEAR_MS))
    spread, centre = max(parts) - min(parts), float(np.median(off))
    return {"beats": len(beats), "near": near, "offset_ms": centre, "parts_ms": parts, "spread_ms": spread,
            "bars_on_1": 1 - len(wrong) / max(len(bars), 1), "wrong_bars": wrong,
            "ok": near >= MIN_NEAR and spread <= MAX_SPREAD_MS and abs(centre) <= MAX_OFFSET_MS}


def lateness_ms(beats, attacks: dict, bpm: float) -> float | None:
    """How late the tracker answers on this song: median of (heard beat minus the drum attack at it). Hats and kicks
    together; ``None`` with too few pairs."""
    all_hits = np.sort(np.concatenate(list(attacks.values())))
    reach = min(HIT_REACH_S, HIT_REACH_BEATS * 60 / bpm)
    d = []
    for b in np.asarray(beats, float):
        near = all_hits[np.abs(all_hits - b) <= reach]
        if len(near):
            d.append(b - near[np.argmin(np.abs(near - b))])
    return float(1000 * np.median(d)) if len(d) >= MIN_HITS else None


def gap_agreement(beats, gaps: list, bpm: float, beat1_s: float, late_ms: float) -> list[dict]:
    """The tracker, its lateness taken off, in every stretch the drums cannot prove."""
    beats, per, out = np.asarray(beats, float), 60.0 / bpm, []
    for a, b in gaps:
        t = beats[(beats >= a) & (beats < b)] - late_ms / 1000
        place = (t - beat1_s) / per
        off = (place - np.round(place)) * per * 1000
        heard = len(t) >= 0.5 * (b - a) / per
        near = float(np.mean(np.abs(off) <= NEAR_MS)) if len(t) else 0.0
        out.append({"from_s": a, "to_s": b, "beats": len(t), "near": near,
                    "median_ms": float(np.median(off)) if len(t) else None,
                    "ok": heard and near >= MIN_NEAR and abs(float(np.median(off))) <= MAX_OFFSET_MS})
    return out


def judge(beats, downbeats, attacks: dict, bpm: float, beat1_s: float, duration: float, quiet=None) -> dict:
    """The verdict and both readings. ``quiet(from_s, to_s)`` says that a stretch is near silence."""
    tracker = against_grid(beats, downbeats, bpm, beat1_s)
    drums = drum_reading(attacks, bpm, beat1_s, duration)
    late = lateness_ms(beats, attacks, bpm)
    silent = [g for g in drums["gaps"] if quiet and quiet(*g)]
    gaps = gap_agreement(beats, [g for g in drums["gaps"] if g not in silent], bpm, beat1_s, late or 0.0)
    why = []
    if drums["off"]:
        verdict, why = "GRID OFF", drums["off"]
    else:
        if drums["drummed"] < MIN_DRUMMED:
            why.append(f"drum hits on only {drums['drummed']:.0%} of the beats")
        why += [f"kick and hat disagree: {s}" for s in drums["split"]]
        why += [f"tracker does not agree at {g['from_s']:.0f}-{g['to_s']:.0f} s" for g in gaps if not g["ok"]]
        verdict = "NOT PROVEN" if why else "GRID OK"
        if not why and not tracker["ok"]:        # an OK the other reading does not share says so
            why = [f"by the drum attacks; the tracker differs: {tracker['near']:.1%} within {NEAR_MS:g} ms, "
                   f"offset {tracker['offset_ms']:+.1f} ms, sixths {tracker['spread_ms']:.0f} ms apart"]
    return {"verdict": verdict, "why": why, "drums": drums, "tracker": tracker, "late_ms": late, "gaps": gaps, "silent": silent}


def best_grid(beats) -> tuple[float, float]:
    """``(bpm, beat1_s)`` of the one tempo, whole or not, the beats fit best."""
    beats = np.asarray(beats, float)
    near = 60 / np.median(np.diff(beats))
    turn = lambda t: np.mean(np.exp(2j * np.pi * beats * t / 60))
    coarse = max(np.arange(near * .93, near * 1.07, .05), key=lambda t: abs(turn(t)))
    bpm = float(max(np.arange(coarse - .06, coarse + .06, .001), key=lambda t: abs(turn(t))))
    if abs(bpm - round(bpm)) <= .01:
        bpm = float(round(bpm))
    return round(bpm, 3), float(np.angle(turn(bpm)) / (2 * np.pi) * 60 / bpm)


# ------------------------------------------------------------------ report
def _ms(v: float | None) -> str:
    return "-" if v is None else f"{v:+.1f}"


def line(name: str, bpm: float, r: dict) -> str:
    m, d = r["tracker"], r["drums"]
    out = [f"{name} {r['verdict']} {bpm:g} BPM" + (f" ({'; '.join(r['why'])})" if r["why"] else "")]
    for kind, k in d["kinds"].items():
        n, med, spread, share = k["all"]
        six = ", ".join(f"{_ms(s[1])}/{'-' if s[2] is None else round(s[2], 1)} ({s[0]})" for s in k["sixths"])
        out.append(f"   {kind}: {n} hits, median {_ms(med)} ms, spread {'-' if spread is None else round(spread, 1)}, "
                   f"{'-' if share is None else f'{share:.0%}'} within {HIT_NEAR_MS:g} ms; per sixth median/spread (hits) {six}")
    out.append(f"   beats with a drum hit {d['drummed']:.0%}; not provable by drums (s): "
               + (", ".join(f"{g['from_s']:.0f}-{g['to_s']:.0f} (tracker {g['beats']} beats, {g['near']:.0%} near, "
                            f"{_ms(g['median_ms'])} ms{'' if g['ok'] else ', NOT AGREED'})" for g in r["gaps"]) or "none")
               + (f"; near silence: {', '.join(f'{a:.0f}-{b:.0f}' for a, b in r['silent'])}" if r["silent"] else ""))
    out.append(f"   tracker: {m['beats']} beats, {m['near']:.1%} within {NEAR_MS:g} ms, offset {m['offset_ms']:+.1f} ms, per sixth "
               f"{[round(p, 1) for p in m['parts_ms']]}, late against the drum attacks by {_ms(r['late_ms'])} ms, bars on 1 "
               f"{m['bars_on_1']:.0%}" + (f", others (bar, beat) {m['wrong_bars'][:12]}" if m["wrong_bars"] else ""))
    return "\n".join(out)


def build_checks(checks: list[dict]) -> str:
    """The build's own checks that did not pass, the ones it could not judge named apart: not judged is not failed."""
    unjudged = [c["name"] for c in checks if not c.get("judged", True)]
    failed = [c["name"] for c in checks if c.get("judged", True) and not c.get("passed")]
    return f"   failed build checks {failed}, not judged {unjudged}"


def load(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def quiet_in(x: np.ndarray):
    """``quiet(from_s, to_s)`` for one file."""
    level = lambda v: float(np.sqrt(np.mean(np.square(v, dtype=float)) + 1e-20))
    whole = level(x)
    return lambda a, b: 20 * np.log10(level(x[int(a * SR):int(b * SR)]) / whole) < QUIET_DB


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("builds", nargs="+", type=Path)
    ap.add_argument("--originals", type=Path)
    args = ap.parse_args()
    from beat_this.inference import File2Beats      # deferred: torch
    hear = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    for d in args.builds:
        rep = json.loads(next(d.glob("*_qa.json")).read_text(encoding="utf-8"))
        name = d.name
        if rep["status"] == "refused":
            print(name, "REFUSED", rep["reason"])
            continue
        mp3 = next(d.glob("*.mp3"))
        x = load(mp3)
        r = judge(*hear(str(mp3)), drum_attacks(x), rep["bpm"], rep["beat1_s"], len(x) / SR, quiet_in(x))
        print(line(name, rep["bpm"], r) + "\n" + build_checks(rep["checks"]), flush=True)
        if args.originals:
            beats, downs = hear(str(args.originals / f"{name}.mp3"))
            bpm, first = best_grid(beats)
            o = against_grid(beats, downs, bpm, first)
            native = (rep.get("one_tempo") or {}).get("native_bpm")
            print(f"   original: best single tempo {bpm:g} BPM (the build read {native}), {o['near']:.1%} within {NEAR_MS:g} ms, "
                  f"per sixth {[round(p, 1) for p in o['parts_ms']]}", flush=True)


if __name__ == "__main__":
    main()
