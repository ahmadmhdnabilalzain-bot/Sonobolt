"""BPM-gap bridge: an instrumental beat with scratches that carries the tempo from one song to the next (DJAI-230, 234).

Used where two songs in a row are more than ``GAP_BPM`` apart. Off unless ``DJAI_BPM_BRIDGE=1``; it never becomes the default
without the owner's listening approval. The shape is the owner's own (10 Nov 2026), counted in the bridge's bars:

* entry: over the last ``ENTRY_BARS`` bars of the outgoing song's second chorus the beat comes up under it on the outgoing
  song's own bars: hats first, kick and clap for the last 2 bars, chords only if their key sits next to the chorus's.
* bars 1-8: the chorus ends, the outgoing song is out, and the beat plays alone with bass and chords in the incoming
  song's key, scratched over (``bridge_scratch``). Its tempo glides from the outgoing tempo to the incoming one on a
  smoothstep over 28 beats and holds the incoming tempo for bar 8, so bar 9 starts on a settled grid.
* bars 9-16: the incoming song's intro comes in on its own bars and tempo with its low end cut, fully up by bar 13, when
  the beat's chords have left for the song's own harmony. The beat's kick, clap and bass carry the floor to the end of
  bar 16; its hats fade over bar 16.
* bar 17: the incoming song's vocal cue bar (``vocal_entry.cue_bar``). Its vocal starts there, verse or chorus, and the low
  end swaps on that downbeat: the beat out, the song's own bass and kick in. One low end at a time, always.

Why the swap waits for bar 17 (the research recipe swaps on bar 13): intros sit well under their vocal bars, and with the
beat's kick and bass gone from bar 13 four of six demo joins fell to -19 to -22 LUFS over bars 13-16 against -14 around
them (35 -> 34, 36 -> 39, 30 -> 31, 31 -> 35): a hole just before the vocal, the drop the owner heard on 5 Nov.

Only the beat and the scratches change tempo; both songs play at their own tempo, never stretched. Everything the bridge
plays is placed in beats and turned into seconds through one tempo map (``Timeline.time_of``).

Why this is not the bridge heard as "instrumental with instrumental, extremely random" on 5 Nov (DJAI-144, ``bridge.py``):
that one drew its kit from a sample library by seed, jittered every hit's level at random, rotated styles so no two
bridges matched, played 3 bars with neither song and set an F# minor riff against a G minor one. Here the kit, pattern and
scratch score are fixed tables, the key is measured on the very bars the beat plays under, the low ends never overlap, and
every bar edge is a beat of one song's own grid or of the map between them.

Levels: both songs are set to ``TARGET_LUFS`` and the beat's bars 1-8 to the same loudness; the scratches are levelled on top
by #242's join-effect leveller (audible over the groove, never dominant). Peaks stay under ``CEILING_DBFS`` by one static gain
over the clip, never a limiter.

Limits: the smoothstep and the 28 + 4 beats are the research's design values, not measured; the beat is one groove for every
genre; the key reading is a chroma heuristic (``setplan.estimate_key``) whose margin is reported, not a probability. Nobody
has listened: the owner's ear decides.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .bridge_beat import keys_sit_together, render_beat
from .loudness import _lufs

FLAG = "DJAI_BPM_BRIDGE"
GAP_BPM = 10.0            # over this no blend carries the join (setplan.MAX_BPM_GAP); the owner's threshold
ENTRY_BARS = 4            # the beat comes up over the outgoing chorus's last 4 bars (owner: "on the second chorus")
RAMP_BARS = 8             # the owner's bars 1-8
RAMP_BEATS = 28           # research 5.2: smoothstep over 7 bars, bar 8 holds the incoming tempo
KNOTS_PER_BEAT = 64       # the ramp's tempo map is integrated this finely
LANDING_BARS = 8          # the owner's bars 9-16
FULL_BAR = 4              # landing bar (0-based) by which the incoming intro is fully up and the chords gone: bridge bar 13
LOW_HZ = 200.0            # the incoming song's low end, held back until bar 17 (research 5.5: a 200 Hz high-pass)
ENTRY_DB = -10.0          # research 5.5 [D]: the beat's level under the chorus's last bar, re its own level after it
TARGET_LUFS = -14.0       # both songs and the bridge's bars 1-8 sit here before the clip's static gain
CEILING_DBFS = -3.0       # DJAI-068 / 230: no peak above -3 dBFS
PEAK_MARGIN_DB = 0.5      # sample peak under the ceiling: room for inter-sample peaks and the MP3 encoder
EDGE_S = 0.01             # every gain step is a 10 ms ramp: no clicks
A_OUT_S = 0.03            # the outgoing song leaves on bar 1's downbeat within this


def enabled() -> bool:
    return os.environ.get(FLAG) == "1"


def needs_bridge(a_bpm: float, b_bpm: float) -> bool:
    """A join the bridge is for: more than ``GAP_BPM`` apart. Whether it plays is ``enabled()``."""
    return abs(a_bpm - b_bpm) > GAP_BPM


def ramp_bpm(a_bpm: float, b_bpm: float, beat: np.ndarray) -> np.ndarray:
    """Tempo at ``beat`` beats into bar 1: a smoothstep from ``a_bpm`` to ``b_bpm`` over ``RAMP_BEATS``, then held. Its slope
    is zero at both ends, so neither song's tempo lurches into the glide."""
    x = np.clip(np.asarray(beat, float) / RAMP_BEATS, 0.0, 1.0)
    return a_bpm + (b_bpm - a_bpm) * x * x * (3 - 2 * x)


