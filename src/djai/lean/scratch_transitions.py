"""Scratch transitions between two songs: five types, demo-only prototype (owner's spec, 10 Nov 2026). Off by default: nothing in
the planner or renderer imports this. Tempo-gap use (types 2 and 5 with different BPMs) overlaps the parked bridge item
(DJAI-235/237) and exists here only to render labelled demo clips.

Types (A = outgoing song, B = incoming; Fa = start of A's final bar, Tb = B's beat 1):
  1 ``power_in``     baby-scratch B's first kick on beats 2-4 of A's final bar over A's fading outro; B plays from Tb.
  2 ``cut_bridge``   A cuts on beat 4 of its final bar (4 ms fade); a one-bar transformer bridge ramps A's tempo to B's; B at Tb.
  3 ``tape_stop``    A's whole mix slows to a stop over beats 1-3 (curve parameter); a spin-up scratch on beat 4 slingshots into B.
  4 ``throw_fade``   a scratch on A's beat 4 sends a heavy 1/4 delay (feedback 45%) whose tail runs into B's clean intro; A cuts
                     to black at the bar line.
  5 ``backspin``     A to beat 4, then a thrown-back backspin of A's own audio (start -4x, friction decay, high-pass sweeping
                     200 Hz -> 2.5 kHz) ending exactly one 16th before Tb; dead silence for that 16th; B at full level with a
                     synthesized crash.

Rules (``Rules``; each transition's ``report`` says how it obeyed them):
  golden    the scratch is silent ``gap_ms`` (default 60, 30-120) before Tb; type 5: exactly one 16th of A. B's beat 1 is placed
            on Tb to the sample.
  contrast  A is "busy" when its final bar's RMS >= ``busy_rms_db`` AND its onset density >= ``busy_onsets_s``; then the
            scratch is minimal (half the events), sharp (short gates, fast strokes) and dry (no reverb or delay sends).
            Type 4 is refused for a busy A (its point is the delay send).
  energy    B's first bar (onset density, RMS) sets the scratch: mean record speed >= MEAN_SPEED x max(1, density / 5.7)
            (5.7 tones/s is Hansen P3's mean), and, unless contrast applies, scratch tone density >= B's onset density.
  pocket    the scratch sits ``pocket_db`` (1.5, accepted 1-2) dB louder than A's audio at that moment: K-weighted loudness with
            400 ms blocks (pyloudnorm) over the scratch's span; where A is silent there, against A's final bar.
  level     (v2) and never outside -6..0 dB of the music's normal level (A's bars before the transition): the pocket target
            is clamped into that range, so the scratch is inside the music, not thrown on top of it.

Every threshold is a choice, not measured on songs; nothing here is listening-accepted.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import librosa
import numpy as np
import pyloudnorm
from scipy.signal import butter, resample_poly, sosfilt

from . import SAMPLE_RATE as SR
from . import scratch_bus as B
from . import scratch_ttm as S

REF_DENSITY = 5.7          # Hansen P3 Table 1: tone density 5.7 tones/s


@dataclass(frozen=True)
class Song:
    audio: np.ndarray        # (n, 2)
    bpm: float
    downbeat: float          # seconds of bar 0's beat 1
    label: str

    def bar(self) -> float:
        return 240.0 / self.bpm

    def bar_start(self, k: int) -> float:
        return self.downbeat + k * self.bar()


@dataclass(frozen=True)
class Rules:
    gap_ms: float = 60.0
    busy_rms_db: float = -20.0
    busy_onsets_s: float = 4.5
    pocket_db: float = 1.5
    pocket_range: tuple[float, float] = (1.0, 2.0)
    vs_music: tuple[float, float] = (-6.0, 0.0)     # v2: the scratch against the music's normal level, never on top of it
    energy_margin: float = 1.1


@dataclass
class Transition:
    kind: str
    audio: np.ndarray                    # master (n, 2), peak <= -1 dBFS
    tb: float                            # B's beat 1 in the output, seconds
    parts: dict = field(default_factory=dict)
    report: dict = field(default_factory=dict)


# ---------------------------------------------------------------- measures
def _mono(x):
    return x.mean(axis=1) if x.ndim == 2 else x


def rms_db(x) -> float:
    r = float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)))
    return 20 * np.log10(r) if r > 0 else -np.inf


def onset_density(x, sr: int = SR, delta: float = 2.0, floor_db: float = -50.0) -> float:
    """Onsets per second: librosa's log-mel spectral flux, peaks picked with an ABSOLUTE ``delta`` (dB of flux, not normalised,
    so a quiet bar does not count its noise as onsets), and only where the 20 ms RMS is above ``floor_db`` dBFS."""
    m = _mono(np.asarray(x, dtype=np.float32))
    if len(m) < int(0.1 * sr) or not np.any(m):
        return 0.0
    env = librosa.onset.onset_strength(y=m, sr=sr)
    on = librosa.onset.onset_detect(onset_envelope=env, sr=sr, normalize=False, delta=delta, units="samples")
    w = int(0.02 * sr)
    keep = [i for i in on if 10 * np.log10(np.mean(m[i:i + w] ** 2) + 1e-12) >= floor_db]
    return len(keep) / (len(m) / sr)


def loudness(x, sr: int = SR) -> float:
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    if len(x) < int(0.4 * sr) or not np.any(x):
        return -np.inf
    return float(pyloudnorm.Meter(sr, block_size=0.4).integrated_loudness(x))


def true_peak_db(x) -> float:
    up = resample_poly(np.asarray(x, dtype=np.float64), 4, 1, axis=0)
    return 20 * np.log10(max(np.abs(up).max(), 1e-12))


def master(parts: list[np.ndarray], ceiling_db: float = -1.0) -> tuple[np.ndarray, float]:
    """Sum, then one gain down (never up) so the 4x-oversampled peak is under the ceiling."""
    y = np.sum(parts, axis=0)
    tp = true_peak_db(y)
    g = min(1.0, 10 ** ((ceiling_db - 0.1 - tp) / 20))
    return (y * g).astype(np.float32), 20 * np.log10(g)


def _fade_cut(x: np.ndarray, t: float, ms: float = 4.0, sr: int = SR) -> np.ndarray:
    """Stop ``x`` at ``t`` with a raised-cosine fade of ``ms`` ending there: a cut, not a click."""
    y = x.copy()
    e = int(round(t * sr))
    k = int(round(ms / 1000 * sr))
    a = max(e - k, 0)
    w = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, e - a))
    y[a:e] *= w[:, None] if y.ndim == 2 else w
    y[e:] = 0
    return y


def _place(n: int, x: np.ndarray, at_s: float, sr: int = SR) -> np.ndarray:
    out = np.zeros((n,) + x.shape[1:])
    i = int(round(at_s * sr))
    m = min(len(x), n - i)
    if m > 0:
        out[i:i + m] = x[:m]
    return out


def synth_crash(seconds: float = 2.5, seed: int = 5, sr: int = SR) -> np.ndarray:
    """SYNTHETIC crash/impact, made here: a 10 ms broadband burst, then noise through metallic resonances (3.1-10.7 kHz) and a
    3 kHz-up wash, decaying with RT60 about 1.5 s; stereo decorrelated. Peak 1."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    t = np.arange(n) / sr
    out = np.zeros((n, 2))
    tau = 1.5 / 6.9
    for ch in range(2):
        noise = rng.standard_normal(n)
        y = noise * np.exp(-t / 0.004) * 1.5
        for f in (3100, 4700, 6200, 8300, 10700):
            y += 0.6 * sosfilt(butter(2, [f * 0.97, f * 1.03], btype="band", fs=sr, output="sos"), noise) * np.exp(-t / tau)
        y += 0.5 * sosfilt(butter(2, 3000, btype="high", fs=sr, output="sos"), noise) * np.exp(-t / (tau * 0.7))
        out[:, ch] = y
    return out / np.abs(out).max()


