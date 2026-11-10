"""Scratch sampler, prototype: TTM-style patterns rendered as a record-position curve (DJAI-235/236, 10 Nov 2026).

The owner's model is a sampler with the platter as position automation and the crossfader as volume automation, both drawn
on the timeline. Here the platter is a playback POSITION curve p(t), not a pitch bend: speed = dp/dt, so pitch follows the
hand (twice the speed is an octave up) and a pull plays the sound backwards, as on a turntable.

Sources (read in full; notes outside Git in research/scratching/WRITTEN-SOURCES.md):
  P1 Hansen 2002, "The basics of scratching", JNMR 31(4).          P2 Hansen & Bresin 2004, LNCS 2915.
  P3 Hansen, Fabiani & Bresin 2011, Acta Acustica 97 (pre-print).  TTM guide, LCME May 2021.  DDJT = Digital DJ Tips guides.

Pattern format (close to TTM: x = 16th notes, y = position in the sample, dot = fader closed / click):
  ``Move(step, steps, to, shape)``: the record hand. ``to`` is the position in degrees from the start mark (the sticker,
  0 = the sound's first transient; negative = the silent lead-in groove) or, with ``unit="frac"``, a fraction of the sample.
  ``to=CUE`` returns the record to where the next stroke needs it. Shapes: linear, ease-in, ease-out, s-curve, hold, release
  (let go: the platter takes the record to normal speed in ``RELEASE_RAMP_MS``).
  ``lead_ms``: the hand starts this long before the grid line (Hansen P3: record and fader move 51 ms before the onset), from
  a pre-roll position solved so the record crosses ``at`` (default the transient) exactly ON the grid line. The lead never
  shifts the audible onset.
  ``Fader(step, state)``: open / closed / click (closed for ``hold_ms``, reopening ON the grid line, or centred on it with
  ``align="centre"``), each with a raised-cosine edge of ``edge_ms`` (2 ms default) centred on its time.

Rendering: p(t) at the audio rate from the moves and the tempo, smoothed by ``INERTIA_MS`` (a real record cannot change speed
instantly); the source is read at p(t) by 4-point Hermite (Catmull-Rom) interpolation. Anti-aliasing: the source is kept in 13
versions, low-passed (127-tap Kaiser FIR, zero phase) at 0.42 x SR / r for r = 2^(k/4), k = 0..12 (1x to 8x); each output sample
blends the two versions bracketing its |speed|, so content that would fold past Nyquist is removed before it is read. Level
follows speed like a velocity pickup (|v| below 1x, sqrt(|v|) above, capped at 2): a stopped record is silent, and a turn
fades through its zero-speed point (P1 p.10, P3 s.5.1.2: level correlates with speed, r = .8). Then the fader gate.

Numbers: measured ones carry their source; "choice" marks values no source gives. Every gesture number comes from at most three
Swedish DJs scratching one "ahhh" sample (P3 s.5): not validated for other samples, and nothing here is listening-accepted.
Off by default: nothing in the engine imports this module.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
from scipy.signal import butter, fftconvolve, firwin, sosfilt

from . import SAMPLE_RATE as SR

# --- record hand
NOMINAL_DEG_S = 200.0        # 33 1/3 rpm: 1 degree = 5 ms of sound at normal speed
MEAN_SPEED = 170.0 / 180.0   # P3 s.5.1.5: mean 170 deg/s against the subjects' nominal 180 deg/s (motor pitched ~10% down)
SPAN_DEG = 36.0              # P3 Table 1: mean gesture span 36 deg (SD 23)
BACK_RATIO = 1.11            # P3 s.5.1.5: backward strokes on average 11% faster than forward
LEAD_MS = 51.0               # P3 Table 1: record and fader move on average 51 ms before the tone onset
BABY_LEAD_MS = 25.0          # choice: a baby is one continuous back-and-forth, so less preparation than an isolated stroke
STAB_LEAD_MS = 15.0          # choice: P3 s.5.1.6 "fader switched on immediately after the record gesture starts"
RELEASE_RAMP_MS = 20.0       # choice: a released record reaches motor speed this fast on a slipmat (no source gives it)
MAX_SPEED = 5.0              # choice bracketed by P3's fastest (about 4x nominal) and needle-skip reports (about 5x)
INERTIA_MS = 3.0             # choice: position smoothing; turns speed steps into short ramps
MIN_RETURN_MS = 15.0         # a CUE return squeezed shorter than this is refused
CHIRP_SPAN_DEG = 20.0        # P3 s.5.2: chirps use only the first 20 deg of the sample
# --- fader hand
EDGE_MS = 2.0                # choice: P1-P3 give the fader as an on/off switch within 1-3 mm of travel, no time in ms
CLICK_MS = 30.0              # choice: closed time of a flare click; P3 fader IOI peaks at 1/32-1/8 notes, no click length
CHIRP_CLOSED_MS = 50.0       # choice: P1 Fig 8 draws 0.1 s silence around the turn at 75 bpm; halved for 16th strokes
TAP_STEPS = 0.5              # choice: a transform tap stays open a 1/32 note (P3 fader IOI peak at 1/32 notes)
REF_BPM = 96.0               # P2's piece, transcribed at about 96 bpm; spans are sized at this tempo
# --- reading
LEVELS = 2.0 ** (np.arange(13) / 4.0)
CUTOFF = 0.42
FIR_TAPS = 127

SHAPES = ("linear", "ease-in", "ease-out", "s-curve", "hold", "release")
FADER_STATES = ("open", "closed", "click")
_PEAK = {"linear": 1.0, "ease-in": 2.0, "ease-out": 2.0, "s-curve": np.pi / 2}


class _Cue:
    def __repr__(self) -> str:
        return "CUE"


CUE = _Cue()   # ``Move.to``: back to where the next stroke needs the record (its pre-roll, or the sticker)


@dataclass(frozen=True)
class Move:
    step: float
    steps: float
    to: float | _Cue | None = None
    shape: str = "s-curve"
    unit: str = "deg"
    lead_ms: float = 0.0
    at: float = 0.0          # for a lead stroke: the position crossed on the grid line (degrees from the sticker)


@dataclass(frozen=True)
class Fader:
    step: float
    state: str
    edge_ms: float = EDGE_MS
    hold_ms: float = CLICK_MS
    align: str = "end"       # click: "end" reopens on the grid line, "centre" centres the closed time on it


@dataclass(frozen=True)
class Pattern:
    name: str
    steps: float
    moves: tuple[Move, ...]
    fader: tuple[Fader, ...] = ()
    start: float | None = None      # record position at step 0; None: where the first stroke needs it
    fader_start: str = "open"
    ttm: str = ""
    source: str = ""


@dataclass(frozen=True)
class Humanise:
    """Per-stroke variation. Choices: the papers give no per-note timing SD; +-5% speed was asked for (P2 p.7: strokes in a pair
    rarely cover the same area)."""
    seed: int = 0
    timing_ms: float = 3.0     # SD of record-stroke times, clipped at 2.5 SD
    speed: float = 0.05        # each stroke's span scaled by U(1 - speed, 1 + speed)
    fader_ms: float = 1.5      # SD of fader times: the fader is the precise hand (P3 s.5.1.6)


@dataclass(frozen=True)
class Source:
    audio: np.ndarray
    label: str
    synthetic: bool
    cue: int = 0               # the sticker, in samples


@dataclass
class Render:
    audio: np.ndarray
    position_deg: np.ndarray
    speed: np.ndarray
    gate: np.ndarray
    onsets: list[float]        # intended audible onsets (s): lead strokes' grid lines and fader openings that sound
    bpm: object
    sr: int = SR
    windows: list[tuple[float, float]] = field(default_factory=list)   # stretches that sound: gate open, record moving in the sound


# ---------------------------------------------------------------- validation
def _f(shape: str, u):
    if shape == "linear":
        return u
    if shape == "ease-in":
        return u * u
    if shape == "ease-out":
        return 1.0 - (1.0 - u) ** 2
    return 0.5 - 0.5 * np.cos(np.pi * u)


def _structure_problems(p: Pattern) -> list[str]:
    out = []
    if not (np.isfinite(p.steps) and p.steps > 0):
        out.append(f"pattern length {p.steps} must be > 0")
    if p.fader_start not in ("open", "closed"):
        out.append(f"fader_start {p.fader_start!r} must be open or closed")
    if p.start is not None and not np.isfinite(p.start):
        out.append("start must be finite")
    last = -np.inf
    for i, m in enumerate(p.moves):
        tag = f"move {i} (step {m.step})"
        if m.shape not in SHAPES:
            out.append(f"{tag}: unknown shape {m.shape!r}")
        if m.unit not in ("deg", "frac"):
            out.append(f"{tag}: unit must be deg or frac")
        if not (np.isfinite(m.step) and np.isfinite(m.steps)) or m.steps <= 0:
            out.append(f"{tag}: steps must be > 0")
        if m.step < 0 or m.step + m.steps > p.steps + 1e-9:
            out.append(f"{tag}: outside the pattern (0..{p.steps})")
        if m.step < last - 1e-9:
            out.append(f"{tag}: starts before the previous move ends")
        last = m.step + m.steps
        if m.lead_ms < 0 or m.lead_ms > 200:
            out.append(f"{tag}: lead_ms must be 0..200")
        if m.shape in ("hold", "release"):
            if m.to is not None:
                out.append(f"{tag}: {m.shape} takes no target")
        elif m.to is None:
            out.append(f"{tag}: {m.shape} needs a target")
        elif m.to is not CUE and not np.isfinite(float(m.to)):
            out.append(f"{tag}: target must be finite")
        if m.to is CUE and m.lead_ms:
            out.append(f"{tag}: a CUE return takes no lead")
        if m.shape == "hold" and m.lead_ms:
            out.append(f"{tag}: a hold takes no lead")
    state = p.fader_start
    prev = -np.inf
    for i, f in enumerate(p.fader):
        tag = f"fader {i} (step {f.step})"
        if f.state not in FADER_STATES:
            out.append(f"{tag}: unknown state {f.state!r}")
            continue
        if not 0.0 < f.edge_ms <= 20.0:
            out.append(f"{tag}: edge_ms must be in (0, 20]")
        if f.step < 0 or f.step > p.steps + 1e-9:
            out.append(f"{tag}: outside the pattern")
        if f.step < prev - 1e-9:
            out.append(f"{tag}: out of order")
        prev = f.step
        if f.state == "click":
            if state != "open":
                out.append(f"{tag}: click needs the fader open")
            if f.hold_ms < 2 * f.edge_ms:
                out.append(f"{tag}: click hold_ms must be at least two edges")
            if f.align not in ("end", "centre"):
                out.append(f"{tag}: align must be end or centre")
        elif f.state == state:
            out.append(f"{tag}: fader is already {state}")
        else:
            state = f.state
    return out


def validate(p: Pattern, bpm: float | None = None, sample_deg: float | None = None) -> None:
    """Raise ``ValueError`` listing every problem. With ``bpm``, also resolves the timing: leads that collide, returns squeezed
    too short, fader edges that overlap, strokes faster than ``MAX_SPEED`` x nominal."""
    problems = _structure_problems(p)
    if not problems and bpm is not None:
        if not all(np.isfinite(b) and 20.0 <= b <= 300.0 for b in (bpm if isinstance(bpm, tuple) else (bpm,))):
            problems.append(f"bpm {bpm} must be 20..300")
        else:
            try:
                strokes = _resolve_moves(p, bpm, sample_deg, None)
                _fader_edges(p, bpm, None)
            except ValueError as e:
                problems.append(str(e))
            else:
                for s in strokes:
                    if s["peak"] > MAX_SPEED + 1e-9:
                        problems.append(f"move at step {s['step']}: peak speed {s['peak']:.1f}x nominal is over {MAX_SPEED}x at {bpm} bpm")
    if problems:
        raise ValueError(f"pattern {p.name!r}: " + "; ".join(problems))


# ---------------------------------------------------------------- timing resolution
def clock(bpm, total_steps: float):
    """Step -> seconds. ``bpm`` is a number, or (start, end) for a tempo ramping linearly in BPM over ``total_steps``."""
    if isinstance(bpm, tuple):
        b0, b1 = float(bpm[0]), float(bpm[1])
        if abs(b1 - b0) > 1e-9:
            k = (b1 - b0) / total_steps
            return lambda s: 15.0 / k * np.log((b0 + k * np.asarray(s, dtype=float)) / b0)
        bpm = b0
    T = 60.0 / float(bpm) / 4.0
    return lambda s: np.asarray(s, dtype=float) * T


def clock_inverse(bpm, total_steps: float):
    if isinstance(bpm, tuple) and abs(bpm[1] - bpm[0]) > 1e-9:
        b0, b1 = float(bpm[0]), float(bpm[1])
        k = (b1 - b0) / total_steps
        return lambda t: b0 * (np.exp(k * np.asarray(t, dtype=float) / 15.0) - 1.0) / k
    b = float(bpm[0] if isinstance(bpm, tuple) else bpm)
    return lambda t: np.asarray(t, dtype=float) / (60.0 / b / 4.0)


def _release_dist(lead_s: float) -> float:
    r = RELEASE_RAMP_MS / 1000.0
    if lead_s <= r:
        return NOMINAL_DEG_S * lead_s * lead_s / (2 * r)
    return NOMINAL_DEG_S * (r / 2 + lead_s - r)


def _deg(value, unit, sample_deg):
    if unit == "frac":
        if sample_deg is None:
            raise ValueError("a fraction target needs the sample's length")
        return float(value) * sample_deg
    return float(value)


def _resolve_moves(p: Pattern, bpm, sample_deg, rng) -> list[dict]:
    clk = clock(bpm, p.steps)
    hm = rng
    raw = []
    for m in p.moves:
        grid, end = float(clk(m.step)), float(clk(m.step + m.steps))
        scale = 1.0
        if hm is not None:
            rng_, h = hm
            sd = h.timing_ms / 1000.0
            grid += float(np.clip(rng_.normal(0, sd), -2.5 * sd, 2.5 * sd)) if sd else 0.0
            end += float(np.clip(rng_.normal(0, sd), -2.5 * sd, 2.5 * sd)) if sd else 0.0
            scale = 1.0 + float(rng_.uniform(-h.speed, h.speed)) if h.speed else 1.0
        to = m.to if m.to in (None, CUE) else _deg(m.to, m.unit, sample_deg)
        at = _deg(m.at, m.unit, sample_deg) if m.unit == "frac" else m.at
        if isinstance(to, float) and m.shape not in ("hold", "release"):
            to = at + (to - at) * scale
        raw.append(dict(m=m, step=m.step, grid=grid, end=max(end, grid + 1e-4), lead=m.lead_ms / 1000.0, to=to, at=at))
    # start times; CUE returns end where the next stroke's lead begins
    for i, s in enumerate(raw):
        s["t0"] = s["grid"] - s["lead"]
        if i and s["t0"] < raw[i - 1]["grid"] - 1e-9 and raw[i - 1]["to"] is not CUE:
            raise ValueError(f"move at step {s['step']}: its {s['m'].lead_ms:g} ms lead starts before the previous stroke ends")
    for i, s in enumerate(raw):
        nxt = raw[i + 1]["t0"] if i + 1 < len(raw) else None
        if s["to"] is CUE:
            s["t0"] = s["grid"]
            if nxt is not None:
                s["end"] = min(s["end"], nxt)
            if s["end"] - s["t0"] < MIN_RETURN_MS / 1000.0:
                raise ValueError(f"move at step {s['step']}: the return has {1000 * (s['end'] - s['t0']):.0f} ms, under {MIN_RETURN_MS:g}")
        elif nxt is not None and s["end"] > nxt + 1e-9:
            if hm is None:
                raise ValueError(f"move at step {s['step']}: overlaps the next stroke's lead")
            s["end"] = max(nxt, s["t0"] + 1e-4)
    # where each lead stroke needs the record before it starts
    for s in raw:
        s["need"] = None
        if s["lead"] > 0:
            if s["m"].shape == "release":
                s["need"] = s["at"] - _release_dist(s["lead"])
            else:
                f0 = float(_f(s["m"].shape, s["lead"] / (s["end"] - s["t0"])))
                s["need"] = (s["at"] - s["to"] * f0) / (1.0 - f0)
    home = p.start if p.start is not None else (raw[0]["need"] if raw and raw[0]["need"] is not None else 0.0)
    pos = home
    for i, s in enumerate(raw):
        s["p0"] = pos
        if s["to"] is CUE:
            if i + 1 < len(raw):
                nxt = raw[i + 1]
                s["p1"] = nxt["need"] if nxt["need"] is not None else nxt["at"]
            else:
                s["p1"] = home
        elif s["m"].shape == "hold":
            s["p1"] = pos
        elif s["m"].shape == "release":
            s["p1"] = None
        else:
            s["p1"] = s["to"]
        dur = s["end"] - s["t0"]
        if s["m"].shape == "release":
            s["peak"] = 1.0
            pos = pos + (_release_dist(dur))
        elif s["m"].shape == "hold":
            s["peak"] = 0.0
        else:
            s["peak"] = abs(s["p1"] - s["p0"]) / dur * _PEAK[s["m"].shape] / NOMINAL_DEG_S
            pos = s["p1"]
    return raw


def _fader_edges(p: Pattern, bpm, rng) -> list[tuple[float, float, float]]:
    """(centre time s, target 0/1, edge s), sorted and not overlapping."""
    clk = clock(bpm, p.steps)
    edges = []
    for f in p.fader:
        t = float(clk(f.step))
        if rng is not None:
            rng_, h = rng
            sd = h.fader_ms / 1000.0
            t += float(np.clip(rng_.normal(0, sd), -2.5 * sd, 2.5 * sd)) if sd else 0.0
        e = f.edge_ms / 1000.0
        if f.state == "click":
            hold = f.hold_ms / 1000.0
            close = t - hold if f.align == "end" else t - hold / 2
            edges += [(close, 0.0, e), (close + hold, 1.0, e)]
        else:
            edges.append((t, 1.0 if f.state == "open" else 0.0, e))
    for a, b in zip(edges, edges[1:]):
        if b[0] - b[2] / 2 < a[0] + a[2] / 2 - 1e-9:
            if rng is None:
                raise ValueError(f"fader edges at {a[0] * 1000:.1f} ms and {b[0] * 1000:.1f} ms overlap")
    return edges


# ---------------------------------------------------------------- rendering
def _gate(edges, start: float, n: int, sr: int) -> np.ndarray:
    g = np.full(n, start, dtype=np.float64)
    t = np.arange(n) / sr
    for c, target, e in edges:
        a, b = c - e / 2, c + e / 2
        prev = g[min(max(int(np.floor(a * sr)), 0), n - 1)] if n else start
        ramp = (t >= a) & (t < b)
        u = (t[ramp] - a) / e
        g[ramp] = prev + (target - prev) * (0.5 - 0.5 * np.cos(np.pi * u))
        g[t >= b] = target
    return g


def _position(strokes, home: float, n: int, sr: int) -> np.ndarray:
    t = np.arange(n) / sr
    p = np.full(n, home, dtype=np.float64)
    for s in strokes:
        dur = s["end"] - s["t0"]
        seg = (t >= s["t0"]) & (t < s["end"])
        u = (t[seg] - s["t0"]) / dur
        shape = s["m"].shape
        if shape == "release":
            tau = t[seg] - s["t0"]
            r = RELEASE_RAMP_MS / 1000.0
            p[seg] = s["p0"] + np.where(tau < r, NOMINAL_DEG_S * tau * tau / (2 * r), NOMINAL_DEG_S * (r / 2 + tau - r))
            final = s["p0"] + _release_dist(dur)
        elif shape == "hold":
            p[seg] = s["p0"]
            final = s["p0"]
        else:
            p[seg] = s["p0"] + (s["p1"] - s["p0"]) * _f(shape, u)
            final = s["p1"]
        p[t >= s["end"]] = final
    return p


def _versions(x: np.ndarray, sr: int) -> list[np.ndarray]:
    out = [x]
    for r in LEVELS[1:]:
        h = firwin(FIR_TAPS, CUTOFF * sr / r, window=("kaiser", 8.6), fs=sr)
        out.append(fftconvolve(x, h[:, None] if x.ndim == 2 else h, mode="same", axes=0))
    return out


def _hermite(x: np.ndarray, pos: np.ndarray) -> np.ndarray:
    i = np.floor(pos).astype(np.int64)
    f = pos - i
    if x.ndim == 2:
        f = f[:, None]
    xm1, x0, x1, x2 = x[i - 1], x[i], x[i + 1], x[i + 2]
    c1 = 0.5 * (x1 - xm1)
    c2 = xm1 - 2.5 * x0 + 2.0 * x1 - 0.5 * x2
    c3 = 0.5 * (x2 - xm1) + 1.5 * (x0 - x1)
    return ((c3 * f + c2) * f + c1) * f + x0


def read(x: np.ndarray, pos: np.ndarray, speed: np.ndarray, sr: int = SR) -> np.ndarray:
    """Band-limited variable-rate read of ``x`` at fractional sample positions ``pos``; zero outside the source."""
    pad = 4
    xs = np.concatenate([np.zeros((pad,) + x.shape[1:]), x, np.zeros((pad,) + x.shape[1:])])
    q = pos + pad
    inside = (q >= 1) & (q <= len(xs) - 3)
    q = np.clip(q, 1, len(xs) - 3)
    s = np.abs(speed)
    lv = np.clip(4.0 * np.log2(np.maximum(s, 1.0)), 0, len(LEVELS) - 1)
    lo = np.floor(lv).astype(int)
    w = lv - lo
    out = np.zeros((len(pos),) + x.shape[1:])
    needed = sorted(set(np.unique(lo)) | set(np.unique(np.minimum(lo[w > 0] + 1, len(LEVELS) - 1))))
    vers = _versions(xs, sr) if max(needed) > 0 else [xs]
    for k in needed:
        wk = np.where(lo == k, 1.0 - w, 0.0) + np.where((lo + 1 == k) & (w > 0), w, 0.0)
        sel = wk > 0
        if sel.any():
            v = _hermite(vers[k], q[sel])
            out[sel] += v * (wk[sel][:, None] if x.ndim == 2 else wk[sel])
    out[~inside] = 0.0
    return out


def speed_gain(speed: np.ndarray) -> np.ndarray:
    """Velocity-pickup level: proportional below 1x (a stopped record is silent), sqrt above (RIAA playback is nearly flat for
    the shifted band above its 2.1 kHz turnover), capped at 2. An approximation, not a cartridge model."""
    s = np.abs(speed)
    return np.where(s < 1.0, s, np.minimum(np.sqrt(s), 2.0))


def render(p: Pattern, bpm, sample, *, cue: int | None = None, humanise: Humanise | None = None,
           sr: int = SR, velocity: bool = True) -> Render:
    """Render ``p`` at ``bpm`` (a number, or (start, end) for a linear tempo ramp) on ``sample`` (array, mono or (n, ch), or
    ``Source``). Output covers steps 0..p.steps."""
    if isinstance(sample, Source):
        cue = sample.cue if cue is None else cue
        sample = sample.audio
    x = np.asarray(sample, dtype=np.float64)
    cue = 0 if cue is None else int(cue)
    sample_deg = (len(x) - cue) / sr * NOMINAL_DEG_S
    validate(p, bpm, sample_deg)
    rng = (np.random.default_rng(humanise.seed), humanise) if humanise else None
    strokes = _resolve_moves(p, bpm, sample_deg, rng)
    for s in strokes:
        if s["peak"] > MAX_SPEED * 1.2:
            raise ValueError(f"humanised stroke at step {s['step']} reaches {s['peak']:.1f}x")
    edges = _fader_edges(p, bpm, rng)
    n = int(round(float(clock(bpm, p.steps)(p.steps)) * sr))
    home = p.start if p.start is not None else (strokes[0]["need"] if strokes and strokes[0]["need"] is not None else 0.0)
    pdeg = _position(strokes, home, n, sr)
    k = max(int(round(INERTIA_MS / 1000.0 * sr)) | 1, 1)
    if k > 1:
        win = np.hanning(k + 2)[1:-1]
        win /= win.sum()
        pdeg = np.convolve(np.pad(pdeg, k // 2, mode="edge"), win, mode="valid")
    psmp = cue + pdeg / NOMINAL_DEG_S * sr
    speed = np.gradient(psmp)
    y = read(x, psmp, speed, sr)
    gain = speed_gain(speed) if velocity else np.ones(n)
    gate = _gate(edges, 1.0 if p.fader_start == "open" else 0.0, n, sr)
    env = gain * gate
    y = y * (env[:, None] if y.ndim == 2 else env)
    out = Render(y.astype(np.float32), pdeg, speed, gate, [], bpm, sr)
    out.windows = sound_windows(out, sample_deg)
    cands = [s["grid"] for s in strokes if s["lead"] > 0] + [c for c, tgt, _ in edges if tgt == 1.0]
    ons = []
    for c in sorted(cands):
        i = int(round(c * sr))
        j = min(i + int(0.004 * sr), n - 1)
        if 0 <= i < n and gate[j] > 0.5 and abs(speed[j]) > 0.05 and 0.0 <= pdeg[j] < sample_deg:
            if not ons or c - ons[-1] > 0.001:
                ons.append(c)
    out.onsets = ons
    return out


def sound_windows(r: Render, sample_deg: float, min_speed: float = 0.05) -> list[tuple[float, float]]:
    on = (r.gate > 0.5) & (np.abs(r.speed) > min_speed) & (r.position_deg >= 0) & (r.position_deg < sample_deg)
    d = np.diff(np.concatenate([[0], on.astype(np.int8), [0]]))
    a, b = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return [(i / r.sr, j / r.sr) for i, j in zip(a, b) if (j - i) / r.sr > 0.005]


# ---------------------------------------------------------------- composing patterns
def _end_state(p: Pattern) -> str:
    s = p.fader_start
    for f in p.fader:
        if f.state != "click":
            s = f.state
    return s


def concat(parts, name: str | None = None) -> Pattern:
    """Play patterns one after another. The record carries its position across (targets are absolute); a fader state that
    differs at a seam gets an edge on the seam's grid line."""
    parts = list(parts)
    moves, fader, off = [], [], 0.0
    state = parts[0].fader_start
    for q in parts:
        own = list(q.fader)
        if q.fader_start != state:
            if own and own[0].step == 0 and own[0].state == state:
                own = own[1:]           # it would only reassert the state the seam already has
            else:
                fader.append(Fader(off, q.fader_start))
        moves += [replace(m, step=m.step + off) for m in q.moves]
        fader += [replace(f, step=f.step + off) for f in own]
        state = _end_state(q)
        off += q.steps
    return Pattern(name or "+".join(q.name for q in parts), off, tuple(moves), tuple(fader), parts[0].start,
                   parts[0].fader_start, " | ".join(q.ttm for q in parts), "; ".join(dict.fromkeys(q.source for q in parts)))


