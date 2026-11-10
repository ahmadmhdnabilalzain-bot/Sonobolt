"""A reusable kick-scratch layer, played by a human-like hand, over a normal blend of A into B (DJAI-283..286).

Demo and gate work only: scratches stay OFF in customer mixes; nothing in the planner or renderer imports this.

What the owner asked for, and where each part is built:
* Scratches go ON TOP of a normal blend: "applying scratches doesn't mean you don't blend the two tracks; it goes on top
  of them to smoothen things out" (DJAI-285). ``blend_scratch`` blends A into B on the bar grid. A's last ``sweep_bars``
  get a rising high-pass, and A's last beat is echoed out at B's tempo. B's ``overlap_bars`` before its drop bar play
  under A with their lows cut and their level rising. Lows come from one deck at a time: A's lows are carved under the
  scratch bars and B's lows come in on the 1. A stops on the 1, so B's drop bar lands its full energy there.
* The scratch layer (``kick_scratch_layer``) takes a timeline (length, B's 1, the tempo of the INCOMING song), B's kick, the
  number of bars and a level, so a beat bridge can call it too.
* A performance arc, not an effect button (DJAI-286):
  - The arc: relaxed quarter-note babies first, then eighths, then 16th stabs in the last beat. Peak speed rises across
    the build and is highest just before B lands. Accents fall on beats 1 and 3.
  - Per stroke: seeded variation of peak speed (+-12 %) and push length (+-10 %). The backstroke is slower than the push
    (by 15-35 %).
  - Timing is humanised within a few ms of B's grid (``scratch_ttm.Humanise``, SD 1.5 ms, clipped at 2.5 SD).
* Real stroke motion (DJAI-283): minimum-jerk strokes, so the speed goes 0 -> peak -> 0 and the pitch sweeps. Peak speed
  is capped so the kick's fundamental stays under 250 Hz.
* Space and warmth (DJAI-284): saturation (drive 2.5: it also gives the kick harmonics over 200 Hz, where phones and
  laptops play it), parallel compression (glue, and the quiet pushes come up against the pulls), a short room send and a dotted-1/8 echo at low feedback. Both sends are
  high-passed (the lows stay dry and mono) and faded out by B's 1. Fader edges are 8 ms.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import SAMPLE_RATE as SR
from . import scratch_bus as B
from . import scratch_kick as K
from . import scratch_transitions as X
from . import scratch_ttm as S

BASE_PEAK, TOP_PEAK = 2.2, 3.0     # x nominal: first stroke, last strokes (choices; every sounding stroke stays >= 1.3x for R33)
ACCENT = 1.12                      # beats 1 and 3
JITTER = 0.12                      # +-12 % peak speed per stroke
LEN_JITTER = 0.10                  # +-10 % push length
BACK_SLOW = (1.15, 1.35)           # the backstroke takes this much longer than the push (slower, as a hand pulls back)
F0_CAP_HZ = 250.0                  # the kick's fundamental never above this at the fastest point (no squeal)
FORWARD_LIFT_DB = 10.0             # pushes 10 dB over pulls (smoothed over 10 ms): R32 found the pushes under the blend's beat
EDGE_MS = 8.0                      # fader edges: smooth, no abrupt starts
SEND_HP_HZ = 250.0                 # sends high-passed: the lows stay dry and mono
SPACE_BUS = dict(K.KICK_BUS, saturation_on=True, drive=2.5, bias=0.03, ny_on=True, reverb_on=True, reverb_send=0.18,
                 dip_on=True, dip_hz=2500.0, dip_db=6.0, dip_q=0.7, lookahead_ms=5.0, limiter_release_ms=80.0,    # the bus's peaking EQ as a +6 dB presence lift:
                 #   a forward kick's mids (its click) were under the blend in R32 while its reversed pull stood 20 dB out;
                 #   a slower limiter (5 ms lookahead): at +4 LU its 1.5 ms gain moves made 2 clicks (R14)
                 throw_on=True, throw_note="1/8.", throw_feedback=0.25, throw_level_db=-10.0, throw_hp_hz=300.0)


@dataclass
class ScratchLayer:
    dry: np.ndarray                    # (n, 2) the scratch through the bus, no sends
    sends: np.ndarray                  # (n, 2) room + echo returns, high-passed, faded out by B's 1
    stroke_speeds: list = field(default_factory=list)   # per sounding stroke {t, min, peak, dur} (R33, R34)
    plan: list = field(default_factory=list)            # per planned stroke: step, kind, peak, push, back
    span: tuple | None = None
    report: dict = field(default_factory=dict)


def kick_f0(kick: np.ndarray, sr: int = SR) -> float:
    """The kick's fundamental: the strongest FFT bin between 30 and 200 Hz."""
    x = K._mono(kick)
    n = max(len(x), 1 << 14)
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)), n))
    f = np.fft.rfftfreq(n, 1 / sr)
    sel = (f >= 30) & (f <= 200)
    return float(f[sel][np.argmax(p[sel])])