def sweep_hpf(x: np.ndarray, f0: float, f1: float, sr: int = SR, power: float = 2.0) -> np.ndarray:
    """High-pass whose corner rises from ``f0`` to ``f1``: f(u) = f0 (f1/f0)^(u^power), sweeping up fast at the end. Two cascaded
    topology-preserving-transform state-variable filters (Butterworth Q), updated every sample: their state stays valid when
    the corner moves, so the sweep has no zipper or clicks (v1 switched biquad coefficients every 64 samples)."""
    x = np.asarray(x, dtype=np.float64)
    mono = x.ndim == 1
    xs = x[:, None] if mono else x
    n = len(xs)
    u = np.arange(n) / max(n - 1, 1)
    g = np.tan(np.pi * np.minimum(f0 * (f1 / f0) ** (u ** power), 0.45 * sr) / sr)
    y = xs.copy()
    for q in (0.5412, 1.3066):          # 4th-order Butterworth pole Qs
        k = 1.0 / q
        a1 = 1.0 / (1.0 + g * (g + k))
        out = np.empty_like(y)
        for c in range(y.shape[1]):
            s1 = s2 = 0.0
            col = y[:, c].tolist()
            res = out[:, c]
            for i, v in enumerate(col):
                gi, ai = g[i], a1[i]
                v1 = ai * (s1 + gi * (v - s2))
                v2 = s2 + gi * v1
                s1, s2 = 2 * v1 - s1, 2 * v2 - s2
                res[i] = v - k * v1 - v2
        y = out
    return y[:, 0] if mono else y


# ---------------------------------------------------------------- rules
def assess(a: Song, a_final_bar: int, b: Song, rules: Rules) -> dict:
    a0, a1 = a.bar_start(a_final_bar), a.bar_start(a_final_bar + 1)
    seg_a = a.audio[int(a0 * SR):int(a1 * SR)]
    b0 = b.downbeat
    seg_b = b.audio[int(b0 * SR):int((b0 + b.bar()) * SR)]
    a_rms, a_dens = rms_db(seg_a), onset_density(seg_a)
    b_rms, b_dens = rms_db(seg_b), onset_density(seg_b)
    busy = a_rms >= rules.busy_rms_db and a_dens >= rules.busy_onsets_s
    e_b = b_dens / REF_DENSITY
    return dict(a_rms_db=round(a_rms, 1), a_onsets_s=round(a_dens, 2), busy=bool(busy), b_rms_db=round(b_rms, 1),
                b_onsets_s=round(b_dens, 2), speed=float(S.MEAN_SPEED * min(max(1.0, e_b * rules.energy_margin), 2.0)),
                min_speed=float(S.MEAN_SPEED * max(1.0, e_b)))


def _scratch_metrics(r: S.Render, offset: float) -> dict:
    w = [(a + offset, b + offset) for a, b in r.windows]
    if not w:
        return dict(tones=0, tone_density=0.0, mean_speed=0.0, span=None)
    on = np.zeros(len(r.speed), bool)
    for a, b in r.windows:
        on[int(a * r.sr):int(b * r.sr)] = True
    dur = w[-1][1] - w[0][0]
    return dict(tones=len(w), tone_density=round(len(w) / max(dur, 1e-3), 2),
                mean_speed=round(float(np.abs(r.speed[on]).mean()), 2), span=(w[0][0], w[-1][1]))


def _pocket_gain(render_bus, a_heard: np.ndarray, span, a_ref_span, rules: Rules, normal_span) -> tuple[B.BusOut, dict]:
    """Set the bus's channel gain (iterating, so the limiter is absorbed) for the level rules (v2):
    * pocket: ``pocket_db`` louder than A over ``span`` (A as heard at that moment, faded or ducked); when A there is silent
      or more than 10 LU under A over ``a_ref_span`` (its final bar before any cut), against that instead;
    * but always within ``vs_music`` (-6..0 dB) of the music's normal level: A over ``normal_span`` (its bars before the
      transition, untouched). The pocket target is clamped into that range; ``pocket_applied`` says whether it was."""
    i0, i1 = int(span[0] * SR), int(span[1] * SR)
    if i1 - i0 < int(0.4 * SR):
        mid = (i0 + i1) // 2
        i0, i1 = max(mid - int(0.2 * SR), 0), mid + int(0.2 * SR)
    la = loudness(a_heard[i0:i1])
    ref = "A at that moment"
    j0, j1 = int(a_ref_span[0] * SR), int(a_ref_span[1] * SR)
    lref = loudness(a_heard[j0:j1])
    if not np.isfinite(la) or la < lref - 10:
        la, ref = lref, "A's final bar (A silent or near silent under the scratch)"
    music = loudness(a_heard[int(normal_span[0] * SR):int(normal_span[1] * SR)])
    want = la + rules.pocket_db
    target = float(np.clip(want, music + rules.vs_music[0], music + rules.vs_music[1]))
    g = 0.0
    for _ in range(5):
        out = render_bus(g)
        ls = loudness(out.scratch[i0:i1])
        diff = ls - target
        if abs(diff) < 0.05:
            break
        g -= diff
    return out, dict(pocket_db=round(ls - la, 2), pocket_ref=ref, pocket_applied=bool(abs(target - want) < 1e-9),
                     scratch_vs_music_db=round(ls - music, 2), music_lufs=round(music, 1), scratch_lufs=round(ls, 1),
                     a_lufs=round(la, 1), scratch_gain_db=round(g, 1))


def _frame(a: Song, a_final_bar: int, context_bars: int):
    bar = a.bar()
    a0 = a.bar_start(a_final_bar - context_bars)
    fa = context_bars * bar
    return a0, fa, fa + bar


