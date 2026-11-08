"""Critic 8 -- generated bridges (DJAI-091): does the bridge play what the plan says?

A bridge has no song in it and its tempo moves on purpose, so the song checks can't
judge it: ``Timeline`` gives its seam no overlap bars, ``beats`` leaves its bars out of
the song's own tempo changes, and this critic reads every ``report["bridges"]`` row.

* **Planned vs measured BPM per bar**: the 2-9 kHz attack envelope of the mix is matched against
  the bar's own drum pattern (``bridge.STYLES``, hits weighted by gain) with the bar
  stretched +-15 % and shifted +-40 ms; the best stretch gives the bar's played tempo.
  More than 2 % off the plan on any bar is reported (0.3 -> 0.8 at 6 %); 2 % is about 4x
  the method's resolution and the low end of the tempo JND. The kit is written on the
  plan's frames, so this catches a render that moved it, not a badly chosen ramp. A ramp
  bar's hits follow the plan's beat-by-beat acceleration; every bar also matches the next
  bar's one, and the last bar leaves out its last two beats (the fill's hits), so it is held
  by the drop itself. A bar whose match stays under peak / mean 2.5 reads as unmeasured
  (``measured_bpm`` None), not as off. Confidence from the match's peak / mean.
* **Kit vs riff**: harmonic-percussive separation (``librosa`` HPSS, full band) over the
  bars with a riff, without the fill: harmonic minus percussive level. A blunt reading,
  not the real ratio. Tonal kicks and congas read as harmonic: at the planned -2 dB the
  synth kit with a chord reads about +1, the library kits in bridge_test +6..+13, and a
  drive kit reads about -5 with no riff at all. So it only says the riff is gone (< 0 dB;
  0.3 -> 0.7 at -4) or the kit is (> 18 dB; 0.3 -> 0.7 at 24), and congas hide a missing
  riff (perc reads about 0 with none). Confidence 0.5, thresholds not listening-tested.
* **Level across the drop**: K-weighted loudness of the bridge's last two bars vs the
  same length after the handover. Next song > 1.5 LU under the bridge: the drop deflates
  (``loudness.SEAM_LU``, 0.3 -> 0.9 at 5 LU). Over it by > 6 LU: it jumps out (0.3 -> 0.7
  at 10 LU); a drop is meant to hit harder, so the upward limit is wider.

* **Is it music at all** (the owner, 5 Nov 2026, on 35 -> 33: "horrible. instrumental with instrumental, extremely
  random"). The tempo and balance above all passed on that bridge, so they can't say this.
  - *Foreign kit* (``bridge_foreign_kit``, from the report): a generated kit plays neither song's drums, and it
    carries the bars where the tempo moves. No threshold, it is true of every bridge ``bridge.py`` can build
    today; it blocks until one is heard and liked. That is one verdict on one bridge, so provisional.
  - *Key jump* (``bridge_riff_clash``): the key each riff measures (HPSS harmonic part, ``key_of``), first
    section vs last, ``KEY_JUMP`` or more Camelot steps apart (0.3 -> 0.7 at 6). The riffs never sound together
    by construction, and chroma cross-dissonance of one against the other read nothing (-0.004, under the blends'
    range), so what this catches is one key swapped for another with no idea leading between: 35 -> 33 measured
    F# minor to G minor, 5 steps. A bar or two of riff is a weak key estimate, and only that one bridge has a
    verdict, so this says "unrelated", never "good".

Silence inside a bridge stays with ``loudness`` (``dead_air`` on the mix), where a bridge
with sound is not dead air even though no deck plays.
"""
from __future__ import annotations

import numpy as np

from .common import ENV_RATE, SR, Finding, camelot_distance, chroma, db, key_of, prominence_confidence, ramp, short_term_lufs, smooth
from .loudness import SEAM_LU

TEMPO_OFF_PCT = 2.0
STRETCH = np.arange(0.85, 1.1501, 0.002)
SHIFT_MS = np.arange(-40, 41, 2)
RIFF_GONE_DB = 0.0
KIT_GONE_DB = 18.0
FILL_BEATS = 2                     # bridge.build_bridge: length_beats of the closing fill
JUMP_LU = 6.0
PROM_MIN = 2.5                     # the beat critic's floor: below it a match says nothing
KEY_JUMP = 2                       # Camelot steps between the keys a bridge's two riffs measure