def repeat(p: Pattern, n: int) -> Pattern:
    return concat([p] * n, name=f"{p.name}x{n}")


def end_before(p: Pattern, bpm, gap_ms: float, edge_ms: float = EDGE_MS) -> Pattern:
    """The owner's golden rule: the scratch is fully silent ``gap_ms`` before the pattern's end (the next song's beat 1). Fader
    events from then on are dropped and, if the fader is open there, it closes with its edge finishing at that moment."""
    clk, inv = clock(bpm, p.steps), clock_inverse(bpm, p.steps)
    t_end = float(clk(p.steps)) - gap_ms / 1000.0
    step = float(inv(t_end - edge_ms / 2000.0))
    keep = [f for f in p.fader if f.step < step - 1e-9 and (f.state != "click" or float(clk(f.step)) + f.hold_ms / 2000.0 * (
        f.align == "centre") < t_end - edge_ms / 1000.0)]
    state = p.fader_start
    for f in keep:
        if f.state != "click":
            state = f.state
    if state == "open":
        keep.append(Fader(step, "closed", edge_ms))
    return replace(p, fader=tuple(keep))


# ---------------------------------------------------------------- technique library
def _span(steps: float, bpm: float = REF_BPM, speed: float = MEAN_SPEED) -> float:
    """Degrees covered in ``steps`` 16ths at ``speed`` x nominal: strokes sized so their mean speed is Hansen's at REF_BPM."""
    return speed * NOMINAL_DEG_S * steps * 60.0 / bpm / 4.0


