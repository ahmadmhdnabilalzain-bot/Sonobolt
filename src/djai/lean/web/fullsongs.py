""""Full songs" preset (DJAI-064 preset 2): whole songs joined end to start.

Deck rules (``full_song_deck``), every bar index on the prepared timeline of
``cli.build_deck(last=True, outro=False)`` with the analysis cue forced to song bar 0
(8 generated intro bars, then the whole song from its first downbeat):

* **First song** plays from its own first downbeat: the generated intro is removed
  (``strip_generated_intro``). Audio before the first downbeat (usually silence or
  a fade-in tail < 1 bar) is not played; its length and level are recorded.
* **Last song** plays to its own end (partial last bar kept, padded with <= 1 beat of
  silence to a whole beat count so it reads the song's tempo; no outro, no ride).
* **Incoming songs** enter on their **own intro** when its first ``OWN_BARS`` bars are
  clean -- vocal stem <= ``VOCAL_SILENT_REL_DB`` re the song's loud singing in every
  bar (the clean-donor rule of ``intro.select_donor``) and no near-silent bar -- the
  generated intro is removed and those bars play under the outgoing song. Under a
  key clash (``mix.key_rule``) the intro's harmonic stems are handed to the mixer as
  ``deck.intro_other`` so the overlap is drums + bass, as for a generated bed.
  Otherwise the generated 8-bar intro leads into song bar 0.
* **Outgoing songs** end on their **own ending**: the last bar is the last complete
  bar before the fade tail (bars > ``END_FLOOR_DB`` under the song's median bar level
  are dropped, ``song_end_cut_bar``). If the last ``OWN_BARS`` bars are clean (vocal
  stem silent) they *are* the overlap (real outro, no loop); else the song is cut
  before its fade (bars > ``GEN_END_FLOOR_DB`` under the median dropped: the loop
  takes its level from the last 2 bars) and the generated 8-bar outro
  (``mix.add_outro``) follows; the next intro plays under it. The meet tempo is held across the overlap only.
* **Generated outro level** (``lift_generated_outro``): the loop is raised (gain
  only, peak-capped, <= ``OUTRO_LIFT_MAX_DB``) to ``OUTRO_BELOW_DB`` under the song's
  last bars, so a quiet loop + a quiet own intro do not dip the overlap.
* **Ending fader ride** (``ending_ride_db``): song endings are often quieter than the
  song (fade-outs, sparse outros) -- the seam then steps up into the next song
  (+2.7 LU measured at 19 -> 04). Over the last ``RIDE_BARS`` bars before the end the
  channel fader is pushed up toward the song's median bar level (minus
  ``RIDE_TOLERANCE_DB``): at most ``RIDE_MAX_DB`` (+ the revise loop's
  ``end_ride_db``, total <= ``RIDE_ABS_MAX_DB``), moving <= ``RIDE_RATE_DB_PER_BAR``
  per bar and never pushing a bar's peak over the song's own peak (so the per-song
  peak trim is unchanged). A gain curve only: no compression, no limiting.

Revise loop (``render_full_songs(revise=N)``): ``revise_loop.revise_render`` with this
deck builder; a ``seam_level_step`` where the incoming song is louder raises the
outgoing song's ending ride (``end_ride_db``, build override) instead of trimming
the whole incoming song down; ``intro_gain_db`` on an own-intro deck is a fader ride
on those intro bars (easing back to unity across the last intro bar).

Limits: vocal silence is a stem-level threshold (separation leakage counts as
"vocal"); the ride targets the song's own median level, not the next song's.
"""
from __future__ import annotations

import argparse
import copy
import json
import threading
from pathlib import Path

import numpy as np

