"""What the outgoing bar carries: echo-out, filter sweep, riser, and the lift guard at the join."""
from __future__ import annotations

import numpy as np

from .buffer import _last_sounding
from .deck import bar_beats
from .overlap import overlap_ride
from .state import RenderState

ECHO_SEND = 0.6           # echo-out return level on the outgoing song's last bar (DJAI-057)
RISER_PEAK_REL = 1.0      # riser peak = RMS of the outgoing song's previous bar (about -10 dB re its peaks)
FX_TARGET_MARGIN_DB = 1.5 # risers/sweeps aimed this far over fills.AUDIBLE_TARGET_DB (limiter/ramps)
CUT_SWEEP_HZ = (40.0, 1800.0)   # ... cutoff rising from / to (the bass leaves first, the echo carries the rest)
CUT_SWEEP_XFADE_S = 0.02  # ... dry-to-wet at its start: the filtered start differs from the dry audio for ~15 ms
DIP_OUT_S = 0.005         # the lift guard's incoming dip is gone this long before the downbeat
RISER_KEEP_DB = 1.0       # ... and it leaves a riser at least this over the groove in its own band
LIFT_MAX_DB = 0.5         # join window (last beat / half beat before a handover): fill + riser + intro
                          # lift together at most this much new full-band energy over the groove
                          # (ears.fxcheck calls > FULLBAND_MAX_DB + 3 = +1 dB dominant)
RISER_TRIES = 5           # riser presets tried (the chosen one first) until one is audible


def echo_out(x: np.ndarray, delay: int, rate: int, feedback: float = 0.5, repeats: int = 8,
             tail: int = 0) -> np.ndarray:
    """Feedback delay ("echo out"): repeats of ``x`` every ``delay`` frames, each
    ``feedback`` quieter, high-passed at 250 Hz so the repeats don't muddy the
    incoming bass. Output length = len(x) + tail."""
    from scipy.signal import butter, sosfilt

    hp = sosfilt(butter(2, 250, "high", fs=rate, output="sos"), x.astype(np.float64), axis=0)
    out = np.zeros((len(x) + tail, 2))
    for k in range(1, repeats + 1):
        a = k * delay
        if a >= len(out):
            break
        seg = hp[:len(out) - a]
        out[a:a + len(seg)] += (feedback ** k) * seg
    return out.astype(np.float32)


def noise_riser(frames: int, rate: int, seed: int = 0, f0: float = 400.0, f1: float = 9000.0
                ) -> np.ndarray:
    """Synthesized riser (copyright-free): stereo white noise through a band-pass
    whose centre sweeps exponentially f0 -> f1, with a rising level; unit peak."""
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((frames, 2))
    n_fft, hop = 2048, 512
    win = np.hanning(n_fft)
    out = np.zeros((frames + n_fft, 2))
    norm = np.zeros(frames + n_fft)
    freqs = np.fft.rfftfreq(n_fft, 1 / rate)
    for start in range(0, frames, hop):
        t = start / max(1, frames - 1)
        fc = f0 * (f1 / f0) ** t
        mask = np.exp(-0.5 * (np.log2(np.maximum(freqs, 1) / fc) / 0.6) ** 2)
        seg = noise[start:start + n_fft]
        if len(seg) < n_fft:
            seg = np.concatenate((seg, np.zeros((n_fft - len(seg), 2))))
        spec = np.fft.rfft(seg * win[:, None], axis=0) * mask[:, None]
        out[start:start + n_fft] += np.fft.irfft(spec, n=n_fft, axis=0) * win[:, None]
        norm[start:start + n_fft] += win ** 2
    out = out[:frames] / np.maximum(norm[:frames], 1e-3)[:, None]
    env = np.linspace(0, 1, frames) ** 2.5
    out *= env[:, None]
    return (out / (np.abs(out).max() + 1e-12)).astype(np.float32)


def hp_sweep(x: np.ndarray, rate: int, f0: float = CUT_SWEEP_HZ[0], f1: float = CUT_SWEEP_HZ[1],
             curve: float = 1.6) -> np.ndarray:
    """The DJ's high-pass filter knob turned up across ``x`` (a tempo cut's last
    bars): STFT mask of a 4th-order-like high-pass whose cutoff rises
    exponentially f0 -> f1 (``curve`` > 1: slow start, the bass leaves first and the
    mids at the end). The reflect padding plus the mask leave the first ~15 ms off
    the dry signal (80 Hz at 0.4: 0.13 at sample 0), so it starts dry and crossfades
    to the filtered audio over ``CUT_SWEEP_XFADE_S``: the first sample is ``x[0]``."""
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
        mask = 1.0 / np.sqrt(1.0 + (fc / f) ** 8)
        seg = pad[a:a + n_fft] * win[:, None]
        out[a:a + n_fft] += np.fft.irfft(np.fft.rfft(seg, axis=0) * mask[:, None], n=n_fft, axis=0) * win[:, None]
        norm[a:a + n_fft] += win ** 2
    out = (out / np.maximum(norm, 1e-6)[:, None])[n_fft:n_fft + n].astype(np.float32)
    w = np.linspace(0, 1, int(CUT_SWEEP_XFADE_S * rate), endpoint=False, dtype=np.float32)[:, None]
    out[:len(w)] = (1 - w) * x[:len(w)] + w * out[:len(w)]     # linear: dry and wet are coherent here
    return out