def _rows(ctx) -> list[tuple[dict, dict]]:
    """(seam, report row) of every bridge."""
    rows = {(b.get("from"), b.get("to")): b for b in ctx.report.get("bridges") or []}
    return [(s, rows[(s["out"], s["in"])]) for s in ctx.timeline.seams if (s["out"], s["in"]) in rows]


def _pattern(row: dict, k: int, bpb: int) -> tuple[np.ndarray, np.ndarray] | None:
    """(bar fraction, gain) of the drum hits of bridge bar ``k``, None for an unknown style."""
    from ..bridge import STYLES  # deferred: the bridge module is the engine (pulls the whole mix package); keeps the critics importable without it
    info = row.get("bridge") or {}
    spec = STYLES.get(info.get("style"))
    sec = info.get("sections") or {}
    if spec is None or not sec:
        return None
    head, ramp_bars = int(sec.get("head", 0)), int(sec.get("ramp", 0))
    beats = np.arange(bpb + 1, dtype=float)      # where the beats fall in the bar
    if head <= k < head + ramp_bars:             # bridge._beat_frames: geometric, beat by beat
        n = ramp_bars * bpb
        r = float(row["entry_bpm"]) / float(row["exit_bpm"])
        step = [r ** -((j + 0.5) / n) for j in range((k - head) * bpb, (k - head + 1) * bpb)]
        beats = np.concatenate(([0.0], np.cumsum(step))) * bpb / sum(step)
    if info["style"] == "halftime":
        first, then = ("fast", "slow") if row.get("exit_bpm", 0) > row.get("entry_bpm", 0) else ("slow", "fast")
        name = first if k < head else then
    else:
        name = "head" if k < head else "ramp" if k < head + ramp_bars else "tail"
    hits: dict[float, float] = {}
    last = k == head + ramp_bars + int(sec.get("tail", 0)) - 1
    for steps, g in spec[name].values():
        for s in steps:
            if s < (bpb - FILL_BEATS if last else bpb) * 4:
                at = float(np.interp(s / 4, np.arange(bpb + 1), beats)) / bpb
                hits[at] = max(hits.get(at, 0.0), g)
    hits[1.0] = 1.0                              # the next bar's one (the last bar's: the drop) anchors the far end
    f = np.array(sorted(hits))
    return f, np.array([hits[x] for x in f])


def _bar_tempo(env: np.ndarray, t0: float, length: float, frac: np.ndarray, gain: np.ndarray) -> tuple[float, float, float]:
    """(stretch of the bar, shift ms, peak / mean of the match) from the onset envelope."""
    a = max(0, int(t0 * ENV_RATE) - 100)
    b = int((t0 + length * STRETCH[-1]) * ENV_RATE) + 100
    e = smooth(env[a:b], 5)
    if not len(e):
        return 1.0, 0.0, 0.0
    at = (t0 * ENV_RATE - a) + np.outer(STRETCH, frac * length * ENV_RATE)
    idx = (at[:, None, :] + SHIFT_MS[None, :, None]).astype(int).clip(0, len(e) - 1)
    score = (e[idx] * gain).sum(axis=-1)
    i, j = np.unravel_index(int(np.argmax(score)), score.shape)
    return float(STRETCH[i]), float(SHIFT_MS[j]), float(score[i, j] / (score.mean() + 1e-12))


def riff_vs_kit_db(x: np.ndarray) -> float | None:
    """Harmonic minus percussive level (HPSS) of a mono signal."""
    import librosa  # deferred: librosa is heavy and only this path needs it
    if len(x) < 4096:
        return None
    h, p = librosa.effects.hpss(np.asarray(x, np.float32))
    return float(db(np.mean(np.square(h, dtype=np.float64))) - db(np.mean(np.square(p, dtype=np.float64))))


