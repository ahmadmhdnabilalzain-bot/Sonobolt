"""The last step of the groove intro (``docs/products/INTROS-V3.md``): join the intro to the song and finish the file.

``finish(groove, song)`` lays out 10 ms of pre-roll, the groove, then the song from ``groove.entry_bar``. The last bar
leads into the voice (DJAI-479): a groove marked ``continuous`` is left as the song's own audio, with no join or added
sound; else the song's own bar from before the entry takes the last bar (and always the beats a vocal pickup needs); else,
when the intro is the song's own music, a plain switch on the bar line; a noise riser only for a beat-only intro. The
intro's gain glides back to the song's level inside the song's own audio. Level: an intro of the song's own music is
compared with the 4 bars it runs into (over 2.5 dB under them it is raised to 1 dB under, at most 4 dB; a joined one over
1 dB over them is lowered), is never turned up so far that it ends over 1 dB above the
first full bar (unless the song does), and gets a 3 dB shelf only when its bass is over 4 dB out (what a shelf down takes
off a lowered intro's level is given back); what it cannot meet is a
line in the report. Dead silence after the song's last sound is cut to one second. Bars of the song's own intro that fall out (a voice
taken out, or one bar under a level intro) are raised, and silence inside it gets the groove's own drums,
the same beat of another bar, or the ring of the beat
before (``even_bars``, ``fill_holes``). Bars 1 to 6 that the file check finds just out of level are turned by
1 dB at most (``level_bars``); more than that is the song's own shape and is left. Bass that the published file's intro
still misses by little is restored by taming the intro's hits and at most a 3 dB shelf (``keep_bass``). A beat-only intro is set about 2 dB under the fullest 8 bars that follow (INTROS-V3 acceptance 2),
judged by ``file_check``. The true peak of the whole file is held under -1 dBTP. Last,
``standard_level`` puts the whole file at the published loudness (DJAI-496). The beat is never muted or stretched.

Shapes (``auto`` picks ``continuous``, ``lead_in``, ``straight`` or ``riser`` and reports why): ``lead_in``,
``straight``, ``riser``, ``fill``, ``riser+fill``, ``drop`` (the last three only when asked for).

Limits: the lead-in thresholds are heuristics; "continuous" is the loop stage's word, not checked here; a lead-in is
taken from stems and mix as they are, so a chord change inside that bar is the song's own; when the song is quiet right
after the entry the intro is louder than what follows it (warned); a bass difference the shelf and level cannot close is
reported; unevenness inside the groove is reported, not repaired; nothing here has been listened to.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import replace

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import butter, resample_poly, sosfilt, sosfiltfilt

from . import fades, file_check, fx, groove_loop, intro_expect, loudness
from .groove_types import BEATS, PLAN_AFTER_BARS, STEMS, Edit, Groove, Song
from .intro_fx import freeverb
from .limiter import peak_envelope, smooth_gain, true_peak_db
from .standard_level import CEILING_DBTP, CODEC_MARGIN_DB, TARGET_LUFS, to_standard

SHAPES = ("lead_in", "straight", "riser", "fill", "riser+fill", "drop")

PREROLL_S = 0.010  # the contract: beat 1 of the file 10 ms after the start
FACT_BARS = 4  # the shape is decided on this many bars each side of the switch
LEVEL_AFTER_BARS = 8  # the level references are 8-bar spans: the one after the entry, and the fullest one
FULLEST_WITHIN_BARS = 40  # ... among this many bars after the entry (INTROS-V3 acceptance 2)
UNDER_FULLEST_DB = 2.0  # aim: reference median 2.2 under the fullest 8 bars
MAX_UNDER_FULLEST_DB = 4.0  # never further under the fullest part than this
AFTER_WINDOW_DB = 3.0  # ... and within this of the 8 bars after the entry, when both can hold
QUIET_ENTRY_DB = MAX_UNDER_FULLEST_DB + 3.0  # the entry this far under the fullest part: both rules cannot hold
MARGIN_DB = 0.3  # aim this far inside a limit, so another meter's rounding does not fail it
BASS_WINDOW_DB = 3.0  # bass within this of its reference
SHELF_HZ = 160.0  # corner of the zero-phase low shelf: nearly its full gain in the band the bass is read in (< 120 Hz)
WORD_EARLY_S = 0.090  # a word that starts this little before the entry is the song's first word, sung early
WORD_RISE_DB = 14.0  # ... when the voice was this far under it just before
WORD_LEVEL_DB = -40.0  # ... and it is a voice, not what the separation left
SHELF_ORDER = 4  # ... and nearly none an octave above
SHELF_RANGE_DB = (-6.5, 6.0)  # "about 6 dB": more than this changes what the groove is
SHELF_STEPS = 8
OWN_SHELF_RANGE_DB = (-3.0, 3.0)  # an intro made of the song's own music is corrected lightly: what it cannot
OWN_MAX_GAIN_DB = 4.0  # ... meet with this much is reported, not forced
OWN_SHELF_FROM_DB = 4.0  # ... and its bass is not touched at all unless it is further than this from the reference
# (an intro with no shelf was approved by ear)
OWN_MATCH_BARS = 4  # its level is compared with these bars it runs into, never with the song's fullest part
OWN_UNDER_DB = 2.5  # up to this far under them it gets no gain (0.3 to 2.1 dB under were approved by ear)
OWN_RAISED_TO_DB = 1.0  # ... a quieter one is raised to this far under them
OWN_OVER_DB = 1.0  # a joined intro over them by more than this is lowered to just inside it; a continuous one is the song's
HEARD_HIGHPASS_HZ = 60.0  # an intro's level as it is heard: without the sub-bass, which the levels above count in full
HEARD_UNDER_DB = 2.8  # ... that far under the same measure of the bars it runs into is past the owner's references
HEARD_RAISED_TO_DB = 1.5  # ... and it is raised to this far under them (the references' median is 0.5 under)
OWN_FULL_BAR_DB = 3.0  # "the first full bar": the first of those bars this close to the loudest of them
OWN_END_OVER_DB = 1.0  # and it does not end more than this over the first full bar after the entry, unless the song does
PREROLL_MEET_S = 0.003  # the end of the pre-roll is bent to meet beat 1, so a layer that starts mid-wave cannot click
MAX_LAST_BAR_RISE_DB = 1.5  # the last bar against the bars before it
STEADY_LIMIT_DB = 2.0  # bars 1 to 6 against their median
BODY_HZ = 30.0  # sub rumble under this is not level
BASS_HZ = 120.0  # what counts as "the bass" here
MAX_LEVEL_GAIN_DB = (
    12.0  # more than this means the groove itself is wrong; report it instead
)

MAX_INTRO_GR_DB = 3.0  # the intro may not be limited by more than this
SETTLE_MS = 20.0  # the gain is back at 1 by the switch: no release tail into the song

LEAD_LEVEL_DB = -10.0  # the song's bar before the entry this close to the groove can lead in
LEAD_STOP_DB = -20.0  # a beat of that bar this far under the groove is a dead stop (accepted intros: -16 at the lowest)
LEAD_DRUMS_DB = -12.0  # ... under this its own drums do not keep the beat, so the groove's are laid under it
BEAT_FLOOR_DB = -50.0  # a drum layer quieter than this is no beat
LEAD_EARLY_VOICE_DB = -20.0  # voice before the pickup this far under that bar: left out of the lead-in
LIFT_BIG_DB = 2.0  # a strong lift starts the riser a bar earlier (bar 6 of 8)
SOFT_LUFS = -16.0  # a soft song gets the riser on the last bar only
RISER_PRESETS = (
    "up_pink_bp_warm",
    "up_white_bp_classic",
    "up_pink_bp_widen",
    "up_white_hp_open",
)  # noise: no key clash
RISER_UNDER_DB = -7.0  # its loudest 400 ms against the groove under it (K-weighted)
RISER_MAX_BAR_RISE_DB = 1.3  # no bar may grow by more than 1.5 dB
CRASH_PRESET = "down_white_bp"
CRASH_UNDER_DB = -15.0  # against the song's first bar
CRASH_BEATS = 2.0
TAIL_UNDER_DB = -16.0  # drop: the reverb tail of the last beat, against the groove
TAIL_BEATS = 1.5
FILL_HITS = (
    (3.0, -9.0),
    (3.5, -7.0),
    (3.75, -5.0),
)  # (beat of the last bar, dB against the backbeat): added, not replacing
FILL_SLICE_BEATS = 0.25
PICKUP_MAX_BEATS = 4.0
FALL_UNDER_DB = 2.0  # a bar this far under the others has fallen out
OTHERS_WITHIN_DB = 2.5  # ... but only if the other bars hold one level: a rise or fall over several is the song's
FALL_WITH_DB = 1.5  # next to such a bar, one this far under has fallen with it (two bars at most)
FALL_LIFT_TO_DB = 1.0  # it is raised to this far under them,
FALL_MAX_LIFT_DB = 6.0  # by no more than this
HOLE_UNDER_DB = -45.0  # as ``file_check``: 10 ms this far under the intro's level is silence,
HOLE_S = 0.13  # ... and this long of it (the check says 0.15; its frames fall elsewhere) is heard as a dropout
TAME_MAX_DB = 7.0  # hits of an intro that hold the whole file under its loudness come down by no more than this
TAME_WORTH_LU = 1.0  # ... and only when the whole file comes at least this much nearer to its loudness
TAME_SPLIT_HZ = 120.0  # the bass and the rest each keep their level: one gain on both would thin the bass
TAME_STEPS = 8
TAME_BACK_S = 0.25  # the made-up level goes back to the song's over this long, this long before the switch
REPAIRS = ("hand_over", "first_beat", "even_bars", "fill_holes", "heard_level", "lift", "level_bars")  # of the intro; each kept
# only if no file check gets worse
EVEN_MOST_DB = 1.0  # no bar is turned further than this to bring bars 1 to 6 level: more would reshape the song's music
EVEN_LEVEL_DB = 0.5  # with it, the bars that are not loud may be raised this far for a level that is just short
FILL_GAIN = (0.2, 2.0)  # a borrowed beat takes the level of the bar it goes into
FIRST_HIT_LATE_MS = 15.0  # the first sound this long after beat 1 is late (the file check fails at 20 ms)
HOLE_TAIL_DB = -30.0  # the ring of the beat before it, this far under the intro, where no drums can fill the hole
STEADY_ROOM_DB = 0.1
HOLD_MOST_DB = 0.3  # a raise may push one bar this far past the steadiness limit; the bar is held back by it
BASS_LAST_DB = (1.0, 2.0, 3.0)  # the shelf steps tried on a finished file whose intro bass still fails
BASS_LOUDNESS_COST_LU = 0.2  # ... and none that leaves the whole file this much quieter
LIFT_SQUASH_DB = 0.5  # a lift after publishing may ask this much more of the peak ceiling in the intro, no more
LEVEL_RETRY_DB = 3.0  # an intro still too quiet after publishing is raised once, by this at most
LEVEL_RETRY_MARGIN_DB = 0.2  # ... aiming this far inside the check's limit (the MP3 still moves it a little)
END_SOUND_DB = -60.0  # the song's last sound: the last 50 ms this close to its overall level (a fade-out stays whole)
END_KEEP_S = 1.0  # silence kept after it
END_FADE_S = 0.05  # and the file ends at digital zero
# The level ways added for DJAI-655. True: on, so that each can be called by itself. ``finish`` turns them off first.
_NEW_WAYS: ContextVar[bool] = ContextVar("new_ways", default=True)


# ---- measuring ----------------------------------------------------------------------------------------------


def _db(x: np.ndarray) -> float:
    return loudness.rms_db(x)


def _k_db(x: np.ndarray, rate: int) -> float:
    return _db(loudness.k_weight(x, rate)) if len(x) else -120.0


def levels(x: np.ndarray, rate: int) -> dict:
    """Raw RMS, K-weighted and bass level of a span (mono, as ``file_check`` hears it), in dB."""
    if len(x) < 64:
        return {"rms": -120.0, "k": -120.0, "bass": -120.0}
    mono = np.asarray(x, np.float64).mean(axis=1)
    body = sosfilt(butter(2, BODY_HZ, "high", fs=rate, output="sos"), mono)
    low = sosfilt(butter(4, BASS_HZ, "low", fs=rate, output="sos"), body)
    return {"rms": _db(body), "k": _k_db(mono[:, None], rate), "bass": _db(low)}


def _span(x: np.ndarray, a: int, b: int) -> np.ndarray:
    return x[max(0, a) : max(0, min(b, len(x)))]


def references(audio: np.ndarray, line: int, bar: float, rate: int) -> dict:
    """The two spans of the song (from frame ``line``) the intro is levelled against: the 8 bars after the entry and the
    fullest 8 bars (by raw level) that start on a bar line within the first 40 after it."""
    seg = audio[line : line + int(round(FULLEST_WITHIN_BARS * bar))].astype(np.float64).mean(axis=1)
    body = sosfilt(butter(2, BODY_HZ, "high", fs=rate, output="sos"), seg)
    low = sosfilt(butter(4, BASS_HZ, "low", fs=rate, output="sos"), body)
    n = int(round(LEVEL_AFTER_BARS * bar))
    starts = [int(round(k * bar)) for k in range(FULLEST_WITHIN_BARS - LEVEL_AFTER_BARS + 1)]
    starts = [a for a in starts if a == 0 or a + n <= len(seg)]
    spans = [{"rms": _db(body[a : a + n]), "bass": _db(low[a : a + n]), "from_bar": k} for k, a in enumerate(starts)]
    return {"after": spans[0], "fullest": max(spans, key=lambda x: x["rms"])}


def quiet_entry(refs: dict) -> bool:
    """True when no level can be both near enough the fullest part and near enough the 8 bars after the entry
    (the same test as ``file_check``)."""
    return refs["fullest"]["rms"] - refs["after"]["rms"] > QUIET_ENTRY_DB


def level_range(refs: dict) -> tuple[float, float]:
    """The lowest and highest raw level the intro may have (INTROS-V3 acceptance 2), a margin inside. A quiet entry
    leaves only the fullest part's rule."""
    after_db, fullest_db = refs["after"]["rms"], refs["fullest"]["rms"]
    floor = fullest_db - MAX_UNDER_FULLEST_DB + MARGIN_DB
    if quiet_entry(refs):
        return floor, fullest_db - MARGIN_DB
    lo = max(floor, after_db - AFTER_WINDOW_DB + MARGIN_DB)
    hi = after_db + AFTER_WINDOW_DB - MARGIN_DB
    return (lo, hi) if lo <= hi else (0.5 * (lo + hi), 0.5 * (lo + hi))


