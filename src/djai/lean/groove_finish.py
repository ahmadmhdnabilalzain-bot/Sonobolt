"""The last step of the groove intro (``docs/products/INTROS-V3.md``): join the intro to the song and finish the file.

``finish(groove, song)`` lays out 10 ms of pre-roll, the groove, then the song from ``groove.entry_bar``. It may add one
treatment to the last bars (a noise riser, a drum fill, or a clean drop), keeps the song's vocal pickup, puts the intro
about 2 dB under the fullest 8 bars that follow (INTROS-V3 acceptance 2) with one gain, turns its bass by a few dB with a
low shelf if it is off, keeps the last bar from jumping, and holds the true peak of the whole file under -1 dBTP. Last,
``standard_level`` puts the whole file at the published loudness (DJAI-496). The beat is never muted or stretched.

Shapes (``auto`` picks one from measured facts and reports why): ``straight``, ``riser``, ``fill``, ``riser+fill``,
``drop``.

Limits: the thresholds behind ``auto`` were set on a small set of songs and are heuristics, not probabilities; when the
song is quiet right after the entry the intro is louder than what follows it (warned); a bass difference beyond the
shelf's 6.5 dB is reported, not forced; unevenness inside the groove is reported, not repaired; the fill assumes a backbeat
on beat 2 or 4; nothing here has been listened to.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import butter, sosfilt, sosfiltfilt

from . import fades, fx, loudness
from .groove_types import BEATS, STEMS, Edit, Groove, Song
from .intro_fx import freeverb
from .limiter import peak_envelope, smooth_gain, true_peak_db
from .standard_level import CEILING_DBTP, CODEC_MARGIN_DB, to_standard

SHAPES = ("straight", "riser", "fill", "riser+fill", "drop")

PREROLL_S = 0.010  # the contract: beat 1 of the file 10 ms after the start
FACT_BARS = 4  # the shape is decided on this many bars each side of the switch
LEVEL_AFTER_BARS = 8  # the level references are 8-bar spans: the one after the entry, and the fullest one
FULLEST_WITHIN_BARS = 40  # ... among this many bars after the entry (INTROS-V3 acceptance 2)
UNDER_FULLEST_DB = 2.0  # aim: reference median 2.2 under the fullest 8 bars
MAX_UNDER_FULLEST_DB = 4.0  # never further under the fullest part than this
AFTER_WINDOW_DB = 3.0  # ... and within this of the 8 bars after the entry, when both can hold
QUIET_ENTRY_DB = MAX_UNDER_FULLEST_DB + 3.0  # the entry this far under the fullest part: both rules cannot hold
MARGIN_DB = 0.2  # aim this far inside a limit, so another meter's rounding does not fail it
BASS_WINDOW_DB = 3.0  # bass within this of its reference
SHELF_HZ = 160.0  # corner of the zero-phase low shelf: nearly its full gain in the band the bass is read in (< 120 Hz)
SHELF_ORDER = 4  # ... and nearly none an octave above
SHELF_RANGE_DB = (-6.5, 6.0)  # "about 6 dB": more than this changes what the groove is
SHELF_STEPS = 6
MAX_LAST_BAR_RISE_DB = 1.5  # the last bar against the bars before it
STEADY_LIMIT_DB = 2.0  # bars 1 to 6 against their median
BODY_HZ = 30.0  # sub rumble under this is not level
BASS_HZ = 120.0  # what counts as "the bass" here
MAX_LEVEL_GAIN_DB = (
    12.0  # more than this means the groove itself is wrong; report it instead
)

MAX_INTRO_GR_DB = 3.0  # the intro may not be limited by more than this
SETTLE_MS = 20.0  # the gain is back at 1 by the switch: no release tail into the song

THIN_DRUM_DB = (
    -9.0
)  # entry-bar drums this far under the groove's: the song goes thin (clean drop)
THIN_BAND_DB = -6.0  # the same for the whole instrumental
# the loop comes from the song's fullest part, so the entry rarely beats it as a band; with the vocal or hook it can
RISER_LIFT_DB = 0.2  # the whole song after the entry this far over the groove: it gets bigger
LIFT_BIG_DB = 2.0  # a strong lift starts the riser a bar earlier (bar 6 of 8)
SOFT_LUFS = -16.0  # a soft song gets the riser on the last bar only
SAME_BEAT_CORR = 0.4  # drum-onset correlation above this: the same beat goes on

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
PICKUP_FADE_S = 0.010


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


def bass_off(intro: dict, refs: dict) -> tuple[float, str]:
    """Intro bass minus its reference's bass in dB, and which reference that is (as ``file_check`` picks it)."""
    name = "fullest" if quiet_entry(refs) else "after"
    return intro["bass"] - refs[name]["bass"], name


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
    a = -1 if groove.window_bar is None or groove.source == "beat" else song.at(groove.window_bar)
    if a < n:
        return groove.audio[-n:]
    if groove.source == "mix":
        return song.mix[a - n : a]
    names = [k for k in STEMS if k != "vocals" and (k in groove.layers or not groove.layers)]
    lead = sum(song.stems[k][a - n : a] for k in names or ("drums", "bass", "other"))
    lead = lead * np.float32(groove.report.get("stem_gain") or 1.0)  # the loop stage may have rescaled the stems
    for name, layer in groove.layers.items():
        if name not in STEMS and name != "rest":  # a beat laid on top carries on from the end of its own loop
            lead = lead + layer[-n:]
    return lead