def _a_track(a: Song, a0: float, n: int) -> np.ndarray:
    i = int(round(a0 * SR))
    x = a.audio[i:i + n]
    return np.concatenate([x, np.zeros((n - len(x), 2))]) if len(x) < n else x.astype(np.float64)


def _check_golden(scratch_dry: np.ndarray, tb: float, gap_ms: float) -> dict:
    """The dry scratch (crackle bed excluded) is silent from Tb - gap; also where it really ends."""
    m = np.abs(scratch_dry).max(axis=1) if scratch_dry.ndim == 2 else np.abs(scratch_dry)
    i_gap, i_tb = int(round((tb - gap_ms / 1000) * SR)), int(round(tb * SR))
    loud = np.flatnonzero(m[:i_tb] > 10 ** (-80 / 20))
    last = loud[-1] / SR if len(loud) else 0.0
    return dict(gap_ms_target=gap_ms, gap_ms_measured=round((tb - last) * 1000, 1),
                golden_ok=bool(m[i_gap:i_tb].max(initial=0) <= 10 ** (-80 / 20)))


def _check_b(b_track: np.ndarray, tb: float) -> dict:
    m = np.abs(b_track).max(axis=1)
    i = int(np.argmax(m > m.max() * 10 ** (-40 / 20)))
    err = (i / SR - tb) * 1000
    return dict(b_beat1_error_ms=round(err, 3), b_on_grid=bool(abs(err) <= 1.0))


def _finish(kind, parts: dict, tb: float, report: dict, scratch_dry, b_track, gap_ms) -> Transition:
    audio, g = master(list(parts.values()))
    report.update(_check_golden(scratch_dry, tb, gap_ms))
    report.update(_check_b(b_track, tb))
    report.update(master_gain_db=round(g, 2), true_peak_db=round(true_peak_db(audio), 2))
    sm = report.get("scratch", {})
    if sm.get("tones") and sm.get("mean_speed") is not None:
        report["energy_ok"] = bool(sm["mean_speed"] >= 0.9 * report["min_speed"] and
                                   (report["busy"] or sm["tone_density"] >= report["b_onsets_s"]))
    r0, r1 = Rules().pocket_range
    if report.get("pocket_db") is None:          # v3 transitions use the band rule instead
        return Transition(kind, audio, tb, parts, report)
    report["pocket_ok"] = bool(report.get("pocket_db") is not None and
                               (r0 - 0.05 <= report["pocket_db"] <= r1 + 0.05 or not report.get("pocket_applied", True)))
    v0, v1 = Rules().vs_music
    report["level_ok"] = bool(report.get("scratch_vs_music_db") is not None and
                              v0 - 0.1 <= report["scratch_vs_music_db"] <= v1 + 0.1)
    return Transition(kind, audio, tb, parts, report)


def _bus_settings(busy: bool, **kw) -> B.BusSettings:
    s = B.settings(**kw)
    return replace(s, **B.DRY_AND_SHARP) if busy else s


def render_gap(rules: Rules, s: B.BusSettings) -> float:
    """The gate closes this long before Tb so that the Haas side and the filters' ring are out by ``gap_ms`` too (v2: 20 ms
    margin; with 3 ms the final mute still caught the Haas side's tail, which the click detector found)."""
    return rules.gap_ms + (s.haas_ms if s.haas_on else 0.0) + 20.0


def _mute_from(y: np.ndarray, t: float, ms: float = 5.0) -> np.ndarray:
    return _fade_cut(y, t, ms)


def _scratch_bus(r: S.Render, offset: float, n: int, bpm, s: B.BusSettings, rules, a_heard, a_ref, throw=(), tb=None,
                 normal=None):
    x = np.zeros(n)
    gate = np.zeros(n)
    i = int(round(offset * SR))
    x[i:i + len(r.audio)] = r.audio if r.audio.ndim == 1 else r.audio.mean(axis=1)
    gate[i:i + len(r.gate)] = r.gate
    music_gain = np.ones(n)
    if s.duck_mode == "spotlight":
        music_gain = B.duck_curve(gate > 0.5, s.duck_db, s.duck_attack_ms, s.duck_release_ms)
    a_heard = a_heard * music_gain[:, None]
    m = _scratch_metrics(r, offset)
    span = m["span"] or (offset, offset + len(r.audio) / SR)
    end = tb - rules.gap_ms / 1000.0 if tb is not None else None
    crack = (span[0] - 0.1, min(span[1] + 0.1, end) if end is not None else span[1] + 0.1)
    bpm_bus = bpm[1] if isinstance(bpm, tuple) else bpm

    def cut(o):
        if end is not None:
            o.scratch = _mute_from(o.scratch, end)
        return o

    def run(g):
        return cut(B.process(x, bpm_bus, s, gate=gate, throw_windows=throw, gain_db=g, n_out=n, crackle_span=crack))

    def run_dry(g):
        return cut(B.process(x, bpm_bus, replace(s, crackle_on=False), gate=gate, throw_windows=throw, gain_db=g, n_out=n))

    dry, pk = _pocket_gain(run_dry, a_heard, span, a_ref, rules, normal)
    out = run(pk["scratch_gain_db"])
    return out, dry, m, pk, a_heard


# ---------------------------------------------------------------- the five types
def power_in(a: Song, a_final_bar: int, b: Song, rules: Rules = Rules(), context_bars: int = 2, b_bars: int = 4,
             bus: dict | None = None, from_beat: int = 2, throw: bool = False) -> Transition:
    """Type 1 (and the one-bar flourish with ``from_beat=1``). Beat-matched: B's tempo must equal A's. ``throw``: a 1/4 delay
    send on the last stroke (refused by the contrast rule when A is busy)."""
    if abs(a.bpm - b.bpm) > 0.01:
        raise ValueError("power_in is beat-matched: A and B need the same tempo")
    if from_beat not in (1, 2, 3, 4):
        raise ValueError("from_beat must be 1..4")
    rep = assess(a, a_final_bar, b, rules)
    a0, fa, tb = _frame(a, a_final_bar, context_bars)
    n = int((tb + b_bars * b.bar() + 1.0) * SR)
    kick = S.from_slice(b.audio, b.downbeat, 0.3, f"{b.label}: first kick")
    first = (from_beat - 1) * 4
    s = _bus_settings(rep["busy"], duck_mode="spotlight", throw_on=throw, throw_note="1/4", **(bus or {}))
    if rep["busy"]:     # contrast: one sharp cut stroke per beat
        sp = S._span(1.1, a.bpm, rep["speed"] * 1.5)
        mv, fd = [], []
        for o in range(first, 16, 4):
            mv += [S.Move(o, 1.1, sp, lead_ms=S.STAB_LEAD_MS), S.Move(o + 1.1, 2.9, S.CUE)]
            fd += [S.Fader(o, "open"), S.Fader(o + S.TAP_STEPS, "closed")]
        pat = S.Pattern("power_in_minimal", 16, tuple(mv), tuple(fd), None, "closed")
    else:
        body = S.baby(16 - first, a.bpm, rep["speed"])
        pat = S.concat([S.Pattern("rest", first, (), (), None, "closed"), body]) if first else body
    pat = S.end_before(pat, a.bpm, render_gap(rules, s))
    r = S.render(pat, a.bpm, kick)
    a_heard = _a_track(a, a0, n)
    t = np.arange(n) / SR
    fade = np.where(t < fa, 0.0, np.clip((t - fa) / (tb - fa), 0, 1) * -6.0)
    a_heard = _fade_cut(a_heard * 10 ** (fade / 20)[:, None], tb)
    last = fa + float(S.clock(a.bpm, 16)(14)) - 0.03
    windows = [(x + fa, y + fa) for x, y in r.windows if x + fa >= last] if s.throw_on else []
    out, dry, m, pk, a_heard = _scratch_bus(r, fa, n, a.bpm, s, rules, a_heard, (fa, tb), throw=windows, tb=tb, normal=(0.0, fa))
    b_track = _place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    music_rev = B.room(a_heard + b_track, s.reverb_send) if s.reverb_on else np.zeros((n, 2))
    rep.update(pk, scratch=m, source=kick.label, pattern=pat.name, sends=dict(reverb=s.reverb_on, throw=s.throw_on),
               a_cuts_s=[tb])
    parts = dict(a=a_heard, b=b_track, scratch=out.scratch, scratch_reverb=out.reverb, throw=out.throw, music_reverb=music_rev)
    return _finish("power_in", parts, tb, rep, dry.scratch, b_track, rules.gap_ms)


