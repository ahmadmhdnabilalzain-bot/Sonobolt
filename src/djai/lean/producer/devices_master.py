"""The master chain (DJAI-683): tilt, mono low end, glue, clipper, true-peak limiter, to a loudness the score names.

The limiter is the repository's (``limiter.smooth_gain`` over ``limiter.peak_envelope``), loudness is ``mastering``'s
BS.1770 integrated measure. The ceiling is the one every finished song of the repository has, -1 dBTP (DJAI-446, DJAI-496,
``booth.engine``). ``mastering.py``'s -6 dBTP belongs to the owner's Mix delivery, whose loudness is a result; a remix has a
loudness to reach, which -6 dBTP would not let it.

**The hits** (DJAI-713). The finished part keeps ``least_crest_db`` (9 dB) of peak over average in its loudest stretches
and ``least_attack_db`` (5 dB) of attack, read as the gate reads it: the level of 10 ms from a kick over the 10 ms before
it. A part that came in under the crest is held within 1 dB of it, one under the attack keeps all it had. Within those two the master goes for the loudness asked, and a
louder ask stops there. What the hits lost from before to after is reported, and said as a warning over 3 dB; ``keep_db``
under 18 makes it a limit too. The clipper takes at most 2 dB while the rule is on. ``least_attack_db`` 0 with
``least_crest_db`` 0 and ``keep_db`` 18 switch it off. Released remixes, read by the lead with the gate, hold 8.9 to 12.6 dB
of peak over average and 3.7 to 9.5 dB of attack.

Method: everything before the gain is done once; the gain into the limiter is then found by secant steps on the predicted
loudness (energy per 100 ms times the mean square of the limiter's gain there) and the result is measured again. The limiter
takes at most ``max_limit_db`` off the highest peak: a louder ask is not forced, and ``report`` says so.

Limits: the transients lost to a loud target are not judged here; listen. Loudness is integrated over the whole part given,
so master the whole remix, not a few bars (for a few bars, give the whole mix's ``report["gain_db"]`` as ``fixed_gain_db``; the clipper still
takes its level from the bars it is given).
"""
from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.signal import butter, sosfilt

from ..limiter import PEAK_TAPS, peak_envelope, smooth_gain
from ..mastering import HOP_S, _env_1ms, hop_energy, integrated_lufs
from . import limits
from .devices_base import PIECE, Data, Num, Strip, gain, spread
from .devices_dyn import Glue
from .devices_tone import Clip, MidSide, Tilt, Width, _bands

CEILING_DBTP = limits.of("true_peak", "high")
MARGIN_DB = 0.05
NEAR_LU = 0.3
MOST_WINDOWS = 10                   # of 3 s, that the hits are judged on
MOST_STAGE_DB = 2.0                 # no one clipper takes more
QUIET_LUFS = -11.0                  # under this the report says so