def _place_riser(out: np.ndarray, rz: dict, rate: int) -> dict:
    """Place one join riser so it lands audible but not dominant (as ``ears.fxcheck``
    hears it, on the global grid's bars and beats: a slow song's native bar is 2 of
    them): the chosen preset first, then the other ``mix_last_bar`` presets from
    the brightest down (a dark whoosh over a chorus whose mids are thinning cannot
    reach +5 dB in its band under the full-band cap: 34 -> 36 measured -5.9 dB), each
    tried on a copy of the last bars; the first audible one is placed, else the one
    with the best novelty SNR. Returns the riser report row (``added`` = the placed
    pcm, for the lift guard)."""
    from ..fills import AUDIBLE_TARGET_DB, FULLBAND_MAX_DB, place_fill
    from ..fx import CONTEXT_FAMILIES, PRESET_BY_NAME, PRESETS, place_fx, render_fx
    end, bpb, rdb = rz["end"], rz["bpb"], rz["rdb"]
    bar_n, beat = rz["grid_bar"], rz["grid_bar"] / rz["grid_beats"]
    n = len(rz["pcm"])
    meta = {"frames": n, "length_beats": n / beat, "kind": "sweep"}
    first = PRESET_BY_NAME.get(rz["preset"])
    fam = CONTEXT_FAMILIES["mix_last_bar"]
    others = sorted((p for p in PRESETS if p.family in fam and p is not first),
                    key=lambda p: (-p.bright, p.name))
    cands = ([first] if first else []) + others[:max(0, RISER_TRIES - 1)]
    a0 = max(0, end - 2 * bar_n - n)
    kw = dict(rate=rate, target_db=float(np.clip(AUDIBLE_TARGET_DB + FX_TARGET_MARGIN_DB + rdb, 0, 12)),
              fullband_max_db=FULLBAND_MAX_DB + min(0.0, rdb))

    def expect_of(buf, e):
        return [np.array(buf[e - k * bar_n - n:e - k * bar_n]) for k in (1, 2) if e - k * bar_n - n >= 0] or None

    def score(r):
        nov = ((r.get("audibility") or {}).get("novelty") or {})
        return min(nov.get("region_snr_db", -99.0), nov.get("phone_region_snr_db", -99.0))
    best = None
    for k, pr in enumerate(cands):
        pcm = rz["pcm"] if k == 0 else place_fx(render_fx(pr, n, rate, rz["seed"], beats=float(bpb)),
                                                 rz["ref"], rate)
        scratch = np.array(out[a0:end], np.float32)
        r = place_fill(scratch, (pcm, meta),
                       end - a0, -15.0 + rdb, None, expect=expect_of(scratch, end - a0), **kw)
        cand = (bool(r.get("audible")), score(r), -k, pr.name, pcm)
        if best is None or cand[:3] > best[:3]:
            best = cand
        if r.get("audible"):
            break
    _, _, _, name, pcm = best
    before = np.array(out[a0:end], np.float32)
    r = place_fill(out, (pcm, meta), end,
                   -15.0 + rdb, None, expect=expect_of(out, end), **kw)
    added = np.array(out[a0:end], np.float32) - before
    return {"end_s": round(end / rate, 2), "preset": name, "gain_db": r.get("gain_db"),
            "limit": r.get("limit"), "audible": r.get("audible"), "tried": k + 1,
            "novelty_snr_db": score(r), **({"override_db": rdb} if rdb else {}),
            "added": (a0, added)}


def _novelty(out: np.ndarray, end: int, win: int, bar_n: int, rate: int) -> dict | None:
    """``ears.fxcheck``'s estimate of what a join window adds over the groove: the
    window [end - win, end) against the same window one and two bars earlier."""
    from ..fills import novelty_audibility
    if end - 2 * bar_n - win < 0 or win < 256:
        return None
    exp = [np.array(out[end - k * bar_n - win:end - k * bar_n]) for k in (1, 2)]
    if min(float(np.mean(np.square(e, dtype=np.float64))) for e in exp) < 1e-7:
        return None           # (near) silent groove: nothing to judge against
    under = np.array(out[end - win:end])
    return novelty_audibility(np.zeros_like(under), under, exp, rate, window=win)