def _units(steps: float, unit: float, name: str):
    n = steps / unit
    if n < 1 or abs(n - round(n)) > 1e-9:
        raise ValueError(f"{name}: steps must be a positive multiple of {unit:g}")
    return [i * unit for i in range(int(round(n)))]


def baby(steps: float = 16, bpm: float = REF_BPM, speed: float = MEAN_SPEED) -> Pattern:
    """TTM: a zig-zag on 16ths, up one 16th (push), down the next (pull); no dots, the fader stays open.
    Source: TTM guide level 1; P1 s.4.3 p.9 ("a steady rhythmical pattern of for example sixteenth-notes", no fader); DDJT
    basic five."""
    s = _span(1, bpm, speed)
    mv = []
    for o in _units(steps, 2, "baby"):
        mv += [Move(o, 1, s, lead_ms=BABY_LEAD_MS), Move(o + 1, 1 / BACK_RATIO, CUE)]
    return Pattern("baby", steps, tuple(mv), (), None, "open",
                   "16th zig-zag: push one 16th, pull the next, fader open", "TTM L1; Hansen P1 s.4.3")


def forward_cut(steps: float = 16, bpm: float = REF_BPM) -> Pattern:
    """TTM: on each 8th a rising line (push) from the bottom with the fader opened on the grid line, a dot where it is cut on the
    next 16th, a silent falling line (pull) back. The push runs a little past the cut so the cut lands while the record still
    moves (choice; TTM draws the cut at the top).
    Source: TTM guide level 1 "forward cut: pushed, cut off, pulled back unheard"; P1 s.4.4 p.11 (forwards); P3 Table 1 lead."""
    s = _span(1.1, bpm)
    mv, fd = [], []
    for o in _units(steps, 2, "forward_cut"):
        mv += [Move(o, 1.1, s, lead_ms=LEAD_MS), Move(o + 1.1, 0.9, CUE)]
        fd += [Fader(o, "open"), Fader(o + 1, "closed")]
    return Pattern("forward_cut", steps, tuple(mv), tuple(fd), None, "closed",
                   "8ths: open on the line, push a 16th, dot (cut), silent pull", "TTM L1; Hansen P1 s.4.4, P3 Table 1")