def cut_bridge(a: Song, a_final_bar: int, b: Song, rules: Rules = Rules(), context_bars: int = 2, b_bars: int = 4,
               bus: dict | None = None, ahh: S.Source | None = None) -> Transition:
    """Type 2. DEMO ONLY for different tempos (parked bridge, DJAI-235/237)."""
    rep = assess(a, a_final_bar, b, rules)
    a0, fa, _ = _frame(a, a_final_bar, context_bars)
    cut = fa + 3 * 60.0 / a.bpm
    ramp = (a.bpm, b.bpm)
    taps = (0, 2, 4, 6) if rep["busy"] else (0, 1, 2, 3, 4, 5, 6, 7)
    pat = S.transform(16, max(a.bpm, b.bpm), rep["speed"] * (1.5 if rep["busy"] else 1.0), taps=taps,
                      tap=0.25 if rep["busy"] else 0.4)
    s = _bus_settings(rep["busy"], duck_mode="off", **(bus or {}))
    pat = S.end_before(pat, ramp, render_gap(rules, s))
    ahh = ahh or S.synth_ahh(1.0)
    r = S.render(pat, ramp, ahh)
    tb = cut + len(r.audio) / SR
    n = int((tb + b_bars * b.bar() + 1.0) * SR)
    a_heard = _fade_cut(_a_track(a, a0, n), cut)
    out, dry, m, pk, a_heard = _scratch_bus(r, cut, n, ramp, s, rules, a_heard, (fa, cut), tb=tb, normal=(0.0, fa))
    b_track = _place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    music_rev = B.room(a_heard + b_track, s.reverb_send) if s.reverb_on else np.zeros((n, 2))
    rep.update(pk, scratch=m, source=ahh.label, pattern=f"transform, tempo ramp {a.bpm:g}->{b.bpm:g}", demo_only=True,
               a_cuts_s=[cut], sends=dict(reverb=s.reverb_on, throw=False))
    parts = dict(a=a_heard, b=b_track, scratch=out.scratch, scratch_reverb=out.reverb, music_reverb=music_rev)
    return _finish("cut_bridge", parts, tb, rep, dry.scratch, b_track, rules.gap_ms)


def tape_stop(a: Song, a_final_bar: int, b: Song, rules: Rules = Rules(), context_bars: int = 2, b_bars: int = 4,
              bus: dict | None = None, stop_beats: float = 3.0, curve: float = 1.5, ahh: S.Source | None = None) -> Transition:
    """Type 3. A's speed v(u) = (1 - u)^curve over ``stop_beats``; level min(1, 4 v) so the bottom is silent, not DC."""
    rep = assess(a, a_final_bar, b, rules)
    a0, fa, tb = _frame(a, a_final_bar, context_bars)
    n = int((tb + b_bars * b.bar() + 1.0) * SR)
    a_heard = _a_track(a, a0, n)
    i_fa = int(round(fa * SR))
    d = int(round(stop_beats * 60.0 / a.bpm * SR))
    u = np.arange(d) / d
    v = (1 - u) ** curve
    pos = i_fa + np.concatenate([[0], np.cumsum(v)[:-1]])
    src = a_heard[:i_fa + 2 * d]
    stopped = S.read(src, pos, v) * np.minimum(1.0, 4 * v)[:, None]
    a_heard = a_heard.copy()
    a_heard[i_fa:i_fa + d] = stopped
    a_heard[i_fa + d:] = 0
    ahh = ahh or S.synth_ahh(1.2)
    T = 60.0 / a.bpm / 4
    v_end = float(np.clip(2.0 * max(1.0, rep["speed"] / S.MEAN_SPEED), 2.0, 4.0))
    sample_deg = len(ahh.audio) / SR * S.NOMINAL_DEG_S
    s = _bus_settings(rep["busy"], duck_mode="off", **(bus or {}))
    steps = 2 if rep["busy"] else 4          # contrast: a shorter, sharper spin-up on the last 8th
    st = 16 - steps
    dur = steps * T - render_gap(rules, s) / 1000.0     # the part that sounds
    D = steps * T                                        # ease-in p = span u^2: speed 2 span u / D, so v_end at u = dur / D
    span = min(0.92 * sample_deg * (D / dur) ** 2, v_end * S.NOMINAL_DEG_S * D * D / (2 * dur))
    pat = S.Pattern("spin_up", 16, (S.Move(st, steps, span, "ease-in"),), (S.Fader(st, "open"),), 0.0, "closed",
                    "ease-in rising line on beat 4", "DDJT (spin-up); owner's spec")
    pat = S.end_before(pat, a.bpm, render_gap(rules, s))
    r = S.render(pat, a.bpm, ahh)
    out, dry, m, pk, a_heard = _scratch_bus(r, fa, n, a.bpm, s, rules, a_heard, (fa - 60.0 / a.bpm, fa), tb=tb, normal=(0.0, fa))
    b_track = _place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    music_rev = B.room(a_heard + b_track, s.reverb_send) if s.reverb_on else np.zeros((n, 2))
    rep.update(pk, scratch=m, source=ahh.label, pattern=f"tape stop {stop_beats:g} beats (curve {curve:g}) + spin-up to "
               f"{v_end:.1f}x", spin_end_speed=round(float(np.abs(r.speed[r.gate > 0.5]).max()), 2),
               a_cuts_s=[fa + d / SR], sends=dict(reverb=s.reverb_on, throw=False))
    parts = dict(a=a_heard, b=b_track, scratch=out.scratch, scratch_reverb=out.reverb, music_reverb=music_rev)
    return _finish("tape_stop", parts, tb, rep, dry.scratch, b_track, rules.gap_ms)


