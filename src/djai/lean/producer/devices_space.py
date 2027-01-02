"""Space strips: chorus, doubler, room, hall and plate reverbs, tempo echo (DJAI-683).

The rooms are the booth's (``booth/fx_reverb.impulse``: fading noise, the same every time; ``decay`` is the seconds until
60 dB down). The echo is the ``daw``'s ``TempoDelay``. What is added here: a plain interface, a share of the effect
(``mix``: 1 is the effect alone, for a return; 0 changes nothing), and the echo that gets out of the way of its source.

A reverb or an echo rings after the part ends: ``tail_s`` says for how long. Pad the input with that much silence to keep
the tail.

Limits: textbook rooms and voices, measured on test signals for doing what is written; how they sound is not judged.
"""
from __future__ import annotations

import os

import numpy as np
from scipy.signal import butter, oaconvolve, sosfilt

from ..booth.fx_reverb import impulse
from ..daw.devices import TempoDelay
from ..daw.timeline import TempoMap
from .devices_base import PIECE, RING_S, Choice, Num, Strip, block_peaks, follow, gain, loud_db, per_frame, sounding, spread


def _blend(x: np.ndarray, wet: np.ndarray, mix: float) -> np.ndarray:
    return wet if mix == 1 else x + mix * (wet - x)


class Chorus(Strip):
    kind = "chorus"
    words = "two slowly drifting copies on each side: wider and softer; for pads, keys and backing voices"
    PARAMS = {
        "mix": Num(0, 1, 0, "0 is off; 0.5 is a clear chorus; 1 the most"),
        "rate_hz": Num(0.05, 8, 0.7, "how fast it drifts"),
        "depth_ms": Num(0, 10, 2.5, "how far it drifts"),
        "delay_ms": Num(5, 40, 14, "how late the copies are"),
    }

    def voices(self, x: np.ndarray) -> np.ndarray:
        s, rate = self.set, self.rate
        n = len(x)
        t = np.arange(n) / rate
        frames = np.arange(n, dtype=np.float64)
        out = np.zeros_like(x)
        for side in (0, 1):
            for base, phase in ((1.0, 0.0), (1.37, 2.1)):           # two voices, not in step, other ones left and right
                delay = (s["delay_ms"] * base + s["depth_ms"] * np.sin(2 * np.pi * s["rate_hz"] * t + phase + 1.6 * side))
                out[:, side] += 0.5 * np.interp(frames - np.maximum(delay, 0.1) * rate / 1000, frames, x[:, side], left=0.0)
        return out

    def apply(self, x):
        wet = 0.5 * self.set["mix"]
        if wet == 0:
            return x
        return x * (1 - wet) + self.voices(x) * wet


class Doubler(Strip):
    kind = "doubler"
    words = "a second take that was never sung: a short different delay left and right, slightly drifting"
    PARAMS = {
        "mix": Num(0, 1, 0, "how loud the doubles are next to the part; 0 is off"),
        "left_ms": Num(5, 60, 17),
        "right_ms": Num(5, 60, 29),
        "drift_ms": Num(0, 4, 0.8, "how much the delays wander"),
    }

    def apply(self, x):
        s, rate = self.set, self.rate
        if s["mix"] == 0:
            return x
        n = len(x)
        frames, t = np.arange(n, dtype=np.float64), np.arange(n) / rate
        mono = x.mean(axis=1)
        twin = np.empty_like(x)
        for side, (base, hz) in enumerate(((s["left_ms"], 0.31), (s["right_ms"], 0.43))):
            delay = base + s["drift_ms"] * np.sin(2 * np.pi * hz * t + 2.4 * side)
            twin[:, side] = np.interp(frames - delay * rate / 1000, frames, mono, left=0.0)
        return x + s["mix"] * twin


ROOMS = {"room": ("hall", 0.6, 6.0), "hall": ("hall", 2.4, 24.0), "plate": ("plate", 1.6, 10.0)}   # impulse, decay, predelay


