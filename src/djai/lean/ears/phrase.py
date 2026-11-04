"""Critic 2 -- downbeats and phrasing at every cut.

Cuts = DJ-edit block joins, intro -> song, song -> outro and the deck
handovers (see ``Timeline._joins``). For each one:

* **On the one** -- low-band (30-200 Hz, the kick) attack strength around the
  cut (+-25 ms) vs the median of the next downbeats of the same song; if the
  strongest nearby kick sits 20-150 ms off the cut while the following
  downbeats are on the grid, the entry is early/late. Groove phase (onset
  peak vs grid) in the 2 bars before vs the 2 bars after: a jump > 15 ms is a
  beat jump at the join. Beat accent after the cut: the kick strength on
  beats 1..4 of the next 4 bars; a clearly stronger beat 2/3/4 (beat 1 < 60 %
  of it) means the bar count is off -- "the one" is not where the edit thinks.
* **First word** -- DJ-edit ``first_words`` (offset in beats from the join):
  > 2 beats late = an empty bar before the vocal (block starts a bar early);
  an uncarried pickup (< -0.25 beat) = the first word is cut. For handovers
  without DJ-edit data, the incoming deck's vocal onset from ``vocal_tracks``.
* **Chopped words** -- the deck's own vocal stem (``vocal_tracks.npy``) in
  10 ms windows: active (>= p95 - 20 dB) just before the cut and > 18 dB down
  within 20 ms after it = a word cut off; silent before and active within
  10 ms after (rise > 18 dB) = a word entering mid-syllable. The outgoing
  vocal faded for an incoming pickup is checked the same way.
* **Clicks** -- 4 kHz high-passed sample peaks within +-3 ms of the cut vs the
  same bar position 1-2 bars before/after (music repeats, a splice doesn't):
  > 10 dB above = click. Plus a whole-mix scan for isolated impulses: a 5 ms
  block > 15.6 dB (x6) above every block in the 20 ms before and after it --
  drum hits decay over tens of ms and do not qualify, splices and DC steps do.
"""
from __future__ import annotations

import numpy as np

from .common import ENV_RATE, Finding, db, fold, power_env, prominence_confidence, ramp

ENTRY_MS = 20.0
PHASE_JUMP_MS = 15.0
CLICK_DB = 10.0
IMPULSE_RATIO = 6.0


def _kick_strength(env_low: np.ndarray, t: float, half_ms: int = 25) -> tuple[float, int]:
    c = int(round(t * ENV_RATE))
    a, b = max(0, c - half_ms), min(len(env_low), c + half_ms + 1)
    if b <= a:
        return 0.0, 0
    i = int(np.argmax(env_low[a:b]))
    return float(env_low[a + i]), a + i - c


def _phase(env, beats):
    p = fold(env, beats, 0.06)
    if not p.any():
        return None
    h = (len(p) - 1) // 2
    i = int(np.argmax(np.convolve(p, np.ones(3) / 3, "same")))
    return i - h, float(p[i] / (p.mean() + 1e-9))


def _vocal_db(v: np.ndarray, rate: int, win_s: float = 0.01):
    e = power_env(v, rate, win_s)
    return db(e)