def throw_fade(a: Song, a_final_bar: int, b: Song, rules: Rules = Rules(), context_bars: int = 2, b_bars: int = 4,
               bus: dict | None = None, ahh: S.Source | None = None, feedback: float = 0.45) -> Transition:
    """Type 4. Refused when A is busy: the contrast rule forbids delay sends there."""
    rep = assess(a, a_final_bar, b, rules)
    if rep["busy"]:
        raise ValueError(f"contrast rule: A is busy ({rep['a_rms_db']} dB, {rep['a_onsets_s']} onsets/s); a delay throw "
                         "needs a send the rule forbids")
    a0, fa, tb = _frame(a, a_final_bar, context_bars)
    n = int((tb + b_bars * b.bar() + 1.0) * SR)
    ahh = ahh or S.synth_ahh()
    pat = S.concat([S.Pattern("rest", 12, (), (), None, "closed"), S.chirp(4, a.bpm, S.CHIRP_SPAN_DEG * rep["speed"] / S.MEAN_SPEED)])
    s = _bus_settings(False, duck_mode="spotlight", throw_on=True, throw_note="1/4", throw_feedback=feedback,
                      throw_level_db=-1.0, **(bus or {}))
    pat = S.end_before(pat, a.bpm, render_gap(rules, s))
    r = S.render(pat, a.bpm, ahh)
    last_unit = fa + float(S.clock(a.bpm, 16)(14)) - 0.03
    throw = [(x + fa, y + fa) for x, y in r.windows if x + fa >= last_unit]
    a_heard = _fade_cut(_a_track(a, a0, n), tb)
    out, dry, m, pk, a_heard = _scratch_bus(r, fa, n, a.bpm, s, rules, a_heard, (fa, tb), throw=throw, tb=tb, normal=(0.0, fa))
    b_track = _place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    music_rev = B.room(a_heard + b_track, s.reverb_send) if s.reverb_on else np.zeros((n, 2))
    tail = np.abs(out.throw).max(axis=1)
    bars = {}
    for db in (40, 60):
        loud = np.flatnonzero(tail > tail.max() * 10 ** (-db / 20))
        bars[f"throw_tail_bars_to_minus{db}dB"] = round(((loud[-1] / SR if len(loud) else tb) - tb) / b.bar(), 2)
    rep.update(pk)
    rep.update(bars, scratch=m, source=ahh.label, pattern="chirps on beat 4, delay throw on the last chirp", a_cuts_s=[tb],
               sends=dict(reverb=s.reverb_on, throw=True))
    parts = dict(a=a_heard, b=b_track, scratch=out.scratch, scratch_reverb=out.reverb, throw=out.throw, music_reverb=music_rev)
    return _finish("throw_fade", parts, tb, rep, dry.scratch, b_track, rules.gap_ms)


def backspin(a: Song, a_final_bar: int, b: Song, rules: Rules = Rules(), context_bars: int = 2, b_bars: int = 4,
             bus: dict | None = None, start_speed: float | None = None, friction: str | None = None, friction_k: float = 3.0,
             hpf=(200.0, 2500.0), crash_db: float = -4.0) -> Transition:
    """Type 5. Speed v(u) over u in [0, 1] of three 16ths: linear v0 (1 - u), or exponential v0 (e^-ku - e^-k) / (1 - e^-k);
    both reach 0 exactly one 16th before Tb. Level min(|v|, 1). Dead silence for that 16th, then B and the crash.
    Energy matching when left to choose: the throw is -4x for a calm B, rising to -5x as B's onset density reaches twice
    Hansen's mean; a B denser than that mean gets linear friction (the record keeps its speed longer), else exponential."""
    rep = assess(a, a_final_bar, b, rules)
    e_b = rep["b_onsets_s"] / REF_DENSITY
    if start_speed is None:
        start_speed = -(4.0 + float(np.clip(e_b - 1.0, 0.0, 1.0)))
    if friction is None:
        friction = "linear" if e_b > 1.0 else "exponential"
    if not -5.0 <= start_speed <= -3.0:
        raise ValueError("start_speed must be -5..-3 (x nominal, backwards)")
    a0, fa, tb = _frame(a, a_final_bar, context_bars)
    n = int((tb + b_bars * b.bar() + 2.5) * SR)
    T = 60.0 / a.bpm / 4
    t4, t_sil = fa + 12 * T, tb - T
    a_full = _a_track(a, a0, n)
    a_heard = _fade_cut(a_full, t4, ms=2.0)
    i4, d = int(round(t4 * SR)), int(round(t_sil * SR)) - int(round(t4 * SR))
    u = np.arange(d) / d
    if friction == "linear":
        v = start_speed * (1 - u)
    elif friction == "exponential":
        v = start_speed * (np.exp(-friction_k * u) - np.exp(-friction_k)) / (1 - np.exp(-friction_k))
    else:
        raise ValueError("friction must be linear or exponential")
    k = int(0.003 * SR)
    v[:k] *= np.linspace(0, 1, k)      # the throw takes 3 ms to reach full speed
    pos = i4 + np.concatenate([[0], np.cumsum(v)[:-1]])
    spin = S.read(a_full[:i4 + 1], pos, v) * np.minimum(np.abs(v), 1.0)[:, None]
    spin = sweep_hpf(spin, hpf[0], hpf[1])
    spin[-int(0.002 * SR):] *= np.linspace(1, 0, int(0.002 * SR))[:, None]
    x = np.zeros((n, 2))
    x[i4:i4 + d] = spin
    s = replace(B.settings(**(bus or {})), reverb_on=False, throw_on=False, crackle_on=False, duck_mode="off", hpf_on=False)
    span = (t4, t_sil)

    def run(g):
        return B.process(x, a.bpm, s, gain_db=g, n_out=n)
    out, pk = _pocket_gain(run, a_heard, span, (t4 - 4 * T, t4), rules, (0.0, fa))
    scratch = out.scratch.copy()
    scratch[int(round(t_sil * SR)):int(round(tb * SR))] = 0.0
    b_track = _place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    crash = _place(n, synth_crash() * np.abs(b_track).max() * 10 ** (crash_db / 20), tb)
    rep.update(pk, scratch=dict(tones=1, start_speed=start_speed, friction=friction, seconds=round(d / SR, 3),
                                mean_speed=round(float(np.abs(v).mean()), 2)), source=f"{a.label}: its own mix",
               pattern=f"backspin {start_speed:.1f}x, {friction} friction, HPF {hpf[0]:g}->{hpf[1]:g} Hz", demo_only=a.bpm != b.bpm)
    rep["busy_note"] = "a backspin is one dry event whatever A's busyness"
    rep.update(a_cuts_s=[t4, t_sil], sends=dict(reverb=False, throw=False))
    parts = dict(a=a_heard, b=b_track, scratch=scratch, crash=crash)
    tr = _finish("backspin", parts, tb, rep, scratch, b_track, T * 1000)
    m = np.abs(tr.audio).max(axis=1)
    tr.report["silent_16th"] = bool(m[int(round(t_sil * SR)):int(round(tb * SR))].max() == 0.0)
    return tr


