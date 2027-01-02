"""May a remix go out? The measured rules, read from the audio alone (DJAI-712).

    python -m djai.lean.producer.gate REMIX --original SONG [--ours] [--bpm B] [--drop S ...] [--style club] [--stems DIR] [--json OUT]

No score and no project files, so it runs on recordings that are not ours. Every rule is printed with what was measured,
the range allowed and ``pass``, ``fault`` or ``not measured``. ``--bpm`` and ``--drop`` (seconds of the first drop) save
guessing; without them the beats are found (Beat This). ``--stems``: a folder of ``drums``, ``bass``, ``vocals`` and
``melody`` files of the remix; without it who leads the drop cannot be measured.

The mix rows' limits are drawn from 242 released recordings (``CALIBRATED``), the rows of the remix's form from a handful of released
and refused remixes, loudness and true peak from ``standards.toml``; each row says which. It measures; it does not hear. **Taste (does the lead fit the song, does the build pull) is not judged.**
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
from . import devices_room, kick_choice, passage, render_loud, standards, style_rules

RATE = 44100
PASS, FAULT, MISSING, REMARK = "pass", "fault", "not measured", "remark"
# The low end between the kicks: every note the bass tool may play, E1 to Eb2 (41 to 78 Hz). It was 35 to 62, and a song in D was called
# thin for its key. The wider band only counts more energy, so no recording that passed the narrow one fails it.
SUB_HZ = (35.0, 80.0)
# ours unless a line says otherwise
# Read on releases (the lead's run, 2 January 2027, n = 7 and 1 refused) the one way the bass tool reads (``bass_line.gap_db``): weak
# blocks (under -15) are at most 17 % of a release and 41 % of the refused remix, and the limit of 25 % stands between. The middle of the
# beat does not tell them apart (the worst release reads -13, the refused -10): its limit is a guard only, 1 dB under that release.
BASS_DB, BASS_SHARE = -12.0, 0.25           # a block is weak 3 dB under this; so many blocks may be
BASS_MIDDLE_DB = -14.0                      # the middle of the beat, a guard
SUNG_BASS_DB = -20.0                        # where no beat plays, as the checks: a released singer part holds -14 to -19
RETURN_DB = 3.0                             # the drop's low end over the bars before it
KICK_HZ = kick_choice.LIMITS_HZ             # where released kicks lie (the one rule of the kick chooser and the checks)
OVER_BUILD_DB = 1.5                         # a drop stands this far over what leads to it
# One reading of a build, used here, by the checks and by the build tool: no level rule of a build stands anywhere else.
# The 18 drops of the seven released remixes read this way (the lead's run, 2 January 2027): the drop from 6 dB over to 1 dB under its
# last four bars, median 3 over, 8 of them under 3; inside, 17 builds fall 4 dB or less and one 9.
BUILD_UNDER_DB = standards.standard("drop_over_build")["low"]     # what the tools aim at: the drop this far over its build
DROP_FAULT_DB = 1.0        # ours, refused: a drop that stands less than this over its build; measured on releases, 17 of 18 pass
BUILD_SAG_DB, BUILD_SAG_REMARK_DB = 10.0, 4.5         # a fall of level inside a build: refused past the first, a remark past the second
HOLE_BARS = int(style_rules.HOLE_MOST)          # the bar or so before a drop that may be a hole: no fall, no sudden stop
LOWS_OUT_DB = standards.standard("bass_out")["low"]   # the bass is out where a bar holds this much less under 120 Hz than the drop
BUILDS_APART_DB = 2.5                       # ours: the middle difference of a cell of the bars into two drops (version 11 reads 2.2 to 2.4)
# The 100 ms before a kick under 120 Hz against the drops' own average (``devices_room``): the seven released remixes read 6.5 under at
# most; a remix of ours with its bass too quiet and too short read 11. One release stands on 6.5, so that is a remark and the fault is
# half a dB further.
ROOM_DB, ROOM_REMARK_DB = 7.0, 6.5
ATTACK_DB = render_loud.LEAST_ATTACK_DB      # what a finished file of ours keeps of a hit's rise (the standards row "attack")
# The mix rows, each limit drawn so that at most 5 % of 242 released recordings fail it (loud_figures on each, 1 January 2027). Of the
# 242, 62 (26 %) fail at least one of these rows: that is the false alarm of the mix side. Low limit, high limit, the figure.
CALIBRATED = {"tone_slope": ("slope_db_oct", -2.5, 0.45), "low_middle": ("low_mid_db", -10.7, -3.2), "sub": ("sub_db", None, -8.0),
              "third_octaves": ("thirds_out", None, 35.0), "peaks": ("peak_over_average_db", standards.standard("peak_over_average")["low"], 16.5), "low_mono": ("low_side_db", None, -5.5),
              "mono_fold": ("mono_loss_db", -1.5, None), "width": ("correlation", 0.45, None), "clipping": ("clipped", None, 0.001)}
ABOUT = {"tone_slope": "a straight line through the third octaves, 100 Hz to 4 kHz, dB an octave", "low_middle": "126 to 317 Hz against the whole",
         "sub": "under 45 Hz against the whole", "third_octaves": "dB outside the releases' 10th to 90th percentile, all 25 bands added",
         "peaks": "largest sample over the average level", "low_mono": "side against middle under 120 Hz", "mono_fold": "level lost folded to mono",
         "width": "left against right", "clipping": "share of samples at full scale"}
FALSE_ALARM = ("Mix rows: each fails at most 5 % of 242 released recordings, and 26 % of them fail at least one. The rows of the remix's form "
               "(running_bass, drop_lows, kick, attack) cannot be set that way: releases are not remixes. On finished audio alone "
               "one row, running_bass, has told a refused remix from seven released ones (n = 7 and 1); every other row only guards.")
# Read from the mix, where the bass and the claps sit in it: not the -33 ``kick_choice`` asks of the kick alone.
CLICK_DB = -36.0                            # 2 to 6 kHz at the blow against the hit: released remixes read -26 to -33, 3 dB of room
LIMITS = ("The rules were written with the help of the recordings they are tried on (7 released remixes and 1 refused): passing them is not proof "
          "for a new song.",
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


OWN_RISE = 0.25                 # of the level it rose from: a blow of its own, about 2 dB up in 10 ms


def _rises(x: np.ndarray, high: float, beats: tuple[float, float] | None = None) -> np.ndarray:
    """Seconds where the level under ``high`` Hz jumps: the blows of a kick. ``beats``: ``(seconds of one beat, beat length)``,
    for the blows on the beat only, within 70 ms of it. Any two within 200 ms are thinned to the bigger, and a bass coming
    back after its duck rises as much as the kick: it took the kick's place and was then thrown out as off the beat. So a
    rise on the beat that lost its place that way is taken back, where it is a blow of its own: ``OWN_RISE`` of the level
    it rose from, which the ripple of a held note is not."""
    low = sosfilt(butter(4, high, "lowpass", fs=RATE, output="sos"), x)
    env = np.sqrt(np.maximum(np.convolve(low ** 2, np.ones(441) / 441, "same"), 0))[::44]
    rise = np.maximum(env - np.concatenate((np.zeros(10), env[:-10])), 0)
    if rise.max() <= 0:
        return np.zeros(0)
    height = 0.25 * np.percentile(rise[rise > 0], 99)
    at = find_peaks(rise, height=height, distance=200)[0]
    if beats is not None:
        start, beat = beats

        def on_beat(p: np.ndarray) -> np.ndarray:
            return p[np.abs((np.maximum(p * 44 / RATE - 0.008, 0) - start + beat / 2) % beat - beat / 2) < 0.07]

        kept = [int(p) for p in on_beat(at)]
        lost = on_beat(find_peaks(rise, height=height)[0])
        lost = lost[rise[lost] >= OWN_RISE * env[np.maximum(lost - 10, 0)]]
        for p in lost[np.argsort(-rise[lost], kind="stable")]:
            if all(abs(p - q) >= 200 for q in kept):
                kept.append(int(p))
        at = np.sort(np.array(kept, int))
    return np.maximum(at * 44 / RATE - 0.008, 0)          # the rise is read 10 ms on: its start


class Song:
    """A finished mix on a bar grid, and what is read of it bar by bar."""

    def __init__(self, x: np.ndarray, bpm: float | None = None, drop: float | None = None, path: str | None = None, scored: bool = False,
                 kicks: list | None = None):
        """``scored``: ``x`` is our own remix with its score's tempo, so its bar 1 is where it starts and the drops given are all.
        ``kicks``: seconds of the kicks as our own score strikes them (``bass_line.kick_seconds``); None: found in the audio."""
        self.scored = scored
        self.x = x
        self.mono = x.mean(axis=1)
        self.kicks_all = _rises(self.mono, 120.0)
        self.bpm, first = self._grid(bpm, drop, path)
        self.beat = 60.0 / self.bpm
        self.bar = 4 * self.beat
        self.t0 = 0.0 if scored else first % self.bar
        self.bars = int((len(x) / RATE - self.t0) / self.bar)
        k = loudness.k_weight(x, RATE)
        self.k = np.concatenate(([0.0], np.cumsum((k * k).sum(axis=1))))
        self.low = sosfiltfilt(butter(4, 120.0, "lowpass", fs=RATE, output="sos"), self.mono)
        self.high = sosfiltfilt(butter(4, 2000.0, "highpass", fs=RATE, output="sos"), self.mono)
        self.side = (x[:, 0] - x[:, 1]) / 2
        self.kicks = (_rises(self.mono, 120.0, (self.t0, self.beat)) if kicks is None          # a low blow within 70 ms of a beat
                      else np.asarray([k for k in kicks if k < len(x) / RATE], float))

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
        """dB of ``SUB_HZ`` in the gaps after the kicks against the whole of bars ``a`` to ``b``: the bass tool's own reading."""
        from . import bass_line          # deferred: it reads this module

        return bass_line.gap_db(self.mono, RATE, self.beat, list(self.kicks), self.t0 + a * self.bar, min(self.t0 + b * self.bar, len(self.mono) / RATE))

    # ------------------------------------------------------------- the drops and what leads to them
    def drops(self, given: float | list | None) -> list[tuple[int, int]]:
        """``(first bar, bar after)`` of every drop: eight bars or so with the beat, near the loudest, entered from something less."""
        louds = np.array([self.loud(k, k + 1) for k in range(self.bars)])
        top = float(np.percentile(louds, 92)) if self.bars else 0.0
        full = [self.beaten(k) and louds[k] >= top - 3.0 for k in range(self.bars)]
        lows = [self.level(self.low, k, k + 1) for k in range(self.bars)]
        starts = []
        for k in range(1, self.bars - 6):
            entered = not full[k - 1] or louds[k] - louds[k - 1] >= 2.0 or lows[k] - lows[k - 1] >= 6.0
            # a fill inside a drop is no new drop: the drop stands over the four bars before it, or they were not the beat
            returns = float(np.median(louds[max(k - 4, 0):k])) <= self.loud(k, k + 4) - OVER_BUILD_DB or sum(full[max(k - 4, 0):k]) <= 2
            # and it rises: louder than the bar before it, with the low end coming back
            rises = self.loud(k, k + 4) >= louds[k - 1] + OVER_BUILD_DB and self.level(self.low, k, k + 4) >= lows[k - 1] + 6.0
            if full[k] and entered and returns and rises and sum(full[k:k + 8]) >= 6 and (not starts or k - starts[-1] >= 12):
                starts.append(k)
        if self.scored or isinstance(given, list) and len(given) > 1:           # from our own score: these and no others
            given = [] if given is None else given if isinstance(given, list) else [given]
            starts = [int(round((t - self.t0) / self.bar)) for t in given]
        elif given is not None:
            first = given[0] if isinstance(given, list) else given
            k = int(round((first - self.t0) / self.bar))
            starts = [k, *(s for s in starts if s - k >= 12)]               # it is the first: nothing before it is a drop
        out = []
        for k in starts:
            end = k + 1
            while end < min(self.bars, k + 16) and (full[end] or (end + 1 < self.bars and full[end + 1])):
                end += 1
            out.append((k, end))
        return out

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