OWN_BARS = 8                 # own intro / own outro length that can carry an 8-bar overlap
VOCAL_SILENT_REL_DB = -30.0  # vocal-stem bar RMS re the song's loud singing: "silent"
OWN_INTRO_MIN_REL_DB = -30.0 # no own-intro bar this far under the song's median bar (dead air)
END_FLOOR_DB = -12.0         # trailing bars this far under the median are the fade tail (dropped)
GEN_END_FLOOR_DB = -6.0      # ... before a generated outro (a loop must not start inside a fade)
RIDE_BARS = 16               # ending region the fader ride may act on
RIDE_LEAD_BARS = 4           # the fader starts moving this many bars before the region
RIDE_MAX_DB = 4.0
RIDE_ABS_MAX_DB = 6.0
RIDE_RATE_DB_PER_BAR = 1.0
RIDE_TOLERANCE_DB = 1.0
RIDE_PEAK_MARGIN_DB = 0.5
END_RIDE_STEP_DB = 3.0       # revise: most the ending ride is raised per round
OUTRO_BELOW_DB = 1.0         # generated outro bed this far under the song's last bars
OUTRO_LIFT_MAX_DB = 6.0
HARMONIC_SKIP = ("drums", "bass", "vocals")

_PATCH_LOCK = threading.RLock()


class _patched:
    """Temporarily replace module attributes (the engine runs in one worker thread;
    the lock keeps two adapters from interleaving)."""

    def __init__(self, mod, **attrs):
        self.mod, self.attrs, self.saved = mod, attrs, {}

    def __enter__(self):
        _PATCH_LOCK.acquire()
        for k, v in self.attrs.items():
            self.saved[k] = getattr(self.mod, k)
            setattr(self.mod, k, v)
        return self

    def __exit__(self, *exc):
        for k, v in self.saved.items():
            setattr(self.mod, k, v)
        _PATCH_LOCK.release()
        return False


# ---------------------------------------------------------------- measures

def _db_pow(p) -> float:
    return float(10 * np.log10(float(p) + 1e-12))


def bar_levels_db(x, bars: list[int], a: int, b: int) -> np.ndarray:
    """RMS dB of bars a..b-1 (bar k = frames [bars[k], bars[k+1]))."""
    out = []
    for k in range(a, b):
        seg = np.asarray(x[bars[k]:bars[k + 1]], dtype=np.float64)
        out.append(_db_pow(np.mean(seg * seg)) if seg.size else -120.0)
    return np.asarray(out)


def bar_peaks_db(x, bars: list[int], a: int, b: int) -> np.ndarray:
    out = []
    for k in range(a, b):
        seg = np.asarray(x[bars[k]:bars[k + 1]])
        out.append(20 * np.log10(float(np.abs(seg).max()) + 1e-12) if seg.size else -120.0)
    return np.asarray(out)


def singing_ref_db(vocals, bars: list[int], a: int, b: int) -> float:
    """The song's loud singing: 90th percentile of the vocal stem's bar levels."""
    v = bar_levels_db(vocals, bars, a, b)
    v = v[v > -90]
    return float(np.percentile(v, 90)) if v.size else -120.0


def vocal_silent(vocals, bars: list[int], a: int, b: int, sing_db: float) -> bool:
    """Every bar a..b-1 has the vocal stem <= ``VOCAL_SILENT_REL_DB`` re the singing."""
    if a < 0 or b > len(bars) - 1 or b <= a:
        return False
    return bool(np.all(bar_levels_db(vocals, bars, a, b) <= sing_db + VOCAL_SILENT_REL_DB))


def song_end_cut_bar(bar_frames: list[int], mix, *, first_body_bar: int = 8, silence_db: float = -20.0,
                     min_body_bars: int = 16) -> int:
    """Prepared bar index where a full song's played part ends: the last complete bar
    of the song, moved back over trailing bars that are more than ``-silence_db`` dB
    below the song's median bar level (silence / the tail of a fade-out), never
    before ``first_body_bar + min_body_bars``."""
    bars = list(bar_frames)
    lens = np.diff(bars)
    body = lens[first_body_bar:] if len(lens) > first_body_bar else lens
    nominal = float(np.median(body)) if len(body) else 0.0
    k = len(bars) - 1
    if k > 0 and nominal and lens[-1] < 0.98 * nominal:     # partial final bar (song's real ending)
        k -= 1
    k = min(k, len(bars) - 1)

    def bar_db(i):
        seg = np.asarray(mix[bars[i - 1]:bars[i]], dtype=np.float64)
        return 10 * np.log10(np.mean(seg * seg) + 1e-12) if len(seg) else -120.0
    levels = [bar_db(i) for i in range(first_body_bar + 1, k + 1)]
    if not levels:
        return k
    ref = float(np.median(levels))
    floor = first_body_bar + min_body_bars
    while k > floor and bar_db(k) < ref + silence_db:
        k -= 1
    return k


