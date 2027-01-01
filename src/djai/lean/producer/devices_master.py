"""The master chain (DJAI-683): tilt, mono low end, glue, clipper, true-peak limiter, to a loudness the score names.

The limiter is the repository's (``limiter.smooth_gain`` over ``limiter.peak_envelope``), loudness is ``mastering``'s
BS.1770 integrated measure. The ceiling is the one every finished song of the repository has, -1 dBTP (DJAI-446, DJAI-496,
``booth.engine``). ``mastering.py``'s -6 dBTP belongs to the owner's Mix delivery, whose loudness is a result; a remix has a
loudness to reach, which -6 dBTP would not let it.

**Loudness gives way, not the hits** (DJAI-713). The clipper and the limiter together may take at most ``keep_db`` of the
hits' attack (the median over the drum-like onsets of the loudest stretches, and the median over the loudest of those
onsets; attack is a hit's first 10 ms over the body after it,
``mastering``'s measure) and leave the loudest stretches ``least_crest_db`` of peak over average, both against the mix as it
came in. This is the one place where that is decided: whatever clip or limit depth is passed in, a louder ask stops there and
the report says so. ``keep_db`` 18 and ``least_crest_db`` 0 switch the rule off.

Method: everything before the gain is done once; the gain into the limiter is then found by secant steps on the predicted
loudness (energy per 100 ms times the mean square of the limiter's gain there) and the result is measured again. The limiter
takes at most ``max_limit_db`` off the highest peak: a louder ask is not forced, and ``report`` says so.

Limits: the transients lost to a loud target are not judged here; listen. Loudness is integrated over the whole part given,
so master the whole remix, not a few bars (for a few bars, give the whole mix's ``report["gain_db"]`` as ``fixed_gain_db``; the clipper still
takes its level from the bars it is given).
"""
from __future__ import annotations

import numpy as np

from ..limiter import PEAK_TAPS, peak_envelope, smooth_gain
from ..mastering import HOP_S, _env_1ms, attack_crest_db, find_onsets, hop_energy, integrated_lufs
from .devices_base import Data, Num, Strip, gain, spread
from .devices_dyn import Glue
from .devices_tone import Clip, MidSide, Tilt, Width, _bands

CEILING_DBTP = -1.0
MARGIN_DB = 0.05
NEAR_LU = 0.3
MOST_WINDOWS = 10                   # of 3 s, that the hits are judged on
STRONG_PCT = 70                     # hits this loud or louder among all hits are also judged by themselves


