"""Tone and colour strips: parametric EQ, saturation, soft clipper, stereo width (DJAI-683).

EQ is the ``daw``'s RBJ biquads (causal). Saturation and the clipper are curves worked out at four times the rate, and only
what the curve adds is brought back down, so a sound that the curve does not touch comes through bit for bit. Width moves
only the side signal, split without phase shift.

Limits: textbook forms, measured on test signals for doing what is written; how they sound is not judged.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from ..daw.devices import rbj
from ..generative.compose.polish import saturate
from .devices_base import Choice, Data, Num, Strip, block_peaks, gain, low_band, oversampled, peak_db
from .devices_hits import Hits


def _bands(name: str, value) -> list:
    out = []
    for band in value:
        if not (isinstance(band, (list, tuple)) and len(band) in (2, 3)):
            raise ValueError(f"{name}: each band is [hz, db] or [hz, db, q]")
        hz, db, q = (*band, 1.0)[:3]
        out.append((Num(20, 20000, 1000).check(f"{name} hz", hz), Num(-24, 18, 0).check(f"{name} db", db),
                    Num(0.1, 18, 1).check(f"{name} q", q)))
    return out


class EQ(Strip):
    kind = "eq"
    words = "parametric EQ: low and high cut, two shelves and any number of bell bands"
    PARAMS = {
        "highpass": Num(0, 2000, 0, "cut below this frequency, Hz; 0 is off (-3 dB at the frequency)"),
        "highpass_slope": Choice((12, 24), 12, "dB an octave"),
        "lowpass": Num(0, 20000, 0, "cut above this frequency, Hz; 0 is off"),
        "lowpass_slope": Choice((12, 24), 12, "dB an octave"),
        "low_shelf_hz": Num(20, 2000, 120, "where the low shelf has half its gain"),
        "low_shelf_db": Num(-24, 18, 0),
        "high_shelf_hz": Num(1000, 18000, 8000, "where the high shelf has half its gain"),
        "high_shelf_db": Num(-24, 18, 0),
        "bands": Data((), "bell bands [[hz, db, q], ...]", _bands),
    }

    def sections(self) -> np.ndarray | None:
        s, rows = self.set, []
        for mode, hz, slope in (("hp", s["highpass"], s["highpass_slope"]), ("lp", s["lowpass"], s["lowpass_slope"])):
            if hz > 0:
                for q in ((0.7071,) if slope == 12 else (0.5412, 1.3066)):
                    rows.append(rbj(mode, hz, q, 0.0, self.rate))
        for mode, name in (("lowshelf", "low_shelf"), ("highshelf", "high_shelf")):
            if s[f"{name}_db"] != 0:
                rows.append(rbj(mode, s[f"{name}_hz"], 0.7071, s[f"{name}_db"], self.rate))
        rows += [rbj("bell", hz, q, db, self.rate) for hz, db, q in s["bands"] if db != 0]
        return np.stack(rows) if rows else None

    def apply(self, x):
        sos = self.sections()
        return x if sos is None else sosfilt(sos, x, axis=0)


class Tilt(EQ):
    kind = "tilt"
    words = "one knob for dark to bright: highs up and lows down by half of it each, or the other way"
    PARAMS = {"db": Num(-6, 6, 0, "brighter when positive"), "hz": Num(200, 5000, 900, "the pivot")}

    def sections(self):
        db, hz = self.set["db"], self.set["hz"]
        if db == 0:
            return None
        return np.stack((rbj("lowshelf", hz, 0.5, -db / 2, self.rate), rbj("highshelf", hz, 0.5, db / 2, self.rate)))


class Saturation(Strip):
    kind = "saturation"
    words = "tape or tube colour: rounds peaks and adds harmonics; quiet sound keeps its level"
    PARAMS = {
        "drive_db": Num(0, 24, 0, "0 is clean; 6 is warm; 12 is dirty"),
        "bias": Num(0, 0.6, 0, "0: odd harmonics only; more adds even ones (tube)"),
        "mix": Num(0, 1, 1, "share of the coloured sound"),
        "output_db": Num(-18, 18, 0),
        "relative": Choice((True, False), True, "drive counted from the part's own peaks, not from full scale"),
    }

    def apply(self, x):
        s = self.set
        k, bias, mix = float(gain(s["drive_db"])) - 1.0, s["bias"], s["mix"]
        y = x
        if k > 0 and mix > 0:
            ref = 1.0
            if s["relative"]:
                own = peak_db(block_peaks(x))
                ref = float(gain(own)) if own > -100 else 1.0
            if bias > 0:
                rest = np.tanh(k * bias)
                def curve(u):
                    return (np.tanh(k * (u + bias)) - rest) / (k * (1 - rest ** 2))
            else:
                def curve(u):
                    return saturate(u, k)
            added = oversampled(x / ref, curve) * ref
            if bias > 0:            # a lopsided curve leaves a standing offset
                added = sosfilt(butter(1, 10, "high", fs=self.rate, output="sos"), added, axis=0)
            y = x + mix * added
        return y * float(gain(s["output_db"])) if s["output_db"] != 0 else y


class Clip(Strip):
    kind = "clip"
    words = ("soft clipper: shaves the highest peaks so that a part can be louder, and no deeper than its hits bear: the ceiling "
             "asked for is raised until they lose at most keep_db of attack")
    PARAMS = {
        "drive_db": Num(0, 18, 0, "gain into the clipper"),
        "ceiling_db": Num(-36, 6, 0, "the level nothing goes past, dBFS (6 with drive 0: off)"),
        "knee_db": Num(0, 12, 3, "how far under the ceiling the bending starts"),
        "relative": Choice((True, False), False, "ceiling counted from the part's own peaks, not from full scale"),
        "keep_db": Num(0, 18, 1.0, "the most attack the part's hits may lose, dB; 18: cut exactly as asked"),
    }

    def apply(self, x):
        s = self.set
        y = x * float(gain(s["drive_db"])) if s["drive_db"] != 0 else x
        peaks = block_peaks(y)
        own = peak_db(peaks) if s["relative"] else 0.0
        top, peak = float(gain(s["ceiling_db"] + own)), float(np.abs(y).max())
        self.report = {"peak_in_db": round(20 * np.log10(peak + 1e-12), 2)}
        if peak <= top * float(gain(-s["knee_db"])) * 0.98:
            return y
        if s["keep_db"] < 18:
            top = self._borne(y, top, peak)
        return self._cut(y, top, peak)

    def _borne(self, y: np.ndarray, top: float, peak: float) -> float:
        """The ceiling asked for, or the lowest one above it at which the hits keep their attack."""
        keep = self.set["keep_db"]
        hits = Hits(y / peak, keep, 0.0, self.rate)
        if len(hits.onsets) < 8:                                    # no hits to speak of: a held part, a voice line
            return top
        part = y[hits.samples]

        def lost(ceiling: float) -> float:
            return hits.cost(self._cut(part, ceiling, peak) / peak)[0]

        cost = lost(top)
        if cost <= keep + 0.02:
            return top
        low, high = 20 * np.log10(top), 20 * np.log10(peak) + self.set["knee_db"]      # at ``high`` nothing is bent
        for _ in range(7):
            middle = (low + high) / 2
            low, high = (low, middle) if lost(float(gain(middle))) <= keep + 0.02 else (middle, high)
        asked = 20 * np.log10(top) - (peak_db(block_peaks(y)) if self.set["relative"] else 0.0)
        cut = asked + high - 20 * np.log10(top)
        self.report.update(asked_ceiling_db=round(float(asked), 2), ceiling_db=round(float(cut), 2),
                           said=f"cut at {cut:.1f} dB, not the {asked:.1f} asked: deeper would take more than {keep:g} dB of the "
                                "hits' attack")
        return float(gain(high))

    def _cut(self, y: np.ndarray, top: float, peak: float) -> np.ndarray:
        """``y`` with nothing past ``top``, bending from ``knee_db`` under it."""
        knee = top * float(gain(-self.set["knee_db"]))
        if peak <= knee * 0.98:
            return y

        def curve(u):
            size = np.abs(u)
            if top > knee:
                bent = knee + (top - knee) * np.tanh((size - knee) / (top - knee))
            else:
                bent = np.full_like(size, top)
            return np.where(size > knee, np.sign(u) * bent, u)

        # the way down from four times the rate can ripple past the ceiling by a few tenths of a dB: hold it
        return np.clip(y + oversampled(y, curve, over=knee), -top, top)


class Width(Strip):
    kind = "width"
    words = "stereo width by band, with a mono low end; works on the side signal, so mono stays as it was"
    PARAMS = {
        "width": Num(0, 2, 1, "side level: 0 mono, 1 as it is, 2 twice as wide"),
        "mono_below": Num(0, 500, 0, "everything under this frequency to the middle, Hz"),
        "high_hz": Num(1000, 16000, 4000, "where the high band starts"),
        "high_width": Num(0, 2, 1, "extra width of the high band only"),
    }

    def apply(self, x):
        s = self.set
        if s["width"] == 1 and s["mono_below"] == 0 and s["high_width"] == 1:
            return x
        side = (x[:, 0] - x[:, 1]) / 2
        if not np.any(side):
            return x
        new = side - low_band(side, s["mono_below"], self.rate) if s["mono_below"] > 0 else side.copy()
        new *= s["width"]
        if s["high_width"] != 1:
            new += (s["high_width"] - 1) * (new - low_band(new, s["high_hz"], self.rate))
        move = new - side
        return x + np.stack((move, -move), axis=1)


class MidSide(Strip):
    kind = "midside"
    words = "the middle and the sides apart: an EQ for each, and the width of lows, middle and highs each on its own"
    PARAMS = {
        "mid_bands": Data((), "bells on the middle [[hz, db, q], ...]", _bands),
        "side_bands": Data((), "bells on the sides [[hz, db, q], ...]", _bands),
        "low_hz": Num(60, 1000, 250, "where the low band of the width ends"),
        "high_hz": Num(1000, 12000, 4000, "where the high band begins"),
        "width_low": Num(0, 2, 1, "0 mono, 1 as it is"),
        "width_mid": Num(0, 2, 1),
        "width_high": Num(0, 2, 1),
    }

    def apply(self, x):
        s = self.set
        mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
        new_mid, new_side = mid, side
        for bands, which in ((s["mid_bands"], "mid"), (s["side_bands"], "side")):
            rows = [rbj("bell", hz, q, db, self.rate) for hz, db, q in bands if db != 0]
            if rows and which == "mid":
                new_mid = sosfilt(np.stack(rows), mid)
            elif rows:
                new_side = sosfilt(np.stack(rows), side)
        widths = (s["width_low"], s["width_mid"], s["width_high"])
        if widths != (1, 1, 1) and np.any(new_side):
            low = low_band(new_side, s["low_hz"], self.rate)
            high = new_side - low_band(new_side, s["high_hz"], self.rate)
            new_side = new_side + (widths[0] - 1) * low + (widths[1] - 1) * (new_side - low - high) + (widths[2] - 1) * high
        if new_mid is mid and new_side is side:
            return x
        dm, ds = new_mid - mid, new_side - side
        return x + np.stack((dm + ds, dm - ds), axis=1)