# ---------------------------------------------------------------- ending fader ride

def ending_ride_db(levels_db, peaks_db, *, ref_db: float, peak_ceiling_db: float,
                   extra_db: float = 0.0, lead: int = RIDE_LEAD_BARS) -> np.ndarray:
    """Per-bar fader gain (dB, >= 0) over an ending region.

    ``levels_db``/``peaks_db``: the region's bars, the first ``lead`` of which only
    carry the fader's approach. Target: ``ref_db + extra_db - RIDE_TOLERANCE_DB``
    on a 3-bar power-smoothed level; the fader only goes up (a running maximum),
    moves at most ``RIDE_RATE_DB_PER_BAR`` per bar (it starts early to arrive in
    time), stays <= ``RIDE_MAX_DB + extra_db`` (<= ``RIDE_ABS_MAX_DB``) and keeps
    every bar's peak <= ``peak_ceiling_db``."""
    lv = np.asarray(levels_db, np.float64)
    pk = np.asarray(peaks_db, np.float64)
    n = len(lv)
    if n == 0:
        return np.zeros(0)
    p = 10 ** (lv / 10)
    sm = np.array([_db_pow(np.mean(p[max(0, k - 1):k + 2])) for k in range(n)])
    cap = float(min(RIDE_ABS_MAX_DB, RIDE_MAX_DB + max(0.0, extra_db)))
    need = np.clip(ref_db + extra_db - RIDE_TOLERANCE_DB - sm, 0.0, cap)
    need[:min(lead, n)] = 0.0
    g = np.maximum.accumulate(need)
    for k in range(n - 2, -1, -1):              # start moving early enough
        g[k] = max(g[k], g[k + 1] - RIDE_RATE_DB_PER_BAR)
    g = np.minimum(g, np.maximum(0.0, peak_ceiling_db - pk))
    prev = 0.0
    for k in range(n):                          # rate limit up from 0 (and after peak caps)
        g[k] = min(g[k], prev + RIDE_RATE_DB_PER_BAR)
        prev = g[k]
    for k in range(n - 2, -1, -1):
        g[k] = min(g[k], g[k + 1] + RIDE_RATE_DB_PER_BAR)
    return np.round(g, 3)


def apply_bar_gain(deck, start_bar: int, gains_db, *, hold: bool = True) -> None:
    """Gain curve on deck.mix and deck.vocals: 0 dB at ``bars[start_bar]``, reaching
    ``gains_db[k]`` at the end of bar ``start_bar + k`` (linear in amplitude within a
    bar); held after the last bar (``hold``) or back to 0 dB."""
    bars = deck.bar_frames
    g = np.asarray(gains_db, np.float64)
    if not g.size or not np.any(g > 0):
        return
    a = bars[start_bar]
    knots_f = [a] + [bars[min(len(bars) - 1, start_bar + k + 1)] for k in range(len(g))]
    knots_g = [1.0] + list(10 ** (g / 20))
    end = len(deck.mix) if hold else knots_f[-1]
    f = np.arange(a, end)
    curve = np.interp(f, knots_f, knots_g).astype(np.float32)
    for attr in ("mix", "vocals"):
        x = np.array(getattr(deck, attr), dtype=np.float32, copy=True)
        x[a:end] *= curve[:, None] if x.ndim == 2 else curve
        setattr(deck, attr, x)


def ride_ending(deck, end_bar: int, *, body_from: int, extra_db: float = 0.0) -> dict:
    """Fader ride over the ``RIDE_BARS`` bars before ``end_bar`` (see module doc)."""
    bars = deck.bar_frames
    r0 = max(body_from, end_bar - RIDE_BARS - RIDE_LEAD_BARS)
    if end_bar - r0 <= RIDE_LEAD_BARS:
        return {"applied": False, "reason": "song too short for an ending ride"}
    levels = bar_levels_db(deck.mix, bars, body_from, end_bar)
    ref = float(np.median(levels))
    body_peak = float(bar_peaks_db(deck.mix, bars, body_from, end_bar).max())
    lv = bar_levels_db(deck.mix, bars, r0, end_bar)
    pk = bar_peaks_db(deck.mix, bars, r0, end_bar)
    g = ending_ride_db(lv, pk, ref_db=ref, peak_ceiling_db=body_peak - RIDE_PEAK_MARGIN_DB,
                       extra_db=extra_db, lead=min(RIDE_LEAD_BARS, end_bar - r0 - 1))
    apply_bar_gain(deck, r0, g)
    return {"applied": bool(np.any(g > 0)), "from_bar": int(r0), "end_bar": int(end_bar),
            "song_median_bar_db": round(ref, 2), "ending_bar_db": [round(float(v), 1) for v in lv],
            "gain_db": [round(float(v), 2) for v in g], "max_db": round(float(g.max()), 2),
            "extra_db": float(extra_db)}