def ramp_map(a_bpm: float, b_bpm: float, bpb: int) -> tuple[np.ndarray, np.ndarray]:
    """(beats, seconds) knots of bars 1-8 from 0: seconds are the integral of 60 / tempo over beats (trapezoid rule)."""
    beats = np.linspace(0.0, RAMP_BARS * bpb, RAMP_BARS * bpb * KNOTS_PER_BEAT + 1)
    spb = 60.0 / ramp_bpm(a_bpm, b_bpm, beats)
    return beats, np.concatenate(([0.0], np.cumsum(np.diff(beats) * (spb[1:] + spb[:-1]) / 2)))


def even_beats(bar_edges_s: np.ndarray, bpb: int) -> np.ndarray:
    """Beat times of consecutive bars, each bar split into ``bpb`` equal beats; the last entry is the last bar's end."""
    edges = np.asarray(bar_edges_s, float)
    inner = edges[:-1, None] + np.diff(edges)[:, None] * np.arange(bpb) / bpb
    return np.append(inner.ravel(), edges[-1])


def bar_edges(bars_s: np.ndarray, first: int, last: int) -> np.ndarray:
    """A song's bar starts ``first``..``last`` (inclusive) in its own seconds; bars before its first downbeat continue its
    median bar length backwards (an intro shorter than the landing)."""
    bars_s = np.asarray(bars_s, float)
    bar = float(np.median(np.diff(bars_s)))
    k = np.arange(first, last + 1)
    return np.where(k >= 0, bars_s[np.clip(k, 0, len(bars_s) - 1)], bars_s[0] + k * bar)


def bpm_of(edges_s: np.ndarray, bpb: int) -> float:
    return 60.0 * bpb / float(np.median(np.diff(edges_s)))