def _deck_vocal_ref(ctx, k: int) -> float | None:
    if ctx.vocals is None or k >= ctx.vocals.shape[0]:
        return None
    d = ctx.timeline.decks[k]
    n = ctx.deck_len(k, d["enter_s"], d["end_s"], kind="vocal")
    if n is None or n < ctx.rate:
        return None
    step = max(1, n // (ctx.rate * 120))          # subsample long tracks
    v = ctx.deck_signal(k, d["enter_s"], d["end_s"], kind="vocal", step=step)
    e = db(power_env(v, ctx.rate // step, 0.05))
    act = e[e > -80]
    return float(np.percentile(act, 95)) if act.size else None


def _chop(ctx, k: int, t: float, ref: float):
    """(state, before_db, after_db) of deck k's vocal around time t, re its p95."""
    v = ctx.deck_signal(k, t - 0.06, t + 0.1, kind="vocal")
    if v is None or len(v) < int(0.1 * ctx.rate):
        return None
    e = _vocal_db(v, ctx.rate) - ref           # 10 ms windows; cut at index 6
    before, after = float(np.max(e[2:5])), float(np.max(e[7:9]))
    at = float(e[5])
    if before >= -20 and at >= -20 and after < before - 18:
        return "cut_off", before, after
    # mid-word: silent before, and already at full level in the first 10 ms after the
    # cut with no attack ramp (a sung onset rises over 20-50 ms; a spliced word doesn't)
    first, later = float(e[6]), float(np.max(e[7:11])) if len(e) > 10 else float(np.max(e[7:]))
    if before < -38 and first >= -20 and first - before > 18 and first >= later - 3.0:
        return "mid_word_entry", before, first
    return "ok", before, after


def _accent(ctx, env_low, t: float, bars: int):
    """Kick (30-200 Hz attack) strength on beats 1..bpb summed over ``bars`` bars from t,
    normalised to the strongest beat."""
    tl = ctx.timeline
    g0 = tl.bar_at(t)
    s = np.zeros(tl.bpb)
    n = 0
    for k in range(bars):
        if tl.bar_time(g0 + k + 1) > ctx.duration - 0.1:
            break
        n += 1
        for b in range(tl.bpb):
            s[b] += _kick_strength(env_low, tl.bar_time(g0 + k + b / tl.bpb))[0]
    if n < 2 or s.max() <= 0:
        return None
    return s / s.max()


def critique(ctx, env: np.ndarray | None = None) -> list[Finding]:
    tl = ctx.timeline
    out: list[Finding] = []
    env_low = ctx.attack("low")
    refs = {k: _deck_vocal_ref(ctx, k) for k in range(len(tl.decks))}
    if ctx.vocals is None:
        ctx.notes.append("vocal_tracks.npy missing: chopped-word and vocal-entry checks skipped")
    hp = ctx.hp4k        # band(mix mono, rate, 4 kHz high-pass, order 2), read by window
    from .beats import PROM_MIN, deck_phase, hf_env
    hf = hf_env(ctx)
    phases = {k: deck_phase(ctx, hf, k)[0] for k in range(len(tl.decks))}
    accents = {}
    for k, d in enumerate(tl.decks):
        a, b = d["solo_s"]
        nb = int(tl.bar_at(b) - tl.bar_at(a)) - 1
        if nb >= 8:
            accents[k] = _accent(ctx, env_low, a, nb)
    for j in tl.joins:
        t = j["time_s"]
        bar = tl.bar_len(int(tl.bar_at(t)))
        where = {"deck": j["deck"], "join": j["kind"], "join_index": j.get("join_index"),
                 **({"seam": j["seam"]} if "seam" in j else {})}
        label = f"{j['kind']} in {j['deck']}" + (" (handover)" if j.get("handover") else "")
        ev = {}
        k_deck = j["deck_index"]
        typical = phases.get(k_deck)
        pb = _phase(hf, tl.beats_between(t - 2 * bar, t))
        pa = _phase(hf, tl.beats_between(t, t + 2 * bar))
        if pa and pa[1] >= PROM_MIN:
            ev["phase_after_ms"] = pa[0]
        if pb and pb[1] >= PROM_MIN:
            ev["phase_before_ms"] = pb[0]
        ev["song_phase_ms"] = typical
        # ---- the block after the cut sits off the song's own grid -> cut not on the one
        if typical is not None and "phase_after_ms" in ev:
            off = ev["phase_after_ms"] - typical
            ev["entry_offset_ms"] = round(off, 1)
            if abs(off) > ENTRY_MS:
                out.append(Finding(
                    "phrase", "entry_off_the_one", t, ramp(abs(off), ENTRY_MS, 80, 0.4, 0.9),
                    f"Entry not on the one: {label}",
                    f"After this cut the beat sits {off:+.0f} ms {'late' if off > 0 else 'early'} "
                    "against the rest of the song: the block was cut/cued off the one.",
                    ev, {"action": "move_cut", "param": "djedit join src frame / cue", "value_ms": -off,
                         "deck": j["deck"]}, where, confidence=0.6 * prominence_confidence(pa[1], lo=0.5)))
        # ---- groove phase jump across a cut inside one song
        if not j.get("handover") and "phase_after_ms" in ev and "phase_before_ms" in ev:
            jump = ev["phase_after_ms"] - ev["phase_before_ms"]
            if abs(jump) > PHASE_JUMP_MS and not any(f.code == "entry_off_the_one" and f.time_s == t
                                                     for f in out):
                out.append(Finding(
                    "phrase", "beat_jump_at_cut", t, ramp(abs(jump), PHASE_JUMP_MS, 50, 0.35, 0.9),
                    f"Beat jumps at {label}",
                    f"The groove shifts {jump:+.0f} ms at this cut: the beat before and after the join "
                    "don't line up, so it stumbles instead of running through the one.",
                    ev, {"action": "move_cut", "param": "djedit join src frame", "value_ms": -jump,
                         "deck": j["deck"]}, where, confidence=0.6 * prominence_confidence(pa[1], pb[1], lo=0.5)))
        # ---- which beat carries the accent after the cut, vs the song's usual accent
        acc = _accent(ctx, env_low, t, 4)
        usual = accents.get(k_deck)
        if acc is not None:
            ev["beat_accent_after"] = [round(float(x), 2) for x in acc]
            if usual is not None:
                ev["beat_accent_song"] = [round(float(x), 2) for x in usual]
            top = int(np.argmax(acc))
            if (usual is not None and int(np.argmax(usual)) == 0 and usual[0] > 1.2 * np.sort(usual)[-2]
                    and top != 0 and acc[0] < 0.6 and tl.bpb == 4):
                out.append(Finding(
                    "phrase", "downbeat_displaced", t, 0.5, f"Bar count off after {label}",
                    f"In this song the kick accent is on beat 1, but after this cut it falls on beat "
                    f"{top + 1} (beat 1 at {100 * acc[0]:.0f} %): the one the edit uses is not the song's one.",
                    ev, {"action": "shift_cue_beats", "param": "cue bar / grid phase", "beats": -top,
                         "deck": j["deck"]}, where))
        j["measures"] = ev
        # ---- first word vs the bar
        for fw in (tl.decks[j["deck_index"]]["track"].get("djedit") or {}).get("first_words", []):
            if j.get("join") and abs(float(fw.get("join_out_s", -1)) - float(j["join"].get("out_s", -9))) < 0.05:
                ob = fw.get("offset_beats")
                if ob is None:
                    continue
                if ob > 2.0:
                    out.append(Finding(
                        "phrase", "first_word_late", t, ramp(ob, 2.0, 4.0, 0.35, 0.7),
                        f"Vocal comes in late after {label}",
                        f"The first word ('{fw.get('first_word')}') starts {ob:.1f} beats after the "
                        "join: half a bar or more of dead air before the vocal -- the block probably "
                        "starts a bar early.",
                        {**ev, "first_word": fw}, {"action": "move_cut", "param": "djedit block start bar",
                                                   "bars": 1, "deck": j["deck"]}, where))
                elif ob < -0.25 and not fw.get("pickup_carried"):
                    out.append(Finding(
                        "phrase", "pickup_cut", t, 0.6, f"Pickup word cut at {label}",
                        f"'{fw.get('first_word')}' starts {-ob:.1f} beats before the join but its "
                        "pickup was not carried over: the first word is chopped.",
                        {**ev, "first_word": fw}, {"action": "carry_pickup", "param": "djedit pickup",
                                                   "deck": j["deck"]}, where))
        # ---- chopped words at the cut
        k = j["deck_index"]
        if refs.get(k) is not None:
            r = _chop(ctx, k, t, refs[k])
            jn = j.get("join") or {}
            carried = (jn.get("pickup_frames") or 0) > 0 or (jn.get("vocal_tail_frames") or 0) > 0
            if r and r[0] != "ok" and not carried:
                state, bfr, aft = r
                out.append(Finding(
                    "phrase", "chopped_word", t, 0.65 if state == "cut_off" else 0.5,
                    f"Word {'cut off' if state == 'cut_off' else 'enters mid-syllable'} at {label}",
                    ("A word is still sounding at the cut and stops dead: the edit chops it."
                     if state == "cut_off" else
                     "The vocal starts at full level right on the cut, mid-word, with no onset: "
                     "the block starts inside a word."),
                    {"vocal_before_db_re_p95": round(bfr, 1), "vocal_after_db_re_p95": round(aft, 1)},
                    {"action": "move_cut" if state == "cut_off" else "carry_pickup",
                     "param": "djedit join / tail", "deck": j["deck"]}, where))
        # ---- click at the cut
        c = int(t * ctx.rate)
        w = int(0.003 * ctx.rate)
        if w < c < len(hp) - w:
            pk = float(np.abs(hp[c - w:c + w]).max())
            rp = []
            for m in (-2, -1, 1, 2):
                cc = int((t + m * bar) * ctx.rate)
                if w < cc < len(hp) - w:
                    rp.append(float(np.abs(hp[cc - w:cc + w]).max()))
            if rp:
                ratio = 20 * np.log10(pk / (max(rp) + 1e-9) + 1e-12)
                if ratio > CLICK_DB and pk > 0.005:
                    out.append(Finding(
                        "phrase", "click_at_join", t, ramp(ratio, CLICK_DB, 25, 0.4, 1.0),
                        f"Click at {label}",
                        f"There is a click/pop at the cut ({ratio:.0f} dB above the same spot in "
                        "the neighbouring bars): a waveform discontinuity at the splice.",
                        {"hf_peak": round(pk, 4), "ratio_db": round(ratio, 1)},
                        {"action": "lengthen_crossfade", "param": "djedit.XFADE_S", "value_s": 0.015,
                         "deck": j["deck"]}, where))
    # ---- outgoing vocal faded for an incoming pickup
    for e in ctx.report.get("events", []):
        if e.get("event") != "outgoing_vocal_faded_for_pickup":
            continue
        k = next((d["index"] for d in tl.decks if d["name"] == e["deck"]), None)
        if k is None or refs.get(k) is None:
            continue
        v = ctx.deck_signal(k, e["output_s"] - 0.16, e["output_s"] - 0.06, kind="vocal")
        if v is not None and len(v):
            lvl = float(db(np.mean(np.square(v, dtype=np.float64)))) - refs[k]
            if lvl > -20:
                out.append(Finding(
                    "phrase", "outgoing_word_cut_for_pickup", e["output_s"], 0.4,
                    f"Outgoing last word cut for the pickup ({e['deck']})",
                    "The outgoing vocal is still singing when it is faded out (60 ms) to make room "
                    "for the incoming pickup: the last word gets clipped.",
                    {"vocal_level_db_re_p95": round(lvl, 1)},
                    {"action": "move_cut", "param": "exit bar / pickup", "deck": e["deck"]},
                    {"deck": e["deck"]}))
    out += [f for f in _impulses(ctx, hp)
            if not any(abs(f.time_s - x.time_s) < 0.01 and x.code == "click_at_join" for x in out)]
    return out


def _impulses(ctx, hp) -> list[Finding]:
    blk = int(0.005 * ctx.rate)
    n = len(hp) // blk
    if n < 20:
        return []
    m = hp.block_max(blk)          # max |hp| per 5 ms block, streamed
    # neighbours: blocks i-5..i-2 and i+2..i+5 (one block of slack each side, so a
    # click straddling a block edge is not its own reference); in pieces of 2^20 blocks
    pad = np.concatenate((np.zeros(5), m, np.zeros(6)))
    ref = np.zeros(n)
    for i0 in range(0, n, 1 << 20):
        i1 = min(n, i0 + (1 << 20))
        w = np.lib.stride_tricks.sliding_window_view(pad[i0:i1 + 10], 4).max(axis=1)  # w[j] = max pad[i0+j..+3]
        ref[i0:i1] = np.maximum(w[:i1 - i0],        # pad[i..i+3]   = m[i-5..i-2]
                                w[7:7 + i1 - i0])   # pad[i+7..i+10] = m[i+2..i+5]
    cand = np.nonzero((m > IMPULSE_RATIO * ref) & (m > 0.01))[0]
    out = []
    used = []
    for i in cand[np.argsort(-m[cand])][:8]:
        t = i * blk / ctx.rate
        if t < 0.05 or t > ctx.duration - 0.05 or any(abs(t - u) < 0.05 for u in used):
            continue
        used.append(t)
        # a transient that recurs at the same spot 1, 2 or 4 bars away is part of the music
        bar = ctx.timeline.bar_len(int(ctx.timeline.bar_at(t)))
        rep = []
        for kb in (-4, -2, -1, 1, 2, 4):
            j = int(round((t + kb * bar) * ctx.rate / blk))
            if 2 <= j < n - 2:
                rep.append(float(m[j - 2:j + 3].max()))
        if rep and max(rep) >= 0.5 * m[i]:
            continue
        ratio = 20 * np.log10(m[i] / (ref[i] + 1e-9))
        out.append(Finding(
            "phrase", "click", t, ramp(ratio, 15.6, 30, 0.4, 1.0), "Click / pop",
            f"An isolated click {ratio:.0f} dB above the music right around it: a splice, fade or "
            "effect edge without a crossfade.",
            {"hf_peak": round(float(m[i]), 4), "ratio_db": round(float(ratio), 1)},
            {"action": "declick", "param": "crossfade at nearest edit / fx edge", "time_s": t}, {}))
    return out