def lift_generated_outro(deck) -> dict:
    """Channel gain on the generated outro (gain only) so its bed sits
    ``OUTRO_BELOW_DB`` under the song's last bars instead of ``mix.add_outro``'s
    -3 dB (and under its +9 dB bed clip, hit by quiet donor bars): measured
    16 -> 19, the overlap of a quiet loop and a quiet own intro dipped 3.2 LU under
    the song and the echo-out/riser dominated it. At most ``OUTRO_LIFT_MAX_DB``;
    the outro's peak stays ``RIDE_PEAK_MARGIN_DB`` under the song's peak."""
    o = deck.info.get("outro") or {}
    k, c = o.get("cut_prepared_bar"), o.get("cut_frame")
    bars = deck.bar_frames
    if k is None or c is None or k < 4 or k + 8 >= len(bars) or bars[k + 7] > len(deck.mix):
        return {"applied": False}
    seg = lambda a, b: np.asarray(deck.mix[a:b], np.float64)      # noqa: E731
    ref = _db_pow(np.mean(seg(bars[k - 4], bars[k - 1]) ** 2))     # last bars before the sweep bar
    out = _db_pow(np.mean(seg(bars[k], bars[k + 7]) ** 2))          # outro bars 1-7 (bar 8 fades)
    song_pk = float(np.abs(seg(0, c)).max()) + 1e-12
    out_pk = float(np.abs(seg(c, len(deck.mix))).max()) + 1e-12
    room = 20 * np.log10(song_pk / out_pk) - RIDE_PEAK_MARGIN_DB
    lift = float(np.clip(min(ref - OUTRO_BELOW_DB - out, room), 0.0, OUTRO_LIFT_MAX_DB))
    if lift > 0.05:
        g = np.float32(10 ** (lift / 20))
        for attr in ("mix", "vocals"):
            x = np.array(getattr(deck, attr), np.float32, copy=True)
            x[c:] *= g                 # the bed enters from silence (10 ms fade): no step
            setattr(deck, attr, x)
    return {"applied": lift > 0.05, "lift_db": round(lift, 2), "ending_db": round(ref, 2),
            "outro_db_before": round(out, 2), "peak_room_db": round(float(room), 2)}


# ---------------------------------------------------------------- deck surgery

def pad_final_bar(deck, rate: int) -> float:
    """The last song's partial final bar (its real ending) padded with silence to a
    whole number of beats at the deck's tempo (<= 1 beat): the planner reads every
    bar's tempo from its length (``mix.native_tempo``) and counted a 3.93-beat ending
    as a 4-beat bar at 121.97 BPM (a "tempo jump" on the last bar). Returns seconds."""
    bars = deck.bar_frames
    if len(bars) < 3 or deck.bpm <= 0:
        return 0.0
    beat = rate * 60.0 / deck.bpm
    L = bars[-1] - bars[-2]
    full = deck.beats_per_bar * beat
    if L >= full - 2:
        return 0.0
    nb = max(1, int(np.ceil(L / beat - 0.02)))
    target = int(round(nb * beat))
    if target <= L:
        return 0.0
    pad = target - L
    end = bars[-1]
    for attr in ("mix", "vocals"):
        x = np.asarray(getattr(deck, attr))[:end]
        z = np.zeros((pad,) + x.shape[1:], np.float32)
        setattr(deck, attr, np.concatenate((np.asarray(x, np.float32), z)))
    deck.bar_frames = list(bars[:-1]) + [end + pad]
    return round(pad / rate, 4)