@dataclass(frozen=True)
class Timeline:
    """The bridge's tempo map in output seconds, from the first entry bar (beat 0) to the vocal cue (the last knot)."""
    knot_beats: np.ndarray
    knot_s: np.ndarray
    bpb: int
    entry_bars: int
    a_offset_s: float         # output time of the outgoing song's 0 s
    b_offset_s: float         # output time of the incoming song's 0 s

    def time_of(self, beats) -> np.ndarray:
        return np.interp(beats, self.knot_beats, self.knot_s)

    def bar_s(self, bar: int) -> float:
        """Start of timeline bar ``bar`` (0 = first entry bar)."""
        return float(self.time_of(bar * self.bpb))

    @property
    def bars(self) -> int:
        return int(round(self.knot_beats[-1])) // self.bpb

    @property
    def tempo(self) -> np.ndarray:
        """Mean BPM of each bar."""
        return 60.0 * self.bpb / np.diff(self.time_of(np.arange(self.bars + 1) * self.bpb))

    @property
    def ramp_beat(self) -> int:
        return self.entry_bars * self.bpb

    @property
    def ramp_s(self) -> float:
        """Bridge bar 1: the outgoing chorus's end."""
        return self.bar_s(self.entry_bars)

    @property
    def landing_start_s(self) -> float:
        """Bridge bar 9: the incoming intro comes in."""
        return self.bar_s(self.entry_bars + RAMP_BARS)

    @property
    def full_s(self) -> float:
        """Bridge bar 13: the incoming intro fully up, the beat's chords gone."""
        return self.bar_s(self.entry_bars + RAMP_BARS + FULL_BAR)

    @property
    def landing_s(self) -> float:
        """Bar 17: the incoming song's vocal cue bar."""
        return float(self.knot_s[-1])


def plan_timeline(a_bars_s: np.ndarray, a_chorus: tuple[int, int], b_bars_s: np.ndarray, b_cue_bar: int,
                  bpb: int) -> Timeline:
    """The bridge's tempo map from the two songs' bar times (seconds), the outgoing second chorus ``(start, end)`` bars and
    the incoming vocal cue bar. Entry and landing bars are the songs' own; only the 8 ramp bars are new."""
    c0, c1 = a_chorus
    entry = min(ENTRY_BARS, c1 - c0)
    a_edges = bar_edges(a_bars_s, c1 - entry, c1)
    b_edges = bar_edges(b_bars_s, b_cue_bar - LANDING_BARS, b_cue_bar)
    ramp_b, ramp_t = ramp_map(bpm_of(a_edges, bpb), bpm_of(b_edges, bpb), bpb)
    entry_t = even_beats(a_edges - a_edges[0], bpb)
    ramp_t = entry_t[-1] + ramp_t
    land_t = ramp_t[-1] + even_beats(b_edges - b_edges[0], bpb)
    n_entry, n_ramp = entry * bpb, RAMP_BARS * bpb
    beats = np.concatenate((np.arange(n_entry + 1), n_entry + ramp_b[1:], n_entry + n_ramp + np.arange(1, LANDING_BARS * bpb + 1)))
    return Timeline(beats, np.concatenate((entry_t, ramp_t[1:], land_t[1:])), bpb, entry,
                    a_offset_s=-float(a_edges[0]), b_offset_s=float(ramp_t[-1] - b_edges[0]))


# --------------------------------------------------------------------------- gains over time
def curve(n: int, rate: int, keys: list[tuple[float, float]]) -> np.ndarray:
    """Gain per frame through ``(seconds, gain)`` keyframes: raised-cosine between neighbours, held before the first and
    after the last. Two keys ``EDGE_S`` apart make a step."""
    t = np.arange(n) / rate
    g = np.full(n, keys[0][1])
    for (t0, g0), (t1, g1) in zip(keys, keys[1:]):
        inside = (t >= t0) & (t < t1)
        u = (t[inside] - t0) / (t1 - t0)
        g[inside] = g0 + (g1 - g0) * (0.5 - 0.5 * np.cos(np.pi * u))
    g[t >= keys[-1][0]] = keys[-1][1]
    return g


