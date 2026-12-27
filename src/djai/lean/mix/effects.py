"""What the outgoing bar carries: echo-out, filter sweep, riser, and the lift guard at the join."""
from __future__ import annotations

from functools import partial

import numpy as np
from scipy.signal import butter, sosfilt

from ..fills import AUDIBLE_MIN_DB, novelty_audibility
from ..gainride import gain_at, plan_ride
from ..fx import loudest_window_rms
from ..transition_fx import effect_for, place_join_effect
from .buffer import _last_sounding
from .deck import bar_beats
from .overlap import overlap_ride
from .state import RenderState

ECHO_SEND = 0.6           # echo-out return level on the outgoing song's last bar (DJAI-057)
RISER_PEAK_REL = 1.0      # riser peak = RMS of the outgoing song's previous bar (about -10 dB re its peaks)
CUT_SWEEP_HZ = (40.0, 1800.0)   # ... cutoff rising from / to (the bass leaves first, the echo carries the rest)
LOW_PASS_HZ = (16000.0, 900.0)  # a blend's low-pass knob on the outgoing song, from / to: the voice still reads at the end
LOW_PASS_CURVE = 1.0      # ... turned evenly (in octaves)
# a loop roll over two bars: (beats, times), 4 + 2 + 1 + 1 beats
ROLL_STEPS = ((2.0, 2), (1.0, 2), (0.5, 2), (0.25, 4))
LOOP_OVER_DB = 1.0         # ``loop_gain``: my choice, not heard by anyone yet
ROLL_IN_S, ROLL_OUT_S = 0.001, 0.004
# a scratch over the last bar: the music under it is turned down this far, and the scratch's loudest tenth of a second sits this
# far under the music's own before that. My choice, measured on 12 pairs so the bar stays within 1.5 dB of the one before it
SCRATCH_DIP_DB, SCRATCH_UNDER_DB = 5.0, 1.5
SCRATCH_IN_S, SCRATCH_OUT_S = 0.03, 0.004
EFFECT_TAIL_BEATS = 0.0   # how far past the one an effect rings: none, no exception (DJAI-058). ``reason.predict`` reads this
CUT_SWEEP_XFADE_S = 0.02  # ... dry-to-wet at its start: the filtered start differs from the dry audio for ~15 ms
DIP_OUT_S = 0.005         # the lift guard's incoming dip is gone this long before the downbeat
RISER_KEEP_DB = 1.0       # ... and it leaves a riser at least this over the groove in its own band
LIFT_MAX_DB = 0.5         # join window (last beat / half beat before a handover): fill + riser + intro
                          # lift together at most this much new full-band energy over the groove
                          # (ears.fxcheck calls > FULLBAND_MAX_DB + 3 = +1 dB dominant)


def echo_out(x: np.ndarray, delay: int, rate: int, feedback: float = 0.5, repeats: int = 8,
             tail: int = 0) -> np.ndarray:
    """Feedback delay ("echo out"): repeats of ``x`` every ``delay`` frames, each
    ``feedback`` quieter, high-passed at 250 Hz so the repeats don't muddy the
    incoming bass. Output length = len(x) + tail."""
    hp = sosfilt(butter(2, 250, "high", fs=rate, output="sos"), x.astype(np.float64), axis=0)
    out = np.zeros((len(x) + tail, 2))
    for k in range(1, repeats + 1):
        a = k * delay
        if a >= len(out):
            break
        seg = hp[:len(out) - a]
        out[a:a + len(seg)] += (feedback ** k) * seg
    return out.astype(np.float32)


def hp_sweep(x: np.ndarray, rate: int, f0: float = CUT_SWEEP_HZ[0], f1: float = CUT_SWEEP_HZ[1],
             curve: float = 1.6) -> np.ndarray:
    """The DJ's high-pass filter knob turned up across ``x`` (a tempo cut's last
    bars): STFT mask of a 4th-order-like high-pass whose cutoff rises
    exponentially f0 -> f1 (``curve`` > 1: slow start, the bass leaves first and the
    mids at the end). The reflect padding plus the mask leave the first ~15 ms off
    the dry signal (80 Hz at 0.4: 0.13 at sample 0), so it starts dry and crossfades
    to the filtered audio over ``CUT_SWEEP_XFADE_S``: the first sample is ``x[0]``."""
    return _filter_knob(x, rate, f0, f1, curve, high_pass=True)