def drop(steps: float = 16, bpm: float = REF_BPM) -> Pattern:
    """TTM: on each beat a 45-degree line (record released at normal speed) for an 8th, then a steep falling line (caught and
    pulled back fast, audible), flat to the next beat. Fader open.
    Source: TTM guide level 1 "drop scratch: release, play, catch, pull back fast"; P2 p.9 (released forwards)."""
    mv = []
    for o in _units(steps, 4, "drop"):
        mv += [Move(o, 2, None, "release", lead_ms=RELEASE_RAMP_MS), Move(o + 2, 1.5, CUE)]
    return Pattern("drop", steps, tuple(mv), (), None, "open",
                   "beats: 45-degree release for an 8th, fast audible pull back", "TTM L1; Hansen P2 p.9")


def drop_cut(steps: float = 16, bpm: float = REF_BPM) -> Pattern:
    """TTM: a 45-degree line (released) from the beat, a dot on the next beat (cut), silent pull back; every half bar.
    Source: TTM guide level 1 "drop cut aka forward/release: released, cut off with the fader at the next beat, pulled back
    unheard"; P2 p.7 (beat-4 forwards followed by a fast pull)."""
    mv, fd = [], []
    for o in _units(steps, 8, "drop_cut"):
        mv += [Move(o, 4.2, None, "release", lead_ms=RELEASE_RAMP_MS), Move(o + 4.2, 3.8, CUE)]
        fd += [Fader(o, "open"), Fader(o + 4, "closed")]
    return Pattern("drop_cut", steps, tuple(mv), tuple(fd), None, "closed",
                   "half bars: release on the beat, dot on the next beat, silent pull", "TTM L1; Hansen P2 p.7")