def _frames(name: str, value) -> np.ndarray:
    frames = np.asarray(value, np.int64)
    if frames.ndim != 1 or (frames < 0).any():
        raise ValueError(f"{name}: a list of frames, none under 0")
    return frames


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
        "keep_db": Num(0, 18, 18, "the most attack the hits may lose, dB; 18: no limit, the loss is only reported"),
        "least_attack_db": Num(0, 18, 5.0, "attack the finished hits never fall under, as the gate reads it; 0: no floor"),
        "least_crest_db": Num(0, 18, 9.0, "peak over average of the loudest stretches never under this; 0: no floor"),
        "hits": Data((), "frames of the kick's, snare's and clap's hits in the part given: the loss reported is theirs; "
                         "the floor stays on the kicks the gate finds", _frames),
        "fixed_gain_db": Num(-40, 60, -40, "use this gain into the limiter instead of searching (-40: search)"),
    }

    pieces = True               # the part stays as it came; its one copy in double precision lives only before the gain

    def _chain(self, x: np.ndarray) -> np.ndarray:
        s = self.set
        sides = {k: s[k] for k in ("width_low", "width_mid", "width_high", "mid_bands", "side_bands")}
        y = x
        for stage in (Tilt(db=s["tilt_db"]), MidSide(**sides), Width(mono_below=s["mono_below"]),
                      Glue(ratio=s["glue_ratio"], threshold_db=s["glue_threshold_db"])):
            y = stage.apply(y)
        return y

    def _before_gain(self, x: np.ndarray) -> dict:
        """All that the gain into the limiter does not touch: the chain, the clipper, the envelope, what the hits were."""
        s, rate = self.set, self.rate
        x = np.asarray(x, np.float64)
        came_in = attack_db(x, s["hits"], rate) if len(s["hits"]) else None          # of the hits named, as they came in
        with ThreadPoolExecutor(1) as beside:                   # what the hits were is read while the chain runs
            reading = beside.submit(lambda part=x: _Hits(part / float(np.abs(part).max()), s["keep_db"], s["least_crest_db"],
                                                         s["least_attack_db"], rate) if np.abs(part).max() > 0 else None)
            y = self._chain(x)
            top = float(np.abs(y).max())
            if top <= 1e-6:
                return {"y": y, "top": top}
            hits = reading.result()                              # as it came in
        if y is x:
            y = y / top                                         # from here the highest sample is 0 dBFS
        else:
            y /= top
        del x
        clip_db = min(s["clip_db"], MOST_STAGE_DB) if hits.ruled else s["clip_db"]
        while clip_db > 0:          # counted from the mix's own peaks: one stray spike must not use up the clipper
            shaved = Clip(relative=True, ceiling_db=-clip_db, knee_db=min(3.0, clip_db)).apply(y)
            if hits.kept(shaved[hits.samples]):
                y = shaved
                break
            clip_db = clip_db / 2 if clip_db > 0.4 else 0.0         # the clipper alone took too much: less of it
        with ThreadPoolExecutor(1) as beside:
            loudness = beside.submit(lambda: hop_energy(y.astype(np.float32), rate))
            env = _envelope(y)
            energy = loudness.result()
        return {"y": y, "top": top, "hits": hits, "clip_db": clip_db, "env": env, "energy": energy,
                "loud": integrated_lufs(energy), "came_in": came_in}

    def apply(self, x):
        s, rate = self.set, self.rate
        ceiling = s["ceiling_db"]
        if s["lufs"] == 0 and s["clip_db"] == 0 and s["fixed_gain_db"] == -40:     # only holding the ceiling
            y = self._chain(np.asarray(x, np.float64))
            if np.abs(y).max() > 1e-6:
                env = _envelope(y)
                if 20 * np.log10(env.max() + 1e-12) <= ceiling - MARGIN_DB:
                    self.report = {"true_peak_dbtp": round(float(20 * np.log10(env.max() + 1e-12)), 2),
                                   "max_limiting_db": 0.0, "said": "under the ceiling as it is"}
                    return y
        key = _part_key(x, rate, {**{k: v for k, v in s.items() if k not in ("fixed_gain_db", "lufs", "hits", "ceiling_db", "max_limit_db")},
                                  "hits": np.asarray(s["hits"], np.int64).tobytes()})
        if _KEPT.get("key") != key:                             # another part, or other settings before the gain
            _KEPT.clear()
            _KEPT.update(self._before_gain(x), key=key)
        top = _KEPT["top"]
        if top <= 1e-6:
            self.report = {"reached": False, "said": "silent: nothing to master"}
            return _KEPT["y"]
        y, hits, clip_db, env, energy, loud = (_KEPT[k] for k in ("y", "hits", "clip_db", "env", "energy", "loud"))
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
            out = np.empty(y.shape, np.float32)                 # a piece at a time: the product is not held in double as well
            for a in range(0, len(y), PIECE):
                out[a:a + PIECE] = y[a:a + PIECE] * (gain(db) * curve[a:a + PIECE])[:, None]
            with ThreadPoolExecutor(1) as beside:
                loudness = beside.submit(lambda: integrated_lufs(hop_energy(out, rate)))
                peak = _true_peak(out)                          # the more careful meter has the last word
                got = loudness.result()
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
        with ThreadPoolExecutor(1) as beside:                   # the named hits' reading beside the judged stretches
            going = beside.submit(attack_db, out, s["hits"], rate) if len(s["hits"]) else None
            attack, crest = hits.cost(y[judged], curve[judged])
        lost = None if attack is None else hits.before - attack
        if going:                                               # the hits the caller names, over the whole part
            came_in, came_out = _KEPT["came_in"], going.result()
            lost = None if came_in is None else came_in - came_out
        held = held and (not search or not reached)             # a gain that was set counts as held whatever it reached
        floor_held = None
        if held:
            spare = {"peak over average": crest - hits.floor, "the attack floor": np.inf if attack is None else attack - hits.attack_floor}
            floor_held = min(spare, key=spare.get)
        if got is None:
            said = "too short or too quiet to measure loudness"
        elif held:
            short_of = f"not the {asked:.1f} asked" if search else f"the gain {held_db:.1f} dB under what was set"
            now = f"{crest:.1f} dB of peak over average" + ("" if attack is None else f", {attack:.1f} dB of attack")
            said = (f"{got:.1f} LUFS, {short_of}: louder would leave under {hits.floor:.1f} dB of peak over average or "
                    f"{hits.attack_floor:.1f} dB of attack (now {now}). Loudness gives way, not the hits")
        elif reached:
            said = f"{got:.1f} LUFS, true peak {peak:.2f} dBTP, limiter {limiting:.1f} dB at most"
        elif limiting >= s["max_limit_db"] - 0.1:
            said = (f"asked {asked:.1f} LUFS, reached {got:.1f}: the limiter is at its {s['max_limit_db']:g} dB. Make the mix "
                    "denser (clip_db, bus compression, less peaky drums) or ask for less")
        else:
            said = f"asked {asked:.1f} LUFS, reached {got:.1f}"
        if lost is not None and lost > warn_lost_db():
            said += f". Warning: the hits lost {lost:.1f} dB of attack in the master"
        if got is not None and asked != 0 and got < min(asked, QUIET_LUFS):
            said += f". Warning: under {QUIET_LUFS:g} LUFS; the bus with the highest peaks needs taming"

        def told(value):
            return None if value is None else round(float(value), 2)

        self.report = {"lufs": told(got), "asked_lufs": asked or None, "reached": bool(reached),
                       "true_peak_dbtp": round(float(peak), 2), "ceiling_dbtp": ceiling,
                       "max_limiting_db": round(float(limiting), 2), "gain_db": round(float(db - own), 3), "said": said,
                       "attack_db": told(attack), "attack_before_db": told(hits.before), "attack_lost_db": told(lost),
                       "attack_lost_on": "the hits named" if len(s["hits"]) else "the kicks",
                       "hits_judged": int(len(hits.kicks)), "peak_over_average_db": round(float(crest), 2),
                       "clip_db": round(float(clip_db), 2), "held_by_the_hits": bool(held), "floor_that_held": floor_held, "gain_held_db": round(float(held_db), 2)}
        return out if x.dtype == np.float32 else out.astype(np.float64)