TYPES = {"power_in": power_in, "cut_bridge": cut_bridge, "tape_stop": tape_stop, "throw_fade": throw_fade, "backspin": backspin}


# ---------------------------------------------------------------- v3: from the owner's 15 lessons
LESSON_BUS = dict(saturation_on=False, ny_on=False, haas_on=False, reverb_on=False, crackle_on=False, duck_mode="off")
"""v3 default for scratches: no lesson processes the scratch (lessons summary, comparison 6) and the owner said "duck
nothing and add no space effects ... except what the lessons show"; the EQ pocket (HPF 150 Hz, 3.2 kHz dip) and the
-1 dBFS limiter stay."""
BAND = (1000.0, 4000.0)
BAND_VS_MUSIC_DB = -6.0
K_CAP_DB = -10.0             # v3: and never more than this K-weighted against the music (v2 sat near -7 band-wise; too loud)
"""v3 level: the scratch's 1-4 kHz power against the music's 1-4 kHz power over the scratch's span (a choice: v2 was about
-1 dB there and the owner heard it as far too loud; L12's producer put scratches about +10 dB over his beat in that band;
see the demos-v3 README)."""


def band_power_db(x: np.ndarray, sr: int = SR, band=BAND) -> float:
    m = _mono(np.asarray(x, dtype=np.float64))
    if not np.any(m):
        return -np.inf
    f = np.fft.rfftfreq(len(m), 1 / sr)
    p = np.abs(np.fft.rfft(m)) ** 2
    sel = (f >= band[0]) & (f < band[1])
    return float(10 * np.log10(p[sel].sum() / len(m) + 1e-30))


def level_report(scratch: np.ndarray, music: np.ndarray, span, sr: int = SR) -> dict:
    """Scratch alone against the music alone over ``span``: 1-4 kHz, broadband, K-weighted (pyloudnorm, 400 ms blocks)
    and, when mosqito is installed, Zwicker (ISO 532-1) loudness of music+scratch over music alone."""
    i0, i1 = int(span[0] * sr), int(span[1] * sr)
    s, m = scratch[i0:i1], music[i0:i1]
    out = dict(band_1_4k_db=round(band_power_db(s) - band_power_db(m), 2),
               broadband_db=round(rms_db(s) - rms_db(m), 2),
               k_weighted_db=round(loudness(s) - loudness(m), 2) if i1 - i0 >= int(0.4 * sr) else None)
    try:
        from mosqito.sq_metrics import loudness_zwtv      # deferred: optional analysis dependency
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            nm = loudness_zwtv(_mono(m + s), sr, field_type="free")[0].mean()
            nb = loudness_zwtv(_mono(m), sr, field_type="free")[0].mean()
        out["zwicker_rise_pct"] = round(100 * (nm / max(nb, 1e-9) - 1), 1)
    except Exception:              # mosqito missing or the span too short: report without it
        out["zwicker_rise_pct"] = None
    return out


def _span_idx(span, n_min_s: float = 0.4):
    i0, i1 = int(span[0] * SR), int(span[1] * SR)
    if i1 - i0 < int(n_min_s * SR):
        mid = (i0 + i1) // 2
        i0, i1 = max(mid - int(n_min_s / 2 * SR), 0), mid + int(n_min_s / 2 * SR)
    return i0, i1


def _band_gain(render_bus, music_heard: np.ndarray, span, normal_span, rules: "Rules", target_db: float,
               k_cap_db: float = K_CAP_DB):
    """Channel gain for the v3 level rule: the scratch's 1-4 kHz power ``target_db`` against the music, AND its K-weighted
    loudness at most ``k_cap_db`` against the music, whichever is quieter (a kick slice has little 1-4 kHz, and the band
    rule alone would push it far over the music). The music is what plays under the scratch, but never taken lower than its
    normal level (``normal_span``) minus 6 dB, so a fade or a cut does not drag the scratch down with it."""
    i0, i1 = _span_idx(span)
    j0, j1 = int(normal_span[0] * SR), int(normal_span[1] * SR)
    ref_b = max(band_power_db(music_heard[i0:i1]), band_power_db(music_heard[j0:j1]) - 6.0)
    ref_k = max(loudness(music_heard[i0:i1]), loudness(music_heard[j0:j1]) - 6.0)
    g, bound = 0.0, None
    for _ in range(6):
        out = render_bus(g)
        db = band_power_db(out.scratch[i0:i1]) - ref_b - target_db
        dk = loudness(out.scratch[i0:i1]) - ref_k - k_cap_db
        d = max(db, dk)
        bound = "1-4 kHz band" if db >= dk else "K-weighted cap"
        if abs(d) < 0.05:
            break
        g -= d
    return out, dict(scratch_gain_db=round(g, 1), level_bound=bound, band_target_db=target_db, k_cap_db=k_cap_db)


def _phrase_bus(r: S.Render, offset: float, n: int, bpm, s: B.BusSettings, music_heard, span_normal, tb, rules,
                target_db, throw=(), k_cap_db: float = K_CAP_DB):
    x = np.zeros(n)
    i = int(round(offset * SR))
    x[i:i + len(r.audio)] = r.audio if r.audio.ndim == 1 else r.audio.mean(axis=1)
    m = _scratch_metrics(r, offset)
    span = m["span"] or (offset, offset + len(r.audio) / SR)
    end = tb - rules.gap_ms / 1000.0

    def run(g):
        o = B.process(x, bpm, s, throw_windows=throw, gain_db=g, n_out=n)
        o.scratch = _mute_from(o.scratch, end)
        return o
    out, lv = _band_gain(run, music_heard, span, span_normal, rules, target_db, k_cap_db)
    return out, m, span, lv


def _drums_for(a: Song, a0: float, offset: float, bars: int) -> np.ndarray:
    from .scratch_phrase import drum_curve
    T = 60.0 / a.bpm / 4
    times = a0 + offset + np.arange(bars * 16) * T
    return drum_curve(a.audio, SR, times)