def stab(steps: float = 16, bpm: float = REF_BPM, rhythm=(0, 3, 6, 8, 11, 14)) -> Pattern:
    """TTM: short steep rising lines (fast pushes) opened on the grid line and dotted a 1/32 later, silent returns; the default
    rhythm is dotted 8ths. Twice Hansen's mean speed, so higher and louder than a forward cut.
    Source: TTM guide level 2 "stab aka chop: quick push, fader opened and closed fast; higher and louder than a forward cut";
    P2 p.9 (stabs "performed faster by using more force"); P3 s.5.1.6 (fader on immediately after the gesture starts)."""
    if steps != 16:
        rhythm = [o + r for o in _units(steps, 16, "stab") for r in rhythm]
    s = _span(0.6, bpm, 2 * MEAN_SPEED)
    mv, fd = [], []
    for i, o in enumerate(rhythm):
        nxt = rhythm[i + 1] if i + 1 < len(rhythm) else steps
        mv += [Move(o, 0.6, s, lead_ms=STAB_LEAD_MS), Move(o + 0.6, nxt - o - 0.6, CUE)]
        fd += [Fader(o, "open"), Fader(o + 0.5, "closed")]
    return Pattern("stab", steps, tuple(mv), tuple(fd), None, "closed",
                   "dotted 8ths: steep short push, open on the line, dot a 1/32 later", "TTM L2; Hansen P2 p.9, P3 s.5.1.6")


