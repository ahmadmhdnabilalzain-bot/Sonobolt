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
    if sm.get("tones"):
        report["energy_ok"] = bool(sm["mean_speed"] >= 0.9 * report["min_speed"] and
                                   (report["busy"] or sm["tone_density"] >= report["b_onsets_s"]))
    r0, r1 = Rules().pocket_range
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