def lp_sweep(x: np.ndarray, rate: int, f0: float = LOW_PASS_HZ[0], f1: float = LOW_PASS_HZ[1],
             curve: float = LOW_PASS_CURVE) -> np.ndarray:
    """The low-pass knob turned down across ``x`` (a blend's last bars): ``hp_sweep``'s mirror, the top closes first."""
    return _filter_knob(x, rate, f0, f1, curve, high_pass=False)


def loop_roll(x: np.ndarray, rate: int) -> np.ndarray:
    """``x`` (two bars of four beats, frames x channels) as a DJ's loop roll: its first beats repeated in ever shorter loops
    (``ROLL_STEPS``), so the last bar tightens into the next song's beat 1. Every repeat starts on the grid with its attack
    whole; the one before it runs out under it."""
    x = np.asarray(x, np.float32)
    beat = len(x) / sum(length * times for length, times in ROLL_STEPS)
    start, tail = int(ROLL_IN_S * rate), int(ROLL_OUT_S * rate)
    out, at = np.zeros((len(x) + tail, x.shape[1]), np.float32), 0.0
    for length, times in ROLL_STEPS:
        for _ in range(times):
            a, b = int(round(at * beat)), int(round((at + length) * beat))
            piece = x[:b - a + tail].copy()
            if a:
                piece[:start] *= np.linspace(0.0, 1.0, start, endpoint=False, dtype=np.float32)[:, None]
            piece[-tail:] *= np.linspace(1.0, 0.0, tail, dtype=np.float32)[:, None]
            out[a:a + len(piece)] += piece
            at += length
    return out[:len(x)]


def loop_gain(x: np.ndarray, at: int, beat: float) -> float:
    """How far the repeats of the beat at ``at`` are turned down: a word caught in a loop is often the loudest of its line, and
    held there it would stand over the song. Level with the two bars before it plus ``LOOP_OVER_DB``; never turned up."""
    before, loop = x[max(0, at - int(8 * beat)):at], x[at:at + int(beat)]
    level, own = (float(np.sqrt(np.mean(np.square(z, dtype=np.float64)))) if len(z) else 0.0 for z in (before, loop))
    return min(1.0, level * 10 ** (LOOP_OVER_DB / 20) / own) if level > 0 and own > 0 else 1.0


def word_loop(x: np.ndarray, at: int, beat: float, rate: int, gain: float = 1.0) -> np.ndarray:
    """``x`` with the beat from frame ``at`` (a word's start) repeated to its end: a DJ's one-beat loop button. A loop of a
    whole beat keeps the drums in step wherever it starts, so it can start on the word. The word itself plays as sung, its repeats at ``gain``."""
    x = np.asarray(x, np.float32)
    start, tail = int(ROLL_IN_S * rate), int(ROLL_OUT_S * rate)
    word = x[at:at + int(beat) + 1 + tail]
    lines = [at + int(round(k * beat)) for k in range(int((len(x) - at) / beat) + 2)]
    out = np.zeros((lines[-1] + tail, x.shape[1]), np.float32)
    out[:at] = x[:at]
    for a, b in zip(lines, lines[1:]):
        piece = word[:b - a + tail].copy()
        if a > at:
            piece[:start] *= np.linspace(0.0, 1.0, start, endpoint=False, dtype=np.float32)[:, None]
            piece *= np.float32(gain)
        piece[-tail:] *= np.linspace(1.0, 0.0, tail, dtype=np.float32)[:, None]
        out[a:a + len(piece)] += piece
    return out[:len(x)]