def chirp(steps: float = 16, bpm: float = REF_BPM, span: float = CHIRP_SPAN_DEG) -> Pattern:
    """TTM: on each 8th a small fast peak (push then pull over the first 20 degrees) with a click dot at the top: the fader is
    closed around the turn, so two short sounds ("chi-rp") per peak.
    Source: TTM guide level 2 "baby + click at the top of the scratch"; P1 p.11-12; P3 s.5.2 (first 20 deg of the sample,
    direction change halfway between two tones)."""
    mv, fd = [], []
    for o in _units(steps, 2, "chirp"):
        mv += [Move(o, 0.6, span, lead_ms=BABY_LEAD_MS), Move(o + 0.6, 0.6 / BACK_RATIO, CUE)]
        fd.append(Fader(o + 0.6, "click", hold_ms=CHIRP_CLOSED_MS, align="centre"))
    return Pattern("chirp", steps, tuple(mv), tuple(fd), None, "open",
                   "8ths: small fast peak, click dot at the top", "TTM L2; Hansen P1 p.11-12, P3 s.5.2")


def tear(steps: float = 16, bpm: float = REF_BPM) -> Pattern:
    """TTM: per beat a push in two parts with a flat stop between, then the pull in two parts: four sounds, record hand only.
    The stops are where the speed reaches zero; the drop in pitch and level reads as a new attack (P1 p.10).
    Source: TTM guide level 2 "tear: push, stop, push, stop, then reverse: four sounds"; P1 s.4.3 p.10; DDJT."""
    h = _span(1, bpm)
    mv = []
    for o in _units(steps, 4, "tear"):
        mv += [Move(o, 1, h, lead_ms=BABY_LEAD_MS), Move(o + 1, 1, 2 * h), Move(o + 2, 1 / BACK_RATIO, h),
               Move(o + 3, 1 / BACK_RATIO, CUE)]
    return Pattern("tear", steps, tuple(mv), (), None, "open",
                   "beats: push-stop-push, pull-stop-pull on 16ths, fader open", "TTM L2; Hansen P1 s.4.3")