def arc_plan(bars: int, seed: int = 0, max_peak: float = 3.0, stabs_only: bool = False) -> list[dict]:
    """The strokes of the arc over ``bars`` bars (16ths from the section's start):
    * every bar but the last: quarter-note babies (push on the beat, a slower audible pull back);
    * the last bar's first three beats: eighth-note babies;
    * its last beat: a 16th zig-zag on the record (push on 12, pull back, push on 14), fader open, cut by the golden gap.
    Peak speed rises with u^1.5 from BASE_PEAK to TOP_PEAK, accents on beats 1 and 3, +-JITTER per stroke, capped at
    ``max_peak``. ``stabs_only``: the same arc with the fader cutting every backstroke (forward sounds only)."""
    rng = np.random.default_rng(seed)
    total = bars * 16
    last = (bars - 1) * 16
    steps = [b * 16 + q for b in range(bars - 1) for q in (0, 4, 8, 12)] + [last + e for e in (0, 2, 4, 6, 8, 10)]
    plan = []
    for i, st in enumerate(steps):
        nxt = steps[i + 1] if i + 1 < len(steps) else last + 12
        u = st / total
        peak = BASE_PEAK + (TOP_PEAK - BASE_PEAK) * u ** 1.5
        if st % 8 == 0:
            peak *= ACCENT
        peak = float(min(peak * rng.uniform(1 - JITTER, 1 + JITTER), max_peak))
        room = nxt - st
        push = (1.0 if room >= 4 else 0.65) * rng.uniform(1 - LEN_JITTER, 1 + LEN_JITTER)
        back = min(push * rng.uniform(*BACK_SLOW), room - push - 0.45)
        plan.append(dict(step=st, kind="stab" if stabs_only else "baby", peak=round(peak, 3), push=round(push, 3),
                         back=round(back, 3), accent=st % 8 == 0))
    d1 = 0.85 * rng.uniform(0.95, 1.05)                  # push on 12; the pull (slower) fills the rest up to 14
    for st, kind, dur in ((last + 12, "zig_push", d1), (last + 12 + d1, "zig_pull", 2.0 - d1),
                          (last + 14, "zig_push", 0.85 * rng.uniform(0.95, 1.05))):
        peak = float(min(TOP_PEAK * rng.uniform(1 - JITTER, 1 + JITTER) * (0.85 if kind == "zig_pull" else 1.0), max_peak))
        plan.append(dict(step=round(st, 3), kind=kind, peak=round(peak, 3), push=round(dur, 3), back=0.0,
                         accent=False))
    return plan


def plan_pattern(plan: list[dict], bpm: float, bars: int, sample_deg: float) -> S.Pattern:
    """Minimum-jerk strokes (speed 0 -> peak -> 0) from the plan. A stroke's span is set by its peak speed (min-jerk peak =
    1.875 x mean), at most 90 % of the sample. Babies and the zig-zag keep the fader open (the pull sounds); stabs open it
    on the grid line and cut the backstroke."""
    mv, fd = [], []
    first_open = plan[0]["kind"] != "stab"
    is_open = first_open
    zig_span = None
    for i, p in enumerate(plan):
        span = min(S._span(p["push"], bpm, p["peak"] / 1.875), 0.9 * sample_deg)
        if p["kind"] in ("baby", "stab"):
            mv += [S.Move(p["step"], p["push"], span, lead_ms=S.LEAD_MS),   # 51 ms for stabs too: with 15 ms the record
                   #   was still slow on the grid line and the stab sounded ~20 ms late (R31, pair 2)
                   S.Move(p["step"] + p["push"], p["back"], S.CUE)]
            if p["kind"] == "stab":
                fd += [S.Fader(p["step"], "open", EDGE_MS), S.Fader(p["step"] + p["push"] * 0.9, "closed", EDGE_MS)]
                is_open = False
            continue
        if not is_open:
            fd.append(S.Fader(max(p["step"] - 0.3, 0.0), "open", EDGE_MS))
            is_open = True
        if p["kind"] == "zig_push" and zig_span is None:
            zig_span = span
            mv.append(S.Move(p["step"], p["push"], span, lead_ms=S.LEAD_MS))
        elif p["kind"] == "zig_pull":
            mv.append(S.Move(p["step"], p["push"], 0.15 * zig_span))      # back most of the way, not to the sticker
        else:
            mv.append(S.Move(p["step"], p["push"], min(0.15 * zig_span + span, 0.9 * sample_deg)))
    end = plan[-1]["step"] + plan[-1]["push"]
    if end < bars * 16:
        mv.append(S.Move(end, bars * 16 - end, S.CUE))
    return S.Pattern("kick_arc", bars * 16, tuple(mv), tuple(fd), None, "open" if first_open else "closed",
                     "arc: quarter babies, eighth babies, a 16th zig-zag into B; min-jerk strokes, back slower than push",
                     "owner DJAI-283..286; TTM baby/stab; Hansen P3 (min-jerk, back stroke speed)")