def layer_keys(tl: Timeline, chords_in_entry: bool) -> dict[str, list[tuple[float, float]]]:
    """Each beat layer's and each song part's gain keyframes on the timeline (see the module docstring)."""
    e = tl.entry_bars
    ramp, land, full, end = tl.ramp_s, tl.landing_start_s, tl.full_s, tl.landing_s
    half, last = tl.bar_s(max(0, e - 2)), tl.bar_s(e + RAMP_BARS + LANDING_BARS - 1)
    under = 10 ** (ENTRY_DB / 20)
    into = [(ramp - EDGE_S, under), (ramp, 1.0)]
    out = [(end - EDGE_S, 1.0), (end, 0.0)]
    return {"hats": [(0.0, 0.0)] + into + [(last, 1.0), (end, 0.0)],
            "snare": [(half, 0.0)] + into + out,
            "kick": [(half, 0.0)] + into + out,
            "bass": [(ramp - EDGE_S, 0.0), (ramp, 1.0)] + out,
            "chords": [(half, 0.0), (ramp - EDGE_S, under if chords_in_entry else 0.0), (ramp, 1.0),
                       (tl.bar_s(e + RAMP_BARS + FULL_BAR - 2), 1.0), (full, 0.0)],
            "a": [(ramp, 1.0), (ramp + A_OUT_S, 0.0)],
            "b_high": [(land, 0.0), (full, 1.0)],
            "b_low": [(end - EDGE_S, 0.0), (end, 1.0)]}


# --------------------------------------------------------------------------- the bridge's own sound
@dataclass
class Bridge:
    timeline: Timeline
    key: str
    chords_in_entry: bool
    beat: np.ndarray          # mono, frames 0 .. landing, gains applied, bars 1-8 at the target
    info: dict


def render(tl: Timeline, key: str, chords_in_entry: bool, rate: int) -> Bridge:
    """The beat on the timeline, its bars 1-8 at ``TARGET_LUFS``. The scratches go on in ``assemble``, over the mix they are
    levelled against."""
    n = int(round(tl.landing_s * rate))
    layers = render_beat(tl.time_of, tl.bars, tl.bpb, key, n, rate, chord_from_bar=tl.entry_bars)
    keys = layer_keys(tl, chords_in_entry)
    beat = sum(v * curve(n, rate, keys[k]) for k, v in layers.items())
    ramp = beat[int(round(tl.ramp_s * rate)):int(round(tl.landing_start_s * rate))]
    gain = 10 ** ((TARGET_LUFS - _lufs(np.stack((ramp, ramp), 1), rate)) / 20)
    info = {"key": key, "chords_in_entry": chords_in_entry, "bar_tempo_bpm": [round(float(x), 2) for x in tl.tempo],
            "entry_bars": tl.entry_bars, "beat_gain_db": round(20 * np.log10(gain), 2)}
    return Bridge(tl, key, chords_in_entry, beat * gain, info)


def ceiling_lin() -> float:
    return 10 ** ((CEILING_DBFS - PEAK_MARGIN_DB) / 20)


# --------------------------------------------------------------------------- the songs around it
def assemble(a: np.ndarray, b: np.ndarray, br: Bridge, rate: int, pre_s: float, post_s: float) -> tuple[np.ndarray, dict]:
    """Outgoing song ``a`` and incoming ``b`` (stereo, already at ``TARGET_LUFS``) around the bridge, from ``pre_s`` before
    the entry to ``post_s`` after the vocal cue, scratched over bars 1-8 (``bridge_scratch``). One static gain keeps the
    clip's peak under the ceiling."""
    tl = br.timeline
    lo, n = int(round(pre_s * rate)), int(round((pre_s + tl.landing_s + post_s) * rate))
    keys = {k: [(t + pre_s, g) for t, g in v] for k, v in layer_keys(tl, br.chords_in_entry).items()}
    b_low = sosfiltfilt(butter(4, LOW_HZ, "low", fs=rate, output="sos"), b, axis=0)
    out = np.zeros((n, 2))
    for x, at_s, k in ((a, tl.a_offset_s, "a"), (b - b_low, tl.b_offset_s, "b_high"), (b_low, tl.b_offset_s, "b_low")):
        _place(out, x, at_s + pre_s, rate, curve(n, rate, keys[k]))
    out[lo:lo + len(br.beat)] += br.beat[:, None]
    rows = scratch_slot(out, tl, lo)
    peak = float(np.abs(out).max())
    gain = min(1.0, ceiling_lin() / peak)
    return out * gain, {"clip_gain_db": round(20 * np.log10(gain), 2), "peak_dbfs": round(20 * np.log10(peak * gain), 2),
                        "scratches": rows}


