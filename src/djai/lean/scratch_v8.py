"""Scratch v8 (DJAI-294): a scratch-in built from the reference performances, not from rules alone.

Demo and gate work only: scratches stay OFF in customer mixes; nothing in the planner or renderer imports this.

The measurements behind every number here are in research/scratching/reference/ANALYSIS (Mr Viktor's "Daily Thrill"
freestyle and DJ Blakey's "90s hip hop mix", research data only; never their audio):
* Source: B's own short mid-range hit, in key by construction. First choice is its first sung word or vowel from B's
  vocal stem (``pick_vocal_hit``): fundamental 120-450 Hz, centroid 500-1500 Hz, 10 % rolloff over 150 Hz, steady
  pitch for at least 80 ms, B's drums at least 15 dB under it. The fallback is B's snare or clap from the drums stem
  (``pick_snare_hit``). Never a sub kick: v7's 41 Hz kick sat 3.5 octaves under real scratching (centroid 65 vs 765 Hz).
* Motion, transferred from Mr Viktor's statistics (his distributions, not his performance; ``reference_plan``):
  - strokes of about 95 ms;
  - each push starts at full speed and slows (``dive``), so the level rises in a few ms (his median 15 ms) and the
    pitch falls (his p90 0.8 octave inside a stroke);
  - an audible pull back, slower than the push;
  - about a third of the strokes are chirps, the fader cut at the turn (his 16-39 % fader-cut share);
  - peak speed up to about 2.3x;
  - the density builds across the section: 1 stroke on the first beat, 2, then 3 to 4 per beat (his 1.6-2.2 sweeps
    per beat, Blakey's 2.3-3.7);
  - seeded variation; timing humanised a few ms on B's grid.
* Placement, from Blakey's scratch-ins (``scratch_in``): 2-6 beats, ending 0-0.7 beat before B's 1. A keeps playing
  under it at its level, only its lows trimmed (-4 dB shelf, no carve, no fade). A stops at the 1 and B comes in on the 1
  with a hard cut.
* Level: the scratch about 1 LU under the music (Mr Viktor: -2.2 LU median, -3.0 .. +0.6).

``scratch_fn`` adapts the layer to the beat bridge's ``ScratchFn`` interface (``bridge_beat.ScratchRequest`` ->
``ScratchLayer``), so the bridge uses this layer instead of its stand-in kick scratch.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

from . import SAMPLE_RATE as SR
from . import scratch_bus as B
from . import scratch_layer as L
from . import scratch_transitions as X
from . import scratch_ttm as S

HIT_F0_HZ = (120.0, 450.0)
HIT_CENTROID_HZ = (500.0, 1500.0)
HIT_ROLLOFF10_MIN = 150.0
HIT_STEADY_MS = 80.0
HIT_BLEED_DB = 15.0
HIT_LEN_S = (0.15, 0.40)
SECTION_BEATS = 4              # Blakey: 2-6 beats; one bar
END_BEATS_BEFORE = 0.25        # Blakey: ends 0-0.7 beat before B's 1 (also >= the golden gap)
A_LOWS_DB = -4.0               # A under the scratch: lows trimmed only (Blakey: -2.3 .. +0.9 dB)
LU_TARGET = -1.0               # scratch minus music (Mr Viktor median -2.2, the coordinator's -3..+1)
PEAK = (1.3, 2.3)              # x nominal: first strokes, last strokes (Mr Viktor p90 2.28)
PUSH_STEPS = 0.62              # about 95 ms at 98 BPM
CHIRP_SHARE = 1 / 3
REF_BUS = dict(X.LESSON_BUS, saturation_on=True, drive=1.2, bias=0.0, reverb_on=True, reverb_send=0.10)
"""The lesson bus (EQ pocket: 150 Hz high-pass and the 3.2 kHz dip, -1 dBFS limiter), light saturation and a short room:
the source is already mid-range, so v6/v7's presence lift, forward lift and heavy drive are gone."""