def transform(steps: float = 16, bpm: float = REF_BPM, speed: float = MEAN_SPEED, taps=(0, 1, 2, 3, 5, 6, 7)) -> Pattern:
    """TTM: a slow rise over a beat and a slow fall over the next (about normal speed), dashed (fader closed) except short
    taps open on 16ths; the turn is not tapped. Fader starts closed and always returns closed.
    Source: TTM guide level 3 "transforming: fader starts closed, tapped open to a rhythm"; P1 p.13 ("relatively long and
    slow strokes, or even at original playback speed"); P2 p.9; DDJT ("wak-ak-ak")."""
    s = _span(4, bpm, speed)
    mv, fd = [], []
    for o in _units(steps, 8, "transform"):
        mv += [Move(o, 4, s, lead_ms=LEAD_MS), Move(o + 4, 4 / BACK_RATIO, CUE)]
        for k in taps:
            fd += [Fader(o + k, "open"), Fader(o + k + TAP_STEPS, "closed")]
    return Pattern("transform", steps, tuple(mv), tuple(fd), None, "closed",
                   "beat-long push and pull, fader tapped open a 1/32 on each 16th", "TTM L3; Hansen P1 p.13, P2 p.9")


def flare(steps: float = 16, bpm: float = REF_BPM, clicks: int = 1) -> Pattern:
    """TTM: fader starts open; each stroke carries ``clicks`` dots (click = close and reopen) spread over it on 16ths, open
    at the turns. 1-click: push and pull over an 8th each, 4 sounds per beat. 2-click (orbit): push and pull over a dotted
    8th each, 6 sounds per cycle; two cycles fill three beats and beat 4 is a released forward cut on the next 8th with a fast
    silent pull, as in P2 (7 of 12 bars end that way).
    Source: TTM guide level 3 (flare; 2-click = orbit); P1 s.4.4 p.12 (n-click flare = n gaps, n+1 onsets per stroke); P2 p.7,
    p.9-10 (twin peaks, beat-4 forwards)."""
    if clicks not in (1, 2):
        raise ValueError("clicks must be 1 or 2")
    mv, fd = [], []
    if clicks == 1:
        s = _span(2, bpm)
        for o in _units(steps, 4, "flare"):
            mv += [Move(o, 2, s, lead_ms=LEAD_MS), Move(o + 2, 2 / BACK_RATIO, CUE)]
            fd += [Fader(o + 1, "click"), Fader(o + 3, "click")]
        return Pattern("flare_1click", steps, tuple(mv), tuple(fd), None, "open",
                       "8th push, 8th pull, one click dot in each", "TTM L3; Hansen P1 s.4.4")
    s = _span(3, bpm)
    for b in _units(steps, 16, "flare"):
        for o in (b, b + 6):
            mv += [Move(o, 3, s, lead_ms=LEAD_MS), Move(o + 3, 3 / BACK_RATIO, CUE)]
            fd += [Fader(o + 1, "click"), Fader(o + 2, "click"), Fader(o + 4, "click"), Fader(o + 5, "click")]
        mv += [Move(b + 12, 2.2, None, "release", lead_ms=RELEASE_RAMP_MS), Move(b + 14.2, 1.8, CUE)]
        fd += [Fader(b + 14, "closed")]
        if b + 16 < steps:
            fd.append(Fader(b + 16, "open"))
    return Pattern("flare_2click", steps, tuple(mv), tuple(fd), None, "open",
                   "dotted-8th push and pull, two click dots in each; beat 4 released forward, cut, silent pull",
                   "TTM L3; Hansen P1 s.4.4, P2 p.7-10")


TECHNIQUES = {
    "baby": baby, "forward_cut": forward_cut, "drop": drop, "drop_cut": drop_cut, "stab": stab, "chirp": chirp,
    "tear": tear, "transform": transform, "flare_1click": lambda steps=16, bpm=REF_BPM: flare(steps, bpm, 1),
    "flare_2click": lambda steps=16, bpm=REF_BPM: flare(steps, bpm, 2),
}