class Reverb(Strip):
    kind = "reverb"
    words = "a room, a hall or a plate; on a return use mix 1, on a part a small mix"
    PARAMS = {
        "space": Choice(tuple(ROOMS), "room", "short room, long hall, bright plate"),
        "decay_s": Num(0, 8, 0, "seconds until 60 dB down; 0: as the space has it (room 0.6, hall 2.4, plate 1.6)"),
        "predelay_ms": Num(-1, 200, -1, "the gap before the room answers; -1: as the space has it (6, 24, 10)"),
        "low_hz": Num(20, 2000, 250, "nothing under this goes into the room"),
        "high_hz": Num(1000, 18000, 9000, "the top of the room"),
        "level_db": Num(-40, 18, 0, "gain of the room"),
        "mix": Num(0, 1, 1, "share of the room against the dry sound"),
    }
    pieces = True

    def apply(self, x):
        s, rate = self.set, self.rate
        if s["mix"] == 0:
            return x
        kind, decay, predelay = ROOMS[s["space"]]
        decay = s["decay_s"] or decay
        predelay = predelay if s["predelay_ms"] < 0 else s["predelay_ms"]
        room = impulse(kind, decay, rate)
        pre = int(round(predelay * rate / 1000))
        self.tail_s = (len(room) + pre) / rate
        out = np.zeros_like(x)
        if (span := sounding(x)) is None:
            return out
        # piece by piece and only as far as the part and the room's ring reach: the send keeps its filter's state, and each
        # piece of the room is read from the send frames that reach into it
        start, end = span[0], min(len(x), span[1] + pre + len(room) + int(RING_S * rate))
        sos = butter(2, [s["low_hz"], min(s["high_hz"], 0.45 * rate)], "band", fs=rate, output="sos")
        state = np.zeros((len(sos), 2, 2))
        send, read = np.zeros((len(room) - 1 + pre, 2)), start       # from frame ``start - pre - len(room) + 1`` on
        level = float(gain(s["level_db"]))

        def answer(job: tuple) -> None:                              # a piece of the room, from the send that reaches it
            a, b, reaching = job
            wet = oaconvolve(reaching, room, mode="valid", axes=0)
            wet *= level
            out[a:b] = _blend(x[a:b].astype(np.float64), wet, s["mix"])

        waiting, most = [], min(2, os.cpu_count() or 1)               # two at a time: each holds its own piece of answer
        for a in range(start, end, PIECE):
            b = min(a + PIECE, end)
            if b - pre > read:
                new, state = sosfilt(sos, x[read:b - pre].astype(np.float64), axis=0, zi=state)
                send, read = np.concatenate((send, new)), b - pre
            waiting.append((a, b, send[:b - a + len(room) - 1]))
            send = send[b - a:]
            if len(waiting) == most or b == end:      # the filter goes in order, the pieces of the room side by side
                spread(answer, waiting)
                waiting = []
        return out


class Echo(Strip):
    kind = "echo"
    words = "tempo echo: repeats on the beat, ping-pong, filtered, quiet while the source plays and up in its gaps"
    PARAMS = {
        "bpm": Num(40, 220, 120),
        "beats": Num(0.0625, 4, 0.75, "time between repeats: 0.75 is a dotted eighth, 0.5 an eighth"),
        "feedback": Num(0, 0.95, 0.35, "how much of each repeat comes again"),
        "pingpong": Choice((True, False), False, "repeats cross from side to side"),
        "low_hz": Num(0, 4000, 300, "repeats keep nothing under this; 0: everything"),
        "high_hz": Num(0, 18000, 6000, "repeats keep nothing over this; 0: everything"),
        "duck_db": Num(0, 30, 0, "the repeats go down this much while the source plays"),
        "level_db": Num(-40, 12, 0, "gain of the repeats"),
        "mix": Num(0, 1, 1, "share of the repeats against the dry sound"),
    }

    def apply(self, x):
        s, rate = self.set, self.rate
        if s["mix"] == 0:
            return x
        seconds = s["beats"] * 60.0 / s["bpm"]
        repeats = 1 if s["feedback"] <= 0.001 else int(np.ceil(np.log(0.001) / np.log(s["feedback"]))) + 1
        self.tail_s = min(seconds * repeats, 30.0)
        delay = TempoDelay(s["beats"], s["feedback"], s["level_db"], hp_hz=s["low_hz"] or None, lp_hz=s["high_hz"] or None,
                           pingpong=s["pingpong"], max_delay_s=seconds + 0.1)
        delay.bind(TempoMap([0.0, 60.0 / s["bpm"]]), rate)
        wet = delay.process(x, 0)
        if s["duck_db"] > 0:
            peaks = block_peaks(x)
            busy = np.clip((20 * np.log10(peaks + 1e-9) - (loud_db(peaks) - 24)) / 12, 0, 1)    # full from -12 under loud
            db = -s["duck_db"] * follow(busy, 10, 180, rate)
            wet = wet * gain(per_frame(db, len(x)))[:, None]
        return _blend(x, wet, s["mix"])