def level_target(refs: dict) -> tuple[float, str | None]:
    """The intro's raw level: about 2 dB under the fullest part, inside ``level_range``. When the entry is too quiet for
    both rules, the fullest part wins and the second value says so."""
    after_db, fullest_db = refs["after"]["rms"], refs["fullest"]["rms"]
    target = float(np.clip(fullest_db - UNDER_FULLEST_DB, *level_range(refs)))
    if not quiet_entry(refs):
        return target, None
    return target, (
        f"the song is {fullest_db - after_db:.0f} dB quieter right after the entry than at its fullest: the intro "
        "follows the fullest part and is louder than what follows it"
    )


def level_checks(audio: np.ndarray, rate: int, bpm: float, intro_bars: int) -> tuple:
    """``file_check``'s own level and bass verdicts on ``audio``, so the two agree by construction."""
    bar = 240.0 / bpm * rate
    head = audio[: int(round((intro_bars + file_check.FULL_SEARCH_BARS) * bar)) + rate]
    mid = head.mean(axis=1).astype(np.float64)
    g = int(np.gcd(file_check.ASR, rate))
    mono = resample_poly(mid, file_check.ASR // g, rate // g) if rate != file_check.ASR else mid
    found = {c.name: c for c in file_check.check_level(mono, bpm, intro_bars)}
    return found["intro_level"], found["intro_bass"]


def lift_to_level(build, gain_db: float, rate: int, bpm: float, intro_bars: int) -> tuple[float, dict]:
    """``(gain_db, {bar: dB})`` for an intro of the song's own music that the file check finds too quiet: the gain is
    raised by what the check says is missing, up to ``OWN_MAX_GAIN_DB``, if that neither ends the intro too loud for
    the check nor costs it the bass. A bar the raise pushes just past the steadiness limit is held back by the excess
    (the dict: what to turn it by)."""
    def seen(x: np.ndarray) -> dict:
        g = int(np.gcd(file_check.ASR, rate))
        mono = resample_poly(x.mean(axis=1, dtype=np.float64), file_check.ASR // g, rate // g)
        checks = [*file_check.check_level(mono, bpm, intro_bars), file_check.check_intro_end(mono, bpm, intro_bars)]
        return {c.name: c for c in checks}

    before = seen(build(gain_db))
    level = before["intro_level"]
    if level.passed or level.value is None or level.value >= 0:
        return gain_db, {}
    want = min(gain_db + level.limit - level.value + 0.1, OWN_MAX_GAIN_DB)
    if want <= gain_db:
        return gain_db, {}
    after = seen(build(want))
    if any(before[k].passed and not after[k].passed for k in ("intro_end", "intro_bass") if k in before and k in after):
        return gain_db, {}
    hold = {}
    steady = after.get("intro_steady")
    near = steady.limit - STEADY_ROOM_DB  # the limiter and the codec still move a bar by this much
    if before["intro_steady"].passed and steady.value > near:
        excess = steady.value - near
        if excess > HOLD_MOST_DB:
            return gain_db, {}
        hold = {steady.bar - 1: -excess if " over " in steady.why else excess}
    return float(want), hold


def gentle_bars(levels_db: list[float], short_db: float) -> dict[int, float]:
    """``{intro bar (0 = first): dB}`` that brings bars 1 to 6 (``levels_db``: bars 1 to the last but one, as the file
    check reads them) inside the steadiness limit, each turned by ``EVEN_MOST_DB`` at most: a loud bar down, a soft one
    up. An intro that is also ``short_db`` under its level gets it from the bars that are not loud, when that is no more
    than ``EVEN_LEVEL_DB``. Empty when the bars are level already or a gentle move cannot level them."""
    b = np.asarray(levels_db, np.float64)
    count = min(6, len(b))
    near = STEADY_LIMIT_DB - STEADY_ROOM_DB
    if count < 3 or np.max(np.abs(b[:count] - np.median(b[:count]))) <= STEADY_LIMIT_DB:
        return {}

    def power_db(x: np.ndarray) -> float:
        return float(10 * np.log10(np.mean(10 ** (x / 10))))

    def levelled(lift: float) -> np.ndarray:
        g = np.where(b <= np.median(b[:count]) + near / 2, lift, 0.0)
        for _ in range(8):  # the median moves with the bars: a few rounds settle it
            now = b[:count] + g[:count]
            m = np.median(now)
            g[:count] += np.clip(m - near - now, 0.0, None) + np.clip(m + near - now, None, 0.0)
        return g

    def gentle(g: np.ndarray, most: float) -> bool:
        now = b[:count] + g[:count]
        return np.max(np.abs(g)) <= most and np.max(np.abs(now - np.median(now))) <= STEADY_LIMIT_DB

    chosen = levelled(0.0)
    if short_db > 0:
        for lift in np.arange(0.05, EVEN_LEVEL_DB + 1e-9, 0.05):
            g = levelled(float(lift))
            if power_db(b + g) - power_db(b) >= short_db + STEADY_ROOM_DB and gentle(g, EVEN_MOST_DB):
                chosen = g
                break
    if not gentle(chosen, EVEN_MOST_DB):
        return {}
    return {int(k): float(chosen[k]) for k in np.flatnonzero(np.abs(chosen) >= 0.02)}


def level_bars(audio: np.ndarray, rate: int, bpm: float, intro_bars: int) -> dict[int, float]:
    """``gentle_bars`` for the finished ``audio``, its bars read as ``file_check.check_level`` reads them."""
    bar = 240.0 / bpm * file_check.ASR
    head = audio[: int(round((intro_bars + file_check.FULL_SEARCH_BARS) * 240.0 / bpm * rate)) + rate]
    g = int(np.gcd(file_check.ASR, rate))
    mono = resample_poly(head.mean(axis=1, dtype=np.float64), file_check.ASR // g, rate // g)
    body = sosfilt(butter(2, BODY_HZ, "high", fs=file_check.ASR, output="sos"), mono)
    found = {c.name: c for c in file_check.check_level(mono, bpm, intro_bars)}
    level = found["intro_level"]
    short = level.limit - level.value if not level.passed and level.value is not None and level.value < 0 else 0.0
    return gentle_bars([_db(body[int(k * bar) : int((k + 1) * bar)]) for k in range(intro_bars - 1)], short)


def keep_last_bar(body: np.ndarray, added: np.ndarray, bar: int) -> tuple[float, float]:
    """Gains ``(for what was added, for the last bar as a whole)`` that keep the last bar at most 1.5 dB over the bars
    before it: what was added (pickup, fill, riser) gives way first."""
    limit = _db(body[:-bar]) + MAX_LAST_BAR_RISE_DB - MARGIN_DB
    bed, extra = body[-bar:], added[-bar:]
    if _db(bed + extra) <= limit:
        return 1.0, 1.0
    if _db(bed) > limit:
        return 0.0, float(10 ** ((limit - _db(bed)) / 20))
    lo, hi = 0.0, 1.0
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if _db(bed + mid * extra) <= limit else (lo, mid)
    return lo, 1.0


def low_shelf(x: np.ndarray, rate: int, gain_db: float) -> np.ndarray:
    """``x`` with everything under ``SHELF_HZ`` turned by ``gain_db``: zero phase, so it goes smoothly from that gain
    at 0 Hz to none above the corner, with no overshoot."""
    if gain_db == 0.0 or len(x) < 64:
        return x
    low = sosfiltfilt(butter(SHELF_ORDER, SHELF_HZ, "low", fs=rate, output="sos"), x.astype(np.float64), axis=0)
    return (x + (10 ** (gain_db / 20) - 1.0) * low).astype(np.float32)


def preroll(groove: Groove, song: Song, n: int) -> np.ndarray:
    """The ``n`` frames that naturally lead into the groove's first frame: the song just before the looped window
    (in the groove's own source), or, for a made beat, the end of its own loop."""
    segments = groove.report.get("segments")  # the loop stage's own plan: its first piece is where the intro starts
    first = segments[0][0] if segments else groove.window_bar
    a = -1 if first is None or groove.source == "beat" else song.at(first)
    if a < n:
        return groove.audio[-n:]
    if groove.source == "mix":
        lead = np.array(song.mix[a - n : a], np.float32)
    else:
        names = [k for k in STEMS if k != "vocals" and (k in groove.layers or not groove.layers)]
        if song.played and np.any(groove.layers.get("other", 1.0)):
            lead = np.array(song.voiceless[a - n : a], np.float32)
        else:
            lead = sum(song.stems[k][a - n : a] for k in names or ("drums", "bass", "other"))
            lead = lead * np.float32(groove.report.get("stem_gain") or 1.0)  # the loop stage may have rescaled the stems
    for name, layer in groove.layers.items():
        if name not in STEMS and name != "rest":  # a beat laid on top carries on from the end of its own loop
            lead = lead + layer[-n:]
    return lead


def heard_db(x: np.ndarray, rate: int) -> float:
    """The level of ``x``, folded to mono, above ``HEARD_HIGHPASS_HZ``."""
    mono = x.mean(axis=1, dtype=np.float64)
    return _db(sosfilt(butter(2, HEARD_HIGHPASS_HZ, "highpass", fs=rate, output="sos"), mono))


def heard_raise(groove: Groove, song: Song, line: int, gain: float) -> tuple[float, dict]:
    """``(extra_db, facts)``: what an intro of the song's own music needs on top of ``gain`` when it is still heard
    more than ``HEARD_UNDER_DB`` (after a cut of ours: ``HEARD_RAISED_TO_DB``) under the ``LEVEL_AFTER_BARS`` bars it
    runs into: deep bass carries the full-band level while the music sounds far off. It is measured against the verse
    that follows, never a later chorus. A joined intro is not raised so far that its last bar is heard over the first
    bar it runs into; a continuous one glides back to the song's level by itself."""
    bar = int(round(song.bar))
    after = _span(song.mix, line, line + LEVEL_AFTER_BARS * bar)
    under = heard_db(after, song.rate) - heard_db(groove.audio, song.rate)
    extra = 0.0
    if under - gain > (HEARD_UNDER_DB if gain >= 0 else HEARD_RAISED_TO_DB):  # a cut of ours goes less far
        extra = min(under - HEARD_RAISED_TO_DB, OWN_MAX_GAIN_DB) - gain
        if not groove.report.get("continuous"):
            room = heard_db(after[:bar], song.rate) - heard_db(groove.audio[-bar:], song.rate) - gain
            extra = min(extra, room)
    return float(max(extra, 0.0)), {"intro_heard_under_next_bars_db": round(under, 2)}


def own_gain(groove: Groove, song: Song, line: int) -> tuple[float, dict]:
    """``(gain_db, facts)`` for an intro made of the song's own music: none when it is near the bars it runs into
    (``OWN_UNDER_DB``, ``OWN_OVER_DB``), else brought near them; and never turned up so far that it ends louder than the song allows."""
    bar = int(round(song.bar))  # levels here are of both channels, as heard: a wide verse folded to mono reads low
    heads = [_db(_span(song.mix, line + k * bar, line + (k + 1) * bar)) for k in range(OWN_MATCH_BARS)]
    ahead = _db(_span(song.mix, line, line + OWN_MATCH_BARS * bar))
    diff = ahead - _db(groove.audio)
    gain = 0.0
    if diff > OWN_UNDER_DB:
        gain = min(diff - OWN_RAISED_TO_DB, OWN_MAX_GAIN_DB)
    elif -diff > OWN_OVER_DB and (not groove.report.get("continuous") or groove.report.get("handed_over")):
        lower = diff + (OWN_OVER_DB - MARGIN_DB if _NEW_WAYS.get() else OWN_OVER_DB / 2)  # new: as far as the rule asks
        gain = max(lower, -OWN_MAX_GAIN_DB)
    first = next((v for v in heads if v >= max(heads) - OWN_FULL_BAR_DB), heads[0])  # the first full bar
    end = _db(groove.audio[-bar:])
    before = _db(song.mix[line - bar : line]) if line >= bar else -np.inf
    excess = end + gain - first - max(OWN_END_OVER_DB, before - first)
    cut = float(np.clip(excess, 0.0, max(gain, 0.0)))  # only what our own gain adds is taken back: the song's
    gain -= cut  # ... own music at its own level is left as it is
    return gain, {"intro_under_next_bars_db": round(diff, 2), "turned_down_for_the_end_db": round(cut, 2)}


def beat_under(groove: Groove, frames: int) -> np.ndarray:
    """The groove's own drums (and any beat laid over it) in its last ``frames`` frames."""
    parts = [x[-frames:] for name, x in groove.layers.items() if name not in STEMS + ("rest",) or name == "drums"]
    return sum(parts) if parts else np.zeros((frames, 2), np.float32)


def facts(groove: Groove, song: Song) -> dict:
    """What can lead into the entry, and how the song sounds there."""
    rate, e = song.rate, groove.entry_bar
    bar, line = int(round(song.bar)), song.at(e)
    drums = groove.layers.get("drums", groove.audio)[-bar:]
    own = groove.audio[-FACT_BARS * bar :]
    after = _span(song.mix, line, song.at(e + FACT_BARS))
    f = {
        "continuous": bool(groove.report.get("continuous")),
        "pickup_beats": float(np.clip(groove.report.get("pickup_beats") or 0.0, 0.0, PICKUP_MAX_BEATS)),
        "lead_level_db": None,
        "lead_drums_db": None,
        "lead_quietest_beat_db": None,
        "beat_to_lay": _db(beat_under(groove, bar)) > BEAT_FLOOR_DB,
        "mix_lift_db": round(_k_db(after, rate) - _k_db(own, rate), 1),
        "song_lufs": round(_k_db(after, rate) + 2.32, 1),
    }
    if line >= bar:
        f["lead_level_db"] = round(_k_db(song.mix[line - bar : line], rate) - _k_db(own, rate), 1)
        f["lead_drums_db"] = round(_db(song.stems["drums"][line - bar : line]) - _db(drums), 1)
        beats = np.array_split(song.mix[line - bar : line], BEATS)
        f["lead_quietest_beat_db"] = round(min(_db(x) for x in beats) - _db(own), 1)
    return f


def lead_in_ok(f: dict) -> bool:
    """The song's own bar before the entry is there, never falls silent (no silent beat, DJAI-405), and the beat goes
    on: its own or the groove's."""
    return (f["lead_level_db"] is not None and f["lead_level_db"] >= LEAD_LEVEL_DB
            and f["lead_quietest_beat_db"] >= LEAD_STOP_DB
            and (f["lead_drums_db"] >= LEAD_DRUMS_DB or f["beat_to_lay"]))


def own_beat(f: dict) -> bool:
    """The song's bar before the entry keeps the beat by itself."""
    return f["lead_drums_db"] is not None and f["lead_drums_db"] >= LEAD_DRUMS_DB


def choose(f: dict, own_music: bool) -> tuple[str, str]:
    """``(shape, reason)`` from ``facts``: the last bar leads into the voice."""
    if f["continuous"]:
        return "continuous", "the intro is the song's own bars up to the entry: nothing is joined or added"
    if lead_in_ok(f):
        return "lead_in", "the song's own bar from right before the entry leads into it"
    if own_music:
        return "straight", "the intro is the song's own music and there is no bar to lead in: plain switch on the bar line"
    return "riser", "a beat-only intro and no bar of the song that can lead in: riser"


def lead_beats(shape: str, f: dict) -> int:
    """How many beats before the entry are the song's own audio: the whole bar for a lead-in, and always at least from
    the beat the vocal pickup starts on, so the voice never comes over a foreign loop."""
    if f["continuous"] or f["lead_level_db"] is None:
        return 0
    if shape == "lead_in":
        return BEATS
    return min(BEATS, int(np.ceil(f["pickup_beats"] - 0.05))) if f["pickup_beats"] > 0 else 0


def riser_bars(f: dict, n_bars: int) -> int:
    """How many bars the riser covers, counted back from the switch: 2 (bars 7-8 of 8), 3 for a strong lift, 1 if soft."""
    n = 1 if f["song_lufs"] < SOFT_LUFS else 3 if f["mix_lift_db"] >= LIFT_BIG_DB else 2
    return max(1, min(n, n_bars // 2))


# ---- the intro's own bars -----------------------------------------------------------------------------------


def _bar_gains(groove: Groove, level: list[float]) -> dict[int, float]:
    """``{intro bar (0 = first): dB to raise it by}``. Two cases, both a fall that sounds like a mistake: bars whose
    voice was taken out and are now under the bars that kept everything; and one bar (with its repeats), or two
    neighbouring bars, under an otherwise level intro. The last bar is never touched: it may break down."""
    n, out = len(level), {}
    taken = set(groove.report.get("voice_replaced_bars") or [])
    kept = [level[k] for k in range(n) if k not in taken]
    if taken and len(kept) >= 3:
        usual = float(np.median(kept))
        for k in sorted(taken):
            if k < n - 1 and level[k] < usual - FALL_UNDER_DB:
                out[k] = min(usual - FALL_LIFT_TO_DB - level[k], FALL_MAX_LIFT_DB)
    now = [v + out.get(k, 0.0) for k, v in enumerate(level)]
    usual = float(np.median(now[: min(6, n - 1)]))
    low = [k for k in range(n - 1) if now[k] < usual - FALL_WITH_DB]
    held = [w + i for w, length, _ in groove.report.get("segments") or [] for i in range(int(length))]
    same = held if len(held) == n else list(range(n))
    together = len({same[k] for k in low}) == 1 or (len(low) == 2 and low[1] == low[0] + 1)
    if any(now[k] < usual - FALL_UNDER_DB for k in low) and together and all(
            abs(now[k] - usual) <= OTHERS_WITHIN_DB for k in range(n - 1) if k not in low):
        for k in low:
            out[k] = min(out.get(k, 0.0) + usual - FALL_LIFT_TO_DB - now[k], FALL_MAX_LIFT_DB)
    return out


def even_bars(groove: Groove, song: Song) -> tuple[Groove, dict]:
    """``groove`` with its fallen-out bars raised (every layer alike, ramped inside the bar's first and last 1/8 beat).
    With the new ways a raise lifts the bar, not the intro's highest peak: a hit that would stand over every peak the loop
    had is held at that height, or the whole intro would be turned down for it (``MAX_INTRO_GR_DB``)."""
    n, bar = groove.n_bars, song.bar
    cuts = [int(round(k * bar)) for k in range(n + 1)]
    gains = _bar_gains(groove, [levels(groove.audio[a:b], song.rate)["rms"] for a, b in zip(cuts, cuts[1:])])
    if not gains:
        return groove, {}
    raised = turn_bars(groove, song, gains)
    if _NEW_WAYS.get():
        hold = smooth_gain(peak_envelope(raised.audio), float(peak_envelope(groove.audio).max()), song.rate)[:, None]
        raised = replace(raised, audio=raised.audio * hold, layers={name: x * hold for name, x in raised.layers.items()})
    return raised, {f"bar {k + 1}": round(float(db), 1) for k, db in sorted(gains.items())}


def turn_bars(groove: Groove, song: Song, gains: dict[int, float]) -> Groove:
    """``groove`` with the bars in ``gains`` (0 = first) turned by those dB, each ramped inside its own first and last 1/8
    beat. With the new ways, between two turned bars the gain goes straight from one to the other before the line, and the
    intro starts at its own: a ramp back to 0 dB there would dip every downbeat."""
    cuts = [int(round(k * song.bar)) for k in range(groove.n_bars + 1)]
    env = np.ones(len(groove.audio), np.float32)
    ramp = int(song.bar / BEATS / 8)
    new = _NEW_WAYS.get()
    for k, db in gains.items():
        a, b = cuts[k], cuts[k + 1]
        shape = np.ones(b - a, np.float32)
        if not new or (k and k - 1 not in gains):
            shape[:ramp] = np.linspace(0.0, 1.0, ramp)
        if not new or k + 1 not in gains:
            shape[-ramp:] = np.linspace(1.0, 0.0, ramp)
        env[a:b] = 1.0 + (10 ** (db / 20) - 1.0) * shape
        if new and k + 1 in gains:
            env[b - ramp : b] = np.linspace(10 ** (db / 20), 10 ** (gains[k + 1] / 20), ramp)
    layers = {name: x * env[:, None] for name, x in groove.layers.items()}
    return replace(groove, audio=groove.audio * env[:, None], layers=layers)


def hand_over(groove: Groove, song: Song) -> tuple[Groove, list]:
    """An own opening that falls apart over its last bars (``groove_loop.fallen_bars``): everything in those bars raised
    towards the bars before (``QUIET_LIFT_DB`` at most), and the song's own bass and music from a full phrase laid under
    them, ``BED_UNDER_DB`` under the opening's usual level."""
    info = groove.report.get("quiet_opening") or {}
    fallen = info.get("fallen_bars")
    if not fallen:
        return groove, []
    n, total = groove.n_bars, len(groove.audio)
    cuts = [int(round(k * song.bar)) for k in range(n + 1)]
    now = [_db(groove.audio[cuts[k] : cuts[k + 1]]) for k in range(n)]
    usual = float(np.median(now[: n // 2]))
    env = {k: float(np.clip(usual - 1.0 - now[k], 0.0, groove_loop.QUIET_LIFT_DB)) for k in fallen}
    out = turn_bars(groove, song, env)
    w = info.get("fallen_bed_bar")
    if w is not None:
        bed = {s: groove_loop.render_loop(x, song, w, 4, n) for s, x in (("bass", song.stems["bass"]), ("other", song.melody))}
        gain = 10 ** ((usual - groove_loop.BED_UNDER_DB - _db(bed["bass"] + bed["other"])) / 20)
        ramp = np.zeros(total, np.float32)
        for k in fallen:
            ramp[cuts[k] : cuts[k + 1]] = min(gain, 10 ** (groove_loop.QUIET_LIFT_DB / 20))
        fade = int(round(song.bar / BEATS / 2))
        ramp = np.convolve(np.pad(ramp, fade, mode="edge"), np.ones(fade) / fade, "same")[fade:-fade].astype(np.float32)
        ramp[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        layers = {**out.layers, **{s: out.layers.get(s, 0.0) + x * ramp[:, None] for s, x in bed.items()}}
        out = replace(out, audio=(out.audio + (bed["bass"] + bed["other"]) * ramp[:, None]).astype(np.float32),
                      layers=layers)
    return replace(out, report={**out.report, "handed_over": True}), [k + 1 for k in fallen]


def worse_checks(new, old) -> list[str]:
    """The file checks that ``new`` fails and ``old`` passed, or that ``new`` fails by more."""
    was = {c.name: c for c in old}
    out = []
    for c in new:
        o = was.get(c.name)
        if c.passed or not c.judged or c.advisory or o is None:
            continue
        if o.passed or not o.judged:
            out.append(c.name)
        elif None not in (c.value, o.value, c.limit, o.limit) and c.limit == o.limit and (c.value < 0) == (o.value < 0):
            if abs(c.value - c.limit) > abs(o.value - o.limit) + 0.1:
                out.append(c.name)
    return out


def lost_by(new, old) -> list[str]:
    """Why ``new`` is not kept over ``old``: the file checks that got worse, unless fewer checks fail than before."""
    def count(checks) -> int:
        return sum(c.judged and not c.passed and not c.advisory for c in checks)

    return [] if count(new) < count(old) else worse_checks(new, old)


def first_beat(groove: Groove, song: Song) -> tuple[Groove, list]:
    """A recording that begins a moment inside its first beat has no hit on beat 1: that beat is taken from the nearest
    intro bar that has one, for bar 1 and for every bar that plays the same song bar again (a loop repeats the hole).
    ``[bar borrowed from (1 = first), milliseconds that were missing]``, or [] when nothing was."""
    rate, beat = song.rate, int(round(song.bar / BEATS))
    level = 0.1 * np.percentile(np.abs(groove.audio[: 2 * int(song.bar)]), 99.5)

    def silence(a: int) -> float:
        loud = np.flatnonzero(np.abs(groove.audio[a : a + beat]).max(axis=1) > level)
        return 1000.0 * loud[0] / rate if len(loud) else np.inf

    missing = silence(0)
    if not FIRST_HIT_LATE_MS < missing < 500.0 * beat / rate:        # half a beat or more is a rest the song has
        return groove, []
    for k in range(1, groove.n_bars - 1):
        a = int(round(k * song.bar))
        if silence(a) > FIRST_HIT_LATE_MS:
            continue
        mix = np.ones((beat, 1), np.float32)
        fade = int(0.01 * rate)
        mix[-fade:, 0] = np.linspace(1.0, 0.0, fade)

        held = [w + i for w, length, _ in groove.report.get("segments") or [] for i in range(int(length))]
        starts = [0]
        if len(held) == groove.n_bars:
            again = [int(round(j * song.bar)) for j in range(1, groove.n_bars - 1) if held[j] == held[0]]
            starts += [b for b in again if FIRST_HIT_LATE_MS < silence(b) < 500.0 * beat / rate]

        def borrowed(x):
            x = np.array(x)
            piece = np.array(x[a : a + beat])
            for b in starts:
                into = np.array(mix)
                if b:  # inside the file: in over a moment, so the join cannot click
                    n = int(0.002 * rate)
                    into[:n, 0] *= np.linspace(0.0, 1.0, n)
                x[b : b + beat] += (piece - x[b : b + beat]) * into
            return x

        layers = {name: borrowed(x) for name, x in groove.layers.items()}
        return replace(groove, audio=borrowed(groove.audio), layers=layers), [k + 1, round(missing, 1)]
    return groove, []


def fill_holes(groove: Groove, song: Song) -> tuple[Groove, list]:
    """Silence inside bars 1 to the last but one gets the same beat(s) of the nearest bar that sounds there: its drums
    on top, else all of it instead; with no such bar, the reverb of the beat before. Returns the groove and ``[bar, seconds]`` of what was filled."""
    n, rate = groove.n_bars, song.rate
    end = int(round((n - 1) * song.bar))
    frame = rate // 100
    mono = groove.audio[:end].mean(axis=1, dtype=np.float64)
    power = np.mean(mono[: len(mono) // frame * frame].reshape(-1, frame) ** 2, axis=1)
    quiet = power < np.mean(mono**2) * 10 ** (HOLE_UNDER_DB / 10)
    quiet &= np.maximum.accumulate(~quiet)  # silence before the first sound is not a hole
    edges = np.flatnonzero(np.diff(np.concatenate(([0], quiet.view(np.int8), [0]))))
    drums = [x for name, x in groove.layers.items() if name == "drums" or name not in STEMS + ("rest",)]
    drums = sum(drums) if drums else np.zeros_like(groove.audio)
    level = float(np.mean(mono**2))
    add, filled = np.zeros_like(groove.audio), []
    fade = int(0.005 * rate)
    beat = song.bar / BEATS

    def sounds(x: np.ndarray, under_db: float) -> bool:
        return float(np.mean(np.square(x, dtype=np.float64))) > level * 10 ** (under_db / 10)

    def level_there(a: int, b: int, s: int) -> float:
        """What turns the bar ``s`` frames away into the level of the bar with the hole ``a..b``, the hole aside."""
        ka = int(round(int(a / song.bar) * song.bar))
        kb = min(int(round(ka + song.bar)), end)
        keep = np.ones(kb - ka, bool)
        keep[max(a - ka, 0) : max(b - ka, 0)] = False
        keep &= (np.arange(ka, kb) + s >= 0) & (np.arange(ka, kb) + s < end)
        here = np.flatnonzero(keep) + ka
        if not len(here):
            return 1.0
        there = float(np.mean(np.square(groove.audio[here + s], dtype=np.float64)))
        ratio = np.sqrt(np.mean(np.square(groove.audio[here], dtype=np.float64)) / max(there, 1e-20))
        return float(np.clip(ratio, *FILL_GAIN))

    def donor(a: int, b: int) -> tuple[int, int, np.ndarray] | None:
        """The beats around the hole ``a..b`` from another bar: its drums on top, else its whole sound instead."""
        lo = int(round(int(a / beat + 0.05) * beat))
        hi = min(int(round(np.ceil(b / beat - 0.05) * beat)), end)
        for source, instead in ((drums, False), (groove.audio, True)):
            for k in sorted(range(-n, n), key=lambda k: (abs(k), k > 0)):
                s = int(round(k * song.bar))
                if k and lo + s >= 0 and hi + s <= end and sounds(source[a + s : b + s], -30.0) and sounds(
                        source[lo + s : hi + s], -12.0 if instead else -20.0):
                    piece = np.array(source[lo + s : hi + s]) * np.float32(level_there(a, b, s))
                    return lo, hi, piece - groove.audio[lo:hi] if instead else piece
        return None

    for first, last in zip(edges[::2], edges[1::2]):
        if (last - first) * frame < HOLE_S * rate:
            continue
        found = donor(first * frame, last * frame)
        a, b = max(first * frame - fade, 0), min(last * frame + fade, end)
        if found:
            a, b, piece = found
        else:  # nothing to repeat: what sounded before rings on
            start = max(a - int(round(beat)), 0)
            x = np.concatenate([groove.audio[start:a], np.zeros((b - a, 2), np.float32)])
            piece = freeverb(x, rate)[a - start :].astype(np.float32)
            power = float(np.mean(np.square(piece, dtype=np.float64)))
            if power <= 0:
                continue
            piece *= np.float32(np.sqrt(level * 10 ** (HOLE_TAIL_DB / 10) / power))
        piece[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
        piece[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        add[a:b] = piece
        filled.append([int(a // song.bar) + 1, round((b - a) / rate, 2)])
    if not filled:
        return groove, []
    layers = {**groove.layers, "beat": groove.layers.get("beat", 0.0) + add}
    return replace(groove, audio=groove.audio + add, layers=layers), filled


# ---- layers -------------------------------------------------------------------------------------------------


def _k_peak_window(x: np.ndarray, rate: int) -> float:
    return 20 * np.log10(
        fx.loudest_window_rms(loudness.k_weight(x, rate), rate) + 1e-12
    )


def riser_layer(
    intro: np.ndarray, rate: int, bar: float, bars: int, seed: int
) -> tuple[np.ndarray, str]:
    """A noise riser over the last ``bars`` bars of ``intro`` that ends at its last frame, level set against it."""
    n = min(int(round(bars * bar)), len(intro))
    name = RISER_PRESETS[seed % len(RISER_PRESETS)]
    wave = fx.render_fx(name, n, rate, seed).astype(np.float64)
    bed = intro[-n:]
    last = int(round(bar))
    wave *= 10 ** (
        (_k_db(bed[-last:], rate) + RISER_UNDER_DB - _k_peak_window(wave, rate)) / 20
    )
    for k in range(bars):  # no bar may get louder than the rule allows
        a = max(0, n - int(round((k + 1) * bar)))
        b = n - int(round(k * bar))
        while (
            _db(bed[a:b] + wave[a:b]) - _db(bed[a:b]) > RISER_MAX_BAR_RISE_DB
            and np.abs(wave).max() > 1e-6
        ):
            wave *= 10 ** (-1.0 / 20)
    out = np.zeros_like(intro, dtype=np.float64)
    out[-n:] = wave
    return out.astype(np.float32), name


def crash_layer(first_bar: np.ndarray, rate: int, beat: float, seed: int) -> np.ndarray:
    """A soft falling crash for beat 1 of the song, mixed low under its first bar."""
    n = int(round(CRASH_BEATS * beat))
    wave = fx.render_fx(CRASH_PRESET, n, rate, seed)
    gain = 10 ** ((_db(first_bar) + CRASH_UNDER_DB) / 20) / (
        fx.loudest_window_rms(wave, rate) + 1e-12
    )
    return (wave * gain).astype(np.float32)


def tail_layer(intro: np.ndarray, rate: int, beat: float) -> np.ndarray:
    """Drop: what keeps ringing after the line, the reverb of the last beat (dry signal not repeated)."""
    b, n = int(round(beat)), int(round(TAIL_BEATS * beat))
    x = np.concatenate([intro[-b:], np.zeros((n, 2), np.float32)])
    wet = freeverb(x, rate)[b:].astype(np.float64)
    wet *= 10 ** ((_db(intro[-b:]) + TAIL_UNDER_DB - _db(wet[:b])) / 20)
    k = max(1, int(0.008 * rate))
    wet[:k] *= np.linspace(0.0, 1.0, k)[:, None]
    wet *= np.cos(0.5 * np.pi * np.linspace(0.0, 1.0, n))[:, None]
    return wet.astype(np.float32)


def fill_layer(drums: np.ndarray, rate: int, bar: float) -> np.ndarray | None:
    """Extra backbeat hits (from the groove's own drums) over the last beat of the last bar; the beat itself stays.
    None when there is no usable hit."""
    beat = bar / BEATS
    start = len(drums) - int(round(bar))
    n = int(round(FILL_SLICE_BEATS * beat))
    cuts = [
        drums[start + int(round(k * beat)) : start + int(round(k * beat)) + n]
        for k in (1, 3)
    ]
    hp = butter(2, 1000.0, "high", fs=rate, output="sos")
    hit = max(cuts, key=lambda c: loudness.rms(sosfilt(hp, c, axis=0))).astype(
        np.float64
    )
    if loudness.rms(hit) < 10 ** (-50 / 20):
        return None
    edge = max(1, int(0.003 * rate))
    hit[: edge // 3 + 1] *= np.linspace(0.0, 1.0, edge // 3 + 1)[:, None]
    hit[-edge:] *= np.linspace(1.0, 0.0, edge)[:, None]
    out = np.zeros_like(drums, dtype=np.float64)
    for pos, gain_db in FILL_HITS:
        a = start + int(round(pos * beat))
        out[a : a + len(hit)] += hit[: len(out) - a] * 10 ** (gain_db / 20)
    return out.astype(np.float32)


def lead_audio(song: Song, groove: Groove, f: dict, beats: int, head: int) -> tuple[np.ndarray, str]:
    """The song's own audio for the last ``beats`` beats before the entry, with ``head`` frames more before them: the
    mix, or, when a voice sounds before the pickup, the instrumental with the voice from the pickup on."""
    line, beat = song.at(groove.entry_bar), song.bar / BEATS
    a = line - int(round(beats * beat)) - head
    mix = np.pad(song.mix[max(0, a) : line], ((max(0, -a), 0), (0, 0))).astype(np.float32)
    voice = np.pad(song.stems["vocals"][max(0, a) : line], ((max(0, -a), 0), (0, 0))).astype(np.float32)
    pickup = int(round(f["pickup_beats"] * beat))
    early = voice[head : len(voice) - pickup]
    if not len(early) or _db(early) < _db(mix[head:]) + LEAD_EARLY_VOICE_DB:
        return mix, "mix"
    k = min(int(0.01 * song.rate), pickup)
    gate = np.zeros(len(voice), np.float32)
    if pickup:
        gate[-pickup:] = 1.0
        gate[-pickup : len(gate) - pickup + k] = np.linspace(0.0, 1.0, k)
    if song.played:                                 # the voice's stem is not all of the voice: the cut without it is
        bare = np.pad(song.voiceless[max(0, a) : line], ((max(0, -a), 0), (0, 0))).astype(np.float32)
        return bare + (mix - bare) * gate[:, None], "instrumental and pickup"
    return mix - voice * (1.0 - gate)[:, None], "instrumental and pickup"


def glide(n: int, over: int, start_db: float) -> np.ndarray:
    """A gain over ``n`` frames that holds ``start_db`` and moves to 0 dB, evenly in dB, over the last ``over``."""
    over = max(1, min(over, n))
    db = np.full(n, start_db, np.float32)
    db[-over:] = np.linspace(start_db, 0.0, over)
    return 10 ** (db / 20)


def glide_length(before_db: float, last_bar: np.ndarray, span: int, gain_db: float, beat: float) -> int:
    """The longest glide (whole ``span``, then halves, down to one beat) that keeps the last bar at most 1.5 dB over
    ``before_db``; else the one that rises least. ``last_bar`` holds the last ``span`` frames at the song's own level."""
    over, tried = span, []
    while True:
        x = np.array(last_bar)
        x[-span:] *= glide(span, over, gain_db)[:, None]
        rise = _db(x) - before_db
        if rise <= MAX_LAST_BAR_RISE_DB - MARGIN_DB:
            return over
        tried.append((round(rise, 1), -over, over))
        if over <= beat:
            return min(tried)[2]  # nothing keeps the rule: the one that rises least, the longest of equals
        over = max(int(beat), over // 2)


# ---- join ---------------------------------------------------------------------------------------------------


def _attack(song: Song, line: int) -> int:
    """Frame where the downbeat's hit starts: the first sharp drum rise from 25 ms before the line to 5 ms after it,
    else the line itself."""
    rate = song.rate
    a, b = max(0, line - int(0.060 * rate)), min(
        len(song.mix), line + int(0.030 * rate)
    )
    env = np.abs(song.stems["drums"][a:b]).max(axis=1) if b > a else np.zeros(0)
    if len(env) < 16 or env.max() < 0.02:
        return line
    env = maximum_filter1d(env, int(0.001 * rate))
    lo, hi = line - a - int(0.025 * rate), line - a + int(0.005 * rate)
    floor = np.percentile(env[: max(1, lo)], 90) if lo > 0 else 0.0
    hits = np.flatnonzero(
        env[max(0, lo) : max(0, hi)] > max(floor * 2.0, env.max() * 0.3)
    )
    return (
        line
        if not len(hits) or (floor > env.max() * 0.3)
        else min(line, a + max(0, lo) + int(hits[0]))
    )


def voice_attack(song: Song, line: int) -> int:
    """Frame where a word that begins just before ``line`` starts to sound, else ``line``: singers come in a little early,
    and a switch on the line would cut the word's first consonant. Only a rise out of a quiet moment counts
    (``WORD_RISE_DB`` over the quietest point of the last ``WORD_EARLY_S``): a voice that sings through the line has no
    start there."""
    step = int(0.005 * song.rate)
    blocks = int(WORD_EARLY_S * song.rate) // step
    a = line - blocks * step
    voice = song.stems["vocals"][max(0, a) : line + 12 * step]
    if a < 0 or len(voice) < (blocks + 12) * step:
        return line
    level = np.array([_db(voice[k * step : (k + 1) * step]) for k in range(blocks + 12)])
    word = float(np.percentile(level[blocks:], 75))
    quiet = int(np.argmin(level[:blocks]))
    if word < WORD_LEVEL_DB or word - level[quiet] < WORD_RISE_DB:
        return line
    started = np.flatnonzero(level[quiet:blocks] > word - WORD_RISE_DB / 2)
    # from the last quiet block before the rise; a rise on the line itself needs nothing
    return line if not len(started) else a + max(0, quiet + int(started[0]) - 1) * step


def join(intro: np.ndarray, song: Song, line: int) -> tuple[np.ndarray, int]:
    """``intro`` (whose last frame is just before the switch) crossfaded into the song's own audio just before ``line``.
    Returns the new intro tail (same length) and the frame, counted from its start, where the fade begins.
    """
    rate = song.rate
    attack = min(_attack(song, line), voice_attack(song, line))
    lead = line - attack
    w = min(len(intro), lead + int(0.030 * rate))
    w = max(w, int(0.020 * rate))
    head = np.zeros((w, 2), np.float32)
    got = song.mix[max(0, line - w) : line]
    head[w - len(got) :] = got
    out = np.array(intro, copy=True)
    out[-w:] = fades.splice_at(intro[-w:], head, rate, (w - lead) / rate)
    fade = int(round((fades.SPLICE_LEAD_MS + fades.SPLICE_MS) * 1e-3 * rate))
    return out, len(intro) - lead - fade


def click_ratio(x: np.ndarray, rate: int, a: int, b: int) -> float:
    """Sharpest step in ``x[a:b]`` (second difference) against the sharpest ordinary ones of the second around it.
    At or under 1: nothing there is sharper than what the music already does."""
    lo, hi = max(0, a - rate // 2), min(len(x), b + rate // 2)
    d = np.abs(np.diff(x[lo:hi], n=2, axis=0)).max(axis=1)
    i, j = max(0, a - lo - 1), min(len(d), b - lo)
    rest = np.concatenate([d[:i], d[j:]])
    if j <= i or not len(rest):
        return 0.0
    return float(d[i:j].max() / (np.percentile(rest, 99.9) + 1e-6))


# ---- peak ---------------------------------------------------------------------------------------------------


def limit_gain(env: np.ndarray, ceiling: float, rate: int, switch: int) -> np.ndarray:
    """Stereo-linked look-ahead gain that keeps ``env * gain <= ceiling``. From ``switch`` on it has no memory of
    the intro, so the song cannot pump."""
    need = np.minimum(1.0, ceiling / np.maximum(env, 1e-9)).astype(np.float32)
    g = smooth_gain(env, ceiling, rate)
    a = max(0, switch - int(SETTLE_MS * 1e-3 * rate))
    if switch > a:
        g[a:switch] = np.minimum(
            need[a:switch], np.maximum(g[a:switch], np.linspace(g[a], 1.0, switch - a))
        )
    g[switch:] = need[switch:]
    return g


# ---- finish -------------------------------------------------------------------------------------------------


def trim_end(rest: np.ndarray, rate: int) -> tuple[np.ndarray, float]:
    """``(audio, seconds cut)``: dead silence after the last sound is cut to ``END_KEEP_S`` and faded to zero."""
    size = int(0.05 * rate)
    blocks = np.mean(rest[: len(rest) // size * size].reshape(-1, size, 2).astype(np.float64) ** 2, axis=(1, 2))
    sounding = np.flatnonzero(blocks > np.mean(blocks) * 10 ** (END_SOUND_DB / 10)) if len(blocks) else []
    keep = (int(sounding[-1]) + 1) * size + int(END_KEEP_S * rate) if len(sounding) else len(rest)
    if keep + size >= len(rest):
        return rest, 0.0
    out = np.array(rest[:keep], np.float32)
    n = int(END_FADE_S * rate)
    out[-n:] *= np.linspace(1.0, 0.0, n, dtype=np.float32)[:, None]
    return out, (len(rest) - keep) / rate


END_ROOM_DB = 0.15  # under the check's limit, so the encoder does not put the intro's end back over it
END_TRIES = 3


def finish(groove: Groove, song: Song, *, shape: str = "auto", seed: int = 0, level_nudge_db: float = 0.0) -> Edit:
    """Join ``groove`` to ``song`` at ``groove.entry_bar`` and finish the file (see the module docstring). The repairs
    of the intro (``REPAIRS``) are kept only if the finished file's checks gain by them (``lost_by``); the
    ones left out are named in ``report["repairs_dropped"]``. Last, the whole file goes to the published loudness.
    ``level_nudge_db`` moves the intro against the song (a listener's "louder" or "quieter"). An intro of the song's
    own music whose bass the file check still fails, and any intro short of bass, gets ``keep_bass``; before that an
    intro that reads too quiet once published is raised once (``raise_quiet``).

    The newer level ways (``_NEW_WAYS``: ``own_gain``, the shelf's give-back, no ramp between raised bars, the held peak)
    are tried only on a file that raises an alarm without them, and kept only if they clear some of it and raise none:
    a file without an alarm stays byte for byte as it was (DJAI-680)."""
    def made(new: bool) -> Edit:
        token = _NEW_WAYS.set(new)
        try:
            return _made(groove, song, shape, seed, level_nudge_db)
        finally:
            _NEW_WAYS.reset(token)

    old = made(False)
    before = _alarms(old, song)
    if not before:
        return old
    new = made(True)
    if not _alarms(new, song) < before:
        return old
    return replace(new, report={**new.report, "listener_ways": sorted(before)})


def _alarms(edit: Edit, song: Song) -> set[str]:
    """The names of the finished-file checks that fail, and of what the intro lost against the material it was made of
    (``intro_expect.lost``). The true peak is not one: the export holds that ceiling itself."""
    names = {c.name for c in _file_checks(edit, song) if c.judged and not c.passed and not c.advisory and c.name != "true_peak"}
    if edit.plan is not None:
        got = edit.audio[edit.beat0:].mean(axis=1)
        names |= {f["check"] for f in intro_expect.lost(got, edit.plan, edit.rate, edit.bpm, edit.intro_bars)}
    return names


def _made(groove: Groove, song: Song, shape: str, seed: int, level_nudge_db: float) -> Edit:
    base = _repaired(groove, song, shape, seed)
    out = publish(base, level_nudge_db)
    base, out = raise_quiet(base, out, song, level_nudge_db)
    own_music = groove.report.get("continuous") or groove.source != "beat"
    bass = level_checks(out.audio, out.rate, out.bpm, out.intro_bars)[1]
    if own_music or (not bass.passed and (bass.value or 0.0) < 0):
        out = keep_bass(base, out, song, level_nudge_db)
    return out if level_nudge_db > 0 else end_level(out, song)


def end_level(edit: Edit, song: Song) -> Edit:
    """``edit`` with the intro turned down, on the finished sound, until it ends no more over the song's first full bars
    than the file check allows. An intro that passes, or whose step the song itself makes, is returned as it is."""
    def mono(audio: np.ndarray, rate: int) -> np.ndarray:
        g = int(np.gcd(file_check.ASR, rate))
        return resample_poly(audio.mean(axis=1, dtype=np.float64), file_check.ASR // g, rate // g)

    source, beat = mono(song.mix, song.rate), 60.0 / edit.bpm * edit.rate
    audio, down = edit.audio, 0.0
    for _ in range(END_TRIES):
        found = file_check.check_intro_end(mono(audio, edit.rate), edit.bpm, edit.intro_bars, source)
        if found.passed or not found.judged or found.value is None:
            break
        down += float(found.value - found.limit) + END_ROOM_DB
        audio = nudge_intro(edit.audio, edit.entry, beat, -down)
    if not down:
        return edit
    return replace(edit, audio=audio, report={**edit.report, "intro_end_turned_down_db": round(down, 2)})


def _file_checks(edit: Edit, song: Song) -> list:
    return file_check.check(edit.audio, bpm=edit.bpm, intro_bars=edit.intro_bars, rate=edit.rate, source=song.mix,
                            source_at_s=edit.source_at_s)


def _over_ceiling(before: Edit, published: Edit) -> float:
    """dB by which the intro's peaks of ``before``, at the gain ``published`` got, would pass the peak ceiling: what has
    to be limited off them."""
    peak = true_peak_db(before.audio[: before.entry]) + published.report["loudness"]["gain_db"]
    return max(peak - (CEILING_DBTP - CODEC_MARGIN_DB), 0.0)


def raise_quiet(base: Edit, out: Edit, song: Song, level_nudge_db: float = 0.0) -> tuple[Edit, Edit]:
    """``(base, out)``, or both with the intro raised once when the published file (``out``) still reads too quiet: by
    what the check says is missing, ``LEVEL_RETRY_DB`` at most, and no further than the peak ceiling has room
    (``LIFT_SQUASH_DB``). Kept when it costs no other check. Never against a listener who asked for quieter."""
    def level(edit: Edit):
        return level_checks(edit.audio, edit.rate, edit.bpm, edit.intro_bars)[0]

    was = level(out)
    if level_nudge_db < 0 or was.passed or not was.judged or was.value is None or was.value >= 0:
        return base, out
    peak = true_peak_db(base.audio[: base.entry]) + level_nudge_db + out.report["loudness"]["gain_db"]
    room = max(CEILING_DBTP - CODEC_MARGIN_DB - peak, 0.0) + LIFT_SQUASH_DB
    aim = -file_check.AFTER_RANGE_DB if was.limit == -file_check.FULL_UNDER_DB else was.limit  # level with what follows
    add = float(min(aim - was.value + LEVEL_RETRY_MARGIN_DB, room, LEVEL_RETRY_DB))
    beat = 60.0 / base.bpm * base.rate
    gain = round(base.report["level"]["intro_gain_db"] + add, 2)
    report = {**base.report, "level": {**base.report["level"], "intro_gain_db": gain},
              "intro_level_repair": {"added_db": round(add, 2), "was_db": round(was.value, 2)}}
    raised = replace(base, audio=nudge_intro(base.audio, base.entry, beat, add), report=report)
    trial = publish(raised, level_nudge_db)
    now = level(trial)
    worse = [n for n in worse_checks(_file_checks(trial, song), _file_checks(out, song)) if n != "intro_level"]
    if worse or not (now.passed or (now.value or -np.inf) > was.value):
        return base, out
    trial.report["intro_level_repair"]["now_db"] = round(float(now.value), 2)
    return raised, trial


def _bass_moved(base: Edit, shelf_db: float, ceiling_db: float, *, tame: bool = True,
                give_back: bool = False) -> tuple[Edit, float]:
    """``(edit, dB)``: ``base`` with the intro's bass shelved by ``shelf_db``, back to nothing before the switch, and,
    when the bass is to stay or grow, the intro's hits brought under ``ceiling_db`` (``tame_hits``), so that the
    published level's limiter does not take the bass off them again. The dB is how far the hits came down."""
    audio, entry, rate = base.audio, base.entry, base.rate
    was, back = base.report["level"], 0.0
    if shelf_db:
        intro = audio[:entry]
        shelved = low_shelf(intro, rate, shelf_db)
        if give_back and shelf_db < 0 and was["intro_gain_db"] < 0:     # turned down already: what the shelf takes comes back
            back = float(np.clip(_db(intro) - _db(shelved), 0.0, -was["intro_gain_db"]))
            shelved = shelved * np.float32(10 ** (back / 20))
        moved = intro + (shelved - intro) * _back_to_the_song(entry, rate)
        audio = np.concatenate([moved.astype(np.float32), audio[entry:]])
    down = 0.0
    if tame and shelf_db >= 0:
        audio, down = tame_hits(audio, entry, rate, ceiling_db)
    report = {**base.report, "level": {**was, "bass_shelf_db": round(was["bass_shelf_db"] + shelf_db, 2),
                                       "intro_gain_db": round(was["intro_gain_db"] + back, 2)}}
    return replace(base, audio=audio, report=report), down


def keep_bass(base: Edit, out: Edit, song: Song, level_nudge_db: float = 0.0) -> Edit:
    """``out`` (``base`` published) unless its intro bass fails the file check by no more than a light shelf can close.
    Then: a bass that is short first has only the intro's hits tamed (the published level's limiter is what takes it off
    a loud kick), then gets a shelf of 1, 2 or 3 dB: with the taming when it is more than ``OWN_SHELF_FROM_DB`` out, else
    without it and only as far as the peak ceiling has room (``LIFT_SQUASH_DB``). A bass that is over gets the shelf down
    when it is that far out, or is over only because the whole intro was raised. The first that passes, costs no other check and leaves the file as loud is taken; else ``out``."""
    def bass(edit: Edit):
        return level_checks(edit.audio, edit.rate, edit.bpm, edit.intro_bars)[1]

    now = bass(out)
    if now.passed or now.value is None or abs(now.value) - BASS_WINDOW_DB > BASS_LAST_DB[-1]:
        return out
    short = now.value < 0
    loud = out.report["loudness"]
    ceiling = CEILING_DBTP - CODEC_MARGIN_DB - (TARGET_LUFS - loud["before_lufs"])  # needs no limiting at the target
    before = None
    ours = not short and base.report["level"]["intro_gain_db"] >= now.value - BASS_WINDOW_DB   # raised over by us
    near = abs(now.value) <= OWN_SHELF_FROM_DB
    shelves = BASS_LAST_DB if short or ours or not near else ()  # a bass that near and over is not shelved
    # each step of a lowered intro first with the level given back
    lowered = _NEW_WAYS.get() and not short and base.report["level"]["intro_gain_db"] < 0
    for step, give_back in [(0.0, False)] * short + [(x, y) for x in shelves for y in ((True, False) if lowered else (False,))]:
        shelf = step if short else -step
        if abs(base.report["level"]["bass_shelf_db"] + shelf) > OWN_SHELF_RANGE_DB[1]:
            continue
        plain_lift = short and near and shelf > 0  # no taming: nothing is squashed to make room for it
        moved, down = _bass_moved(base, shelf, ceiling, tame=not plain_lift, give_back=give_back)
        if not shelf and not down:
            continue
        trial = publish(moved, level_nudge_db)
        if plain_lift and _over_ceiling(moved, trial) > _over_ceiling(base, out) + LIFT_SQUASH_DB:
            continue
        after = bass(trial)
        if abs(after.value or 0.0) > BASS_WINDOW_DB - STEADY_ROOM_DB:
            continue
        if trial.report["loudness"]["after_lufs"] < loud["after_lufs"] - BASS_LOUDNESS_COST_LU:
            continue
        before = before or _file_checks(out, song)
        if worse_checks(_file_checks(trial, song), before):
            continue
        warnings = [w for w in trial.report["warnings"] if not w.startswith("the intro's bass cannot be matched")]
        fixed = {"shelf_db": shelf, "hits_down_db": down, "was_db": round(now.value, 2), "now_db": round(after.value, 2)}
        return replace(trial, report={**trial.report, "warnings": warnings, "intro_bass_repair": fixed})
    return out


def _repaired(groove: Groove, song: Song, shape: str, seed: int) -> Edit:
    """The joined file with the repairs that its checks gain by, before the published loudness."""
    def build(repairs) -> tuple[Edit, set]:
        did: set = set()
        return _finish(groove, song, shape, seed, set(repairs), did), did

    def checks(edit: Edit) -> list:
        return _file_checks(edit, song)

    full, did = build(REPAIRS)
    if not did:
        return full
    best = build(())[0]
    before = checks(best)
    if not lost_by(checks(full), before):
        return full
    kept, dropped = set(), []
    for name in REPAIRS:
        trial, did = build(kept | {name})
        if name not in did:
            continue
        after = checks(trial)
        worse = lost_by(after, before)
        if worse:
            dropped.append(f"{name} (would worsen {', '.join(worse)})")
        else:
            kept.add(name)
            best, before = trial, after
    best.report["repairs_dropped"] = dropped
    return best


def nudge_intro(audio: np.ndarray, entry: int, beat: float, db: float) -> np.ndarray:
    """``audio`` with the intro (up to frame ``entry``) ``db`` louder or quieter, back to 0 dB over the beat before the
    switch so the song is untouched."""
    ramp = max(entry - int(round(beat)), 0)
    gain = np.ones(len(audio), np.float32)
    gain[:ramp] = 10 ** (db / 20)
    gain[ramp:entry] = np.linspace(10 ** (db / 20), 1.0, entry - ramp, dtype=np.float32)
    return audio * gain[:, None]


def tame_hits(audio: np.ndarray, entry: int, rate: int, ceiling_db: float) -> tuple[np.ndarray, float]:
    """``(audio, dB)``: the hits of the intro (up to frame ``entry``) brought down to ``ceiling_db``, by ``TAME_MAX_DB``
    at most, and the intro's level and its bass kept. The song after it is untouched. 0 dB: nothing to do."""
    intro = audio[:entry]
    over = min(true_peak_db(intro) - ceiling_db, TAME_MAX_DB)
    if over <= 0:
        return audio, 0.0
    ceiling = 10 ** ((true_peak_db(intro) - over) / 20)
    split = butter(2, TAME_SPLIT_HZ, "lowpass", fs=rate, output="sos")
    low = sosfiltfilt(split, intro, axis=0).astype(np.float32)
    high = intro - low
    low_db = high_db = 0.0
    back = _back_to_the_song(entry, rate)
    for _ in range(TAME_STEPS):  # what limiting takes off either band is put back, which limits a little more
        out = low * (10 ** (low_db / 20 * back)) + high * (10 ** (high_db / 20 * back))
        out *= smooth_gain(peak_envelope(out), ceiling, rate)[:, None]
        out_low = sosfiltfilt(split, out, axis=0)
        low_db += _db(low) - _db(out_low)
        high_db += _db(high) - _db(out - out_low)
    return np.concatenate([out, audio[entry:]]), round(float(over), 2)


def _back_to_the_song(frames: int, rate: int) -> np.ndarray:
    """1 over the intro, down to 0 over ``TAME_BACK_S`` and 0 for as long before its end: the song takes over at the
    level it goes on with, without a step."""
    n = min(int(TAME_BACK_S * rate), frames // 4)
    ramp = np.concatenate([np.ones(frames - 2 * n), np.linspace(1.0, 0.0, n), np.zeros(n)])
    return ramp[:, None].astype(np.float32)


def _to_standard(audio: np.ndarray, entry: int, rate: int, bpm: float) -> tuple[np.ndarray, dict, float]:
    """``_at_standard``; when the file it makes has lost low hits by the sheet's own check, the same with the limiter
    held off them (the loudness target gives way, not the song's hits). A file without that alarm is left as it is."""
    out, level, tamed = _at_standard(audio, entry, rate)
    if not loses_low_hits(audio * np.float32(10 ** (level["gain_db"] / 20)), out, entry, rate, bpm):
        return out, level, tamed
    return _at_standard(audio, entry, rate, hit_cap=True)


def loses_low_hits(made: np.ndarray, done: np.ndarray, entry: int, rate: int, bpm: float) -> bool:
    """Whether the song of ``done`` has lost or weakened low hits against ``made`` (the same file at the same gain,
    not limited), read by the function and limits of the sheet's ``kicks`` line."""
    from .song_check import plain  # the sheet's reading; it imports the file checks

    bar = BEATS * 60.0 / bpm
    found = plain.compare_kicks(done.mean(axis=1), made.mean(axis=1), None, entry_s=entry / rate, bar_s=bar,
                                their_bar_s=bar, about_s=entry / rate, intro_bars=int(round(entry / rate / bar)))
    return bool(found.gone or found.weak)


def _at_standard(audio: np.ndarray, entry: int, rate: int, *, hit_cap: bool = False) -> tuple[np.ndarray, dict, float]:
    """``to_standard``; when peaks keep the file under the target and the intro's hits are the highest of them, once more
    with those tamed, so a drum intro neither holds the whole song down nor sinks under it in the limiter. Kept only when
    it is worth it (``TAME_WORTH_LU``). The last value is ``tame_hits``' dB."""
    out, level = to_standard(audio, rate, hit_cap=hit_cap) if hit_cap else to_standard(audio, rate)
    if not level["capped"] or true_peak_db(audio[:entry]) <= true_peak_db(audio[entry:]):
        return out, level, 0.0
    fits = CEILING_DBTP - CODEC_MARGIN_DB - (TARGET_LUFS - level["before_lufs"])  # needs no limiting at the target
    tamed, over = tame_hits(audio, entry, rate, fits)
    after, reached = to_standard(tamed, rate, hit_cap=hit_cap) if hit_cap else to_standard(tamed, rate)
    if reached["after_lufs"] - level["after_lufs"] < TAME_WORTH_LU:
        return out, level, 0.0
    return after, reached, over


def publish(edit: Edit, level_nudge_db: float = 0.0) -> Edit:
    """``edit`` at the published loudness (``standard_level``, DJAI-496), its report brought up to the final audio."""
    audio, entry, pre, rate = edit.audio, edit.entry, edit.beat0, edit.rate
    bar = BEATS * 60.0 / edit.bpm * rate
    if level_nudge_db:
        audio = nudge_intro(audio, entry, bar / BEATS, level_nudge_db)
    audio, level, tamed = _to_standard(audio, entry, rate, edit.bpm)
    measured, fit = _measure(audio, rate, edit.bpm, entry, bar, pre)
    was, last = edit.report["level"], entry - int(round(bar))
    warnings = list(edit.report["warnings"])
    if level["reason"]:
        warnings.append("loudness: " + level["reason"])
    if fit["cannot_meet"]:
        warnings.append("outside the limits: " + ", ".join(fit["cannot_meet"]))
    report = {
        **edit.report,
        "warnings": warnings,
        "level": {**was, "file_gain_db": round(was["file_gain_db"] + level["gain_db"], 2), **measured, **fit,
                  "last_bar_change_db": round(_db(audio[last:entry]) - _db(audio[pre:last]), 2)},
        "loudness": level,
        "peak": {**edit.report["peak"], "true_peak_dbtp": level["true_peak_dbtp"]},
    }
    if tamed:
        report["intro_hits_tamed_db"] = tamed
    if level_nudge_db:
        report["level_nudge_db"] = level_nudge_db
    return replace(edit, audio=audio, report=report)


def _finish(groove: Groove, song: Song, shape: str, seed: int, repairs: set, did: set) -> Edit:
    """The joined file with the repairs named in ``repairs``; the ones that changed something are added to ``did``."""
    rate, bar = song.rate, song.bar
    beat = bar / BEATS
    n = int(round(groove.n_bars * bar))
    if len(groove.audio) != n:
        raise ValueError(
            f"the groove is {len(groove.audio)} frames, {groove.n_bars} bars at {song.bpm} BPM are {n}"
        )
    if shape != "auto" and shape not in SHAPES:
        raise ValueError(f"unknown shape {shape!r}; use auto or one of {SHAPES}")
    line = song.at(groove.entry_bar)
    if not 0 <= line < len(song.mix) - int(beat):
        raise ValueError(f"entry bar {groove.entry_bar} is outside the song")

    raised, filled, handed, begun = {}, [], [], []
    if "hand_over" in repairs:
        groove, handed = hand_over(groove, song)
    if "first_beat" in repairs:
        groove, begun = first_beat(groove, song)
    if "even_bars" in repairs and groove.source != "beat" and not handed:     # a fallen opening is not patched
        groove, raised = even_bars(groove, song)
    if "fill_holes" in repairs:
        groove, filled = fill_holes(groove, song)
    did.update(name for name, what in zip(REPAIRS, (handed, begun, raised, filled)) if what)
    f = facts(groove, song)
    own_music = f["continuous"] or groove.source != "beat"
    shelf_range = OWN_SHELF_RANGE_DB if own_music else SHELF_RANGE_DB
    max_gain = OWN_MAX_GAIN_DB if own_music else MAX_LEVEL_GAIN_DB
    shape_used, reason = choose(f, own_music) if shape == "auto" or f["continuous"] else (shape, "asked for by name")

    # level: one gain on the whole groove, measured before anything is added to it
    bar_n = int(round(bar))
    own = groove.audio[: max(bar_n, n - bar_n)]
    refs = references(song.mix, line, bar, rate)
    target, level_warning = level_target(refs)

    own_level, matching = own_gain(groove, song, line) if own_music else (0.0, {})
    if own_music and "heard_level" in repairs:
        extra, heard = heard_raise(groove, song, line, own_level)
        own_level, matching = own_level + extra, {**matching, **heard}
        if extra > 0:
            did.add("heard_level")
    if own_music:
        level_warning = None

    def shelf_cost(shelf_db: float) -> float:
        """What the shelf takes off the intro's whole level, dB (0 for a shelf up)."""
        return max(_db(own) - _db(low_shelf(own, rate, shelf_db)), 0.0) if shelf_db < 0 else 0.0

    def gain_for(shelf_db: float) -> float:
        if own_music:                       # turned down once, not twice: what a bass shelf takes is given back
            return min(own_level + shelf_cost(shelf_db), 0.0) if give_back else own_level
        rms = levels(low_shelf(own, rate, shelf_db), rate)["rms"]
        return float(np.clip(target - rms, -max_gain, max_gain))

    give_back = _NEW_WAYS.get() and own_music and own_level < 0
    before = levels(own, rate)
    entry_levels = levels(_span(song.mix, line, song.at(groove.entry_bar + LEVEL_AFTER_BARS)), rate)
    gain_db = gain_for(0.0)
    rest, end_cut_s = trim_end(np.array(song.mix[line:], np.float32), rate)

    beats = 0 if shape_used == "continuous" else lead_beats(shape_used, f)
    span = min(n, int(round(beats * beat)))
    if span:
        head = min(int(0.05 * rate), n - span)
        own_lead, lead_from = lead_audio(song, groove, f, beats, head)

    def build(g_db: float, shelf_db: float):
        gain = np.float32(10 ** (g_db / 20))
        raw = groove.audio.astype(np.float32)
        base = low_shelf(raw, rate, shelf_db) * gain
        added: dict = {}
        extra_after = None
        if shape_used == "continuous":
            # the song's own audio already: only the intro's gain and shelf glide back to the song's level
            tail_bar = base[-bar_n:] / gain
            flat = raw[-bar_n:]
            over = glide_length(_db(base[:-bar_n]), flat, bar_n, g_db, beat)
            w = np.clip(np.linspace(0.0, bar_n / over, bar_n) - (bar_n / over - 1.0), 0.0, 1.0)[:, None].astype(np.float32)
            intro = np.array(base)
            intro[-bar_n:] = (tail_bar * (1 - w) + flat * w) * glide(bar_n, over, g_db)[:, None]
            added["glide_beats"] = round(over / beat, 2)
        elif span:
            bed = np.array(base)
            piece = own_lead * gain
            if not own_beat(f):  # the song's bar has no beat of its own: the groove's drums keep it going
                piece[head:] += beat_under(groove, span) * gain
                added["beat_under"] = True
            ref = piece[head:] / gain
            rest_of_bar = base[-bar_n : n - span] / gain
            over = glide_length(_db(base[:-bar_n]), np.concatenate([rest_of_bar, ref]), span, g_db, beat)
            incoming = np.zeros_like(base)
            incoming[-len(piece) :] = piece
            incoming[-span:] *= (glide(span, over, g_db) / gain)[:, None]
            intro = fades.splice_at(bed, incoming, rate, (n - span) / rate)
            added.update(lead_beats=beats, lead_from=lead_from, glide_beats=round(over / beat, 2))
        else:
            extra = np.zeros_like(base)
            if "fill" in shape_used:
                drums = groove.layers.get("drums", groove.audio) * gain
                hits = fill_layer(drums, rate, bar)
                if hits is not None:
                    extra += hits
                    added["fill"] = "backbeat hits over the last beat"
                else:
                    added["fill"] = "skipped: no drum hit to build it from"
            if "riser" in shape_used:
                bars = riser_bars(f, groove.n_bars)
                wave, name = riser_layer(base + extra, rate, bar, bars, seed)
                added["riser"] = {"preset": name, "bars": bars, "from_bar": groove.n_bars - bars + 1}
                extra_after = crash_layer(rest[:bar_n], rate, beat, seed)
            else:
                wave = np.zeros_like(base)
            bed = join(base, song, line)[0]  # what is added goes through the same crossfade, so nothing doubles
            extra = join(base + extra, song, line)[0] - bed + wave
            k_extra, k_bar = keep_last_bar(bed, extra, bar_n)
            k_bar = 1.0 if own_music else k_bar  # the song's own last bar is not turned down
            extra[-bar_n:] *= np.float32(k_extra)
            intro = bed + extra
            if k_bar < 1.0:
                ramp = np.ones(bar_n, np.float32) * np.float32(k_bar)
                m = int(0.01 * rate)
                ramp[:m] = np.linspace(1.0, k_bar, m)
                intro[-bar_n:] *= ramp[:, None]
            if k_extra < 1.0 or k_bar < 1.0:
                added["last_bar_held_db"] = round(float(20 * np.log10(max(k_extra if k_bar == 1.0 else k_bar, 1e-3))), 1)
        intro, fade_at = join(intro, song, line)  # the same audio on both sides changes nothing
        if shape_used == "drop" and not span:
            extra_after = tail_layer(intro, rate, beat)
            added["tail_beats"] = TAIL_BEATS
        tail = rest
        if extra_after is not None:
            tail = rest.copy()
            m = min(len(extra_after), len(tail))
            tail[:m] += extra_after[:m]
        return intro, tail, fade_at, added

    pre = int(round(PREROLL_S * rate))
    ceiling = 10 ** ((CEILING_DBTP - CODEC_MARGIN_DB) / 20)
    fade_up = np.linspace(0.0, 1.0, pre, endpoint=False, dtype=np.float32)[:, None]

    def assemble(g_db: float, shelf_db: float):
        intro, tail, fade_at, added = build(g_db, shelf_db)
        lead = low_shelf(preroll(groove, song, int(0.2 * rate)), rate, shelf_db)[-pre:]
        lead = lead * np.float32(10 ** (g_db / 20)) * fade_up
        meet = int(PREROLL_MEET_S * rate)
        bend = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, meet)))[:, None]
        lead[-meet:] += ((intro[0] - lead[-1]) * bend).astype(np.float32)
        audio = np.concatenate([lead, intro, tail]).astype(np.float32)
        return audio, fade_at, added

    # shelve the bass (a few dB) and move the level, each inside its limits, until the file check's own numbers pass
    shelf_db = 0.0
    limit = BASS_WINDOW_DB - MARGIN_DB
    aim = target
    if own_music:
        untouched = level_checks(assemble(gain_db, 0.0)[0], rate, song.bpm, groove.n_bars)[1]
        if abs(untouched.value or 0.0) <= OWN_SHELF_FROM_DB:
            shelf_range = (0.0, 0.0)
    for _ in range(2 if give_back else 1):  # the second time as it is: no level given back, where that costs the bass
        for _ in range(SHELF_STEPS):
            level_check, bass_check = level_checks(assemble(gain_db, shelf_db)[0], rate, song.bpm, groove.n_bars)
            off = bass_check.value or 0.0
            step = limit - off - 0.05 if off > limit else -limit - off + 0.05 if off < -limit else 0.0
            lowest = shelf_range[0]
            if give_back and lowest < 0:      # ... and the shelf may go on by that much: as much bass as before
                lowest = max(lowest - (gain_for(shelf_db) - own_level), SHELF_RANGE_DB[0])
            new = float(np.clip(shelf_db + step, lowest, shelf_range[1]))
            floor_db = -(MAX_UNDER_FULLEST_DB - MARGIN_DB)
            short = floor_db - (level_check.value or 0.0) if level_check.limit == -MAX_UNDER_FULLEST_DB else 0.0
            moved = target
            if short > 0.02:  # the finished file reads too far under the fullest part
                moved = min(target + short, max(target, level_range(refs)[1]))
            elif new == shelf_db:  # the shelf is used up (or not needed): give way with the level, inside its own limits
                moved = float(np.clip(target + step, *level_range(refs)))
            if new == shelf_db and gain_for(new) == gain_db and moved == target:
                break
            target, shelf_db = moved, new
            gain_db = gain_for(shelf_db)
        bass_check = level_checks(assemble(gain_db, shelf_db)[0], rate, song.bpm, groove.n_bars)[1]
        if bass_check.passed or not give_back:
            break
        give_back, target, shelf_db = False, aim, 0.0
        gain_db = gain_for(0.0)
    bass_given_up = not bass_check.passed
    if bass_given_up:  # it fails either way (an entry with little bass): keep the groove whole, judge by the fullest part
        target, shelf_db = aim, 0.0
        gain_db = gain_for(shelf_db)
        for _ in range(0 if own_music else 2):  # the song's own music is left as it is: a line in the report
            gain_db = gain_for(shelf_db)
            off = levels(low_shelf(own, rate, shelf_db), rate)["bass"] + gain_db - refs["fullest"]["bass"]
            step = limit - off if off > limit else -limit - off if off < -limit else 0.0
            shelf_db = float(np.clip(shelf_db + step, *SHELF_RANGE_DB))
        gain_db = gain_for(shelf_db)

    if own_music and "lift" in repairs:
        was = gain_db
        gain_db, hold = lift_to_level(lambda g: assemble(g, shelf_db)[0], gain_db, rate, song.bpm, groove.n_bars)
        if hold or gain_db != was:
            did.add("lift")
        if hold:
            groove = turn_bars(groove, song, hold)  # ``assemble`` reads ``groove``: the next build has it
            raised.update({f"bar {k + 1} held": round(float(db), 2) for k, db in hold.items()})
    if own_music and "level_bars" in repairs:
        # read as it will be published: the limiter takes a loud bar down, which changes what the others are beside it
        turned = level_bars(to_standard(assemble(gain_db, shelf_db)[0], rate)[0], rate, song.bpm, groove.n_bars)
        if turned:
            did.add("level_bars")
            groove = turn_bars(groove, song, turned)
            raised.update({f"bar {k + 1} evened": round(db, 2) for k, db in turned.items()})

    for attempt in range(2):
        audio, fade_at, added = assemble(gain_db, shelf_db)
        entry = pre + n
        env = peak_envelope(audio)
        # a song already over the ceiling turns the whole file down by one gain; the limiter is for the intro's peaks
        master = min(1.0, ceiling / max(float(env[entry:].max()), 1e-9))
        env *= np.float32(master)
        g = limit_gain(env, ceiling, rate, entry)
        gr_db = float(-20 * np.log10(max(float(g[:entry].min()), 1e-9)))
        over = gr_db - MAX_INTRO_GR_DB
        own_rms = levels(low_shelf(own, rate, shelf_db), rate)["rms"]
        floor = refs["fullest"]["rms"] - MAX_UNDER_FULLEST_DB + MARGIN_DB - own_rms
        if own_music:
            floor = min(gain_db, 0.0)
        if attempt or over <= 0 or gain_db <= floor:
            break
        gain_db = max(floor, gain_db - over)

    audio *= (g * np.float32(master))[:, None]
    peak = true_peak_db(audio)
    if (
        peak > CEILING_DBTP - CODEC_MARGIN_DB + 0.05
    ):  # oversampled peaks moved by the gain itself
        trim = 10 ** ((CEILING_DBTP - CODEC_MARGIN_DB - peak) / 20)
        audio *= np.float32(trim)
        master *= trim
        peak = CEILING_DBTP - CODEC_MARGIN_DB

    at = int(np.argmin(g[:entry]))
    warnings = [level_warning] if level_warning else []
    if bass_given_up:
        how = "left as the song has it" if own_music else "matched to the song's fullest part instead"
        warnings.append(f"the intro's bass cannot be matched to the song right after the entry: {how}")
    report = {
        "shape": shape_used,
        "reason": reason,
        "ending": ending(shape_used, added),
        "facts": f,
        "added": added,
        "bars_raised_db": raised,
        "holes_filled": filled,
        "first_beat_from": begun,
        "end_cut_s": round(end_cut_s, 2),
        "warnings": warnings,
        "level": {
            "before_db": {k: round(before[k] - entry_levels[k], 2) for k in before},
            "intro_gain_db": round(gain_db, 2),
            "file_gain_db": round(float(20 * np.log10(master)), 2),
            "bass_shelf_db": round(shelf_db, 2),
            **matching,
        },
        "peak": {
            "true_peak_dbtp": round(peak, 2),
            "max_gain_reduction_db": round(gr_db, 2),
            "at_s": round(at / rate, 3) if gr_db > 0.01 else None,
            "bar": int((at - pre) // bar) + 1 if gr_db > 0.01 else None,
            "max_gain_reduction_after_entry_db": round(
                float(-20 * np.log10(max(float(g[entry:].min()), 1e-9))), 2
            ),
        },
        "join": {
            "click_ratio": round(
                click_ratio(
                    audio,
                    rate,
                    pre + fade_at,
                    pre + fade_at + int(fades.SPLICE_MS * 1e-3 * rate),
                ),
                2,
            )
        },
    }
    laid, tail, _, _ = build(0.0, 0.0)
    plan = np.concatenate([laid, tail[: int(round(PLAN_AFTER_BARS * bar))]]).mean(axis=1).astype(np.float32)
    return Edit(audio, song.bpm, pre, entry, groove.n_bars, rate, report, plan, line)


def ending(shape: str, added: dict) -> str:
    """One sentence: how the intro ends."""
    if shape == "continuous":
        return "continuous: the song's own bars run into the entry, gain back to the song's level over " \
            f"{added['glide_beats']:g} beats"
    if "lead_beats" in added:
        under = ", the groove's beat under it" if added.get("beat_under") else ""
        return f"the song's own last {added['lead_beats']} beat(s) before the entry ({added['lead_from']}){under}"
    if "riser" in added:
        return f"riser from bar {added['riser']['from_bar']} into the entry"
    return {"drop": "groove stops at the line with a short tail", "straight": "the groove runs into the song"}.get(
        shape, "drum fill over the last beat")


def _measure(audio: np.ndarray, rate: int, bpm: float, entry: int, bar: float, pre: int) -> tuple[dict, dict]:
    """The finished file's intro against its own song: the numbers, and which limits are not met."""
    n = int(round(bar))
    bars = int(round((entry - pre) / bar))  # ``n`` is rounded up for some tempos: eight bars would read as seven
    intro = levels(audio[pre : max(pre + n, entry - n)], rate)
    refs = references(audio, entry, bar, rate)
    after = levels(audio[entry : entry + int(round(LEVEL_AFTER_BARS * bar))], rate)
    level_check, bass_check = level_checks(audio, rate, bpm, bars)
    bass, bass_ref = bass_check.value or 0.0, "fullest" if quiet_entry(refs) else "after"
    under = intro["rms"] - refs["fullest"]["rms"]
    near = intro["rms"] - refs["after"]["rms"]
    per_bar = [_db(audio[pre + k * n : pre + (k + 1) * n].mean(axis=1)) for k in range(min(6, max(1, bars - 1)))]
    steady = float(np.max(np.abs(np.array(per_bar) - np.median(per_bar))))
    rise = _db(audio[entry - n : entry]) - _db(audio[pre : entry - n])
    failed = {
        "under_fullest": under < -MAX_UNDER_FULLEST_DB,
        "after": not quiet_entry(refs) and abs(near) > AFTER_WINDOW_DB,
        "intro_level": not level_check.passed,
        "bass": not bass_check.passed,
        "steady": steady > STEADY_LIMIT_DB,
        "last_bar": rise > MAX_LAST_BAR_RISE_DB,
    }
    measured = {
        "after_db": {
            "rms": round(near, 2),
            "k": round(intro["k"] - after["k"], 2),
            "bass": round(intro["bass"] - refs["after"]["bass"], 2),
        },
        "under_fullest_db": round(under, 2),
        "fullest_from_bar": refs["fullest"]["from_bar"],
        "bass_off_db": round(bass, 2),
        "bass_reference": bass_ref,
        "steady_db": round(steady, 2),
    }
    return measured, {"cannot_meet": [k for k, v in failed.items() if v]}