def release_out(steps: float = 4) -> Pattern:
    """End of a phrase: release on the grid line, cut on the pattern's end (the next one); P2 p.7, DJAI-058."""
    return Pattern("release_out", steps, (Move(0, steps, None, "release", lead_ms=RELEASE_RAMP_MS),),
                   (Fader(steps, "closed"),), None, "open", "45-degree release, dot on the one", "Hansen P2 p.7")


def release_in(steps: float) -> Pattern:
    """Let the record go on the grid line and leave it playing: a scratched intro released into the song."""
    return Pattern("release_in", steps, (Move(0, steps, None, "release", lead_ms=RELEASE_RAMP_MS),), (), None, "open",
                   "45-degree release, left playing", "DDJT (Cartledge): baby the first downbeat, then let it go")


# ---------------------------------------------------------------- sound sources
def trim_to_transient(x: np.ndarray, threshold_db: float = -40.0, sr: int = SR) -> np.ndarray:
    """Cut the silence before the first transient (the first sample within ``threshold_db`` of the peak), so the sticker sits on
    the attack and the onset lands on the grid line; 5 ms fade at the end so a read past it does not click."""
    x = np.asarray(x, dtype=np.float64)
    mono = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    peak = mono.max() if mono.size else 0.0
    if peak <= 0:
        raise ValueError("silent slice")
    i = int(np.argmax(mono >= peak * 10 ** (threshold_db / 20)))
    y = x[i:].copy()
    k = min(int(0.005 * sr), len(y))
    fade = np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    y[len(y) - k:] *= fade[:, None] if y.ndim == 2 else fade
    return y


def from_slice(audio: np.ndarray, start_s: float, length_s: float, label: str, sr: int = SR) -> Source:
    """Any short slice the caller gives (e.g. the incoming song's kick or first downbeat), trimmed to its transient."""
    a = int(round(start_s * sr))
    seg = np.asarray(audio)[a:a + int(round(length_s * sr))]
    return Source(trim_to_transient(seg, sr=sr), label, synthetic=False)


def synth_ahh(seconds: float = 0.7, seed: int = 0, sr: int = SR) -> Source:
    """SYNTHETIC "ahh", made here, licence-clean. Modelled on the classic scratch "ahhh" as P1 and P3 describe it (not on any
    recording): a chorus of four sung voices on /a/ (additive harmonics shaped by formants 730 / 1090 / 2440 Hz plus a resonance
    at 1350 Hz) and breath noise band-passed about 1 kHz wide around 1.35 kHz with its centre swinging 1200-1500 Hz (P3 s.3); the
    pitch falls 330 cents over the sound, mostly at the end (P3 s.4.1.3; P1 "falling glissando at the end"). Sharp attack."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    t = np.arange(n) / sr
    fall = 2.0 ** (-3.3 / 12.0 * (t / seconds) ** 2)
    formants = ((730, 90, 1.0), (1090, 110, 0.8), (1350, 300, 0.9), (2440, 170, 0.35))

    def env(fr):
        return sum(a / (1 + ((fr - f) / (bw / 2)) ** 2) for f, bw, a in formants) + 0.03

    voiced = np.zeros(n)
    for v in range(4):
        f0 = 207.0 * 2 ** (rng.uniform(-12, 12) / 1200) * fall * (1 + 0.004 * np.sin(2 * np.pi * rng.uniform(4.5, 6) * t + rng.uniform(0, 6)))
        ph = 2 * np.pi * np.cumsum(f0) / sr
        for k in range(1, int(9000 / 207) + 1):
            fk = k * f0
            voiced += (fk < 0.45 * sr) * env(fk) / k ** 0.6 * np.sin(k * ph + rng.uniform(0, 2 * np.pi))
    voiced /= np.abs(voiced).max()
    noise = rng.standard_normal(n)
    lo = sosfilt(butter(2, [850, 1850], btype="band", fs=sr, output="sos"), noise)
    hi = sosfilt(butter(2, [1000, 2000], btype="band", fs=sr, output="sos"), noise)
    sweep = 0.5 + 0.5 * np.sin(2 * np.pi * 3.0 * t)
    breath = (1 - sweep) * lo + sweep * hi
    breath /= np.abs(breath).max()
    y = 0.55 * voiced + 0.45 * breath
    a = int(0.003 * sr)
    amp = np.ones(n)
    amp[:a] = np.linspace(0, 1, a)
    amp *= np.where(t > seconds - 0.15, np.cos(np.clip((t - (seconds - 0.15)) / 0.15, 0, 1) * np.pi / 2) ** 2, 1.0)
    y = y * amp
    return Source((0.9 * y / np.abs(y).max()).astype(np.float32), "synthetic ahh (formant + breath, made in code)", True)


def synth_kick(seconds: float = 0.35, tune_hz: float = 52.0, sr: int = SR) -> Source:
    """SYNTHETIC kick, made here: a sine falling from 3x to ``tune_hz`` in about 40 ms, 120 ms decay, plus a 3 ms click."""
    n = int(seconds * sr)
    t = np.arange(n) / sr
    f = tune_hz * (1 + 2 * np.exp(-t / 0.04))
    body = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t / 0.12)
    click = np.random.default_rng(7).standard_normal(n) * np.exp(-t / 0.003) * 0.3
    click = sosfilt(butter(2, 2000, btype="high", fs=sr, output="sos"), click)
    y = body + click
    y[-int(0.01 * sr):] *= np.linspace(1, 0, int(0.01 * sr))
    return Source((0.9 * y / np.abs(y).max()).astype(np.float32), "synthetic kick (made in code)", True)