# ---------------------------------------------------------------- the source
def _mono(x):
    x = np.asarray(x, np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def hit_measures(seg: np.ndarray, drums: np.ndarray | None = None, sr: int = SR) -> dict:
    """The pass measures of a candidate hit: median f0 and the longest steady-pitch run (pYIN), centroid and 10 % rolloff
    of its loud frames, and how far B's drums sit under it."""
    import librosa
    m = _mono(seg).astype(np.float32)
    f0, vf, _ = librosa.pyin(m, fmin=70, fmax=1000, sr=sr, frame_length=2048, hop_length=256)
    ok = vf & np.isfinite(f0)
    run, best = 0, 0
    for i in range(len(f0)):
        if ok[i] and i and ok[i - 1] and abs(12 * np.log2(f0[i] / f0[i - 1])) < 0.5:
            run += 1
            best = max(best, run)
        else:
            run = 0
    S_ = np.abs(librosa.stft(m, n_fft=2048, hop_length=512)) ** 2
    lev = 10 * np.log10(S_.sum(0) + 1e-12)
    loud = lev >= lev.max() - 10
    out = dict(f0_hz=float(np.median(f0[ok])) if ok.any() else None, steady_ms=best * 256 / sr * 1000,
               centroid_hz=float(np.median(librosa.feature.spectral_centroid(S=S_, sr=sr)[0][loud])),
               rolloff10_hz=float(np.median(librosa.feature.spectral_rolloff(S=S_, sr=sr, roll_percent=0.10)[0][loud])))
    if drums is not None:
        out["bleed_db"] = float(10 * np.log10(np.mean(_mono(seg) ** 2) + 1e-12) - 10 * np.log10(np.mean(_mono(drums) ** 2) + 1e-12))
    return out


def hit_passes(h: dict) -> bool:
    return (h["f0_hz"] is not None and HIT_F0_HZ[0] <= h["f0_hz"] <= HIT_F0_HZ[1] and h["steady_ms"] >= HIT_STEADY_MS
            and HIT_CENTROID_HZ[0] <= h["centroid_hz"] <= HIT_CENTROID_HZ[1] and h["rolloff10_hz"] >= HIT_ROLLOFF10_MIN
            and h.get("bleed_db", 99.0) >= HIT_BLEED_DB)


def pick_vocal_hit(vocals: np.ndarray, drums: np.ndarray, t_from: float = 0.0, t_to: float | None = None,
                   sr: int = SR, max_candidates: int = 40) -> tuple[np.ndarray | None, dict]:
    """B's first sung word or vowel that passes the bounds: vocal-stem onsets (librosa, on the stem) in [t_from, t_to],
    each cut from its onset to the next onset or the end of its sound, 150-400 ms, faded (1 ms in, 20 ms out)."""
    import librosa
    v = _mono(vocals)
    t_to = t_to if t_to is not None else len(v) / sr
    ons = librosa.onset.onset_detect(y=v.astype(np.float32), sr=sr, hop_length=256, units="time", backtrack=True)
    ons = [t for t in ons if t_from <= t <= t_to][:max_candidates]
    tried = []
    for k, t in enumerate(ons):
        nxt = ons[k + 1] if k + 1 < len(ons) else t + HIT_LEN_S[1]
        ln = float(np.clip(nxt - t, HIT_LEN_S[0], HIT_LEN_S[1]))
        i0, i1 = int(t * sr), int((t + ln) * sr)
        seg = vocals[i0:i1]
        if len(seg) < int(HIT_LEN_S[0] * sr) or not np.any(seg):
            continue
        h = hit_measures(seg, drums[i0:i1], sr)
        h.update(t=round(float(t), 3), length_s=round(ln, 3), passes=hit_passes(h))
        tried.append(h)
        if h["passes"]:
            return S.trim_to_transient(_mono(seg)), dict(method="B's first sung word/vowel that passes", hit=h, tried=len(tried))
    return None, dict(method="no vocal hit passed", tried=tried[:12])


def pick_snare_hit(drums: np.ndarray, t_from: float = 0.0, sr: int = SR, length_s: float = 0.2) -> tuple[np.ndarray, dict]:
    """Fallback: B's loudest snare/clap-like drum hit (most energy at 200 Hz-5 kHz, least under 150 Hz) after t_from."""
    from .ears import scratch_judge as J
    d = _mono(drums)
    acts = [a for a in J.attacks(d, sr, floor_rel_db=-20.0) if a["t"] >= t_from]
    best, info = None, None
    for a in acts[:60]:
        i0 = int(a["t"] * sr) - int(0.002 * sr)
        seg = d[max(0, i0):i0 + int(length_s * sr)]
        mid = sosfiltfilt(butter(4, [200.0, 5000.0], btype="band", fs=sr, output="sos"), seg)
        low = sosfiltfilt(butter(4, 150.0, btype="low", fs=sr, output="sos"), seg)
        score = 10 * np.log10(np.mean(mid ** 2) + 1e-12) - 10 * np.log10(np.mean(low ** 2) + 1e-12)
        if best is None or score > info["mid_over_low_db"]:
            best, info = seg, dict(t=round(a["t"], 3), mid_over_low_db=round(float(score), 1))
    return S.trim_to_transient(best), dict(method="B's snare/clap (drums stem)", hit=info)


# ---------------------------------------------------------------- the motion
def reference_plan(beats: int = SECTION_BEATS, seed: int = 0) -> list[dict]:
    """Strokes over ``beats`` beats (16th steps from the section's start), building toward B: one stroke on the first
    beat, two on the second (eighths), then 16ths. Each stroke is a push (``dive``: full speed on the grid line, slowing)
    and an audible pull back; about a third are chirps (the fader cut around the turn). Peak speed rises from PEAK[0] to
    PEAK[1] with +-12 % per stroke; push length PUSH_STEPS +-15 %; the pull 15-35 % longer than the push."""
    rng = np.random.default_rng(seed)
    total = beats * 4
    steps = []
    for b in range(beats):
        frac = b / max(beats - 1, 1)
        if frac < 0.25:
            steps += [b * 4]
        elif frac < 0.6:
            steps += [b * 4, b * 4 + 2]
        else:
            steps += [b * 4, b * 4 + 1, b * 4 + 2, b * 4 + 3] if b < beats - 1 else [b * 4, b * 4 + 1, b * 4 + 2]
    plan = []
    for i, st in enumerate(steps):
        nxt = steps[i + 1] if i + 1 < len(steps) else total - END_BEATS_BEFORE * 4
        room = nxt - st
        u = st / total
        peak = float((PEAK[0] + (PEAK[1] - PEAK[0]) * u) * rng.uniform(0.88, 1.12))
        push = float(min(PUSH_STEPS * rng.uniform(0.85, 1.15), room * 0.45))
        back = float(min(push * rng.uniform(1.15, 1.35), room - push - 0.05))
        kind = "chirp" if rng.random() < CHIRP_SHARE else "baby"
        plan.append(dict(step=st, kind=kind, peak=round(peak, 3), push=round(push, 3), back=round(back, 3)))
    return plan


def plan_to_pattern(plan: list[dict], bpm: float, beats: int, sample_deg: float) -> S.Pattern:
    """Pushes as ``dive`` strokes (fast start: the level rises in ms, the pitch falls), pulls back to the cue (minimum
    jerk, audible), chirps with the fader closed for 25-35 ms around the turn."""
    mv, fd = [], []
    for p in plan:
        span = min(S._span(p["push"], bpm, p["peak"] / 1.6), 0.9 * sample_deg)     # dive peak about 1.6 x its mean
        mv += [S.Move(p["step"], p["push"], span, "dive", lead_ms=S.STAB_LEAD_MS),
               S.Move(p["step"] + p["push"], p["back"], S.CUE)]
        if p["kind"] == "chirp":
            fd.append(S.Fader(p["step"] + p["push"], "click", hold_ms=30.0, align="centre"))
    end = plan[-1]["step"] + plan[-1]["push"] + plan[-1]["back"]
    if end < beats * 4:
        mv.append(S.Move(end, beats * 4 - end, None, "hold"))
    return S.Pattern("reference_scratch", beats * 4, tuple(mv), tuple(fd), None, "open",
                     "a build: 1, 2, then 3-4 strokes per beat; dive pushes, audible pulls, a third chirped",
                     "Mr Viktor's stroke statistics; Blakey's scratch-in placement (DJAI-294)")


@dataclass
class RefLayer:
    dry: np.ndarray
    sends: np.ndarray
    stroke_speeds: list = field(default_factory=list)
    onsets: list = field(default_factory=list)
    span: tuple | None = None
    plan: list = field(default_factory=list)
    report: dict = field(default_factory=dict)


def reference_layer(n: int, tb: float, bpm: float, source: S.Source, beats: int = SECTION_BEATS, gain_db: float = 0.0,
                    seed: int = 0, rules: X.Rules = X.Rules(), stop_s: float | None = None) -> RefLayer:
    """The scratch layer on any timeline: ``beats`` beats of the reference-shaped build ending about a quarter beat before
    ``tb`` (B's 1), at ``bpm`` (B's grid), through ``REF_BUS`` at ``gain_db``; the room send stops at ``tb``."""
    beat = 60.0 / bpm
    start = tb - beats * beat
    if start < 0:
        raise ValueError("no room for the scratch before B's 1")
    plan = reference_plan(beats, seed)
    sample_deg = len(source.audio) / SR * S.NOMINAL_DEG_S
    s = B.settings(**REF_BUS)
    gap_ms = max(rules.gap_ms, END_BEATS_BEFORE * beat * 1000)
    pat = S.end_before(plan_to_pattern(plan, bpm, beats, sample_deg), bpm, gap_ms)
    r = S.render(pat, bpm, source, humanise=S.Humanise(seed=seed, timing_ms=1.5, speed=0.0, fader_ms=1.0))
    x = np.zeros(n)
    i = int(round(start * SR))
    y = _mono(r.audio)
    x[i:i + len(y)] = y[:max(0, n - i)]
    out = B.process(x, bpm, s, gain_db=gain_db, n_out=n)
    stop = min(tb, stop_s or tb)
    dry = X._mute_from(out.scratch, stop - gap_ms / 1000.0)
    sends = L._fade_out_by(sosfiltfilt(butter(4, 250.0, btype="high", fs=SR, output="sos"), out.reverb, axis=0), stop)
    speeds = L.stroke_speeds(r, start)
    span = (start + r.windows[0][0], start + r.windows[-1][1]) if r.windows else None
    return RefLayer(dry, sends, speeds, [start + o for o in r.onsets], span, plan,
                    dict(beats=beats, bpm=bpm, gain_db=gain_db, seed=seed, bus="REF_BUS", gap_ms=round(gap_ms, 1),
                         strokes=len(plan), chirps=sum(p["kind"] == "chirp" for p in plan)))


# ---------------------------------------------------------------- the scratch-in
def scratch_in(a: X.Song, a_final_bar: int, b: X.Song, source: S.Source, gain_db: float = -6.0, seed: int = 0,
               beats: int = SECTION_BEATS, context_bars: int = 3, b_bars: int = 2, a_lows_db: float = A_LOWS_DB,
               rules: X.Rules = X.Rules()) -> X.Transition:
    """Blakey's scratch-in: A plays its last bars (its lows trimmed ``a_lows_db`` under the scratch, nothing else), the
    scratch over its last ``beats`` beats, A stops on the 1 and B comes in on the 1 with a hard cut. Beat-matched."""
    if abs(a.bpm - b.bpm) > 0.05:
        raise ValueError("scratch_in is beat-matched: A and B need the same tempo")
    a0, fa, tb = X._frame(a, a_final_bar, context_bars)
    n = int((tb + b_bars * b.bar() + 1.0) * SR)
    a_full = X._a_track(a, a0, n)
    t0 = tb - beats * 60.0 / b.bpm
    low = sosfiltfilt(butter(2, 150.0, btype="low", fs=SR, output="sos"), a_full, axis=0)
    g = np.zeros(n)
    i0, i1, r = int(t0 * SR), int(tb * SR), int(0.03 * SR)
    g[i0:i1] = 1.0
    g[max(0, i0 - r):i0] = np.linspace(0, 1, i0 - max(0, i0 - r))
    a_heard = a_full + (10 ** (a_lows_db / 20) - 1) * low * g[:, None]          # a low shelf, faded in over 30 ms
    a_heard = X._fade_cut(a_heard, tb)
    b_track = X._place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    lay = reference_layer(n, tb, b.bpm, source, beats, gain_db, seed, rules)
    rep = X.assess(a, a_final_bar, b, rules)
    rep.update(scratch=dict(span=lay.span, tones=len(lay.stroke_speeds)), source=source.label, pattern="reference_scratch",
               layer=lay.report, plan=lay.plan, stroke_speeds=lay.stroke_speeds, a_cuts_s=[tb],
               sends=dict(reverb=True, throw=False), scratch_gain_db=gain_db,
               placement=dict(start_beats_before=beats, end_beats_before=END_BEATS_BEFORE, a_lows_db=a_lows_db,
                              b_entry="hard cut on the 1"))
    parts = dict(a=a_heard, b=b_track, scratch=lay.dry, scratch_reverb=lay.sends)
    return X._finish("scratch_in", parts, tb, rep, lay.dry, b_track, rules.gap_ms)


# ---------------------------------------------------------------- the beat bridge's ScratchFn
def scratch_fn(source: np.ndarray | None = None, seed: int = 0, gain_db: float = 0.0):
    """A ``bridge_beat.ScratchFn``: request -> layer with the bridge's fields (dry, wet, stroke_speeds, onsets, report).
    ``source``: B's mid-range hit (``pick_vocal_hit`` / ``pick_snare_hit``); when None the request's own source is used,
    high-passed at 150 Hz so a kick's body is not scratched. Only the bridge's "drop" bars are scratched (the reference
    scratch-in before B's 1); its "offbeat" ride bars are left to the bridge's own pattern."""
    def fn(req):
        try:
            from .bridge_beat import ScratchLayer as BL   # the bridge branch's dataclass, when present
        except ImportError:                              # pragma: no cover - exercised only with the bridge merged
            BL = None
        src = np.asarray(source if source is not None else req.source, np.float64)
        if source is None:
            src = sosfilt(butter(4, 150.0, btype="high", fs=SR, output="sos"), src)
        drop = sorted(b for b, k in req.bars.items() if k == "drop")
        beats = max(2, min(6, 4 * len(drop))) if drop else SECTION_BEATS
        bpm = float(req.tmap.bpm_at(req.tmap.beat_of(req.landing_s) - 0.5)) if hasattr(req.tmap, "beat_of") else 98.0
        lay = reference_layer(req.n, req.landing_s, bpm, S.Source(S.trim_to_transient(src), "B's hit", False), beats,
                              gain_db, seed, stop_s=req.stop_s)
        speeds = [dict(t=s_["t"], min=s_["min"], peak=s_["peak"]) for s_ in lay.stroke_speeds]
        rep = dict(lay.report, implementation="scratch_v8.reference_layer (DJAI-294)")
        if BL is not None:
            return BL(lay.dry, lay.sends, speeds, lay.onsets, rep)
        return RefLayer(lay.dry, lay.sends, lay.stroke_speeds, lay.onsets, lay.span, lay.plan, rep)
    return fn