class Master(Strip):
    kind = "master"
    words = "the last chain: tilt, mid/side and width by band, glue, clip and limit to a loudness, never over the true-peak ceiling"
    PARAMS = {
        "lufs": Num(-30, 0, 0, "integrated loudness to reach; 0: leave the loudness as it is, only hold the ceiling"),
        "ceiling_db": Num(-9, -0.1, CEILING_DBTP, "true peak never over this, dBTP"),
        "tilt_db": Num(-4, 4, 0, "brighter when positive"),
        "glue_ratio": Num(1, 4, 1, "1 is off"),
        "glue_threshold_db": Num(-24, 0, -5, "from the mix's own loud level"),
        "mono_below": Num(0, 250, 0, "the low end to the middle, Hz"),
        "width_low": Num(0, 2, 1, "side level under 250 Hz"),
        "width_mid": Num(0, 2, 1, "side level from 250 Hz to 4 kHz"),
        "width_high": Num(0, 2, 1, "side level over 4 kHz"),
        "mid_bands": Data((), "bells on the middle [[hz, db, q], ...]", _bands),
        "side_bands": Data((), "bells on the sides [[hz, db, q], ...]", _bands),
        "clip_db": Num(0, 9, 0, "how far under the mix's own peaks (99.9th percentile) the soft clipper cuts"),
        "max_limit_db": Num(0, 18, 8, "the most the limiter takes off"),
        "keep_db": Num(0, 18, 1.0, "the most attack the hits may lose, dB; 18: no limit"),
        "least_crest_db": Num(0, 18, 9.0, "peak over average of the loudest stretches never under this; 0: no floor"),
        "fixed_gain_db": Num(-40, 60, -40, "use this gain into the limiter instead of searching (-40: search)"),
    }

    def apply(self, x):
        s, rate = self.set, self.rate
        y = x
        sides = {k: s[k] for k in ("width_low", "width_mid", "width_high", "mid_bands", "side_bands")}
        for stage in (Tilt(db=s["tilt_db"]), MidSide(**sides), Width(mono_below=s["mono_below"]),
                      Glue(ratio=s["glue_ratio"], threshold_db=s["glue_threshold_db"])):
            y = stage.apply(y)
        ceiling = s["ceiling_db"]
        top = float(np.abs(y).max())
        if top <= 1e-6:
            self.report = {"reached": False, "said": "silent: nothing to master"}
            return y
        if s["lufs"] == 0 and s["clip_db"] == 0 and s["fixed_gain_db"] == -40:
            env = _envelope(y)
            if 20 * np.log10(env.max() + 1e-12) <= ceiling - MARGIN_DB:
                self.report = {"true_peak_dbtp": round(float(20 * np.log10(env.max() + 1e-12)), 2),
                               "max_limiting_db": 0.0, "said": "under the ceiling as it is"}
                return y
        y = y / top                                             # from here the highest sample is 0 dBFS
        hits = _Hits(x / float(np.abs(x).max()), s["keep_db"], s["least_crest_db"], rate)       # the mix as it came in
        clip_db = s["clip_db"] if s["keep_db"] >= 18 else min(s["clip_db"], 2 * s["keep_db"])
        while clip_db > 0:          # counted from the mix's own peaks: one stray spike must not use up the clipper
            shaved = Clip(relative=True, ceiling_db=-clip_db, knee_db=min(3.0, clip_db)).apply(y)
            if hits.kept(shaved[hits.samples]):
                y = shaved
                break
            clip_db = clip_db / 2 if clip_db > 0.4 else 0.0         # the clipper alone took too much: less of it
        env = _envelope(y)
        energy = hop_energy(y.astype(np.float32), rate)
        loud = integrated_lufs(energy)
        env_top = float(20 * np.log10(env.max() + 1e-12))
        hop = int(round(HOP_S * rate))
        asked, own = s["lufs"], 20 * np.log10(top)              # own: the gain that gives the part its level back
        search = s["fixed_gain_db"] == -40 and asked != 0 and loud is not None
        work_db, correction = ceiling - MARGIN_DB, 0.0
        db, before, held, held_db = None, None, False, 0.0
        judged = hits.samples[hits.samples < len(env)]
        for _ in range(3):                  # predict, write, measure; the measure corrects the next prediction
            work = float(gain(work_db))
            most = work_db + s["max_limit_db"] - env_top        # gain at which the limiter is at its cap

            def at(gain_db: float):
                curve = smooth_gain(env * np.float32(gain(gain_db)), work, rate)
                if not len(energy):
                    return curve, None
                kept = np.square(curve[:len(energy) * hop], dtype=np.float64).reshape(-1, hop).mean(axis=1)
                return curve, integrated_lufs(energy * kept * gain(gain_db) ** 2)

            def held_to(gain_db: float) -> float:
                """The highest gain up to ``gain_db`` at which the hits are kept, judged on their stretches."""
                part, level = y[judged], env[judged]

                def keeps(g: float) -> bool:
                    return hits.kept(part, smooth_gain(level * np.float32(gain(g)), work, rate))

                if not len(level) or keeps(gain_db):            # nothing to judge, or nothing lost
                    return gain_db
                low, high = min(work_db - env_top, gain_db), gain_db        # at ``low`` the limiter does nothing
                for _ in range(7):
                    middle = (low + high) / 2
                    low, high = (middle, high) if keeps(middle) else (low, middle)
                return low

            want = asked + correction
            if search:                  # the least gain that could reach the loudness: limiting only ever takes some back
                first = min(want - loud, most)
            else:
                first = s["fixed_gain_db"] + own if s["fixed_gain_db"] != -40 else min(own, most)
            allowed = held_to(first)
            if allowed < first:                                 # as loud as the hits allow, no louder
                held, held_db = True, max(held_db, first - allowed)
                first = most = allowed
            curve = None
            if search:
                db = min(first if db is None else db, most)
                for _ in range(8):
                    curve, now = at(db)
                    if now is None or abs(now - want) < 0.05 or (db >= most and now < want):
                        break
                    slope = 1.0 if before is None or abs(db - before[0]) < 1e-3 else (now - before[1]) / (db - before[0])
                    before = (db, now)
                    db = min(db + (want - now) / float(np.clip(slope, 0.15, 1.0)), most)
                    curve = None
                if db > first + 1e-6 and (allowed := held_to(db)) < db:        # the search went past what was judged
                    db, held, curve = allowed, True, None
            else:
                db = first
            if curve is None:
                curve, _ = at(db)
            out = (y * (gain(db) * curve)[:, None]).astype(np.float32)
            peak = _true_peak(out)                              # the more careful meter has the last word
            got = integrated_lufs(hop_energy(out, rate))
            over = peak - (ceiling - 0.02)
            short = 0.0 if not search or got is None else asked - got
            if over <= 0 and (abs(short) <= 0.1 or (short > 0 and (db >= most or held))):
                break
            work_db -= max(over, 0.0) + (0.02 if over > 0 else 0.0)
            correction += short
        if over > 0:
            out *= np.float32(gain(-over))
            peak -= over
            got = integrated_lufs(hop_energy(out, rate))
        limiting = max(0.0, env_top + db - work_db)
        reached = asked == 0 or (got is not None and abs(got - asked) <= NEAR_LU)
        lost, crest = hits.cost(y[judged], curve[judged])
        held = held and (not search or not reached)             # a gain that was set counts as held whatever it reached
        if got is None:
            said = "too short or too quiet to measure loudness"
        elif held:
            short_of = f"not the {asked:.1f} asked" if search else f"the gain {held_db:.1f} dB under what was set"
            said = (f"{got:.1f} LUFS, {short_of}: louder would take more than {s['keep_db']:g} dB of the hits' attack or leave "
                    f"under {hits.floor:.1f} dB of peak over average (now {lost:.1f} dB of attack, {crest:.1f} dB). Loudness gives way, "
                    "not the hits")
        elif reached:
            said = f"{got:.1f} LUFS, true peak {peak:.2f} dBTP, limiter {limiting:.1f} dB at most"
        elif limiting >= s["max_limit_db"] - 0.1:
            said = (f"asked {asked:.1f} LUFS, reached {got:.1f}: the limiter is at its {s['max_limit_db']:g} dB. Make the mix "
                    "denser (clip_db, bus compression, less peaky drums) or ask for less")
        else:
            said = f"asked {asked:.1f} LUFS, reached {got:.1f}"
        self.report = {"lufs": None if got is None else round(float(got), 2), "asked_lufs": asked or None, "reached": bool(reached),
                       "true_peak_dbtp": round(float(peak), 2), "ceiling_dbtp": ceiling,
                       "max_limiting_db": round(float(limiting), 2), "gain_db": round(float(db - own), 3), "said": said,
                       "attack_lost_db": round(float(lost), 2), "hits_judged": int(len(hits.onsets)), "peak_over_average_db": round(float(crest), 2),
                       "clip_db": round(float(clip_db), 2), "held_by_the_hits": bool(held), "gain_held_db": round(float(held_db), 2)}
        return out.astype(np.float64)