def critique(ctx) -> list[Finding]:
    tl = ctx.timeline
    out: list[Finding] = []
    ctx.bridge_measures = []
    for s, row in _rows(ctx):
        bars = int(row.get("bars") or len(row.get("tempo") or []))
        plan = [float(v) for v in row.get("tempo") or []]
        g1 = s["global_bar"]
        g0 = g1 - bars
        if bars < 1 or g0 < 0 or len(plan) != bars:
            ctx.notes.append(f"Bridge {s['out']} -> {s['in']}: the report has no usable bars/tempo; not checked.")
            continue
        where = {"seam": s["index"], "out": s["out"], "in": s["in"]}
        name = f"bridge {s['index'] + 1} ({s['out']} -> {s['in']})"
        bpb = tl.bpb
        env = ctx.attack("hf")      # 2-9 kHz, as the beat critic: a riff's sustained low-mids mask hits lower down
        per_bar, worst = [], None
        for k in range(bars):
            t0, length = tl.bar_time(g0 + k), tl.bar_len(g0 + k)
            pat = _pattern(row, k, bpb)
            if pat is None:
                ctx.notes.append(f"{name}: style {(row.get('bridge') or {}).get('style')} has no known pattern; "
                                 "bar tempo not measured.")
                break
            st, shift, prom = _bar_tempo(env, t0, length, *pat)
            bpm = 60.0 * bpb / (length * st)
            off = 100.0 * (bpm - plan[k]) / plan[k]
            row_k = {"bar": g0 + k, "planned_bpm": round(plan[k], 2), "measured_bpm": round(bpm, 2),
                     "off_pct": round(off, 2), "shift_ms": shift, "match_peak_mean": round(prom, 2)}
            per_bar.append(row_k)
            if prom < PROM_MIN:
                row_k.update(measured_bpm=None, off_pct=None)
            elif worst is None or abs(off) > abs(worst["off_pct"]):
                worst = row_k
        m = {"out": s["out"], "in": s["in"], "start_s": round(tl.bar_time(g0), 3), "end_s": round(tl.bar_time(g1), 3),
             "style": (row.get("bridge") or {}).get("style"), "bars": per_bar, "level": row.get("level")}
        ctx.bridge_measures.append(m)
        if worst is not None and abs(worst["off_pct"]) > TEMPO_OFF_PCT:
            out.append(Finding(
                "bridge", "bridge_tempo_off", tl.bar_time(worst["bar"]),
                ramp(abs(worst["off_pct"]), TEMPO_OFF_PCT, 6.0, 0.3, 0.8),
                f"Bar plays off the plan in {name}",
                f"Bar {worst['bar'] - g0 + 1} of the bridge plays at {worst['measured_bpm']:.1f} BPM, the plan says "
                f"{worst['planned_bpm']:.1f} ({worst['off_pct']:+.1f} %): the kit has left the grid the next song "
                "drops on.", {"worst_bar": worst, "bars": per_bar},
                {"param": "bridge._beat_frames / mix bridge placement"}, where,
                confidence=prominence_confidence(worst["match_peak_mean"])))
        # ---- kit vs riff
        sec = (row.get("bridge") or {}).get("sections") or {}
        spans = []
        if sec.get("tail"):
            spans.append((g1 - int(sec["tail"]), tl.bar_time(g1) - FILL_BEATS * tl.beat_s(tl.bar_time(g1) - 1e-3)))
        if sec.get("head") and ((row.get("bridge") or {}).get("riff") or {}).get("outgoing"):
            spans.append((g0, tl.bar_time(g0 + int(sec["head"]))))
        vals = [riff_vs_kit_db(ctx.seg(tl.bar_time(a), b)) for a, b in spans]
        vals = [v for v in vals if v is not None]
        if vals:
            m["riff_vs_kit_db"] = [round(v, 2) for v in vals]
            ev = {"riff_vs_kit_db": m["riff_vs_kit_db"]}
            if min(vals) < RIFF_GONE_DB:
                out.append(Finding(
                    "bridge", "bridge_balance", s["overlap_start_s"], ramp(-min(vals), RIFF_GONE_DB, 4.0, 0.3, 0.7),
                    f"Riff missing in {name}",
                    f"Harmony reads {min(vals):.0f} dB against the kit: a drum solo, nothing of either song "
                    "connects them.", ev, {"param": "bridge.RIFF_DB"}, where))
            elif max(vals) > KIT_GONE_DB:
                out.append(Finding(
                    "bridge", "bridge_balance", s["overlap_start_s"], ramp(max(vals), KIT_GONE_DB, 24.0, 0.3, 0.7),
                    f"Kit missing in {name}",
                    f"Harmony reads {max(vals):.0f} dB against the kit: the drums stop carrying the tempo the "
                    "bridge exists to move.", ev, {"param": "bridge.RIFF_DB"}, where))
        # ---- a kit from neither song, and two unrelated riffs
        info = row.get("bridge") or {}
        if info.get("kit") in ("library", "synth"):
            no_riff = sum(int(sec.get(k, 0)) for k, v in ((row.get("level") or {}).get("sections") or {}).items()
                          if v.get("riff_rms_dbfs") is None)
            out.append(Finding(
                "bridge", "bridge_foreign_kit", s["overlap_start_s"], 0.7, f"Generated kit in {name}",
                f"The bridge's drums ({info.get('kit')}, style {info.get('style')}) are neither song's, and {no_riff} of "
                f"its {bars} bars have nothing from either song: it sounds like a third, random track, not a move "
                "from one song to the next. Prefer the echo-out and drop.",
                {"kit": info.get("kit"), "style": info.get("style"), "bars": bars, "bars_without_a_song": no_riff},
                {"action": "use_tempo_cut", "param": "mix.plan use_bridges"}, where))
        if sec.get("head") and sec.get("tail") and (info.get("riff") or {}).get("outgoing"):
            import librosa  # deferred: librosa is heavy and only this path needs it
            ka, kb = (key_of(chroma(librosa.effects.hpss(np.asarray(ctx.seg(a, b), np.float32), margin=3.0)[0], SR))
                      for a, b in ((tl.bar_time(g0), tl.bar_time(g0 + int(sec["head"]))),
                                   (tl.bar_time(g1 - int(sec["tail"])), tl.bar_time(g1))))
            jump = camelot_distance(ka["camelot"], kb["camelot"])
            m.update(riff_keys=[ka["key"], kb["key"]], riff_key_jump=jump)
            if jump >= KEY_JUMP:
                out.append(Finding(
                    "bridge", "bridge_riff_clash", s["overlap_start_s"], ramp(jump, KEY_JUMP, 6, 0.3, 0.7),
                    f"Unrelated riffs in {name}",
                    f"It starts on a riff in {ka['key']} and ends on one in {kb['key']}, {jump} Camelot steps apart: "
                    "one key swapped for another with no idea leading between them.",
                    {"keys": [ka["key"], kb["key"]], "camelot_steps": jump, "fit": [ka["fit"], kb["fit"]]},
                    {"action": "use_tempo_cut", "param": "mix.plan use_bridges"}, where))
        # ---- level across the drop
        t1 = tl.bar_time(g1)
        dur = t1 - tl.bar_time(max(g0, g1 - 2))
        la = short_term_lufs(ctx.seg(t1 - dur, t1, mono=False), ctx.rate, win_s=dur)[1]
        lb = short_term_lufs(ctx.seg(t1, t1 + dur, mono=False), ctx.rate, win_s=dur)[1]
        if len(la) and len(lb):
            step = float(lb[0] - la[0])
            m.update(tail_lufs=round(float(la[0]), 2), drop_lufs=round(float(lb[0]), 2), drop_step_lu=round(step, 2))
            ev = {"bridge_tail_lufs": m["tail_lufs"], "drop_lufs": m["drop_lufs"], "step_lu": m["drop_step_lu"],
                  "window_s": round(dur, 2)}
            fix = {"param": "bridge.TOWARD_INCOMING / level_bridge"}
            if step < -SEAM_LU:
                out.append(Finding(
                    "bridge", "bridge_drop_level", t1, ramp(-step, SEAM_LU, 5.0, 0.3, 0.9),
                    f"Drop deflates after {name}",
                    f"The next song hits {-step:.1f} LU under the end of the bridge: the build promises more "
                    "than the drop delivers.", ev, fix, where))
            elif step > JUMP_LU:
                out.append(Finding(
                    "bridge", "bridge_drop_level", t1, ramp(step, JUMP_LU, 10.0, 0.3, 0.7),
                    f"Drop jumps out after {name}",
                    f"The next song comes in {step:.1f} LU over the end of the bridge: more a jolt than a drop.",
                    ev, fix, where))
    return out