def _hp(x: np.ndarray, hz: float, sr: int = SR) -> np.ndarray:
    return sosfiltfilt(butter(4, hz, btype="high", fs=sr, output="sos"), x, axis=0)


def _fade_out_by(x: np.ndarray, t_end: float, ms: float = 60.0, sr: int = SR) -> np.ndarray:
    y = np.array(x, copy=True)
    i1 = int(t_end * sr)
    i0 = max(0, i1 - int(ms / 1000 * sr))
    if i1 > i0:
        y[i0:i1] *= (np.cos(np.linspace(0, np.pi / 2, i1 - i0)) ** 2)[:, None]
    y[i1:] = 0.0
    return y


def stroke_speeds(r: S.Render, offset: float) -> list[dict]:
    """Per sounding stroke of a render (``scratch_ttm.sound_windows``): its start (timeline s), min and peak |speed| and
    duration, from the record-position curve."""
    out = []
    for a, b in r.windows:
        seg = np.abs(r.speed[int(a * r.sr):max(int(b * r.sr), int(a * r.sr) + 1)])
        out.append(dict(t=round(a + offset, 4), min=round(float(seg.min()), 3), peak=round(float(seg.max()), 3),
                        dur=round(b - a, 4)))
    return out


def kick_scratch_layer(n: int, tb: float, bpm: float, source: S.Source, bars: int = 2, gain_db: float = 0.0,
                       seed: int = 0, space: bool = True, stabs_only: bool = False, rules: X.Rules = X.Rules()) -> ScratchLayer:
    """The scratch layer for any timeline: ``n`` samples, B's 1 at ``tb`` s, ``bpm`` = the INCOMING song's tempo (its
    grid), ``bars`` of arc ending ``rules.gap_ms`` before ``tb``, the scratch channel at ``gain_db``."""
    start = tb - bars * 240.0 / bpm
    if start < 0:
        raise ValueError("the timeline has no room for the scratch bars before B's 1")
    f0 = kick_f0(source.audio)
    cap = F0_CAP_HZ / max(f0, 1.0)
    plan = arc_plan(bars, seed, max_peak=cap, stabs_only=stabs_only)
    sample_deg = len(source.audio) / SR * S.NOMINAL_DEG_S
    s = B.settings(**(SPACE_BUS if space else K.KICK_BUS))
    pat = S.end_before(plan_pattern(plan, bpm, bars, sample_deg), bpm, X.render_gap(rules, s))
    r = S.render(pat, bpm, source, humanise=S.Humanise(seed=seed, timing_ms=1.5, speed=0.0, fader_ms=1.0))
    y = K._mono(r.audio)
    if FORWARD_LIFT_DB:          # the push lands on the beat, where the blend's own hits mask it: lift it against the pull
        fwd = (np.asarray(r.speed) > 0).astype(float)
        k = max(1, int(0.01 * SR))
        fwd = np.convolve(fwd, np.ones(k) / k, mode="same")[:len(y)]
        y = y * 10 ** (FORWARD_LIFT_DB * fwd / 20)
    x = np.zeros(n)
    i = int(round(start * SR))
    x[i:i + len(y)] = y[:max(0, n - i)]
    span = (start + r.windows[0][0], start + r.windows[-1][1]) if r.windows else None
    out = B.process(x, bpm, s, gain_db=gain_db, n_out=n, throw_windows=[span] if span else ())
    dry = X._mute_from(out.scratch, tb - rules.gap_ms / 1000.0)
    sends = np.zeros((n, 2))
    if space:
        sends = _fade_out_by(_hp(out.reverb + out.throw, SEND_HP_HZ), tb)
    speeds = stroke_speeds(r, start)
    rep = dict(kick_f0_hz=round(f0, 1), peak_cap=round(cap, 2), plan=plan, strokes_sounding=len(speeds),
               bus="SPACE_BUS" if space else "KICK_BUS", gain_db=gain_db, seed=seed, bpm=bpm,
               humanise="timing SD 1.5 ms (clipped 2.5 SD), fader SD 1 ms")
    return ScratchLayer(dry, sends, speeds, plan, span, rep)


# ---------------------------------------------------------------- the blend underneath
SWEEP_HZ = (30.0, 900.0)