def strip_generated_intro(deck, n: int = 8) -> int:
    """Remove the first ``n`` prepared bars (the generated intro): the deck starts on
    the song's own first downbeat. Every prepared-bar index in ``deck`` is shifted.
    Returns the removed frame count."""
    off = int(deck.bar_frames[n])
    deck.mix = np.ascontiguousarray(deck.mix[off:])
    deck.vocals = np.ascontiguousarray(deck.vocals[off:])
    deck.bar_frames = [int(b) - off for b in deck.bar_frames[n:]]
    if deck.exit_bar is not None:
        deck.exit_bar -= n
    info = deck.info
    if info.get("tempo_hold_bar") is not None:
        info["tempo_hold_bar"] = int(info["tempo_hold_bar"]) - n
    o = info.get("outro")
    if o:
        o["cut_prepared_bar"] = int(o["cut_prepared_bar"]) - n
        o["cut_frame"] = int(o["cut_frame"]) - off
    deck.intro_other = None
    info["pickup_frames"] = 0
    for k in ("donor_bar", "donor_metrics", "bed_policy", "intro_fader_boost_db"):
        info.pop(k, None)
    q = info.get("quality") or {}
    info["quality"] = {k: v for k, v in q.items()
                       if k in ("grid_regular", "bpm", "outro_join_db")}
    # ears/phrasestart map prepared bar 8 -> song bar ``cue_bar``: now bar p is song bar p
    info["cue_bar"] = n
    return off


def _harmonic(stems: dict, a: int, n: int) -> np.ndarray | None:
    parts = [np.asarray(v[a:a + n], np.float32) for k, v in stems.items() if k not in HARMONIC_SKIP]
    if not parts:
        return None
    out = np.zeros((n, 2), np.float32)
    for p in parts:
        out[:len(p)] += p if p.ndim == 2 else p[:, None]
    return out