def _onsets(x: np.ndarray, rate: int) -> np.ndarray:
    """Rise of the high-passed energy in 10 ms frames: where the drum hits are."""
    y = sosfilt(butter(2, 60.0, "high", fs=rate, output="sos"), x.mean(axis=1))
    hop = max(1, rate // 100)
    n = len(y) // hop
    e = np.sqrt(np.mean(y[: n * hop].reshape(n, hop) ** 2, axis=1))
    return np.maximum(np.diff(e, prepend=e[:1]), 0.0)


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    n = min(len(a), len(b))
    if n < 4 or a[:n].std() < 1e-9 or b[:n].std() < 1e-9:
        return 0.0
    return float(np.corrcoef(a[:n], b[:n])[0, 1])


def facts(groove: Groove, song: Song) -> dict:
    """What the song does at the entry, compared with the groove that leads into it."""
    rate, e = song.rate, groove.entry_bar
    bar = int(round(song.bar))
    last = slice(len(groove.audio) - bar, len(groove.audio))
    drums = groove.layers.get("drums", groove.audio)
    band = song.instrumental
    first = _span(band, song.at(e), song.at(e + 1))
    after = _span(band, song.at(e), song.at(e + FACT_BARS))
    s_drums = _span(song.stems["drums"], song.at(e), song.at(e + 1))
    own = groove.audio[-FACT_BARS * bar :]
    return {
        "drum_step_db": round(_k_db(s_drums, rate) - _k_db(drums[last], rate), 1),
        "first_bar_step_db": round(_k_db(first, rate) - _k_db(own, rate), 1),
        "lift_db": round(_k_db(after, rate) - _k_db(own, rate), 1),
        "beat_match": round(
            _corr(_onsets(drums[last], rate), _onsets(s_drums, rate)), 2
        ),
        "mix_lift_db": round(
            _k_db(_span(song.mix, song.at(e), song.at(e + FACT_BARS)), rate) - _k_db(own, rate), 1
        ),
        "song_lufs": round(
            _k_db(_span(song.mix, song.at(e), song.at(e + FACT_BARS)), rate) + 2.32, 1
        ),
    }


def choose(f: dict) -> tuple[str, str]:
    """``(shape, reason)`` from ``facts``."""
    if f["drum_step_db"] <= THIN_DRUM_DB or f["first_bar_step_db"] <= THIN_BAND_DB:
        return "drop", (
            f"the song goes thin after the entry (drums {f['drum_step_db']:+.1f} dB, "
            f"band {f['first_bar_step_db']:+.1f} dB against the groove): clean drop"
        )
    if f["mix_lift_db"] >= RISER_LIFT_DB:
        return "riser", f"the song gets bigger after the entry ({f['mix_lift_db']:+.1f} dB): riser into it"
    if f["beat_match"] >= SAME_BEAT_CORR:
        return "straight", (
            f"the same beat goes on (drum-hit match {f['beat_match']:.2f}, "
            f"level {f['mix_lift_db']:+.1f} dB): nothing added"
        )
    return (
        "fill",
        f"the beat changes at the entry (drum-hit match {f['beat_match']:.2f}) without getting bigger: short fill",
    )


def riser_bars(f: dict, n_bars: int) -> int:
    """How many bars the riser covers, counted back from the switch: 2 (bars 7-8 of 8), 3 for a strong lift, 1 if soft."""
    n = 1 if f["song_lufs"] < SOFT_LUFS else 3 if f["mix_lift_db"] >= LIFT_BIG_DB else 2
    return max(1, min(n, n_bars // 2))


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


def pickup_layer(song: Song, groove: Groove) -> tuple[np.ndarray | None, float]:
    """The song's vocal pickup before the entry line, laid over the intro's last beats at the song's own level."""
    beats = float(
        np.clip(groove.report.get("pickup_beats") or 0.0, 0.0, PICKUP_MAX_BEATS)
    )
    e = song.at(groove.entry_bar)
    a = max(0, e - int(round(beats * song.bar / BEATS)))
    n = min(e - a, len(groove.audio))
    if beats <= 0 or n <= 0:
        return None, 0.0
    cut = song.stems["vocals"][e - n : e].astype(np.float64)
    k = max(1, min(int(PICKUP_FADE_S * song.rate), n))
    cut[:k] *= np.linspace(0.0, 1.0, k)[:, None]
    out = np.zeros((len(groove.audio), 2), np.float32)
    out[-n:] = cut
    return out, beats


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


def join(intro: np.ndarray, song: Song, line: int) -> tuple[np.ndarray, int]:
    """``intro`` (whose last frame is just before the switch) crossfaded into the song's own audio just before ``line``.
    Returns the new intro tail (same length) and the frame, counted from its start, where the fade begins.
    """
    rate = song.rate
    attack = _attack(song, line)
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


def nudge_intro(audio: np.ndarray, entry: int, beat: float, db: float) -> np.ndarray:
    """``audio`` with the intro (up to frame ``entry``) ``db`` louder or quieter, back to 0 dB over the beat before the
    switch so the song is untouched."""
    ramp = max(entry - int(round(beat)), 0)
    gain = np.ones(len(audio), np.float32)
    gain[:ramp] = 10 ** (db / 20)
    gain[ramp:entry] = np.linspace(10 ** (db / 20), 1.0, entry - ramp, dtype=np.float32)
    return audio * gain[:, None]


def finish(groove: Groove, song: Song, *, shape: str = "auto", seed: int = 0, level_nudge_db: float = 0.0) -> Edit:
    """Join ``groove`` to ``song`` at ``groove.entry_bar`` and finish the file (see the module docstring).
    ``level_nudge_db`` moves the intro against the song (a listener's "louder" or "quieter")."""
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

    f = facts(groove, song)
    shape_used, reason = choose(f) if shape == "auto" else (shape, "asked for by name")

    # level: one gain on the whole groove, measured before anything is added to it
    bar_n = int(round(bar))
    own = groove.audio[: max(bar_n, n - bar_n)]
    refs = references(song.mix, line, bar, rate)
    target, level_warning = level_target(refs)

    def gain_for(shelf_db: float) -> float:
        rms = levels(low_shelf(own, rate, shelf_db), rate)["rms"]
        return float(np.clip(target - rms, -MAX_LEVEL_GAIN_DB, MAX_LEVEL_GAIN_DB))

    before = levels(own, rate)
    entry_levels = levels(_span(song.mix, line, song.at(groove.entry_bar + LEVEL_AFTER_BARS)), rate)
    gain_db = gain_for(0.0)
    rest = np.array(song.mix[line:], np.float32)

    def build(g_db: float, shelf_db: float):
        base = low_shelf(groove.audio.astype(np.float32), rate, shelf_db) * np.float32(10 ** (g_db / 20))
        added: dict = {}
        extra = np.zeros_like(base)
        extra_after = None
        if "fill" in shape_used:
            drums = groove.layers.get("drums", groove.audio) * np.float32(10 ** (g_db / 20))
            hits = fill_layer(drums, rate, bar)
            if hits is not None:
                extra += hits
                added["fill"] = "backbeat hits over the last beat"
            else:
                added["fill"] = "skipped: no drum hit to build it from"
        pickup, beats = pickup_layer(song, groove)
        if pickup is not None:
            extra += pickup
            added["pickup_beats"] = beats
        bed, fade_at = join(base, song, line)  # what is added goes through the same crossfade, so nothing doubles
        extra = join(base + extra, song, line)[0] - bed
        if "riser" in shape_used:
            bars = riser_bars(f, groove.n_bars)
            wave, name = riser_layer(bed + extra, rate, bar, bars, seed)
            extra += wave
            added["riser"] = {"preset": name, "bars": bars, "from_bar": groove.n_bars - bars + 1}
            extra_after = crash_layer(rest[:bar_n], rate, beat, seed)
        k_extra, k_bar = keep_last_bar(bed, extra, bar_n)
        extra[-bar_n:] *= np.float32(k_extra)
        intro = bed + extra
        if k_bar < 1.0:
            ramp = np.ones(bar_n, np.float32) * np.float32(k_bar)
            m = int(0.01 * rate)
            ramp[:m] = np.linspace(1.0, k_bar, m)
            intro[-bar_n:] *= ramp[:, None]
        if k_extra < 1.0 or k_bar < 1.0:
            added["last_bar_held_db"] = round(float(20 * np.log10(max(k_extra if k_bar == 1.0 else k_bar, 1e-3))), 1)
        if shape_used == "drop":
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
        audio = np.concatenate([lead * np.float32(10 ** (g_db / 20)) * fade_up, intro, tail]).astype(np.float32)
        return audio, fade_at, added

    # bass: shelve the intro (a few dB at most) towards its reference; each step changes the level, so set it again
    shelf_db = 0.0
    limit = BASS_WINDOW_DB - MARGIN_DB
    for _ in range(SHELF_STEPS):
        shaped = levels(low_shelf(own, rate, shelf_db), rate)
        off = bass_off({k: v + gain_db for k, v in shaped.items()}, refs)[0]
        step = limit - off - 0.05 if off > limit else -limit - off + 0.05 if off < -limit else 0.0
        new = float(np.clip(shelf_db + step, *SHELF_RANGE_DB))
        if new == shelf_db:  # the shelf is used up (or not needed): give way with the level, inside its own limits
            moved = float(np.clip(target + step, *level_range(refs)))
            if moved == target:
                break
            target = moved
        shelf_db = new
        gain_db = gain_for(shelf_db)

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
        floor = gain_for(shelf_db) + refs["fullest"]["rms"] - MAX_UNDER_FULLEST_DB + MARGIN_DB - target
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

    if level_nudge_db:
        audio = nudge_intro(audio, entry, beat, level_nudge_db)
    # the published level (DJAI-496) is decided here, on the whole file; all that is measured below is the final audio
    audio, level = to_standard(audio, rate)
    file_gain_db = float(20 * np.log10(master)) + level["gain_db"]
    peak = level["true_peak_dbtp"]
    at = int(np.argmin(g[:entry]))
    measured, fit = _measure(audio, rate, entry, bar, pre)
    warnings = [level_warning] if level_warning else []
    if level["reason"]:
        warnings.append("loudness: " + level["reason"])
    if fit["cannot_meet"]:
        warnings.append("outside the limits: " + ", ".join(fit["cannot_meet"]))
    report = {
        "shape": shape_used,
        "reason": reason,
        "facts": f,
        "added": added,
        "warnings": warnings,
        "level": {
            "before_db": {k: round(before[k] - entry_levels[k], 2) for k in before},
            "intro_gain_db": round(gain_db, 2),
            "file_gain_db": round(file_gain_db, 2),
            "bass_shelf_db": round(shelf_db, 2),
            **measured,
            **fit,
            "last_bar_change_db": round(_db(audio[entry - bar_n : entry]) - _db(audio[pre : entry - bar_n]), 2),
        },
        "loudness": level,
        "peak": {
            "true_peak_dbtp": peak,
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
    if level_nudge_db:
        report["level_nudge_db"] = level_nudge_db
    return Edit(audio, song.bpm, pre, entry, groove.n_bars, rate, report)


def _measure(audio: np.ndarray, rate: int, entry: int, bar: float, pre: int) -> tuple[dict, dict]:
    """The finished file's intro against its own song: the numbers, and which limits are not met."""
    n = int(round(bar))
    bars = (entry - pre) // n
    intro = levels(audio[pre : max(pre + n, entry - n)], rate)
    refs = references(audio, entry, bar, rate)
    after = levels(audio[entry : entry + int(round(LEVEL_AFTER_BARS * bar))], rate)
    bass, bass_ref = bass_off(intro, refs)
    under = intro["rms"] - refs["fullest"]["rms"]
    near = intro["rms"] - refs["after"]["rms"]
    per_bar = [_db(audio[pre + k * n : pre + (k + 1) * n].mean(axis=1)) for k in range(min(6, max(1, bars - 1)))]
    steady = float(np.max(np.abs(np.array(per_bar) - np.median(per_bar))))
    rise = _db(audio[entry - n : entry]) - _db(audio[pre : entry - n])
    failed = {
        "under_fullest": under < -MAX_UNDER_FULLEST_DB,
        "after": not quiet_entry(refs) and abs(near) > AFTER_WINDOW_DB,
        "bass": abs(bass) > BASS_WINDOW_DB,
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