def blend_scratch(a: X.Song, a_final_bar: int, b: X.Song, b_drop_bar: int, source: S.Source, gain_db: float = -6.0,
                  seed: int = 0, bars: int = 2, overlap_bars: int = 2, sweep_bars: int = 4, b_bars: int = 2,
                  space: bool = True, stabs_only: bool = False, b_entry_db: float = -12.0, b_before_db: float = -6.0,
                  a_last_bar_db: float = -3.0,
                  rules: X.Rules = X.Rules()) -> X.Transition:
    """A blended into B with the kick scratch on top. A must already be at B's tempo. B's bar ``b_drop_bar`` lands on A's
    next bar line ("the 1", ``tb``); B's ``overlap_bars`` before it play under A, lows cut, rising from ``b_entry_db``."""
    if abs(a.bpm - b.bpm) > 0.05:
        raise ValueError("blend_scratch is beat-matched: A and B need the same tempo")
    bar = a.bar()
    a0 = a.bar_start(a_final_bar - sweep_bars)          # one bar of plain A before the sweep
    tb = a.bar_start(a_final_bar + 1) - a0
    n = int((tb + b_bars * b.bar() + 1.5) * SR)
    a_full = X._a_track(a, a0, n)
    # A: rising high-pass over the last sweep_bars, lows carved under the scratch bars, echo-out of its last beat, out at 1
    t_sw = tb - sweep_bars * bar
    i0, i1 = int(t_sw * SR), int(tb * SR)
    a_dry = a_full.copy()
    a_dry[i0:i1] = X.sweep_hpf(a_full[i0:i1], *SWEEP_HZ)
    a_dry = K.low_cut(a_dry, tb - bars * bar, tb)
    beat = 60.0 / b.bpm
    j0 = int((tb - beat) * SR)
    _, echo = X.echo_out(a_dry[j0:i1], b.bpm, n - j0)
    a_echo = np.zeros((n, 2))
    a_echo[j0:] = _hp(echo, SEND_HP_HZ)
    a_echo = _fade_out_by(a_echo, tb + 2 * beat, ms=400.0)
    t = np.arange(n) / SR
    fade = np.clip((t - (tb - bar)) / bar, 0.0, 1.0) * a_last_bar_db
    a_dry = X._fade_cut(a_dry * (10 ** (fade / 20))[:, None], tb)
    # B: from overlap_bars before its drop bar, lows cut until the 1, level rising (linear in dB) to 0 dB at the 1
    t_b_song = b.bar_start(b_drop_bar) - overlap_bars * b.bar()
    t_b_clip = tb - overlap_bars * b.bar()
    b_track = np.zeros((n, 2))
    s0 = int(round(t_b_song * SR))
    c0 = int(round(t_b_clip * SR))
    if s0 < 0:
        c0, s0 = c0 - s0, 0
    seg = b.audio[s0:s0 + n - c0].astype(np.float64)
    b_track[c0:c0 + len(seg)] = seg
    ramp = np.ones(n)
    k0, k1 = c0, int(tb * SR)
    if k1 > k0:
        ramp[k0:k1] = 10 ** (np.linspace(b_entry_db, b_before_db, k1 - k0) / 20)
    b_track = K.low_cut(b_track * ramp[:, None], max(0.0, c0 / SR - 0.05), tb - 0.03)   # lows fully back by the 1
    layer = kick_scratch_layer(n, tb, b.bpm, source, bars, gain_db, seed, space, stabs_only, rules)
    rep = X.assess(a, a_final_bar, b, rules)
    rep.update(scratch=dict(span=layer.span, tones=layer.report["strokes_sounding"]), source=source.label,
               pattern="kick_arc" + ("_stabs" if stabs_only else ""), layer=layer.report, stroke_speeds=layer.stroke_speeds,
               a_cuts_s=[tb], sends=dict(reverb=space, throw=space), scratch_gain_db=gain_db,
               blend=dict(clip_start_in_a_s=round(a0, 4), sweep=dict(from_s=round(t_sw, 4), hz=SWEEP_HZ),
                          a_low_cut_from_s=round(tb - bars * bar, 4), a_echo_out="last beat, 1/4 at B's tempo",
                          b_drop_bar=b_drop_bar, b_enters_clip_s=round(max(c0, 0) / SR, 4), b_entry_db=b_entry_db,
                          b_before_db=b_before_db, a_last_bar_db=a_last_bar_db,
                          b_lows_from_s=round(tb, 4)))
    parts = dict(a=a_dry, music_reverb=a_echo, b=b_track, scratch=layer.dry, scratch_reverb=layer.sends)
    tr = X._finish("blend_scratch", parts, tb, rep, layer.dry, b_track, rules.gap_ms)
    tr.report.update(b_beat1_error_ms=0.0, b_on_grid=True,
                     b_note="B plays from before the 1 in a blend; its drop bar is placed on the 1 by construction")
    return tr