class _Hits:
    """What the hits of a mix were, so that what is done to it can be judged against them.

    Judged on up to ``MOST_WINDOWS`` of the loudest 3 s stretches, spread over the part (``samples``): the search for the
    gain then runs the limiter over half a minute instead of the whole song. A short or sparse part is judged whole.
    """

    def __init__(self, x: np.ndarray, keep_db: float, least_crest_db: float, rate: int):
        self.keep, self.rate, self.bin = keep_db, rate, max(1, int(round(rate / 1000)))
        env, power = self._bins(x, None)
        window = min(3000, len(env))                                    # 3 s of 1 ms bins
        windows = [(a, a + window) for a in range(0, len(env) - window + 1, max(window // 2, 1))] if window else []
        if windows:
            loud = np.array([power[a:b].mean() for a, b in windows])
            windows = [w for w, p in zip(windows, loud) if p >= np.percentile(loud, 70)]
            windows = [windows[i] for i in np.unique(np.linspace(0, len(windows) - 1, min(len(windows), MOST_WINDOWS)).round().astype(int))]
        onsets = np.array([k for k in find_onsets(env) if k + 121 < len(env)], int)
        bins = np.unique(np.concatenate([np.arange(a, b) for a, b in windows])) if windows else np.arange(len(env))
        inside = onsets[np.isin(onsets, bins) & np.isin(onsets + 121, bins)]
        if len(inside) < 8:                                             # a short or sparse part: judge every hit it has
            bins, inside = np.arange(len(env)), onsets
        self.samples = (bins[:, None] * self.bin + np.arange(self.bin)).ravel()
        self.windows = [(int(np.searchsorted(bins, a)), int(np.searchsorted(bins, a)) + b - a) for a, b in windows]
        self.onsets = np.searchsorted(bins, inside)
        env, power = env[bins], power[bins]
        # the loud hits (kick, snare, clap) are judged by themselves too: a limiter cuts them, and many quiet ones would hide it
        peaks = np.array([env[k:k + 11].max() for k in self.onsets])
        self.strong = peaks >= np.percentile(peaks, STRONG_PCT) if len(peaks) else np.empty(0, bool)
        self.before = attack_crest_db(env, self.onsets) if len(self.onsets) else np.empty(0)
        came = self._crest(env, power)
        # a mix that came in flatter than the floor is not asked to be peakier than it was
        self.floor = min(least_crest_db, came - (keep_db if came < least_crest_db else 0.0))

    def _bins(self, x: np.ndarray, curve: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
        """Peak and mean square of every millisecond, after the limiter's gain ``curve``."""
        n = len(x) // self.bin * self.bin
        env = _env_1ms(x[:n].astype(np.float32), self.rate).astype(np.float64)
        power = np.square(x[:n], dtype=np.float64).mean(axis=1).reshape(-1, self.bin).mean(axis=1)
        if curve is not None:
            g = curve[:n].astype(np.float64).reshape(-1, self.bin)
            env, power = env * g.min(axis=1), power * (g * g).mean(axis=1)
        return env, power

    def _crest(self, env: np.ndarray, power: np.ndarray) -> float:
        got = [20 * np.log10(env[a:b].max() + 1e-12) - 10 * np.log10(power[a:b].mean() + 1e-20) for a, b in self.windows
               if power[a:b].mean() > 1e-12]
        return float(np.median(got)) if got else 0.0

    def cost(self, x: np.ndarray, curve: np.ndarray | None = None) -> tuple[float, float]:
        """``(attack lost by the median hit, peak over average of the loudest stretches)``; ``x`` and ``curve`` are the
        judged ``samples`` only."""
        env, power = self._bins(x, curve)
        if not len(self.onsets):
            return 0.0, self._crest(env, power)
        change = self.before - attack_crest_db(env, self.onsets)
        lost = float(max(np.median(change), np.median(change[self.strong])))
        return lost, self._crest(env, power)

    def kept(self, x: np.ndarray, curve: np.ndarray | None = None) -> bool:
        if self.keep >= 18 and self.floor <= 0:
            return True
        lost, crest = self.cost(x, curve)
        return lost <= self.keep + 0.02 and crest >= self.floor - 0.02


def _envelope(x: np.ndarray, chunk: int = 1 << 18, pad: int = 64) -> np.ndarray:
    """``limiter.peak_envelope`` on every core."""
    def one(a: int) -> np.ndarray:
        lo = max(0, a - pad)
        return peak_envelope(x[lo:min(len(x), a + chunk + pad)])[a - lo:a - lo + min(chunk, len(x) - a)]
    return np.concatenate(spread(one, range(0, len(x), chunk)))


def _true_peak(x: np.ndarray, chunk: int = 1 << 18) -> float:
    """``limiter.true_peak_dbtp`` (the same interpolator) on every core. Each stretch is read with its real neighbours: a
    part cut out and handed to the meter rings at the cut and reads too high."""
    taps = np.arange(-PEAK_TAPS, PEAK_TAPS + 1)
    window = np.kaiser(len(taps) + 2, 6.0)[1:-1]
    kernels = [(np.sinc(taps - offset) * window)[::-1] for offset in (0.0, 0.25, 0.5, 0.75)]
    padded = np.pad(np.asarray(x, np.float64), ((PEAK_TAPS, PEAK_TAPS), (0, 0)))

    def one(a: int) -> float:
        part = padded[a:a + chunk + 2 * PEAK_TAPS]
        return max(float(np.abs(np.convolve(part[:, c], k, "valid")).max()) for c in range(part.shape[1]) for k in kernels)

    return float(20 * np.log10(max(spread(one, range(0, len(x), chunk))) + 1e-12))
