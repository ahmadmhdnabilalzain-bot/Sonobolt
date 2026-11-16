"""Render an ``Arrangement`` to audio: one stem per track and their sum, loudness-matched and limited by the engine's own code.

Method.
1. Time. Each bar has a start time: the nominal ``bpm`` grid, or the downbeats of a target song (``target_grid``). A step's time
   is its bar start plus its share of that bar's duration, so a song with a drifting tempo gets music whose every downbeat lands
   on the song's. This warps the events, not the audio, so nothing is time-stretched. ``gridlock.plan`` checks the grid first
   (every bar must be between 1/1.15 and 1.15 of the nominal bar) and the render refuses a grid it calls hopeless. Output
   frame 0 is time 0 of the song's grid, so a first downbeat at 1.2 s means 1.2 s of lead-in.
2. Sound. Each event is synthesised (``synth``), mixed into its track's stereo buffer with its velocity and pan. Swing delays
   the off 16ths; a 1.5 ms seeded jitter loosens the drums other than kick (kick and bass sit exactly on the grid).
3. Voice polish. Per stem: saturation on the bass, a low-pass that follows the energy curve on chords, arp and lead, stereo
   width with a mono low end (side signal high-passed at 120 Hz), and a short seeded room reverb send (``polish``). Velocity
   (about 4 %) and timing (about 2 ms on the harmony, 1.5 ms on drums; kick and bass stay exact) are humanised with seeded jitter;
   notes that start on the same step share one offset, so chords stay tight.
   With a verified ``kit.Kit`` the drum roles it holds use recorded one-shots; the rest use the built-in voices.
4. Sidechain. The kick ducks bass, chords and arp by the preset's depth, a 0.3-beat recovery.
5. Balance. ``balance.stem_gains_db`` (measured before the sidechain, so the duck is kept) sets each stem's gated RMS relative to the drums for the style, then ``balance.tonal_eq`` moves
   the sum's eight band shares towards the style target (the same zero-phase filter on every stem).
6. Master. The stems are summed, and ONE gain and ONE limiter curve (``limiter.gain_curve``,
   look-ahead, ceiling -1 dBFS by default) are applied to every stem, iterating the gain until BS.1770 integrated loudness
   (``loudness._lufs``) is within 0.05 LU of the target. Because the same gain curve multiplies every stem, the stems sum to the
   mix.

Limits. Loudness is the integrated BS.1770 value of the whole piece; a piece shorter than 0.4 s is not measured and is
peak-normalised instead. The limiter is the engine's per-song one, not a mastering chain. Deterministic: same arrangement, same
seed, same machine library versions give the same samples.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ... import SAMPLE_RATE
from ...audio_io import save_wav
from ...fx import render_fx
from ...limiter import gain_curve
from ...loudness import _lufs
from ...sounds import _impact
from .. import gridlock
from . import balance, polish, synth
from .events import Arrangement, Note
from .presets import PRESETS

DEFAULT_LUFS = -14.0
DEFAULT_CEILING_DBFS = -1.0
HUMANIZE_S = 0.0015
TAIL_S = 1.5
NO_JITTER = {"kick", "dum", "crash"}
DUCKED = ("bass", "chords", "arp")
RELEASE_BEATS = 0.3
MAX_BAR_RATIO = 1.15
HUMANIZE_PITCHED_S = 0.002
VEL_JITTER = 0.04
# drum voices that feed the room reverb (the kick and closed hats stay dry)
REVERB_VOICES = {"clap", "snare", "rim", "tak", "ka", "perc_hi", "perc_lo", "tom_hi", "tom_lo", "ohat", "shaker"}
# per stem: (reverb seconds, reverb level, stereo width, low-pass range in Hz that follows the energy curve or None, saturation drive)
CHAINS = {"drums": (0.35, 0.22, 0.0, None, 1.15), "bass": (0.0, 0.0, 0.0, None, 1.5),
          "chords": (0.8, 0.16, 0.25, (1500.0, 16000.0), 1.0), "arp": (0.7, 0.18, 0.2, (2000.0, 16000.0), 1.0),
          "lead": (0.7, 0.16, 0.1, (2500.0, 16000.0), 1.0), "fx": (0.0, 0.0, 0.1, None, 1.0)}


@dataclass
class Rendered:
    rate: int
    stems: dict[str, np.ndarray]               # name -> (frames, 2) float32, after the master gain and limiter
    mix: np.ndarray                            # (frames, 2) float32, the sum of the stems
    bar_times: np.ndarray                      # start time in seconds of every bar, plus the end of the last
    meta: dict = field(default_factory=dict)

    def write(self, out_dir: str | Path, arrangement: Arrangement | None = None) -> dict[str, Path]:
        """Stems under ``out_dir/stems``, the mix, and (with an arrangement) its JSON and MIDI. Returns name -> path."""
        out = Path(out_dir)
        (out / "stems").mkdir(parents=True, exist_ok=True)
        paths: dict[str, Path] = {}
        for name, pcm in self.stems.items():
            paths[f"stem_{name}"] = out / "stems" / f"{name}.wav"
            save_wav(paths[f"stem_{name}"], pcm, self.rate)
        paths["mix"] = out / "mix.wav"
        save_wav(paths["mix"], self.mix, self.rate)
        paths["meta"] = out / "meta.json"
        paths["meta"].write_text(json.dumps(self.meta, indent=1))
        if arrangement is not None:
            paths["arrangement"] = out / "arrangement.json"
            paths["arrangement"].write_text(arrangement.dumps())
            paths["midi"] = out / "arrangement.mid"
            paths["midi"].write_bytes(arrangement.to_midi())
        return paths


def bar_times(arr: Arrangement, target_grid=None) -> tuple[np.ndarray, dict]:
    """Start time of each bar and one extra for the end. With ``target_grid`` (downbeat seconds) the song's bars are used and
    missing ones are added at the song's median bar length."""
    bars = arr.bars
    nominal = 240.0 / arr.bpm
    if target_grid is None:
        return np.arange(bars + 1) * nominal, {"grid": "nominal"}
    g = np.asarray(target_grid, float)
    if len(g) < 2 or np.any(np.diff(g) <= 0):
        raise ValueError("target_grid needs at least two increasing downbeat times")
    period = float(np.median(np.diff(g)))
    times = np.concatenate([g[:bars + 1], g[-1] + period * np.arange(1, max(0, bars + 1 - len(g)) + 1)])[:bars + 1]
    gen = times[0] + np.arange(bars + 1) * nominal           # where a constant-tempo render would put its downbeats
    plan = gridlock.plan(gen, times, tol_s=0.25 * nominal, max_ratio=MAX_BAR_RATIO)
    if not plan.ok:
        raise ValueError("target grid cannot be followed: " + "; ".join(plan.reasons))
    return times, {"grid": "target", "bars_from_grid": int(min(bars, len(g))), "bars_extended": int(max(0, bars - len(g) + 1)),
                   "matched_share": round(plan.matched_share, 3),
                   "bar_ratio_min": round(plan.min_ratio, 4), "bar_ratio_max": round(plan.max_ratio, 4)}