def full_song_deck(path: Path, work: Path, *, last: bool, cli_mod, build_deck, add_outro, rate: int,
                   first: bool = False, overrides: dict | None = None):
    """Deck that plays the whole song (DJAI-064 "Full songs"); rules in the module doc.

    ``build_deck(path, work, last=True, outro=False)`` with the analysis record's
    ``first_vocal_bar`` forced to 0: 8 generated intro bars, then the song from its
    first downbeat to its real end. ``prepare_track`` is wrapped to capture the
    timeline (outro bed) and the stems. ``overrides``: revise-loop build overrides
    (``end_ride_db`` is used here; the rest go to ``build_deck``)."""
    ov = dict(overrides or {})
    end_ride = float(ov.pop("end_ride_db", 0.0) or 0.0)
    captured = {}
    orig_prepare, orig_analyze = cli_mod.prepare_track, cli_mod.analyze

    def prepare(*a, **kw):
        pcm, tl = orig_prepare(*a, **kw)
        captured["tl"] = tl
        if len(a) >= 2:
            captured["stems"] = a[1]
        return pcm, tl

    def analyze(*a, **kw):
        rec = dict(orig_analyze(*a, **kw))
        rec["first_vocal_bar_original"] = rec.get("first_vocal_bar")
        rec["first_vocal_bar"] = 0
        return rec
    # this preset strips/keeps the generated intro itself: never the engine's native-intro path
    kw = {"native_intro": False, **({"overrides": ov} if ov else {})}
    with _patched(cli_mod, prepare_track=prepare, analyze=analyze):
        deck, rec = build_deck(path, work, last=True, outro=False, **kw)
    deck.info.pop("exit", None)
    deck.info["preset"] = "full"
    tl = captured.get("tl")
    stems = captured.get("stems")
    bars = deck.bar_frames
    nbars = len(bars) - 1
    body = 8                                       # prepared bar of the song's first downbeat
    sing = singing_ref_db(deck.vocals, bars, body, nbars)
    med = float(np.median(bar_levels_db(deck.mix, bars, body, nbars))) if nbars > body else -120.0
    fs = {"first": bool(first), "last": bool(last), "singing_ref_db": round(sing, 1),
          "median_bar_db": round(med, 1)}
    # ---- entry
    if first:
        intro = "none (first song: plays from its first downbeat)"
    else:
        lv = bar_levels_db(deck.mix, bars, body, min(nbars, body + OWN_BARS))
        clean = (nbars >= body + OWN_BARS + 16 and vocal_silent(deck.vocals, bars, body, body + OWN_BARS, sing)
                 and bool(np.all(lv >= med + OWN_INTRO_MIN_REL_DB)))
        intro = "own" if clean else "generated"
        fs["own_intro_bar_db"] = [round(float(v), 1) for v in lv]
    fs["intro"] = intro
    # ---- exit
    if last:
        deck.info["exit"] = {"policy": "full_song_to_end"}
        fs["outro"] = "none (last song: plays to its end)"
        fs["end_pad_s"] = pad_final_bar(deck, rate)
    else:
        end = song_end_cut_bar(bars, deck.mix, first_body_bar=body, silence_db=END_FLOOR_DB)
        real = end - OWN_BARS >= body + 16 and vocal_silent(deck.vocals, bars, end - OWN_BARS, end, sing)
        if not real:
            # the generated loop takes its level from the last 2 bars: hand over to it
            # before a fade-out has started, not from inside it
            end = song_end_cut_bar(bars, deck.mix, first_body_bar=body, silence_db=GEN_END_FLOOR_DB)
        fs["ride"] = ride_ending(deck, end, body_from=body, extra_db=end_ride)
        if real:
            deck.exit_bar = end
            deck.info["tempo_hold_bar"] = end - OWN_BARS     # meet tempo only across the overlap
            deck.info["exit"] = {"policy": "full_song_own_outro", "prepared_cut_bar": end,
                                 "style": "outro"}
            fs["outro"] = "own"
        else:
            if tl is None:
                raise ValueError(f"{Path(path).name}: intro timeline unavailable; cannot add an outro")
            end_src = int(tl["cue_bar_source"]) + end - 8
            add_outro(deck, tl, end_src, rate)
            fs["outro_lift"] = lift_generated_outro(deck)
            deck.info["tempo_hold_bar"] = end              # meet tempo only across the outro
            deck.info["exit"] = {"policy": "full_song_outro", "source_bar": end_src,
                                 "prepared_cut_bar": end, "style": "outro"}
            fs["outro"] = "generated"
        fs["end_bar_song"] = int(end - body)
    # ---- strip the generated intro (first song, clean own intro)
    if intro != "generated":
        cue_frame = int((tl or {}).get("cue_frame_source", 0) or 0)
        if first and cue_frame > 0:
            src = cli_mod.load(path) if hasattr(cli_mod, "load") else None
            if src is not None:
                lead = np.asarray(src[:cue_frame], np.float64)
                fs["lead_in_s"] = round(cue_frame / rate, 3)
                fs["lead_in_rel_db"] = round(_db_pow(np.mean(lead * lead)) - med, 1) if lead.size else None
        strip_generated_intro(deck, 8)
        if intro == "own":
            if stems is not None:
                deck.intro_other = _harmonic(stems, cue_frame, deck.bar_frames[OWN_BARS] + 4096)
            g = float(ov.get("intro_gain_db", 0.0) or 0.0)
            if g:
                # fader ride on the own intro: g over bars 0..6, back to unity across bar 7
                lin = np.full(deck.bar_frames[OWN_BARS], 10 ** (g / 20), np.float32)
                r0, r1 = deck.bar_frames[OWN_BARS - 1], deck.bar_frames[OWN_BARS]
                lin[r0:r1] = np.linspace(10 ** (g / 20), 1.0, r1 - r0).astype(np.float32)
                for attr in ("mix", "vocals"):
                    y = np.array(getattr(deck, attr), np.float32, copy=True)
                    y[:len(lin)] *= lin[:, None] if y.ndim == 2 else lin
                    setattr(deck, attr, y)
                fs["own_intro_gain_db"] = g
    deck.info["full_songs"] = fs
    return deck, rec


# ---------------------------------------------------------------- revise actions