def scratch_slot(out: np.ndarray, tl: Timeline, at: int) -> list[dict]:
    """Empty slot for scratches over bars 1-8. Plays nothing: the owner rejected every scratch demo (10 Nov 2026) and
    parked scratches until a design he approves."""
    return []


def _place(out: np.ndarray, x: np.ndarray, at_s: float, rate: int, gain: np.ndarray) -> None:
    """Add song ``x`` with its 0 s at output ``at_s`` (may be negative), under the per-frame ``gain``."""
    at = int(round(at_s * rate))
    s0, d0 = max(0, -at), max(0, at)
    m = min(len(x) - s0, len(out) - d0)
    if m > 0:
        out[d0:d0 + m] += x[s0:s0 + m] * gain[d0:d0 + m, None]


# --------------------------------------------------------------------------- what the analysis says
@dataclass(frozen=True)
class Song:
    """The facts the bridge reads from a prepared track: grid, second chorus, vocal cue, whole-track key."""
    path: Path
    bars_s: np.ndarray
    bpb: int
    second_chorus: tuple[int, int]
    cue_bar: int
    vocal_onset_s: float | None
    key: str


def read_song(track_dir: str | Path) -> Song:
    from .music.track import Track      # deferred: music pulls librosa
    t = Track.open(track_dir)
    choruses = t.structure.get("choruses") or []
    if not choruses:
        raise ValueError(f"{t.path.name}: no chorus in structure.json")
    c = choruses[1] if len(choruses) > 1 else choruses[0]
    entry = t.record.get("vocal_entry") or {}
    return Song(t.path, t.bars, t.beats_per_bar, (int(c["start_bar"]), int(c["end_bar"])), int(entry.get("cue_bar", 0)),
                entry.get("onset_s"), t.record["key"]["key"])


def measured_key(song: Song, first: int, last: int) -> dict:
    """The key of bars [first, last) as heard: ``setplan.estimate_key`` on their bass and other stems. Falls back to the
    whole-track key when those bars are silent or have no stems."""
    from .music.track import SR, Track
    from .setplan import estimate_key
    edges = bar_edges(song.bars_s, first, last)
    try:
        harmonic = Track.open(song.path).mixed_stems(("other", "bass"), max(0.0, float(edges[0])), float(edges[-1]))
        est = estimate_key(harmonic, SR)
    except FileNotFoundError:
        est = {"key": None}
    if est.get("key") is None:
        return {"key": song.key, "bars": "whole track", "margin": None}
    return {"key": est["key"], "bars": [first, last], "margin": est["confidence"]}


def beat_key(a: Song, b: Song) -> dict:
    """The beat's key: the incoming song's, read on the landing bars its chords play over (the owner: "a key similar to
    song 31's key"). Its chords may already play under the outgoing chorus only when the two keys sit together.

    Not a compromise key between the songs: the outgoing song is gone by the time the chords play, and on 31 -> 35 (G major
    against Ab major, 5 Camelot steps) the compromise, Eb major, would have put a Bb major chord over 35's Ab major intro."""
    c1 = a.second_chorus[1]
    ka = measured_key(a, c1 - ENTRY_BARS, c1)
    kb = measured_key(b, b.cue_bar - LANDING_BARS, b.cue_bar)
    return {"key": kb["key"], "outgoing": ka, "incoming": kb, "chords_in_entry": keys_sit_together(ka["key"], kb["key"])}