# ------------------------------------------------------------------------------------------------ the loud passages
def loud_figures(x: np.ndarray) -> dict | None:
    """The mix figures of a finished recording, read as the released recordings of the standards were: the loud quarter of its 8 s
    windows (every 4 s, at least three), each measured by ``passage``, the middle value kept. ``thirds_out``: dB by which its third
    octaves lie outside the releases' 10th to 90th percentile, all bands added up; ``bands_out``: how many bands do."""
    size, hop = 8 * RATE, 4 * RATE
    starts = list(range(0, max(len(x) - size, 0) + 1, hop))
    loud = sorted(starts, key=lambda a: -_power(x[a:a + size]))[: max(len(starts) // 4, 3)]
    got = [f for a in loud if (f := passage.figures(x[a:a + size], RATE))]
    if not got:
        return None
    read = {k: [f[k] for f in got if f[k] is not None] for k in got[0] if not isinstance(got[0][k], list)}     # not the per-third lists
    out = {k: float(np.median(v)) if v else None for k, v in read.items()}                                   # None: read in no window
    thirds = np.median([f["thirds_db"] for f in got], axis=0)
    ranges = np.array(standards.releases()["thirds_db"])
    over = np.maximum(thirds - ranges[:, 2], 0) + np.maximum(ranges[:, 0] - thirds, 0)
    out["thirds_out"], out["bands_out"] = float(over.sum()), int((over > 0).sum())
    out["clipped"] = float(np.mean(np.abs(x) >= 0.999))
    return out


# ------------------------------------------------------------------------------------------------ the rules
def _told(row: str, style: str | None) -> tuple[dict, str]:
    s = standards.standard(row, style)
    low, high = s.get("low"), s.get("high")
    return s, f"{low:g} to {high:g}" if low is not None and high is not None else f"at least {low:g}" if high is None else f"at most {high:g}"


def _held(name: str, mix: dict | None) -> Rule:
    """One mix row of ``CALIBRATED`` against the loud passages."""
    key, low, high = CALIBRATED[name]
    allowed = f"{low:g} to {high:g}" if low is not None and high is not None else f"at least {low:g}" if high is None else f"at most {high:g}"
    if mix is None:
        return Rule(name, "-", allowed, MISSING, "the file is too short or silent")
    if (value := mix[key]) is None:
        return Rule(name, "-", allowed, MISSING, "not known: the figure could not be read in any loud window")
    bad = (low is not None and value < low - 1e-9) or (high is not None and value > high + 1e-9)
    note = ABOUT[name] + (f" ({mix['bands_out']} bands out)" if name == "third_octaves" else "")
    return Rule(name, f"{value:.4f}" if name == "clipping" else f"{value:.2f}", allowed, FAULT if bad else PASS, note)


def running_bass(song: Song) -> Rule:
    from . import bass_line          # deferred: it reads this module

    rows = []                                                                  # (bar, dB over the floor it is held to)
    middle = []
    for a, beaten in bass_line.heard_blocks(song):       # the bass tool raises these very stretches
        if (v := song.between(a, a + 4)) is None:
            continue
        if beaten:
            middle.append(v)
        rows.append((a, v - (BASS_DB if beaten else SUNG_BASS_DB)))
    allowed = (f"{BASS_MIDDLE_DB:g} dB or more in the middle of the beat, and at most {BASS_SHARE:.0%} of all blocks 3 dB under {BASS_DB:g} "
               f"({SUNG_BASS_DB:g} where no beat plays)")
    if not middle:
        return Rule("running_bass", "-", allowed, MISSING, "no stretch with a beat was found")
    usual = float(np.median(middle))
    thin = [a for a, over in rows if over < -3]
    bad = usual < BASS_MIDDLE_DB or len(thin) > BASS_SHARE * len(rows)
    return Rule("running_bass", f"{usual:.0f} dB, {len(thin)} of {len(rows)} blocks thin", allowed,
                FAULT if bad else PASS, f"{SUB_HZ[0]:g} to {SUB_HZ[1]:g} Hz between the kicks against the whole" + (
                    f"; thin in bars {_stretches(thin)}, where the beat or the singer plays: put the bass there" if bad and thin else ""))


def _stretches(blocks: list[int]) -> str:
    """Four-bar blocks (first bar from 0) as runs of bars counted from 1: "13-40, 69-88"."""
    runs: list[list[int]] = []
    for a in blocks:
        if runs and a <= runs[-1][1]:
            runs[-1][1] = a + 4
        else:
            runs.append([a, a + 4])
    return ", ".join(f"{a + 1}-{b}" for a, b in runs)


def drop_lows(song: Song, drops: list) -> Rule:
    allowed = f"the drop's low end {RETURN_DB:g} dB or more over the bars before it"
    got = [song.level(song.low, d, d + 4) - float(np.median([song.level(song.low, k, k + 1) for k in range(max(d - 8, 0), d)])) for d, _ in drops if d >= 2]
    if not got:
        return Rule("drop_lows", "-", allowed, MISSING, "no drop with bars before it was found")
    return Rule("drop_lows", ", ".join(f"{v:+.0f} dB" for v in got), allowed, FAULT if sum(v < RETURN_DB for v in got) * 2 > len(got) else PASS, "under 120 Hz")


def build_reading(level: list, low: list) -> dict:
    """What the bars before a drop do, from the level (whole and under 120 Hz, dB) of each bar: the bars before it, then 4 of the
    drop. ``under``: the four bars before against the drop; ``gone``: bars counted back from the drop with the lows ``LOWS_OUT_DB`` or
    more under the drop's, one bar of a fill among them allowed; ``fall``: how far the last bar falls under the three before it."""
    drop, deep = float(np.median(level[-4:])), float(np.median(low[-4:])) - LOWS_OUT_DB
    out = [x <= deep + 0.05 for x in low[:-4]][::-1]                  # from the bar before the drop backwards
    gone, filled = 0, False
    for i, is_out in enumerate(out):
        if not is_out and (filled or i + 1 >= len(out) or not out[i + 1]):
            break
        filled |= not is_out
        gone = i + 1
    return {"under": float(np.median(level[-8:-4])) - drop, "gone": gone, "fall": float(np.median(level[-8:-5])) - level[-5]}


def build_sag(levels: list) -> tuple[float, int]:
    """``(dB, index)``: the deepest fall of a bar of a build under the loudest bar before it, and where; ``(0, 0)`` without one."""
    most, fall, at = -np.inf, 0.0, 0
    for i, level in enumerate(levels):
        most = max(most, level)
        if most - level > fall:
            fall, at = float(most - level), i
    return fall, at


def build_faults(levels: list, jump: float | None, least: float = DROP_FAULT_DB) -> list[str]:
    """What is wrong with the level of a build. ``levels``: dB of each bar before its hole (the last bar before the drop may be
    one, and is not given); ``jump``: dB the drop stands over the build, None where it is not known; ``least``: a tool that writes a
    build asks ``BUILD_UNDER_DB`` of it, more than a check refuses."""
    out = []
    fall, _ = build_sag(levels)
    if fall > BUILD_SAG_DB + 0.05:
        out.append(f"the level falls {fall:.0f} dB inside the build, released ones waver by {BUILD_SAG_DB:g} at most")
    if jump is not None and jump < least - 0.05:
        out.append(f"only {jump:.0f} dB under its drop ({least:g} asked)")
    return out


def build_remarks(levels: list, jump: float | None) -> list[str]:
    """What is worth a look and refuses nothing: releases do it, but seldom."""
    out = []
    fall, _ = build_sag(levels)
    if BUILD_SAG_REMARK_DB + 0.05 < fall <= BUILD_SAG_DB + 0.05:
        out.append(f"the level falls {fall:.0f} dB inside the build (one released build in 18 falls so far)")
    if jump is not None and DROP_FAULT_DB - 0.05 <= jump < BUILD_UNDER_DB - 0.05:
        out.append(f"only {jump:.0f} dB under its drop (aim at {BUILD_UNDER_DB:g} or more)")
    return out


def build_verdict(under: list[float], ours: bool, sags: list = ()) -> str:
    """Ours is a fault where a drop does not stand ``DROP_FAULT_DB`` over the four bars before it, or a build falls further inside
    than released ones do (``build_faults``). Of another's recording only a remark: sung full-beat parts are found as drops there."""
    wrong = any(build_faults([], -u) for u in under) or any(x > BUILD_SAG_DB + 0.05 for x in sags)
    return FAULT if ours and wrong else REMARK


def build(song: Song, drops: list, ours: bool = False) -> Rule:
    allowed = (f"ours: refused where the drop stands under {DROP_FAULT_DB:g} dB over the four bars before it (17 of 18 released drops pass), a remark under {BUILD_UNDER_DB:g}. The 18 released "
               "drops read this way stand 6 dB over to 1 dB under them, median 3 over; bass out 2 to 30 bars before every one")
    told, under, sags = [], [], []
    for i, (d, _) in enumerate(drops):
        a = max(d - 40, 0)                                       # the longest released stretch without bass is 30 bars
        if d - a < 8:
            continue
        got = build_reading([song.loud(k, k + 1) for k in range(a, d + 4)], [song.level(song.low, k, k + 1) for k in range(a, d + 4)])
        under.append(got["under"])
        sags.append(build_sag([song.loud(k, k + 1) for k in range(max(d - 8, 0), d - HOLE_BARS)])[0])
        told.append(f"drop {i + 1}: {got['under']:+.0f} dB under the drop, lows gone {got['gone']} bars, last bar falls {got['fall']:.0f} dB, falls {sags[-1]:.0f} dB inside")
    if not told:
        return Rule("build", "-", allowed, MISSING, "no drop with 8 bars before it was found")
    verdict = build_verdict(under, ours, sags)
    weak = any(u > -DROP_FAULT_DB + 0.05 for u in under)
    look = [x for u, s in zip(under, sags) for x in build_remarks([0.0, -s], -u)]
    note = (("a drop is hardly louder than its build: take the level and the lows out of the build (mix step, before: build level, allowed: "
             f"{DROP_FAULT_DB:g} dB or more under the drop, aim {BUILD_UNDER_DB:g})" if weak else
             f"a build falls further inside than released ones do ({BUILD_SAG_DB:g} dB)") if verdict == FAULT else
            f"worth a look: {'; '.join(sorted(set(look)))}" if ours and look else "the shape of a build is judged from its score (checks: builds)")
    return Rule("build", "; ".join(told), allowed, verdict, note)


def builds_differ(song: Song, drops: list, ours: bool = False) -> Rule:
    allowed = (f"ours: the four bars into one drop {BUILDS_APART_DB:g} dB or more from those into another (the middle difference of a cell of the sound "
               "picture), the owner's own word; released remixes read 0.7 to 8.3 dB, one repeats its build, so for others only a remark")
    got = [d for d, _ in drops if d >= 4]
    if len(got) < 2:
        return Rule("builds_differ", "-", allowed, MISSING, "fewer than two drops with a build were found")

    def line(d: int) -> np.ndarray:                                 # the level of each beat of the four bars into a drop
        return np.array([song.loud(k / 4, (k + 1) / 4) for k in range(4 * (d - 4), 4 * d)])

    def gone(d: int) -> int:
        a = max(d - 40, 0)
        return build_reading([song.loud(k, k + 1) for k in range(a, d + 4)], [song.level(song.low, k, k + 1) for k in range(a, d + 4)])["gone"]
    apart, told = [], []
    for i, d1 in enumerate(got):
        for d2 in got[i + 1:]:
            apart.append(float(np.median(np.abs(song.picture(d1 - 4, d1) - song.picture(d2 - 4, d2)))))      # the four bars into each
            told.append(f"sound picture {apart[-1]:.1f} dB apart, level line {float(np.median(np.abs(line(d1) - line(d2)))):.1f} dB apart, "
                        f"lows gone {gone(d1)} and {gone(d2)} bars")
    same = ours and min(apart) < BUILDS_APART_DB
    return Rule("builds_differ", "; ".join(told), allowed, FAULT if same else PASS if ours else REMARK,
                "the first build-up should be different from the second: give the second another kind, other sounds or another length" if same else
                "" if ours else "audio alone cannot tell two builds from one; ours is also judged from its score (checks: builds)")


def kick(song: Song, drops: list, key: tuple[str, set[int]] | None) -> Rule:
    allowed = f"body {KICK_HZ[0]:g} to {KICK_HZ[1]:g} Hz, and a click: 2 to 6 kHz at the blow holds {CLICK_DB:g} dB or more of the hit"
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
    aside = f"remark: {body:.0f} Hz is not a note of {key[0]}; " if key and note not in key[1] else ""
    if not KICK_HZ[0] - 0.5 <= body <= KICK_HZ[1] + 0.5:
        wrong.append(f"its body is at {body:.0f} Hz")
    if click < CLICK_DB:
        wrong.append("no click to be heard")
    return Rule("kick", f"body {body:.0f} Hz, click {click:.0f} dB", allowed, FAULT if wrong else PASS,
                aside + ("; ".join(wrong) or "read from the mix, so the bass and the claps sit in it too"))


def lead_share(drops: list, song: Song, stems: Path | None) -> Rule:
    row = standards.standard("lead_over_drums")
    allowed = (f"ours: in each drop the leader (the melody or the singer, the louder of the two) {row['low']:g} dB or more over the drums from "
               f"{standards.LEAD_OVER_HZ:.0f} Hz up, and no part louder; over {row['high']:g} is worth a look")
    if stems is None or not drops:
        return Rule("lead_share", "-", allowed, MISSING, "it needs the parts apart (--stems DIR); no splitter is on this machine")
    files = {p: next(iter(sorted(stems.glob(f"{p}.*"))), None) for p in ("drums", "bass", "vocals", "melody")}
    if not all(files.values()):
        return Rule("lead_share", "-", allowed, MISSING, "the folder needs drums, bass, vocals and melody")
    parts = {p: read(f) for p, f in files.items()}
    got, under, much = [], 0, 0
    for d, e in drops:
        level = {p: standards.part_power(v[song.span(d, e)], RATE) for p, v in parts.items()}      # both channels
        leader = max(("vocals", "melody"), key=level.get)
        over = _db(level[leader]) - _db(level["drums"])
        got.append(f"{leader} {over:+.0f} dB over the drums")
        under += over < row["low"] - 0.05 or level[leader] < max(level.values())
        much += over > row["high"] + 0.05
    return Rule("lead_share", "; ".join(got), allowed, FAULT if under else REMARK if much else PASS,
                "from four releases split by a separator: a floor, not a target")


def room_verdict(under: float, ours: bool) -> str:
    """``under``: the room before the kicks, dB against the drops' own average (0 or more: as full as usual)."""
    if ours and under < -ROOM_DB - 0.05:
        return FAULT
    return REMARK if under <= -ROOM_REMARK_DB + 0.05 else PASS


def room_before_kick(song: Song, drops: list, ours: bool = False) -> Rule:
    allowed = (f"in the drops the 100 ms before a kick, under 120 Hz, at most {ROOM_REMARK_DB:g} dB under the drops' own average there (the seven released "
               f"remixes); ours refused past {ROOM_DB:g}; aim about 3")
    try:
        got = devices_room.before_kicks(song.x, [(song.span(d, e).start, song.span(d, e).stop) for d, e in drops], (song.kicks * RATE).astype(int))
    except ValueError:
        return Rule("room_before_kick", "-", allowed, MISSING, "no kick in a drop was found")
    under = got["under_120"]
    verdict = room_verdict(under, ours)
    return Rule("room_before_kick", f"{under:+.1f} dB", allowed, verdict,
                "the low end before the kick is empty: raise the bass or lengthen its notes (checks: low_runs says which)" if verdict != PASS else "")


def hit_rise(mono: np.ndarray, times: list, span: tuple[float, float], rate: int = RATE) -> float | None:
    """The middle rise of the hits of ``times`` (seconds) inside ``span``: the level of 10 ms from a hit over the 10 ms before it,
    the best place within 20 ms; 30 Hz high-passed mono. None without hits."""
    a, b = max(int((span[0] - 0.05) * rate), 0), min(int((span[1] + 0.05) * rate), len(mono))
    part = sosfilt(butter(2, 30, "highpass", fs=rate, output="sos"), mono[a:b])
    run = np.concatenate(([0.0], np.cumsum(np.square(part, dtype=np.float64))))
    ten, rises = rate // 100, []
    for t in (t for t in times if span[0] <= t < span[1]):
        at = np.arange(int((t - 0.02) * rate) - a, int((t + 0.02) * rate) - a, max(rate // 1000, 1))
        at = at[(at >= ten) & (at + ten < len(run))]
        if len(at):
            rises.append(max(_db((run[i + ten] - run[i]) / ten) - _db((run[i] - run[i - ten]) / ten) for i in at))
    return float(np.median(rises)) if rises else None


def attack(song: Song, drops: list, style: str | None) -> Rule:
    allowed = f"the hits on the beats rise {ATTACK_DB:g} dB or more in 10 ms (released remixes 3.7 to 9.5, about 6 in the middle)"
    got = [v for d, e in drops if (v := hit_rise(song.mono, list(song.kicks), (song.span(d, e).start / RATE, song.span(d, e).stop / RATE))) is not None]
    if not got:
        return Rule("attack", "-", allowed, MISSING, "no hits in a drop")
    return Rule("attack", ", ".join(f"{v:.1f} dB" for v in got), allowed, FAULT if sum(v < ATTACK_DB for v in got) * 2 > len(got) else PASS,
                "what the chain took cannot be told from a finished file alone; this reads what is left")


def judge(x: np.ndarray, *, bpm: float | None = None, drop: float | list | None = None, style: str | None = None, key: tuple[str, set[int]] | None = None,
          stems: Path | None = None, path: str | None = None, ours: bool = False, scored: bool = False,
          kicks: list | None = None) -> tuple[list[Rule], dict]:
    """Every rule on ``x``, and what was found (tempo, drops)."""
    drop = drop or None
    song = Song(x, bpm, drop[0] if isinstance(drop, list) else drop, path, scored, kicks)
    drops = song.drops(drop)
    mix = loud_figures(x)
    top, _ = render_loud.measure(x, RATE, song.bpm)

    peak = float(limiter.true_peak_db(x))
    loud = _told("loudness", style)
    low_ok, high_ok = loud[0]["low"] - 0.5, loud[0]["high"] + 0.5
    ceiling = standards.standard("true_peak")["high"]
    rules = [running_bass(song), drop_lows(song, drops), build(song, drops, ours), builds_differ(song, drops, ours), kick(song, drops, key),
             lead_share(drops, song, stems), attack(song, drops, style), room_before_kick(song, drops, ours), *(_held(name, mix) for name in CALIBRATED),
             Rule("loudness", f"{top:.1f} LUFS" if top is not None else "-", f"{loud[1]} (the loudest 8 bars)",
                  MISSING if top is None else PASS if low_ok <= top <= high_ok else FAULT if ours and top > high_ok else REMARK,
                  (f"a warning: under {loud[0]['low']:g} LUFS, aim at {loud[0]['aim']:g}" if top is not None and top < low_ok else "the standard's wish")
                  if ours else "a wish for our own files; on others only a remark"),
             Rule("true_peak", f"{peak:+.1f} dBTP", f"at most {ceiling:g}", PASS if peak <= ceiling + 0.05 else FAULT if ours else REMARK,
                  "the ceiling for what we make" if ours else "a rule for our own files; on others only a remark")]
    if not ours:                                                       # released remixes go under both: 8.89 against 9, 3.7 against 5
        for r in rules:
            if r.name in ("peaks", "attack", "lead_share") and r.verdict == FAULT:
                r.verdict, r.note = REMARK, "a rule for our own files; on others only a remark"
    found = {"ours": ours, "bpm": round(song.bpm, 2), "bar_one_s": round(song.t0, 3), "drops_s": [round(song.t0 + d * song.bar, 1) for d, _ in drops]}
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
    what = "drops at" if found.get("ours") else "full beat from"                  # of another's song a sung full-beat part is found too
    out = [f"{name}: {found['bpm']:g} BPM, {what} {', '.join(f'{t:g} s' for t in found['drops_s']) or 'none found'}"]
    out += [f"  {r.verdict.upper() if r.verdict == FAULT else r.verdict:12s} {r.name:14s} {r.value}  [allowed: {r.allowed}]" + (f"  {r.note}" if r.note else "") for r in rules]
    faults = [r.name for r in rules if r.verdict == FAULT]
    out.append(f"  {len(faults)} fault(s){': ' + ', '.join(faults) if faults else ''}; {sum(r.verdict == MISSING for r in rules)} not measured; taste: not judged")
    if not found["drops_s"]:                                    # a sheet with three of the owner's points unread never reads as well
        out.append("  drops not found: three points not read (the kick, the build-up, the two build-ups alike); give them with --drop")
    elif len(found["drops_s"]) == 1:
        out.append("  one drop found: the two build-ups are not compared")
    return "\n".join(out + [f"  false alarm: {FALSE_ALARM}"] + [f"  limit: {x}" for x in LIMITS])


def drop_runs(score: dict) -> list[list[dict]]:
    """The sections of each whole drop: neighbouring "drop" sections (a chop drop and the sung drop after it) are one drop; a
    build, a break or a pause between them makes two."""
    runs: list = []
    last: dict = {}
    for s in score.get("sections") or []:
        if s["kind"] == "drop":
            if last.get("kind") == "drop" and s.get("from") == last.get("to"):         # bars left empty between them are a pause
                runs[-1].append(s)
            else:
                runs.append([s])
        last = s
    return runs


def drops_of(score: dict) -> list[float]:
    """Seconds of the drops a score holds: the first section of each run of "drop", and where a build leads to some runs, only
    those (a turn or a sung drop goes on a drop; it is not a new one)."""
    sections = score["sections"]
    runs = [run[0] for run in drop_runs(score)]
    built = [s for s in runs if (i := sections.index(s)) and sections[i - 1]["kind"] == "build"]
    return [round((s["from"] - 1) * 240 / score["bpm"], 2) for s in built or runs]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--original", help="the song it was made from: its key is read for the kick's note")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--drop", type=float, nargs="+", help="seconds of the first drop, or of every drop (then no others are looked for)")
    ap.add_argument("--style")
    ap.add_argument("--score", type=Path, help="the score it was rendered from: its tempo, drops and style, and bar 1 at the start of the file")
    ap.add_argument("--ours", action="store_true", help="the file is one we made: loudness and true peak are rules for it, not remarks")
    ap.add_argument("--stems", type=Path)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    kicks = None
    if a.score:
        from . import bass_line          # deferred: it reads this module

        score = json.loads(a.score.read_text(encoding="utf-8"))
        a.bpm, a.drop, a.style = a.bpm or score["bpm"], a.drop or drops_of(score), a.style or score.get("style")
        kicks = bass_line.kick_seconds(score)
    key = key_of(a.original) if a.original else None
    rules, found = judge(read(a.file), bpm=a.bpm, drop=a.drop, style=a.style, key=key, stems=a.stems, path=a.file, ours=a.ours, scored=bool(a.score),
                          kicks=kicks)
    sys.stdout.write(said(rules, found, Path(a.file).name) + "\n")
    if a.json:
        a.json.write_text(json.dumps({**found, "rules": [asdict(r) for r in rules], "false_alarm": FALSE_ALARM, "limits": LIMITS, "taste": "not judged"}, indent=1))
    return 1 if any(r.verdict == FAULT for r in rules) else 0 if found["drops_s"] else 2          # 2: no fault, but not all read


if __name__ == "__main__":
    raise SystemExit(main())