class _Clock:
    def __init__(self, arr: Arrangement, times: np.ndarray, rate: int):
        self.arr, self.times, self.rate = arr, times, rate
        self.spb = arr.steps_per_bar

    def t(self, step: float) -> float:
        b = min(int(step // self.spb), len(self.times) - 2)
        frac = (step - b * self.spb) / self.spb
        return float(self.times[b] + frac * (self.times[b + 1] - self.times[b]))

    def start(self, step: int) -> float:
        """Seconds of an event's onset, with swing on the odd 16ths."""
        late = self.arr.swing * (step % 2) if self.arr.swing else 0.0
        return self.t(step + late)


def _mix_in(buf: np.ndarray, x: np.ndarray, start: int, gain: float, pan: float = 0.0) -> None:
    if start >= len(buf) or start + len(x) <= 0:
        return
    a = max(0, -start)
    b = min(len(x), len(buf) - start)
    gl, gr = synth.pan_gain(pan)
    seg = x[a:b]
    if seg.ndim == 1:
        buf[start + a:start + b, 0] += seg * gain * gl
        buf[start + a:start + b, 1] += seg * gain * gr
    else:
        buf[start + a:start + b, 0] += seg[:, 0] * gain * gl
        buf[start + a:start + b, 1] += seg[:, 1] * gain * gr


def _render_track(name: str, notes: list[Note], clock: _Clock, rate: int, n: int, style: str, seed: int, kit=None
                  ) -> tuple[np.ndarray, np.ndarray | None]:
    """The dry stem and, for drums, the buffer of hits that feed the reverb (else None)."""
    buf = np.zeros((n, 2), np.float64)
    send = np.zeros((n, 2), np.float64) if name == "drums" else None
    arr = clock.arr
    cache: dict = {}
    rr = np.random.default_rng([seed & 0xFFFFFFFF, sum(map(ord, name))])
    for i, note in enumerate(notes):
        t0 = clock.start(note.step)
        vel = float(np.clip(note.vel * (1.0 + rr.normal(0.0, VEL_JITTER)), 0.05, 1.0)) if name != "fx" else note.vel
        if name == "drums":
            if note.voice not in NO_JITTER:
                t0 += float(rr.uniform(-HUMANIZE_S, HUMANIZE_S)) * (1 if note.step % arr.steps_per_bar else 0)
            key = (note.voice, i % synth.ROUND_ROBIN)
            if key not in cache:
                cache[key] = synth.drum_hit(style, note.voice, key[1], rate, kit)
            gain, pan, at = 0.9 * vel ** 1.2, synth.PAN.get(note.voice, 0.0), int(round(t0 * rate))
            _mix_in(buf, cache[key], at, gain, pan)
            if note.voice in REVERB_VOICES:
                _mix_in(send, cache[key], at, gain, pan)
        elif name == "fx":
            _render_fx(buf, note, clock, rate, seed, arr)
        else:
            if name != "bass":                  # one offset per step: chord tones start together, steps differ by a couple of ms
                j = np.random.default_rng([seed & 0xFFFFFFFF, note.step, sum(map(ord, name))])
                t0 += float(j.uniform(-HUMANIZE_PITCHED_S, HUMANIZE_PITCHED_S))
            dur = max(clock.t(note.step + note.length) - clock.t(note.step), 0.02)
            key = (note.voice, note.pitch, round(dur * 200))
            if key not in cache:
                cache[key] = synth.pitched(note.voice, note.pitch, dur, rate, i % synth.ROUND_ROBIN)
            pan = (0.25 if (note.step // 2) % 2 else -0.25) if name == "arp" else 0.0
            _mix_in(buf, cache[key], int(round(t0 * rate)), vel ** 1.1 * (0.5 if name == "chords" else 0.8), pan)
    return buf, send


def _energy_curve(arr: Arrangement, times: np.ndarray, n: int, rate: int) -> np.ndarray:
    """Per-frame energy 0..1 interpolated between bar centres."""
    e = np.asarray(arr.energy if len(arr.energy) else [0.6] * arr.bars, float)
    centres = (times[:-1] + times[1:]) / 2
    return np.interp(np.arange(n) / rate, centres[:len(e)], e[:len(centres)])


def _chain(name: str, buf: np.ndarray, send: np.ndarray | None, energy: np.ndarray, rate: int, seed: int) -> np.ndarray:
    """Per-stem polish: filter movement, saturation, width, room reverb. All linear except the saturation, which is per stem."""
    secs, level, width, lp, drive = CHAINS.get(name, (0.0, 0.0, 0.0, None, 1.0))
    y = buf
    if lp is not None:
        lo, hi = lp
        y = polish.lowpass_follow(y, rate, lo * (hi / lo) ** np.clip(0.3 + 0.7 * energy, 0, 1))
    if drive != 1.0:
        y = polish.saturate(y, drive)
    if width:
        y = polish.widen(y, rate, width)
    if secs > 0 and level > 0:
        ir = polish.room_ir(rate, secs, seed + sum(map(ord, name)))
        y = y + polish.reverb(send if send is not None else y, ir, rate, level)
    return y


def _render_fx(buf: np.ndarray, note: Note, clock: _Clock, rate: int, seed: int, arr: Arrangement) -> None:
    t0, t1 = clock.t(note.step), clock.t(min(note.step + note.length, arr.n_steps))
    frames = int(round((t1 - t0) * rate))
    beat_s = (clock.t(arr.steps_per_bar) - clock.t(0)) / arr.beats_per_bar
    if note.voice == "riser":
        y = render_fx("up_white_bp_classic", frames, rate, seed, beats=frames / rate / beat_s)
        _mix_in(buf, y, int(round(t0 * rate)), 0.8 * note.vel)
    elif note.voice == "downlifter":
        y = render_fx("down_white_bp", frames, rate, seed, beats=frames / rate / beat_s)
        _mix_in(buf, y, int(round(t0 * rate)), 0.7 * note.vel)
    elif note.voice == "impact":
        y = _impact(rate, np.random.default_rng([seed & 0xFFFFFFFF, note.step]), min(2.0, max(0.5, t1 - t0)))
        _mix_in(buf, y / (np.abs(y).max() + 1e-9), int(round(t0 * rate)), 0.9 * note.vel)
    else:
        raise ValueError(f"unknown fx voice {note.voice!r}")


def _sidechain(buf: np.ndarray, kicks: list[float], depth: float, beat_s: float, rate: int) -> np.ndarray:
    if depth <= 0 or not kicks:
        return buf
    g = np.ones(len(buf))
    rel = max(8, int(RELEASE_BEATS * beat_s * rate))
    curve = 1.0 - depth * (1.0 - np.arange(rel) / rel) ** 2
    for t in kicks:
        a = int(round(t * rate))
        if 0 <= a < len(g):
            seg = g[a:a + rel]
            np.minimum(seg, curve[:len(seg)], out=seg)
    return buf * g[:, None]


def _master(stems: dict[str, np.ndarray], rate: int, target_lufs: float, ceiling_db: float) -> tuple[dict, np.ndarray, dict]:
    mix = sum(stems.values())
    ceiling = 10 ** (ceiling_db / 20)
    peak0 = float(np.abs(mix).max())
    if peak0 < 1e-9:
        return {k: v.astype(np.float32) for k, v in stems.items()}, mix.astype(np.float32), {"gain_db": 0.0, "lufs": None}
    measured = _lufs(mix, rate)
    if measured is None:                                   # too short or too quiet to measure: peak-normalise
        g = ceiling / peak0
        gc = np.ones(len(mix))
        lufs = None
    else:
        g = 10 ** ((target_lufs - measured) / 20)
        gc = np.ones(len(mix))
        lufs = measured
        for _ in range(8):
            gc = gain_curve((mix * g).astype(np.float32), ceiling, rate).astype(np.float64)
            lufs = _lufs(mix * g * gc[:, None], rate)
            if lufs is None or abs(lufs - target_lufs) <= 0.05:
                break
            g *= 10 ** ((target_lufs - lufs) / 20)
    out = {k: (v * g * gc[:, None]).astype(np.float32) for k, v in stems.items()}
    total = sum(out.values()).astype(np.float32)
    return out, total, {"gain_db": round(float(20 * np.log10(g)), 3), "lufs": None if lufs is None else round(float(lufs), 3),
                        "limiter_max_reduction_db": round(float(-20 * np.log10(max(gc.min(), 1e-9))), 3)}


def render(arr: Arrangement, rate: int = SAMPLE_RATE, *, target_grid=None, target_lufs: float = DEFAULT_LUFS,
           ceiling_dbfs: float = DEFAULT_CEILING_DBFS, seed: int | None = None, kit=None,
           mix_balance: bool = True) -> Rendered:
    """Synthesise ``arr``. ``target_grid``: downbeat times of a song (seconds) to sit on. Stems are float32 stereo, all the same
    length. ``kit``: a verified ``kit.Kit`` of recorded one-shots (drums fall back to the built-in voices without it).
    ``mix_balance=False`` skips the measured stem-level and tonal steps (the preset ``gains_db`` are used instead). Raises ValueError
    for a grid the render cannot follow."""
    arr.check()
    seed = arr.seed if seed is None else seed
    times, grid_meta = bar_times(arr, target_grid)
    clock = _Clock(arr, times, rate)
    n = int(np.ceil((times[-1] + TAIL_S) * rate))
    pre = PRESETS[arr.style]
    beat_s = (times[1] - times[0]) / arr.beats_per_bar
    kicks = [clock.t(x.step) for x in arr.track("drums") if x.voice == "kick"]
    stems: dict[str, np.ndarray] = {}
    energy = _energy_curve(arr, times, n, rate)
    for name in arr.tracks():
        buf, send = _render_track(name, arr.track(name), clock, rate, n, arr.style, seed, kit)
        stems[name] = _chain(name, buf, send, energy, rate, seed)
    if not stems:
        raise ValueError("the arrangement has no notes")
    bal: dict = {}
    if mix_balance:                                  # levels are measured before the kick ducks anything, so the duck survives
        gains, levels = balance.stem_gains_db(stems, arr.style, rate)
    else:
        gains = {k: pre.gains_db.get(k, -6.0) for k in stems}
    plain = {k: v * 10 ** (gains[k] / 20) for k, v in stems.items()}
    stems = {k: (_sidechain(v, kicks, pre.sidechain, beat_s, rate) if k in DUCKED else v) * 10 ** (gains[k] / 20) for k, v in stems.items()}
    if mix_balance:
        stems, eq = balance.tonal_eq(stems, rate, arr.style, measure=plain)
        bal = {"stem_gated_rms_dbfs_before": {k: round(v, 1) for k, v in levels.items()},
               "stem_gain_db": {k: round(v, 1) for k, v in gains.items()}, "bands": eq, **balance.low_end_check(stems, rate)}
    out, mix, master = _master(stems, rate, target_lufs, ceiling_dbfs)
    meta = {"style": arr.style, "bpm": arr.bpm, "bars": arr.bars, "key_pc": arr.key_pc, "mode": arr.mode, "seed": seed,
            "rate": rate, "frames": int(n), "target_lufs": target_lufs, "ceiling_dbfs": ceiling_dbfs,
            "peak": round(float(np.abs(mix).max()), 5), **master, **grid_meta,
            "sections": [list(s) for s in arr.sections], "tracks": list(out), "balance": bal,
            "kit": None if kit is None else {"name": kit.name, "sounds": kit.sounds()}}
    return Rendered(rate, out, mix, times, meta)