def phrase_in(a: Song, a_final_bar: int, b: Song, source: S.Source, rules: Rules = Rules(), bars: int = 2,
              context_bars: int = 1, b_bars: int = 2, seed: int = 0, bus: dict | None = None,
              target_db: float = BAND_VS_MUSIC_DB, variation: float = 0.2, k_cap_db: float = K_CAP_DB) -> Transition:
    """v3 power-in / hand-off: a composed phrase (``scratch_phrase``) over A's last ``bars`` bars, answering A's drums,
    building over its last bar, silent ``gap_ms`` before B's beat 1; A plays to the bar line and cuts; B on the one.
    Beat-matched: B's tempo must equal A's (time-stretch A first)."""
    from .scratch_phrase import compose
    if abs(a.bpm - b.bpm) > 0.05:
        raise ValueError("phrase_in is beat-matched: A and B need the same tempo")
    rep = assess(a, a_final_bar, b, rules)
    a0, fa, tb = _frame(a, a_final_bar, context_bars + bars - 1)
    start = tb - bars * a.bar()
    n = int((tb + b_bars * b.bar() + 1.0) * SR)
    drums = _drums_for(a, a0, start, bars)
    ph = compose(bars, a.bpm, drums=drums, seed=seed, variation=variation, build_bars=1)
    s = B.settings(**{**LESSON_BUS, **(bus or {})})
    pat = S.end_before(ph.pattern, a.bpm, render_gap(rules, s))
    r = S.render(pat, a.bpm, source)
    a_heard = _fade_cut(_a_track(a, a0, n), tb)
    out, m, span, lv = _phrase_bus(r, start, n, a.bpm, s, a_heard, (0.0, start), tb, rules, target_db, k_cap_db=k_cap_db)
    b_track = _place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    music = a_heard + b_track
    rep.update(lv, scratch=m, source=source.label, pattern=pat.ttm, units=[(u["step"], u["kind"]) for u in ph.units],
               blocks=ph.blocks, drum_curve=[round(float(v), 2) for v in drums], a_cuts_s=[tb], sends=dict(reverb=False))
    rep["levels"] = level_report(out.scratch, music, span)
    parts = dict(a=a_heard, b=b_track, scratch=out.scratch)
    return _finish("phrase_in", parts, tb, rep, out.scratch, b_track, rules.gap_ms)


def stutter_intro(a: Song, a_final_bar: int, b: Song, rules: Rules = Rules(), context_bars: int = 1, b_bars: int = 2,
                  steps=(12, 13, 14, 15), lengths=(0.55, 0.4, 0.7, 0.5), chunk_s: float = 0.47,
                  a_until_step: int = 12, trim: bool = False, gain_db: float = 0.0) -> Transition:
    """v3, L15: B's first ``chunk_s`` (from its downbeat; L15 took 0.044-0.511 s) played as hard-gated hits on the 16ths
    ``steps`` of A's final bar (default the last four, as in the lesson's audio: four ~60 ms hits one 16th apart, the last a
    16th before the song), each ``lengths`` of a 16th long (varied, L15), the last one ending at least ``gap_ms`` before B's
    beat 1. No pitch, no processing, at B's own level (L15: the chops measured at the song's own level). A plays to step
    ``a_until_step`` of its final bar and cuts (4 ms), so the hits fill the gap (drop on the one, L01/L08/L10)."""
    if len(steps) != len(lengths) or not 3 <= len(steps) <= 5:
        raise ValueError("3-5 hits, one length each")
    rep = assess(a, a_final_bar, b, rules)
    a0, fa, tb = _frame(a, a_final_bar, context_bars)
    T = 60.0 / a.bpm / 4
    n = int((tb + b_bars * b.bar() + 1.0) * SR)
    i0 = int(round(b.downbeat * SR))
    chunk = b.audio[i0:i0 + int(chunk_s * SR)].astype(np.float64)
    if trim:            # v4: each hit starts on B's first transient, not on wherever the grid put B's downbeat
        chunk = S.trim_to_transient(b.audio[max(0, i0 - int(0.04 * SR)):i0 + int(chunk_s * SR)].astype(np.float64))
    hits = np.zeros((n, 2))
    e = int(0.004 * SR)
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, e))
    placed = []
    for st, ln in zip(steps, lengths):
        t = fa + st * T
        dur = min(ln * T, chunk_s, tb - rules.gap_ms / 1000.0 - t)
        k = int(dur * SR)
        if k <= 2 * e:
            raise ValueError(f"hit at step {st} leaves no room before B")
        g = np.ones(k)
        g[:e] = ramp                    # 4 ms edges: hold-only gate (L12/L14 volume envelope)
        g[-e:] = ramp[::-1]
        j = int(round(t * SR))
        hits[j:j + k] += chunk[:k] * g[:, None] * 10 ** (gain_db / 20)
        placed.append(dict(step=st, t=round(t, 4), ms=round(1000 * k / SR, 1)))
    cut = fa + a_until_step * T
    a_heard = _fade_cut(_a_track(a, a0, n), cut)
    b_track = _place(n, b.audio[i0:], tb)
    rep.update(scratch=dict(tones=len(placed), span=(placed[0]["t"], placed[-1]["t"] + placed[-1]["ms"] / 1000)),
               hits=placed, source=f"{b.label}: its first {chunk_s:g} s", pattern="L15 stutter intro", a_cuts_s=[cut],
               sends=dict(reverb=False), scratch_gain_db=gain_db,
               level_against="B itself (L15: same level as the song)" if gain_db == 0 else f"B itself {gain_db:+.1f} dB")
    first_beat = b_track[int(round(tb * SR)):int(round((tb + 60.0 / b.bpm) * SR))]
    hit_rms = [rms_db(hits[int(h["t"] * SR):int((h["t"] + h["ms"] / 1000) * SR)]) for h in placed]
    rep["levels"] = dict(hits_rms_dbfs=[round(v, 1) for v in hit_rms], b_first_beat_rms_dbfs=round(rms_db(first_beat), 1),
                         note="the hits are B's own audio at B's level (L15)")
    parts = dict(a=a_heard, b=b_track, scratch=hits)
    tr = _finish("stutter_intro", parts, tb, rep, hits, b_track, rules.gap_ms)
    tr.report["energy_ok"] = None
    return tr