def _lift_guard(out: np.ndarray, k: int, end: int, bar_n: int, bpb: int, rate: int,
                riser_added, in_window) -> dict:
    """Fill + riser + the incoming intro's own end lift share the join's last beat
    (the critic cannot tell them apart: a +4.2 dB "fill" at 8:51 was the three
    stacked). When their full-band novelty over the groove exceeds ``LIFT_MAX_DB``
    in the last beat or half beat, the incoming deck's fader is dipped over the shortest of
    those spans that is over (<= 9 dB, for as long as that helps; eased in and back out, so the
    downbeat is clean), then the riser is pulled down over the same span, never under
    ``RISER_KEEP_DB`` in its own window, the last beat (DJAI-085: audible and a flavour). A dip can
    take away what the riser's audibility leaned on (it was placed over the deck's own lift): its
    head, before the last half beat, then comes back up as far as the limit allows. Judged after
    the overlap ride, whose release rises under this very window."""
    from ..fills import AUDIBLE_MIN_DB
    beat = max(256, bar_n // max(1, bpb))
    half = max(256, beat // 2)
    wins = (beat, half)

    ends = [end] + ([in_window[2]] if in_window is not None and abs(in_window[2] - end) > 2 else [])

    def worst(ws=wins):
        r = [_novelty(out, e, w, bar_n, rate) for w in ws for e in ends]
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
        r = _novelty(out, end, beat, bar_n, rate)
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


def place_join_effects(st: RenderState) -> tuple[list, list, list]:
    """Once every deck is in: the master ride over each overlap, then each join's riser and the lift guard,
    then the cue fills of intros that play alone. Returns (rides, riser rows, lift-guard rows)."""
    out, buf, rate, ceiling_dbtp, decks = st.out, st.buf, st.rate, st.ceiling_dbtp, st.decks
    overlaps, risers, events, cut_rows, bridge_rows = st.overlaps, st.risers, st.events, st.cut_rows, st.bridge_rows
    lift_windows, cue_windows = st.lift_windows, st.cue_windows
    st.prev_track = None
    st.out = out = out[:_last_sounding(out, buf) + 1]
    rides = []
    for a, b, r in overlaps:
        rides.append(overlap_ride(out, a, b, r, rate, ceiling_dbtp))
        buf.drop()
    riser_levels = []
    lift_rows = []
    for rz in risers:
        end = rz["end"]
        if end - len(rz["pcm"]) < 0 or end > len(out):
            continue
        from ..transition_fx import place_join_effect
        row = place_join_effect(out, rz, rate)
        riser_levels.append(row)
        if row.get("preset") != rz["preset"]:
            for ev in events:
                if ev.get("event") == "echo_out_and_riser" and ev["deck"] == decks[rz["join"]].name:
                    ev["riser"], ev["riser_first_choice"] = row["preset"], rz["preset"]
            for cr in cut_rows + bridge_rows:
                if cr["from"] == decks[rz["join"]].name:
                    cr["riser"] = row["preset"]
        lift_rows.append(_lift_guard(out, rz["join"], end, rz["grid_bar"], rz["grid_beats"], rate, row.get("added"),
                                     lift_windows.get(rz["join"])))
        row.pop("added", None)
    for end, bar_n, bpb, win, k in cue_windows:
        if end <= len(out):
            lift_rows.append({**_lift_guard(out, k - 1, end, bar_n, bpb, rate, None, win),
                              "at": "cue after tempo cut" if k else "first cue"})
    buf.drop()
    return rides, riser_levels, lift_rows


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
    b8, e8 = local[n - uo], local[n]
    bpb8 = max(1, int(round(sum(bar_beats(d, first + n - k, rate) for k in range(1, uo + 1)) / uo)))
    beat = (e8 - b8) // bpb8
    dry = y[b8:e8]
    # DJAI-058: every effect ends exactly at the transition downbeat -- the
    # echo repeats decay inside the last bar and are silent at the cue
    wet = echo_out(dry, beat // 2, rate, feedback=0.5, tail=0)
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
    # riser from the synthesized FX bank (fx.py), one bar long, ending exactly
    # on the handover downbeat (DJAI-057/058), leveled under the music
    from ..transition_fx import effect_for      # DJAI-090: varied across the set
    rise, preset, fx_keys = effect_for(decks, cuts, i, e8 - b8, rate, y[b8 - (e8 - b8):b8], bpb8)
    # placed after all decks are summed so its level is set against the
    # real overlap (both songs), audible but under the music (fills.place_fill)
    risers.append({"pcm": rise, "end": o0 + e8, "bpb": bpb8,
                   "rdb": float((d.info.get("overrides") or {}).get("riser_db", 0.0)),
                   "preset": preset.name, "seed": i, "ref": np.array(y[b8 - (e8 - b8):b8]),
                   "join": i, "bar_n": e8 - b8, "grid_bar": int(local[n] - local[n - 1]),
                   "grid_beats": bar_beats(d, first + n - 1, rate), **fx_keys})
    events.append({"deck": d.name, "event": "echo_out_and_riser", "riser": preset.name,
                   "output_s": a0 / rate, "bar_s": (e8 - b8) / rate})
    return gone_local, b8, e8, preset