_KEPT: dict = {}                    # the last part's work before the gain: the level loop asks for the same part again


def _part_key(x: np.ndarray, rate: int, settings: dict) -> str:
    said = hashlib.blake2b(np.ascontiguousarray(x), digest_size=20)
    said.update(f"{x.shape} {x.dtype} {rate} {sorted(settings.items())!r}".encode())
    return said.hexdigest()


def forget() -> None:
    """Let go of the last part's work before the gain: the level loop that asked for it has ended."""
    _KEPT.clear()


def kicks_of(x: np.ndarray, rate: int) -> np.ndarray:
    """The frames where the kicks of ``x`` start, as the gate finds them."""
    from .gate import _rises                        # the gate reads the renderer, which makes these devices

    return (_rises(np.asarray(x, np.float32).mean(axis=1), 120.0) * rate).astype(int) if len(x) >= rate // 2 else np.empty(0, int)


def warn_lost_db() -> float:
    """The attack the master may take before it is said: ``render_loud`` holds what the master may take (it reads this module)."""
    from .render_loud import MOST_ATTACK_LOST_DB

    return MOST_ATTACK_LOST_DB


def attack_db(x: np.ndarray, kicks: np.ndarray, rate: int) -> float | None:
    """The gate's attack of ``x``: the level of 10 ms from a hit over the 10 ms before it, the best place within 20 ms of
    each kick, the middle one of the kicks. None without kicks."""
    if not len(kicks):
        return None
    mono = sosfilt(butter(2, 30, "highpass", fs=rate, output="sos"), x.mean(axis=1))
    run = np.concatenate(([0.0], np.cumsum(np.square(mono, dtype=np.float64))))
    ten = rate // 100
    at = kicks[:, None] + np.arange(-2 * ten, 2 * ten, rate // 1000)[None, :]
    there = (at >= ten) & (at + ten < len(run))
    at = np.clip(at, ten, len(run) - ten - 1)
    after, before = ((run[at + ten] - run[at]) / ten, (run[at] - run[at - ten]) / ten)
    rise = np.where(there, 10 * np.log10(after + 1e-12) - 10 * np.log10(before + 1e-12), -np.inf)
    return float(np.median(rise.max(axis=1)[there.any(axis=1)])) if there.any() else None


class _Hits:
    """What the hits of a mix were, so that what is done to it can be judged against them.

    Judged on up to ``MOST_WINDOWS`` of the loudest 3 s stretches, spread over the part (``samples``): the search for the
    gain then runs the limiter over half a minute instead of the whole song. A short or sparse part is judged whole.
    """

    def __init__(self, x: np.ndarray, keep_db: float, least_crest_db: float, least_attack_db: float, rate: int):
        self.keep, self.rate, self.bin = keep_db, rate, max(1, int(round(rate / 1000)))
        self.ruled = keep_db < 18 or least_crest_db > 0 or least_attack_db > 0
        env, power = self._bins(x, None)
        window = min(3000, len(env))                                    # 3 s of 1 ms bins
        windows = [(a, a + window) for a in range(0, len(env) - window + 1, max(window // 2, 1))] if window else []
        if windows:
            loud = np.array([power[a:b].mean() for a, b in windows])
            windows = [w for w, p in zip(windows, loud) if p >= np.percentile(loud, 70)]
            windows = [windows[i] for i in np.unique(np.linspace(0, len(windows) - 1, min(len(windows), MOST_WINDOWS)).round().astype(int))]
        bins = np.unique(np.concatenate([np.arange(a, b) for a, b in windows])) if windows else np.arange(len(env))
        self.samples = (bins[:, None] * self.bin + np.arange(self.bin)).ravel()
        kicks, near = kicks_of(x, rate), 3 * rate // 100
        judged = np.zeros(len(x), bool)
        judged[self.samples] = True
        inside = kicks[judged[np.clip(kicks - near, 0, len(x) - 1)] & judged[np.clip(kicks + near, 0, len(x) - 1)]] if len(x) else kicks
        if len(inside) < 8:                                             # a short or sparse part: judge every hit it has
            bins, inside = np.arange(len(env)), kicks
            self.samples = (bins[:, None] * self.bin + np.arange(self.bin)).ravel()
        self.windows = [(int(np.searchsorted(bins, a)), int(np.searchsorted(bins, a)) + b - a) for a, b in windows]
        self.kicks = np.searchsorted(self.samples, inside)
        self.before = attack_db(x[self.samples], self.kicks, rate)
        came = self._crest(env[bins], power[bins])
        # a part that came in under a floor is not asked to be peakier or sharper than it was
        self.floor = least_crest_db if came >= least_crest_db else came - 1.0
        if self.before is None or least_attack_db == 0:
            self.attack_floor = 0.0
        else:
            self.attack_floor = min(least_attack_db, self.before)        # what came in under it loses nothing more

    def _bins(self, x: np.ndarray, curve: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
        """Peak and mean square of every millisecond, after the limiter's gain ``curve``."""
        n = len(x) // self.bin * self.bin
        env = _env_1ms(x[:n].astype(np.float32), self.rate).astype(np.float64)
        power, low, mean = np.empty(n // self.bin), np.empty(n // self.bin), np.empty(n // self.bin)
        step = max(1, (1 << 19) // self.bin) * self.bin             # whole bins, a piece at a time
        for a in range(0, n, step):
            b = min(a + step, n)
            here = slice(a // self.bin, b // self.bin)
            power[here] = np.square(x[a:b], dtype=np.float64).mean(axis=1).reshape(-1, self.bin).mean(axis=1)
            if curve is not None:
                g = curve[a:b].astype(np.float64).reshape(-1, self.bin)
                low[here], mean[here] = g.min(axis=1), (g * g).mean(axis=1)
        if curve is not None:
            env, power = env * low, power * mean
        return env, power

    def _crest(self, env: np.ndarray, power: np.ndarray) -> float:
        got = [20 * np.log10(env[a:b].max() + 1e-12) - 10 * np.log10(power[a:b].mean() + 1e-20) for a, b in self.windows
               if power[a:b].mean() > 1e-12]
        return float(np.median(got)) if got else 0.0

    def cost(self, x: np.ndarray, curve: np.ndarray | None = None) -> tuple[float | None, float]:
        """``(attack, peak over average of the loudest stretches)`` of ``x`` after ``curve``; ``x`` and ``curve`` are the
        judged ``samples`` only."""
        after = x if curve is None else x * curve[:, None]
        return attack_db(after, self.kicks, self.rate), self._crest(*self._bins(x, curve))

    def kept(self, x: np.ndarray, curve: np.ndarray | None = None) -> bool:
        if not self.ruled:
            return True
        attack, crest = self.cost(x, curve)
        if crest < self.floor - 0.02:
            return False
        return attack is None or (attack >= self.attack_floor - 0.02 and self.before - attack <= self.keep + 0.02)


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
    def one(a: int) -> float:
        # the stretch with its neighbours, silence beyond the ends: made for each, the whole part is never held in double
        part = np.asarray(x[max(a - PEAK_TAPS, 0):a + chunk + PEAK_TAPS], np.float64)
        short = max(PEAK_TAPS - a, 0), max(a + chunk + PEAK_TAPS - len(x), 0)
        if any(short):
            part = np.pad(part, (short, (0, 0)))
        return max(float(np.abs(np.convolve(part[:, c], k, "valid")).max()) for c in range(part.shape[1]) for k in kernels)

    return float(20 * np.log10(max(spread(one, range(0, len(x), chunk))) + 1e-12))