def word_hits(a: Song, a_final_bar: int, b: Song, source: S.Source, rules: Rules = Rules(), context_bars: int = 1,
              b_bars: int = 2, steps=(12, 13, 14), lengths=(0.55, 0.55, None), a_until_step: int = 12,
              target_db: float = BAND_VS_MUSIC_DB, k_cap_db: float = K_CAP_DB) -> Transition:
    """v4: a recorded word chopped on the last 16ths of A's final bar (the L15 stutter, on a voice instead of B's first hit:
    "he-he-hey"), A cut at ``a_until_step`` so the word fills the gap, the last hit the whole word up to ``gap_ms`` before
    B's beat 1 (``None`` length = as long as that allows). Hard-gated hits with 4 ms raised-cosine edges, no pitch change,
    no processing. Level: the v3 band rule against A's normal level (``_band_gain``; the music under the hits is the cut,
    so A's bars before the transition set it)."""
    if len(steps) != len(lengths) or not 1 <= len(steps) <= 5:
        raise ValueError("1-5 hits, one length each")
    rep = assess(a, a_final_bar, b, rules)
    a0, fa, tb = _frame(a, a_final_bar, context_bars)
    T = 60.0 / a.bpm / 4
    n = int((tb + b_bars * b.bar() + 1.0) * SR)
    word = np.asarray(source.audio, np.float64)
    word = word.mean(axis=1) if word.ndim == 2 else word
    e = int(0.004 * SR)
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, e))
    hits = np.zeros(n)
    placed = []
    end = tb - rules.gap_ms / 1000.0
    for st, ln in zip(steps, lengths):
        t = fa + st * T
        dur = min((ln * T) if ln is not None else 1e9, len(word) / SR, end - t)
        k = int(dur * SR)
        if k <= 2 * e:
            raise ValueError(f"hit at step {st} leaves no room before B")
        g = np.ones(k)
        g[:e] = ramp
        g[-e:] = ramp[::-1]
        j = int(round(t * SR))
        hits[j:j + k] += word[:k] * g
        placed.append(dict(step=st, t=round(t, 4), ms=round(1000 * k / SR, 1)))
    cut = fa + a_until_step * T
    a_heard = _fade_cut(_a_track(a, a0, n), cut)
    b_track = _place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    span = (placed[0]["t"], placed[-1]["t"] + placed[-1]["ms"] / 1000)

    class _O:
        pass

    def run(gdb):
        o = _O()
        o.scratch = np.stack([hits, hits], axis=1) * 10 ** (gdb / 20)
        return o
    out, lv = _band_gain(run, a_heard, span, (0.0, fa), rules, target_db, k_cap_db)
    rep.update(lv, scratch=dict(tones=len(placed), span=span), hits=placed, source=source.label, pattern="word hits",
               a_cuts_s=[cut], sends=dict(reverb=False))
    rep["levels"] = level_report(out.scratch, a_heard + b_track, span)
    parts = dict(a=a_heard, b=b_track, scratch=out.scratch)
    tr = _finish("word_hits", parts, tb, rep, out.scratch, b_track, rules.gap_ms)
    tr.report["energy_ok"] = None
    return tr


def echo_out(a_seg: np.ndarray, bpm_b: float, n_out: int, feedback: float = 0.45, reverb_send: float = 0.35,
             hpf=(40.0, 1500.0), note: str = "1/4") -> tuple[np.ndarray, np.ndarray]:
    """L08/L10 echo-out on A's last beat: A's dry part high-passed with a rising corner and faded to silence, and a wet part:
    a delay synced to B's tempo (L08: "set the echo to the new tempo"), 300 Hz-6 kHz in the loop, plus a lot of reverb
    (L10: "a lot of echo and a lot of reverb ... filter off and volume down"). Returns (dry, wet), both (n_out, 2)."""
    n = len(a_seg)
    dry = sweep_hpf(a_seg, hpf[0], hpf[1])
    fade = np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    dry = dry * fade[:, None]
    dry_out = np.zeros((n_out, 2))
    dry_out[:n] = dry
    s = B.settings(throw_feedback=feedback, throw_note=note, throw_level_db=-3.0)
    send = np.zeros(n_out)
    send[:n] = _mono(a_seg)
    echo = B.delay_throw(send, [(0.0, n / SR)], bpm_b, s, SR, n_out)
    ir = B.room_ir(SR, seconds=2.5, rt60=1.8, seed=3)
    rev = B.room(send, reverb_send, SR, ir)
    return dry_out, echo + rev


def throw_fade3(a: Song, a_final_bar: int, b: Song, source: S.Source, rules: Rules = Rules(), context_bars: int = 1,
                b_bars: int = 2, bus: dict | None = None, target_db: float = BAND_VS_MUSIC_DB,
                chirp_on_grid: bool = False, k_cap_db: float = K_CAP_DB) -> Transition:
    """v3 type 4 (``chirp_on_grid``: v4's chirps, both sounds starting on a 16th): chirps on A's beat 4 on a real scratch source, the last one thrown into a delay at B's tempo (L08); A's
    last beat echoed out at B's tempo with a lot of reverb, a rising high-pass and the fader down (L08, L10); B on the one.
    Works across a tempo change: everything echoing is at B's tempo."""
    rep = assess(a, a_final_bar, b, rules)
    if rep["busy"]:
        raise ValueError("contrast rule: A is busy; a delay throw needs a send the rule forbids")
    a0, fa, tb = _frame(a, a_final_bar, context_bars)
    T = 60.0 / a.bpm / 4
    t4 = fa + 12 * T
    n = int((tb + b_bars * b.bar() + 1.5) * SR)
    pat = S.concat([S.Pattern("rest", 12, (), (), None, "closed"), S.chirp(4, a.bpm, on_grid=chirp_on_grid)])
    s = B.settings(**{**LESSON_BUS, "throw_on": True, "throw_note": "1/4", "throw_feedback": 0.45,
                      "throw_level_db": -3.0, **(bus or {})})
    pat = S.end_before(pat, a.bpm, render_gap(rules, s))
    r = S.render(pat, a.bpm, source)
    last = fa + float(S.clock(a.bpm, 16)(14)) - 0.03
    throw = [(x + fa, y + fa) for x, y in r.windows if x + fa >= last]
    a_full = _a_track(a, a0, n)
    i4, ib = int(round(t4 * SR)), int(round(tb * SR))
    dry, wet = echo_out(a_full[i4:ib], b.bpm, n - i4)
    a_heard = a_full.copy()
    a_heard[i4:] = dry
    a_wet = np.zeros((n, 2))
    a_wet[i4:] = wet
    out, m, span, lv = _phrase_bus(r, fa, n, b.bpm, s, a_heard, (0.0, fa), tb, rules, target_db, throw=throw,
                                   k_cap_db=k_cap_db)
    b_track = _place(n, b.audio[int(round(b.downbeat * SR)):], tb)
    music = a_heard + a_wet + b_track
    rep.update(lv, scratch=m, source=source.label, pattern="chirps on beat 4; echo-out of A's last beat at B's tempo",
               echo_bpm=b.bpm, a_cuts_s=[tb], sends=dict(reverb=True, throw=True))
    rep["levels"] = level_report(out.scratch, music, span)
    parts = dict(a=a_heard, music_reverb=a_wet, b=b_track, scratch=out.scratch, throw=out.throw)
    return _finish("throw_fade3", parts, tb, rep, out.scratch, b_track, rules.gap_ms)