def _filter_knob(x: np.ndarray, rate: int, f0: float, f1: float, curve: float, *, high_pass: bool) -> np.ndarray:
    """``x`` through a filter whose cutoff moves exponentially from ``f0`` to ``f1``; its first sample is ``x[0]``."""
    x = np.asarray(x, np.float32)
    n = len(x)
    if n < 4096:
        return x.copy()
    n_fft, hop = 2048, 512
    win = np.hanning(n_fft)
    pad = np.pad(x.astype(np.float64), ((n_fft, n_fft), (0, 0)), mode="reflect")
    out = np.zeros_like(pad)
    norm = np.zeros(len(pad))
    f = np.maximum(np.fft.rfftfreq(n_fft, 1 / rate), 1.0)
    for a in range(0, len(pad) - n_fft + 1, hop):
        u = float(np.clip((a + n_fft // 2 - n_fft) / max(1, n - 1), 0.0, 1.0))
        fc = f0 * (f1 / f0) ** (u ** curve)
        mask = 1.0 / np.sqrt(1.0 + (fc / f if high_pass else f / fc) ** 8)
        seg = pad[a:a + n_fft] * win[:, None]
        out[a:a + n_fft] += np.fft.irfft(np.fft.rfft(seg, axis=0) * mask[:, None], n=n_fft, axis=0) * win[:, None]
        norm[a:a + n_fft] += win ** 2
    out = (out / np.maximum(norm, 1e-6)[:, None])[n_fft:n_fft + n].astype(np.float32)
    w = np.linspace(0, 1, int(CUT_SWEEP_XFADE_S * rate), endpoint=False, dtype=np.float32)[:, None]
    out[:len(w)] = (1 - w) * x[:len(w)] + w * out[:len(w)]     # linear: dry and wet are coherent here
    return out


def _novelty(out: np.ndarray, end: int, win: int, bar_n: int, rate: int, gain=None) -> dict | None:
    """``ears.fxcheck``'s estimate of what a join window adds over the groove: the
    window [end - win, end) against the same window one and two bars earlier.
    ``gain`` (frame -> linear) is the master ride not yet applied: each window is judged at the gain it will have."""
    if end - 2 * bar_n - win < 0 or win < 256:
        return None
    exp = [np.array(out[end - k * bar_n - win:end - k * bar_n]) for k in (1, 2)]
    if gain is not None:
        exp = [e * gain(end - k * bar_n - win // 2) for k, e in zip((1, 2), exp)]
    if min(float(np.mean(np.square(e, dtype=np.float64))) for e in exp) < 1e-7:
        return None           # (near) silent groove: nothing to judge against
    under = np.array(out[end - win:end])
    if gain is not None:
        under = under * gain(end - win // 2)
    return novelty_audibility(np.zeros_like(under), under, exp, rate, window=win)


def _lift_guard(out: np.ndarray, k: int, end: int, bar_n: int, bpb: int, rate: int,
                riser_added, in_window, gain=None) -> dict:
    """Fill + riser + the incoming intro's own end lift share the join's last beat
    (the critic cannot tell them apart: a +4.2 dB "fill" at 8:51 was the three
    stacked). When their full-band novelty over the groove exceeds ``LIFT_MAX_DB``
    in the last beat or half beat, the incoming deck's fader is dipped over the shortest of
    those spans that is over (<= 9 dB, for as long as that helps; eased in and back out, so the
    downbeat is clean), then the riser is pulled down over the same span, never under
    ``RISER_KEEP_DB`` in its own window, the last beat (DJAI-085: audible and a flavour). A dip can
    take away what the riser's audibility leaned on (it was placed over the deck's own lift): its
    head, before the last half beat, then comes back up as far as the limit allows. Judged after
    the overlap ride, whose release rises under this very window, and at the master gain ride's gain
    (``gain``), which is applied only after this guard."""
    beat = max(256, bar_n // max(1, bpb))
    half = max(256, beat // 2)
    wins = (beat, half)

    ends = [end] + ([in_window[2]] if in_window is not None and abs(in_window[2] - end) > 2 else [])

    def worst(ws=wins):
        r = [_novelty(out, e, w, bar_n, rate, gain) for w in ws for e in ends]
        r = [x for x in r if x]
        return max((max(x["fullband_db"], x["phone_fullband_db"]) for x in r), default=-99.0)
    row = {"join": int(k), "end_s": round(end / rate, 3), "before_db": round(worst(), 2),
           "riser_cut_db": 0.0, "incoming_dip_db": 0.0}
    cur = row["before_db"]
    if cur <= LIFT_MAX_DB:
        row["after_db"] = cur
        return row
    dip = {"g": 1.0}
    span = beat if worst((beat,)) > LIFT_MAX_DB else half

    def heard():
        """What the effect's own window, the last beat, still adds over the groove."""
        r = _novelty(out, end, beat, bar_n, rate, gain)
        return min(r["region_snr_db"], r["phone_region_snr_db"]) if r else 99.0

    def dip_to(db_):
        """Incoming deck fader over [span, cue) at -db_ (eased in over 10 ms)."""
        if in_window is None:
            return False
        s0, yin, _ = in_window
        a, b = max(s0, min(ends) - span), min(max(ends), s0 + len(yin))
        if b - a <= 256:
            return False
        seg = yin[a - s0:b - s0]
        r = min(b - a, int(0.01 * rate))
        q = min(b - a, int(DIP_OUT_S * rate))
        g = 10 ** (-db_ / 20)

        def shape(gv):
            sh = np.full(b - a, gv, np.float32)
            sh[:r] = 1.0 - (1.0 - gv) * np.linspace(0, 1, r)
            sh[-q:] = gv + (1.0 - gv) * np.linspace(0, 1, q)     # a level step on the one clicks
            return sh
        out[a:b] += (seg * (shape(g) - shape(dip["g"]))[:, None]).astype(out.dtype)
        dip["g"] = g
        row["incoming_dip_db"] = db_
        return True
    # 1. the incoming intro's own lift/fill ridden down, the riser kept
    was = 0.0
    for db_ in (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.5, 9.0):
        if not dip_to(db_):
            break
        prev, cur = cur, worst()
        if cur > prev - 0.03:             # the excess isn't this deck's: leave it alone
            dip_to(was)
            cur = prev
            break
        was = db_
        if cur <= LIFT_MAX_DB:
            break
    # 2. then the riser, 1 dB at a time, as far as it stays audible
    if cur > LIFT_MAX_DB and riser_added is not None:
        a0, add = riser_added
        g_prev = 1.0
        ease = np.zeros(len(add), np.float32)
        k0 = max(0, len(add) - span)
        ease[k0:] = 1.0
        ease[k0:k0 + int(0.01 * rate)] = np.linspace(0, 1, len(ease[k0:k0 + int(0.01 * rate)]))
        add = add * ease[:, None]
        for k_db in range(1, 13):
            g = 10 ** (-k_db / 20)
            out[a0:a0 + len(add)] -= (add * (g_prev - g)).astype(out.dtype)
            if heard() < RISER_KEEP_DB:
                out[a0:a0 + len(add)] += (add * (g_prev - g)).astype(out.dtype)
                break
            g_prev = g
            row["riser_cut_db"] = float(k_db)
            cur = worst()
            if cur <= LIFT_MAX_DB:
                break
    # 3. the riser's head back up to be heard, if the dip left it short
    elif riser_added is not None and row["incoming_dip_db"] > 0:
        a0, add = riser_added
        head = np.zeros(len(add), np.float32)
        k1 = max(0, len(add) - half)
        head[:k1] = 1.0
        head[max(0, k1 - int(0.01 * rate)):k1] = np.linspace(1, 0, k1 - max(0, k1 - int(0.01 * rate)))
        add = add * head[:, None]
        for k_db in range(1, 13):
            if heard() >= AUDIBLE_MIN_DB:
                break
            step = (add * (10 ** (k_db / 20) - 10 ** ((k_db - 1) / 20))).astype(out.dtype)
            out[a0:a0 + len(add)] += step
            cur = worst()
            if cur > LIFT_MAX_DB:
                out[a0:a0 + len(add)] -= step
                cur = worst()
                break
            row["riser_cut_db"] = -float(k_db)
    row["after_db"] = round(cur, 2)
    return row


def scratch_bar(bed: np.ndarray, word: dict, technique: str, beats: int, rate: int) -> tuple[np.ndarray, dict]:
    """``bed`` (the finished bar before the one) with ``word`` (``Deck.scratch_word``) scratched over it: the record's last frame
    is the bar's last, so the one is untouched. Returns the bar and what was done."""
    from ..scratch import Sample, phrase, render      # deferred: the simulator pulls the ears, needed for a scratch only
    sample = Sample(np.asarray(word["voice"], np.float64), int(word["start"]), "word", 0.0, "", rate)
    y = render(phrase(technique, beats), sample, rate * 60.0 * beats / len(bed))
    y = y[-len(bed):] if len(y) >= len(bed) else np.pad(y, ((len(bed) - len(y), 0), (0, 0)))
    gain = 10 ** (-SCRATCH_UNDER_DB / 20) * loudest_window_rms(bed, rate, 0.1) / max(loudest_window_rms(y, rate, 0.1), 1e-9)
    low = 10 ** (-SCRATCH_DIP_DB / 20)
    fader = np.full(len(bed), low)
    a, b = int(SCRATCH_IN_S * rate), int(SCRATCH_OUT_S * rate)
    fader[:a], fader[-b:] = np.linspace(1.0, low, a), np.linspace(low, 1.0, b)
    return (bed * fader[:, None] + y * gain).astype(np.float32), {"technique": technique, "beats": beats,
                                                                 "music_db": -SCRATCH_DIP_DB, "scratch_gain_db": round(float(20 * np.log10(max(gain, 1e-9))), 1)}


def place_join_effects(st: RenderState) -> tuple[list, list, list]:
    """Once every deck is in: the ride over each overlap, then each join's riser, then the master gain ride is
    planned (``st.ride``; applied later by the master stage) and each join's lift guard judges its join at that
    ride's gain, then the cue fills of intros that play alone. Returns (rides, riser rows, lift-guard rows)."""
    out, buf, rate, ceiling_dbtp, decks = st.out, st.buf, st.rate, st.ceiling_dbtp, st.decks
    overlaps, risers, events, cut_rows = st.overlaps, st.risers, st.events, st.cut_rows
    lift_windows, cue_windows = st.lift_windows, st.cue_windows
    st.prev_track = None
    st.out = out = out[:_last_sounding(out, buf) + 1]
    rides = []
    for a, b, r in overlaps:
        rides.append(overlap_ride(out, a, b, r, rate, ceiling_dbtp))
        buf.drop()
    for row in st.scratches:
        a, b = row.pop("span")
        if 0 <= a and b <= len(out):
            out[a:b], done = scratch_bar(np.array(out[a:b]), row.pop("word"), row.pop("technique"), row.pop("beats"), rate)
            events.append({**row, "event": "scratch", **done})
    riser_levels = []
    placed = []
    for rz in risers:
        end = rz["end"]
        if end - len(rz["pcm"]) < 0 or end > len(out):
            continue
        row = place_join_effect(out, rz, rate)
        riser_levels.append(row)
        placed.append((rz, row))
        if row.get("preset") != rz["preset"]:
            for ev in events:
                if ev.get("event") == "echo_out_and_riser" and ev["deck"] == decks[rz["join"]].name:
                    ev["riser"], ev["riser_first_choice"] = row["preset"], rz["preset"]
            for cr in cut_rows:
                if cr["from"] == decks[rz["join"]].name:
                    cr["riser"] = row["preset"]
    st.ride = plan_ride(out, rate, ceiling_dbtp, buf)
    gain = partial(gain_at, st.ride[0])
    lift_rows = []
    for rz, row in placed:
        lift_rows.append(_lift_guard(out, rz["join"], rz["end"], rz["grid_bar"], rz["grid_beats"], rate, row.get("added"),
                                     lift_windows.get(rz["join"]), gain))
        row.pop("added", None)
    for end, bar_n, bpb, win, k in cue_windows:
        if end <= len(out):
            lift_rows.append({**_lift_guard(out, k - 1, end, bar_n, bpb, rate, None, win, gain),
                              "at": "cue after tempo cut" if k else "first cue"})
    buf.drop()
    return rides, riser_levels, lift_rows


def _echo_on_last_bar(out: np.ndarray, y: np.ndarray, o0: int, b8: int, e8: int, beat: int, pickup_gate: int | None,
                      rate: int) -> None:
    """DJAI-058: every effect ends exactly at the transition downbeat -- the echo repeats decay inside the
    last bar and are silent at the cue."""
    wet = echo_out(y[b8:e8], beat // 2, rate, feedback=0.5, tail=int(EFFECT_TAIL_BEATS * beat))
    fade_t = np.cos(np.linspace(0, np.pi / 2, len(wet))).astype(np.float32) ** 0.5
    fade_t[-int(0.01 * rate):] = np.linspace(fade_t[-int(0.01 * rate)], 0, int(0.01 * rate))
    wet *= (ECHO_SEND * fade_t)[:, None]
    if pickup_gate is not None and pickup_gate - b8 < len(wet):
        # incoming vocal pickup: the echoes are gone (60 ms fade) when it starts
        q1 = max(0, pickup_gate - b8)
        q0 = max(0, q1 - int(0.06 * rate))
        wet[q0:q1] *= np.linspace(1, 0, q1 - q0, dtype=np.float32)[:, None]
        wet[q1:] = 0
    a0 = o0 + b8
    out[a0:a0 + len(wet)] += wet[:max(0, len(out) - a0)]


def echo_and_riser(st: RenderState, dk: DeckPass) -> tuple[int, int, int, object]:
    """A leaving deck's last native bar: the echo-out goes in now, the riser is queued for ``place_join_effects``.
    Returns (frame from which the deck is silent, last bar's start and end frames, the riser preset)."""
    i, d, first, n, local, o0, y, u_out, pickup_gate = dk.i, dk.d, dk.first, dk.n, dk.local, dk.o0, dk.y, dk.u_out, dk.pickup_gate
    out, rate, decks, cuts, risers, events = st.out, st.rate, st.decks, st.cuts, st.risers, st.events
    # measured: the frame from which this deck is silent (its release reached 0)
    nz = np.flatnonzero(np.any(y != 0, axis=1))
    gone_local = int(nz[-1] + 1) if len(nz) else 0
    del nz
    # DJAI-057: echo-out on the last bar + a small riser through it -- the
    # outgoing song's last NATIVE bar (DJAI-076: a slow song's is 2 fast bars),
    # counted in its own beats
    uo = u_out["out"]
    shape = dk.shape_out
    b8, e8 = local[n - uo], local[n]
    bpb8 = max(1, int(round(sum(bar_beats(d, first + n - k, rate) for k in range(1, uo + 1)) / uo)))
    beat = (e8 - b8) // bpb8
    if shape.echo:
        _echo_on_last_bar(out, y, o0, b8, e8, beat, pickup_gate, rate)
    if shape.scratch:
        word = decks[i + 1].scratch_word
        if word is None:
            raise ValueError(f"{decks[i + 1].name}: no clean word to scratch into this song")
        st.scratches.append({"deck": d.name, "word_of": decks[i + 1].name, "span": (o0 + b8, o0 + e8), "word": word,
                             "technique": shape.scratch, "beats": bpb8, "output_s": (o0 + b8) / rate, "bar_s": (e8 - b8) / rate})
    if not shape.effect:
        return gone_local, b8, e8, None
    a0 = o0 + b8
    # riser from the synthesized FX bank (fx.py), one bar long, ending exactly
    # on the handover downbeat (DJAI-057/058), leveled under the music
    rise, preset, fx_keys = effect_for(decks, cuts, i, e8 - b8, rate, y[b8 - (e8 - b8):b8], bpb8, shape.riser)
    # placed after all decks are summed so its level is set against the
    # real overlap (both songs), audible but under the music (fills.place_fill)
    risers.append({"pcm": rise, "end": o0 + e8, "bpb": bpb8,
                   "rdb": float((d.info.get("overrides") or {}).get("riser_db", 0.0)) + shape.riser_db,
                   "preset": preset.name, "seed": i, "ref": np.array(y[b8 - (e8 - b8):b8]),
                   "join": i, "bar_n": e8 - b8, "grid_bar": int(local[n] - local[n - 1]),
                   "grid_beats": bar_beats(d, first + n - 1, rate), **fx_keys})
    events.append({"deck": d.name, "event": "echo_out_and_riser", "riser": preset.name,
                   "output_s": a0 / rate, "bar_s": (e8 - b8) / rate})
    return gone_local, b8, e8, preset