def make_apply_actions(orig):
    """``revise_loop.apply_actions`` for the full-songs preset: an incoming song that
    jumps out at a seam (``seam_level_step`` > 0) raises the outgoing song's ending
    ride (``end_ride_db``) instead of trimming the whole incoming song."""
    def apply(overrides, actions, crit, report):
        ov = copy.deepcopy(overrides)
        rest, applied, skipped = [], [], []
        for a in actions:
            fix = a.get("fix") or {}
            f = next((x for x in crit.get("findings", []) if x["code"] == a["code"]
                      and x.get("time_s") == a.get("time_s")), {})
            where = f.get("where") or {}
            step = -float(fix.get("delta_db", 0.0) or 0.0)
            key = [a.get("action"), fix.get("deck") or a.get("target")]
            if a.get("code") == "seam_level_step" and step > 0 and where.get("out"):
                d = ov.setdefault(where["out"], {})
                cur = float(d.get("end_ride_db", 0.0))
                room = RIDE_ABS_MAX_DB - RIDE_MAX_DB
                new = round(float(np.clip(cur + min(step, END_RIDE_STEP_DB), 0.0, room)), 2)
                rec = {"code": a["code"], "severity": a["severity"], "action": a.get("action"),
                       "deck": where["out"], "time_s": a.get("time_s"), "key": key}
                if new > cur:
                    d["end_ride_db"] = new
                    applied.append({**rec, "change": f"end_ride_db={new} (outgoing ending ride)"})
                else:
                    skipped.append({**rec, "reason": "outgoing ending ride already at its maximum"})
                continue
            rest.append(a)
        ov2, ap2, sk2 = orig(ov, rest, crit, report)
        return ov2, applied + ap2, skipped + sk2
    return apply


# ---------------------------------------------------------------- render

def render_full_songs(songs: list[Path], work: Path, out: Path, *, revise: int = 0,
                      cli_mod=None, revise_mod=None) -> dict:
    """Render the full-songs mix (``cli.render_songs`` with ``full_song_deck`` decks);
    ``revise`` > 0 runs the self-review loop (``revise_loop.revise_render``) and
    returns the best round's ``mix_report.json`` (the loop's log in
    ``out/revise_log.json``)."""
    if cli_mod is None:
        from djai.lean import cli as cli_mod      # deferred: the web layer must not load the audio stack at import
    from djai.lean.mix import add_outro      # deferred: same reason
    songs = [Path(s) for s in songs]
    cli_mod.MVSEP_ROOT = None        # analyses are cached already; build_deck only reads them
    orig = cli_mod.build_deck
    first_song = songs[0] if songs else None

    def deck(path, work_dir, *, last, rate=None, save_prepared=None, outro=True, style="chorus",
             overrides=None):
        return full_song_deck(path, work_dir, last=last, first=Path(path) == first_song, cli_mod=cli_mod,
                              build_deck=orig, add_outro=add_outro, rate=rate or cli_mod.SAMPLE_RATE,
                              overrides=overrides)
    args = argparse.Namespace(songs=songs, work=Path(work), out=Path(out), overlap=8, style="outro",
                              ceiling=-3.0, mvsep_root=None, revise=int(revise))
    keys = tuple(cli_mod.BUILD_KEYS) + (("end_ride_db",) if "end_ride_db" not in cli_mod.BUILD_KEYS else ())
    with _patched(cli_mod, build_deck=deck, BUILD_KEYS=keys):
        if revise <= 0:
            return cli_mod.render_songs(args)
        if revise_mod is None:
            from djai.lean import revise_loop as revise_mod      # deferred: same reason
        with _patched(revise_mod, apply_actions=make_apply_actions(revise_mod.apply_actions)):
            log = revise_mod.revise_render(args)
    rp = Path(out) / "mix_report.json"
    rep = json.loads(rp.read_text()) if rp.exists() else {}
    rep["revise"] = {k: log.get(k) for k in ("best_round", "best_score", "first_score", "best_overrides")}
    rep["revise"]["scores"] = [r.get("score") for r in log.get("rounds", [])]
    return rep


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="DJAI full-songs mix (DJAI-064 preset 2), with the revise loop")
    ap.add_argument("songs", nargs="+", type=Path)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--revise", type=int, default=2)
    a = ap.parse_args(argv)
    rep = render_full_songs(a.songs, a.work, a.out, revise=a.revise)
    print(json.dumps({"duration_s": rep.get("duration_s"), "revise": rep.get("revise")}, default=str))


if __name__ == "__main__":
    main()
