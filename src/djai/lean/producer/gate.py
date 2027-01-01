"""May a remix go out? The measured rules, read from the audio alone (DJAI-712).

    python -m djai.lean.producer.gate REMIX --original SONG [--bpm B] [--drop S] [--style club] [--stems DIR] [--json OUT]

No score and no project files, so it runs on recordings that are not ours. Every rule is printed with what was measured,
the range allowed and ``pass``, ``fault`` or ``not measured``. ``--bpm`` and ``--drop`` (seconds of the first drop) save
guessing; without them the beats are found (Beat This). ``--stems``: a folder of ``drums``, ``bass``, ``vocals`` and
``melody`` files of the remix; without it who leads the drop cannot be measured.

Ranges come from ``standards.toml`` (243 released recordings and published practice) and the owner's rules; the ones that
are our own say so. It measures; it does not hear. **Taste (does the lead fit the song, does the build pull) is not judged.**
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr
from scipy.signal import butter, find_peaks, sosfilt, sosfiltfilt

from .. import limiter, loudness
from . import passage, render_loud, standards

RATE = 44100
PASS, FAULT, MISSING = "pass", "fault", "not measured"
SUB_HZ = (35.0, 62.0)
# ours unless a line says otherwise
BASS_DB, BASS_SHARE = -12.0, 0.25           # under the whole between the kicks (releases 9 to 10 dB); blocks allowed far under it
SUNG_BASS_DB = -20.0                        # where no beat plays, as the checks: a released singer part holds -14 to -19
RETURN_DB = 3.0                             # the drop's low end over the bars before it
SAME_BUILD_DB = 2.5                         # middle difference a cell: identical builds read 1.4 to 2.1, different made ones 3.8
SHORT_BARS = 5                              # bars of climb; the refused remixes climb for 3 to 4
CLIP_SHARE = 0.001                          # of all samples at full scale: released masters go to about 0.07 %
CLICK_DB = -33.0                            # 2 to 6 kHz at the blow against the hit: the lead's "about -30" with 3 dB of room
LIMITS = ("The rules were written with the help of the recordings they are tried on: passing them is not proof for a new song.",
          "Taste is not judged: whether the lead fits the song, whether a build pulls, whether it is good.")


@dataclass
class Rule:
    name: str
    value: str
    allowed: str
    verdict: str
    note: str = ""


def read(path: str | Path) -> np.ndarray:
    """``(frames, 2)`` float32 at 44.1 kHz."""
    x, rate = sf.read(str(path), dtype="float32", always_2d=True)
    x = x[:, :2] if x.shape[1] > 1 else np.repeat(x, 2, axis=1)
    return x if rate == RATE else soxr.resample(x, rate, RATE).astype(np.float32)


def _db(power: float) -> float:
    return float(10 * np.log10(power + 1e-12))


def _power(x: np.ndarray) -> float:
    return float(np.mean(np.square(x, dtype=np.float64))) if len(x) else 0.0


def _rises(x: np.ndarray, high: float) -> np.ndarray:
    """Seconds where the level under ``high`` Hz jumps: the blows of a kick."""
    low = sosfilt(butter(4, high, "lowpass", fs=RATE, output="sos"), x)
    env = np.sqrt(np.maximum(np.convolve(low ** 2, np.ones(441) / 441, "same"), 0))[::44]
    rise = np.maximum(env - np.concatenate((np.zeros(10), env[:-10])), 0)
    if rise.max() <= 0:
        return np.zeros(0)
    at = find_peaks(rise, height=0.25 * np.percentile(rise[rise > 0], 99), distance=200)[0]
    return np.maximum(at * 44 / RATE - 0.008, 0)          # the rise is read 10 ms on: its start


class Song:
    """A finished mix on a bar grid, and what is read of it bar by bar."""

    def __init__(self, x: np.ndarray, bpm: float | None = None, drop: float | None = None, path: str | None = None):
        self.x = x
        self.mono = x.mean(axis=1)
        self.kicks_all = _rises(self.mono, 120.0)
        self.bpm, first = self._grid(bpm, drop, path)
        self.beat = 60.0 / self.bpm
        self.bar = 4 * self.beat
        self.t0 = first % self.bar
        self.bars = int((len(x) / RATE - self.t0) / self.bar)
        k = loudness.k_weight(x, RATE)
        self.k = np.concatenate(([0.0], np.cumsum((k * k).sum(axis=1))))
        self.low = sosfiltfilt(butter(4, 120.0, "lowpass", fs=RATE, output="sos"), self.mono)
        self.high = sosfiltfilt(butter(4, 2000.0, "highpass", fs=RATE, output="sos"), self.mono)
        self.side = (x[:, 0] - x[:, 1]) / 2
        # a kick: a low blow within 70 ms of a beat
        away = (self.kicks_all - self.t0 + self.beat / 2) % self.beat - self.beat / 2
        self.kicks = self.kicks_all[np.abs(away) < 0.07]

    def _grid(self, bpm: float | None, drop: float | None, path: str | None) -> tuple[float, float]:
        """``(bpm, seconds of some bar line)``."""
        if bpm and drop is not None:
            return float(bpm), float(drop)
        downs: np.ndarray = np.zeros(0)
        if path is not None:
            from ..grid import estimate_beats

            beats, downs = estimate_beats(str(path))
            bpm = bpm or float(60.0 / np.median(np.diff(beats)))
        if not bpm:
            raise ValueError("the tempo could not be read: give --bpm")
        bar = 240.0 / bpm
        if drop is not None:
            return float(bpm), float(drop)
        marks = np.asarray(downs if len(downs) else self.kicks_all)
        if not len(marks):
            return float(bpm), 0.0
        angle = np.angle(np.exp(2j * np.pi * marks / bar).mean())
        return float(bpm), float(angle / (2 * np.pi) * bar)

    # ------------------------------------------------------------- by bar (from 0)
    def span(self, a: float, b: float) -> slice:
        return slice(max(int((self.t0 + a * self.bar) * RATE), 0), max(int((self.t0 + b * self.bar) * RATE), 0))

    def loud(self, a: float, b: float) -> float:
        s = self.span(a, b)
        i, j = min(s.start, len(self.mono)), min(s.stop, len(self.mono))
        return _db((self.k[j] - self.k[i]) / max(j - i, 1)) - 0.691

    def level(self, signal: np.ndarray, a: float, b: float) -> float:
        return _db(_power(signal[self.span(a, b)]))

    def beaten(self, bar: int) -> bool:
        a, b = self.t0 + bar * self.bar, self.t0 + (bar + 1) * self.bar
        return int(((self.kicks >= a - 0.07) & (self.kicks < b - 0.07)).sum()) >= 2      # half time and dembow are beats too

    def between(self, a: float, b: float) -> float | None:
        """dB of 35 to 62 Hz under the whole in the gaps after the kicks, as the bass line tool reads it; without kicks, whole."""
        start, end = self.t0 + a * self.bar, min(self.t0 + b * self.bar, len(self.mono) / RATE)
        here = [t for t in self.kicks if start - 1e-6 <= t < end]
        spans = [(k + self.beat / 3, min(after, k + self.beat / 3 + 2 * self.beat)) for k, after in zip(here, [*here[1:], end])]
        if not here:
            spans = [(t, min(t + 2 * self.beat, end)) for t in np.arange(start, end, 2 * self.beat)]
        low = whole = 0.0
        for p, q in spans:
            piece = self.mono[int(p * RATE):int(min(q, end) * RATE)]
            if len(piece) < 2000:
                continue
            size = max(1 << 14, len(piece))
            power = np.abs(np.fft.rfft(piece * np.hanning(len(piece)), size)) ** 2
            hz = np.fft.rfftfreq(size, 1 / RATE)
            low += power[(hz >= SUB_HZ[0]) & (hz < SUB_HZ[1])].sum()
            whole += power.sum()
        return float(10 * np.log10(low / whole + 1e-20)) if whole > 0 else None

    # ------------------------------------------------------------- the drops and what leads to them
    def drops(self, given: float | None) -> list[tuple[int, int]]:
        """``(first bar, bar after)`` of every drop: eight bars or so with the beat, near the loudest, entered from something less."""
        louds = np.array([self.loud(k, k + 1) for k in range(self.bars)])
        top = float(np.percentile(louds, 92)) if self.bars else 0.0
        full = [self.beaten(k) and louds[k] >= top - 3.0 for k in range(self.bars)]
        lows = [self.level(self.low, k, k + 1) for k in range(self.bars)]
        starts = []
        low_of = lambda a, b: float(np.median(lows[max(a, 0):b]))
        for k in range(1, self.bars - 6):
            entered = not full[k - 1] or louds[k] - louds[k - 1] >= 2.0 or lows[k] - lows[k - 1] >= 6.0
            # a fill inside a drop is no new drop: the low end comes back, or the bars before were not the beat
            returns = low_of(k - 4, k) <= low_of(k, k + 4) - 3 or sum(full[max(k - 4, 0):k]) <= 2
            if full[k] and entered and returns and sum(full[k:k + 8]) >= 6 and (not starts or k - starts[-1] >= 12):
                starts.append(k)
        if given is not None:
            k = int(round((given - self.t0) / self.bar))
            starts = [k, *(s for s in starts if s - k >= 12)]               # it is the first: nothing before it is a drop
        out = []
        for k in starts:
            end = k + 1
            while end < min(self.bars, k + 16) and (full[end] or (end + 1 < self.bars and full[end + 1])):
                end += 1
            out.append((k, end))
        return out

    def build(self, drop: int, after: int) -> dict | None:
        """What leads to the drop at bar ``drop``: ``bars`` of rise, ``rise`` of the top (dB), ``gap`` (beats), ``lows``."""
        floor = max(after, drop - 24)
        if drop - floor < 2:
            return None
        usual = float(np.median([self.loud(k, k + 1) for k in range(max(floor, drop - 8), drop)]))
        gap = 0
        while gap < 8 and self.loud(drop - (gap + 1) / 4, drop - gap / 4) < usual - 6:
            gap += 1
        end = drop - gap / 4
        tops = [self.level(self.high, k, min(k + 1, end)) for k in range(floor, int(np.ceil(end)))]
        if len(tops) < 2:
            return None
        base = float(np.median(tops[-16:-8] or tops[:-4] or tops))             # the top before anything climbs
        i = len(tops)
        while i and tops[i - 1] > base + 1.5:                                  # back along the climb
            i -= 1
        start = floor + min(i, len(tops) - 1)
        full = self.level(self.low, drop, drop + 4)
        lows = [self.level(self.low, k, min(k + 1, end)) for k in range(start, int(np.ceil(end)))]
        if min(lows) > full - 6:
            how = "never leave"
        else:
            how = "step by step" if sum(full - 18 <= v <= full - 3 for v in lows) >= 2 else "at once"
        return {"from": start, "bars": drop - start if i < len(tops) else 0, "rise": tops[-1] - base, "gap": gap, "lows": how}

    def picture(self, a: int, b: int) -> np.ndarray:
        """Levels of eight bands in every sixteenth of bars [a, b), the overall level taken off; near silence counts as 40 dB down."""
        edges = (30, 90, 200, 400, 800, 1600, 3200, 6400, 16000)
        rows = []
        for i in range((b - a) * 16):
            piece = self.mono[self.span(a + i / 16, a + (i + 1) / 16)]
            power = np.abs(np.fft.rfft(piece * np.hanning(len(piece)), 8192)) ** 2
            hz = np.fft.rfftfreq(8192, 1 / RATE)
            rows.append([10 * np.log10(power[(hz >= lo) & (hz < hi)].sum() + 1e-9) for lo, hi in zip(edges, edges[1:])])
        out = np.array(rows)
        out = np.maximum(out, np.percentile(out, 95) - 40)
        return out - out.mean()


# ------------------------------------------------------------------------------------------------ the rules
def _told(row: str, style: str | None) -> tuple[dict, str]:
    s = standards.standard(row, style)
    low, high = s.get("low"), s.get("high")
    return s, f"{low:g} to {high:g}" if low is not None and high is not None else f"at least {low:g}" if high is None else f"at most {high:g}"


def _held(name: str, row: str, values: list[float], style: str | None, note: str = "", show: str = "{:.1f}") -> Rule:
    """A standard of ``standards.toml`` held against the value of every drop: a fault when most drops are outside."""
    if not values:
        return Rule(name, "-", _told(row, style)[1], MISSING, "no drop was found")
    s, allowed = _told(row, style)
    off = [v for v in values if ("low" in s and v < s["low"] - 0.05) or ("high" in s and v > s["high"] + 0.05)]
    return Rule(name, ", ".join(show.format(v) for v in values), allowed, FAULT if len(off) * 2 > len(values) else PASS, note)


def running_bass(song: Song) -> Rule:
    louds = [song.loud(k, k + 1) for k in range(song.bars)]
    top = float(np.percentile(louds, 92)) if louds else 0.0
    rows = []                                                                  # (bar, dB over the floor it is held to)
    middle = []
    for a in range(8, song.bars - 8, 4):                                       # a DJ's mix-in and mix-out may go without
        if song.loud(a, a + 4) < top - 12 or (v := song.between(a, a + 4)) is None:       # a hole or a near-silent break
            continue
        beaten = sum(song.beaten(k) for k in range(a, a + 4)) >= 3
        if beaten:
            middle.append(v)
        rows.append((a, v - (BASS_DB if beaten else SUNG_BASS_DB)))
    allowed = (f"{BASS_DB:g} dB or more in the middle of the beat, and at most {BASS_SHARE:.0%} of all blocks 3 dB under {BASS_DB:g} "
               f"({SUNG_BASS_DB:g} where no beat plays)")
    if not middle:
        return Rule("running_bass", "-", allowed, MISSING, "no stretch with a beat was found")
    usual = float(np.median(middle))
    thin = [a for a, over in rows if over < -3]
    bad = usual < BASS_DB or len(thin) > BASS_SHARE * len(rows)
    return Rule("running_bass", f"{usual:.0f} dB, {len(thin)} of {len(rows)} blocks thin", allowed, FAULT if bad else PASS,
                "35 to 62 Hz between the kicks against the whole" + (f"; thin from {', '.join(f'{song.t0 + a * song.bar:.0f} s' for a in thin[:6])}" if bad and thin else ""))


def drop_lows(song: Song, drops: list, builds: list) -> Rule:
    allowed = f"the drop's low end {RETURN_DB:g} dB or more over the bars before it"
    got = [song.level(song.low, d, d + 4) - float(np.median([song.level(song.low, k, k + 1) for k in range(max(d - 8, 0), d)])) for d, _ in drops if d >= 2]
    if not got:
        return Rule("drop_lows", "-", allowed, MISSING, "no drop with bars before it was found")
    return Rule("drop_lows", ", ".join(f"{v:+.0f} dB" for v in got), allowed, FAULT if sum(v < RETURN_DB for v in got) * 2 > len(got) else PASS, "under 120 Hz")


def build(song: Song, builds: list) -> Rule:
    allowed = f"{SHORT_BARS} bars of climb or more, or 4 with the top climbing 12 dB; lows leaving step by step, a gap before the drop"
    got = [b for b in builds if b]
    if not got:
        return Rule("build", "-", allowed, MISSING, "no drop with bars before it was found")
    faults = []
    for i, b in enumerate(got):
        short = b["bars"] < SHORT_BARS and not (b["bars"] >= 4 and b["rise"] >= 12)
        what = [w for w, bad in (("short and dry", short), ("the beat stops at once", b["lows"] == "at once"), ("no gap", b["gap"] == 0 and b["lows"] == "never leave"))
                if bad]
        if what:
            faults.append(f"build {i + 1}: {', '.join(what)}")
    value = "; ".join(f"{b['bars']} bars, top {b['rise']:+.0f} dB, gap {b['gap']} beats, lows {b['lows']}" for b in got)
    return Rule("build", value, allowed, FAULT if faults else PASS, "; ".join(faults) or "the thresholds are ours")


def builds_differ(song: Song, drops: list, builds: list) -> Rule:
    allowed = f"the four bars before two drops differ by {SAME_BUILD_DB:g} dB or more (the middle difference of a cell)"
    got = [(d, b) for (d, _), b in zip(drops, builds) if b and d >= 4]
    if len(got) < 2:
        return Rule("builds_differ", "-", allowed, MISSING, "fewer than two drops with a build were found")
    apart = []
    for i, (d1, _) in enumerate(got):
        for d2, _ in got[i + 1:]:
            apart.append(float(np.median(np.abs(song.picture(d1 - 4, d1) - song.picture(d2 - 4, d2)))))      # the four bars into each
    return Rule("builds_differ", ", ".join(f"{v:.1f} dB" for v in apart), allowed, FAULT if min(apart) < SAME_BUILD_DB else PASS,
                "levels of 8 bands in every sixteenth; ours, set on the refused remixes")


def kick(song: Song, drops: list, key: tuple[str, set[int]] | None) -> Rule:
    allowed = "body 49 to 66 Hz" + (f" on a note of {key[0]}" if key else "") + f", and a click: 2 to 6 kHz at the blow holds {CLICK_DB:g} dB or more of the hit"
    at = [t for t in song.kicks if any(song.t0 + d * song.bar <= t < song.t0 + e * song.bar for d, e in drops)
          and int((t - song.t0 + 0.07) / song.beat) % 2 == 0]                      # beats 1 and 3: no clap on them
    if len(at) < 8:
        return Rule("kick", "-", allowed, MISSING, "too few kicks on beats 1 and 3 of a drop")
    low = sosfilt(butter(4, 200.0, "lowpass", fs=RATE, output="sos"), song.mono)
    spec = sum(np.abs(np.fft.rfft(low[int((t + 0.04) * RATE):int((t + 0.04) * RATE) + 8192] * np.hanning(8192), 1 << 16)) ** 2
               for t in at[:96] if int((t + 0.04) * RATE) + 8192 <= len(low))
    hz = np.fft.rfftfreq(1 << 16, 1 / RATE)
    band = (hz >= 35) & (hz < 130)
    body = float(hz[band][np.argmax(spec[band])])
    top = sosfilt(butter(4, [2000, 6000], "bandpass", fs=RATE, output="sos"), song.mono)
    shares = [_db(_power(top[int(t * RATE):int((t + 0.025) * RATE)]) / 4) - _db(_power(song.mono[int(t * RATE):int((t + 0.1) * RATE)])) for t in at[:96]]
    click = float(np.median(shares))
    wrong = []
    note = int(round(69 + 12 * np.log2(body / 440))) % 12
    if not 49 <= body <= 66:
        wrong.append(f"its body is at {body:.0f} Hz")
    elif key and note not in key[1]:
        wrong.append(f"its body at {body:.0f} Hz is not a note of {key[0]}")
    if click < CLICK_DB:
        wrong.append("no click to be heard")
    return Rule("kick", f"body {body:.0f} Hz, click {click:.0f} dB", allowed, FAULT if wrong else PASS,
                "; ".join(wrong) or "read from the mix, so the bass and the claps sit in it too")


def lead_share(drops: list, song: Song, stems: Path | None) -> Rule:
    row = standards.standard("lead_over_drums")
    allowed = f"in each drop the leader is at least {row['low']:g} dB over the drums above {standards.LEAD_OVER_HZ:.0f} Hz, and no part is louder than it"
    if stems is None or not drops:
        return Rule("lead_share", "-", allowed, MISSING, "it needs the parts apart (--stems DIR); no splitter is on this machine")
    files = {p: next(iter(sorted(stems.glob(f"{p}.*"))), None) for p in ("drums", "bass", "vocals", "melody")}
    if not all(files.values()):
        return Rule("lead_share", "-", allowed, MISSING, "the folder needs drums, bass, vocals and melody")
    sos = butter(4, standards.LEAD_OVER_HZ, "highpass", fs=RATE, output="sos")
    parts = {p: sosfilt(sos, read(f).mean(axis=1)) for p, f in files.items()}
    got, bad = [], 0
    for d, e in drops:
        level = {p: _power(v[song.span(d, e)]) for p, v in parts.items()}
        leader = max(("vocals", "melody"), key=level.get)
        over = _db(level[leader]) - _db(level["drums"])
        got.append(f"{leader} {over:+.0f} dB over the drums")
        bad += over < row["low"] or level[leader] < max(level.values())
        if over > row["high"]:
            got[-1] += " (a remark: very far over)"
    return Rule("lead_share", "; ".join(got), allowed, FAULT if bad * 2 > len(drops) else PASS,
                "a leader less than that over the drums, or not the loudest, is the fault")


def attack(song: Song, drops: list, style: str | None) -> Rule:
    """The level of 10 ms from a hit over the 10 ms before it, the best place within 20 ms of each kick."""
    allowed = "the hits on the beats rise 3 dB or more in 10 ms (our floor, from few releases)"
    mono = sosfilt(butter(2, 30, "highpass", fs=RATE, output="sos"), song.mono)
    run = np.concatenate(([0.0], np.cumsum(np.square(mono, dtype=np.float64))))
    ten = RATE // 100
    got = []
    for d, e in drops:
        s = song.span(d, e)
        rises = []
        for t in song.kicks[(song.kicks >= s.start / RATE) & (song.kicks < s.stop / RATE)]:
            at = np.arange(int((t - 0.02) * RATE), int((t + 0.02) * RATE), RATE // 1000)
            at = at[(at >= ten) & (at + ten < len(run))]
            if len(at):
                rises.append(max(_db((run[i + ten] - run[i]) / ten) - _db((run[i] - run[i - ten]) / ten) for i in at))
        if rises:
            got.append(float(np.median(rises)))
    if not got:
        return Rule("attack", "-", allowed, MISSING, "no hits in a drop")
    return Rule("attack", ", ".join(f"{v:.1f} dB" for v in got), allowed, FAULT if sum(v < 3 for v in got) * 2 > len(got) else PASS,
                "what the chain took cannot be told from a finished file alone; this reads what is left")


def judge(x: np.ndarray, *, bpm: float | None = None, drop: float | None = None, style: str | None = None, key: tuple[str, set[int]] | None = None,
          stems: Path | None = None, path: str | None = None) -> tuple[list[Rule], dict]:
    """Every rule on ``x``, and what was found (tempo, drops)."""
    song = Song(x, bpm, drop, path)
    drops = song.drops(drop)
    builds, after = [], 0
    for d, e in drops:
        builds.append(song.build(d, after))
        after = e
    figures = [f for d, e in drops if (f := passage.figures(x[song.span(d, e)], RATE))]
    top, _ = render_loud.measure(x, RATE, song.bpm)
    tone = [_held("tone_slope", "slope", [f["slope_db_oct"] for f in figures], style, "a straight line through the third octaves, 100 Hz to 4 kHz"),
            _held("low_middle", "low_mid", [f["low_mid_db"] for f in figures], style, "126 to 317 Hz against the whole"),
            _held("sub", "sub", [f["sub_db"] for f in figures], style, "under 45 Hz against the whole")]
    low, high = standards.third_range()
    off = [sum(v < lo or v > hi for v, lo, hi in zip(f["thirds_db"], low, high)) for f in figures]
    tone.append(Rule("third_octaves", ", ".join(f"{n} of 25 outside" for n in off) or "-", "at most 2 of 25 outside the releases' range with 3 dB room",
                     MISSING if not off else FAULT if sum(n > 2 for n in off) * 2 > len(off) else PASS))
    # a style's own range where one is named; else the middle eight tenths of the released recordings
    if style and style in standards.standard("loudness").get("by_style", {}):
        quiet, hot = standards.standard("loudness", style)["low"], standards.standard("loudness", style)["high"]
    else:
        quiet, hot = standards.releases()["figures"]["lufs"][0], standards.releases()["figures"]["lufs"][2]
    peak = float(limiter.true_peak_db(x))
    clipped = float(np.mean(np.abs(x) >= 0.999))
    rules = [running_bass(song), drop_lows(song, drops, builds), build(song, builds), builds_differ(song, drops, builds), kick(song, drops, key),
             lead_share(drops, song, stems), _held("peaks", "peak_over_average", [f["peak_over_average_db"] for f in figures], style, "peak over average"),
             attack(song, drops, style), *tone, _held("low_mono", "low_side", [f["low_side_db"] for f in figures], style, "side against middle under 120 Hz"),
             _held("mono_fold", "mono_loss", [f["mono_loss_db"] for f in figures], style),
             _held("width", "correlation", [f["correlation"] for f in figures], style, "left against right", "{:.2f}"),
             Rule("loudness", f"{top:.1f} LUFS" if top is not None else "-", f"{quiet:g} to {hot:g} (the loudest 8 bars)",
                  MISSING if top is None else PASS if quiet - 0.5 <= top <= hot + 0.5 else FAULT, "the style's" if style else "the releases' 10th to 90th percentile"),
             Rule("true_peak", f"{peak:+.1f} dBTP", _told("true_peak", style)[1], FAULT if peak > standards.standard("true_peak")["high"] + 0.05 else PASS,
                  "the ceiling for what we make; many commercial masters pass it"),
             Rule("clipping", f"{100 * clipped:.3f} % of samples at full scale", f"at most {100 * CLIP_SHARE:g} %", FAULT if clipped > CLIP_SHARE else PASS, "ours")]
    found = {"bpm": round(song.bpm, 2), "bar_one_s": round(song.t0, 3), "drops_s": [round(song.t0 + d * song.bar, 1) for d, _ in drops]}
    return rules, found


def key_of(path: str | Path) -> tuple[str, set[int]] | None:
    """The original's key as ``(name, pitch classes of its chord)``, by the repository's key reader (``setplan.estimate_key``; a
    heuristic); None when the song does not behave like a major or minor one."""
    from ..setplan import estimate_key

    told = estimate_key(read(path), RATE)
    if not told.get("mode_certain", True):
        return None
    root = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B").index(told["tonic"].replace("Db", "C#").replace("D#", "Eb")
                                                                                   .replace("Gb", "F#").replace("G#", "Ab").replace("A#", "Bb"))
    return told["key"], {root, (root + (3 if told["mode"] == "minor" else 4)) % 12, (root + 7) % 12}


def said(rules: list[Rule], found: dict, name: str) -> str:
    out = [f"{name}: {found['bpm']:g} BPM, drops at {', '.join(f'{t:g} s' for t in found['drops_s']) or 'none found'}"]
    out += [f"  {r.verdict.upper() if r.verdict == FAULT else r.verdict:12s} {r.name:14s} {r.value}  [allowed: {r.allowed}]" + (f"  {r.note}" if r.note else "") for r in rules]
    faults = [r.name for r in rules if r.verdict == FAULT]
    out.append(f"  {len(faults)} fault(s){': ' + ', '.join(faults) if faults else ''}; {sum(r.verdict == MISSING for r in rules)} not measured; taste: not judged")
    return "\n".join(out + [f"  limit: {x}" for x in LIMITS])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--original", help="the song it was made from: its key is read for the kick's note")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--drop", type=float, help="seconds of the first drop")
    ap.add_argument("--style")
    ap.add_argument("--stems", type=Path)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    key = key_of(a.original) if a.original else None
    rules, found = judge(read(a.file), bpm=a.bpm, drop=a.drop, style=a.style, key=key, stems=a.stems, path=a.file)
    sys.stdout.write(said(rules, found, Path(a.file).name) + "\n")
    if a.json:
        a.json.write_text(json.dumps({**found, "rules": [asdict(r) for r in rules], "limits": LIMITS, "taste": "not judged"}, indent=1))
    return 1 if any(r.verdict == FAULT for r in rules) else 0


if __name__ == "__main__":
    raise SystemExit(main())
