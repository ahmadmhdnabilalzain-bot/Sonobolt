"""Native intro: use a song's OWN instrumental opening as its 8-bar intro.

The engine normally generates an 8-bar drums+bass bed (``intro.prepare_track``) and
continues from the song's first sustained vocal bar. When the original song already
has an instrumental passage of exactly 8 bars that leads straight into the first sung
vocal, that passage is the intro instead (it may follow a short spoken / vocal bit at
the very start; the deck then simply starts at the window). Otherwise the generated
intro is used unchanged.

``find_native_intro`` (pure, no I/O) scans the song's own bar grid for the EARLIEST
window of 8 consecutive bars [s, s+8) that passes every test below.

Method (all levels are bar RMS in dB; ``fullsongs.bar_levels_db``):

* (a) vocal-clean: every window bar of the vocal stem is <= singing reference
  - ``VOCAL_CLEAN_REL_DB`` (singing reference = p90 of the vocal stem's bar levels over
  the whole song, ``fullsongs.singing_ref_db``). Backing vocals, humming, ad-libs and
  faint voice all count as vocals because the test is a level threshold on the
  separated vocal stem, not a classifier.
* (b) not near-silent: every window bar of the mix is >= median bar level of the song
  + ``MIN_BAR_REL_DB`` (dead air / fade-in rejected).
* (c) rhythmic: the drum stem is present (>= p90 of the drum stem's bar levels +
  ``DRUM_PRESENT_REL_DB``) in at least ``MIN_DRUM_BARS`` of the 8 bars, so a pad or
  ambience is not taken for a beat.
* (d) the bar grid is regular (``grid_regular``; the caller passes ``Grid.regular``).
* (e) leads directly into the first sustained vocal: bar s+8 and at least
  ``ENTRY_ACTIVE_MIN`` of the next ``ENTRY_LOOKAHEAD`` bars are vocal-active
  (vocal stem above the same threshold), so a stray one-bar tag does not count.
* (f) the entry bar s+8 is <= ``MAX_ENTRY_BAR`` (no hunting through the whole song).
* (h) ASR words (optional ``word_spans``): a bar any ASR word overlaps counts as vocal-active,
  even when the stem level is low (spoken voice-overs, sung words missed by the stem).
* (g) kicks (owner's rule: every intro has them). Kick onsets of the drum stem's low
  band (``grid.kick_strength``, 30-120 Hz) are read on a 16th-note slot grid of the
  regular bar grid (``SLOTS_PER_BEAT`` per beat). A slot is a hit when its onset
  strength is >= ``KICK_SLOT_REL`` x the song's p95 slot strength AND
  >= ``KICK_CONTRAST`` x the median slot strength (so a kick-less song's noise is not
  read as kicks). A window bar "has kick" with >= ``KICK_BAR_MIN_HITS`` hit; those
  bars are never touched. If every bar has a kick nothing is added. Otherwise the
  song's OWN kick loop is established (``find_kick_loop``): in the first stable
  ``KICK_STRETCH_BARS`` bars after the cue (starting no later than
  ``KICK_REF_MAX_GAP_BARS`` after it; a 2- or 4-bar loop only within ``KICK_PHASE_MAX_GAP_BARS``, as its phase is not trusted over a longer gap) the shortest loop length L in (1, 2, 4) whose
  bars repeat -- smallest Jaccard similarity of the hit sets of bars i and i+L over the
  stretch >= ``KICK_LOOP_SIM`` -- with >= ``KICK_MIN_HITS_PER_BAR`` hits per bar on
  average. Taking the MINIMUM (not the mean) keeps a dropped kick at a phrase end part
  of the loop instead of averaging it away. Intro bar k replaces source bar b = s+k and
  gets the real audio of reference bar R + ((b - R) mod L), i.e. the bar at the same
  loop position (a 2-bar alternation stays alternating, a 4-bar phrase keeps its
  dropped kick), taken from the drum stem low-passed at ``KICK_LOWPASS_HZ`` (the
  kick keeps its own sound; hats and snare are removed), laid at gain 1 with
  ``KICK_FADE_S`` equal-power edge fades. No hit is ever synthesized or placed on a
  slot the loop does not have. If the loop cannot be established (low similarity,
  too few kicks, none in the song) the window is refused: generated intro.

``build_native_intro`` returns the same ``(pcm, timeline)`` shapes as
``intro.prepare_track``: audio before the window is dropped; the window plays as
intro bars 0-7 and the body from the entry bar is sample-identical to the source.
The ONLY added audio is (1) the song's own kick layer in window bars that had none
(see (g)) and (2) a riser over the last half bar of intro bar 8 (owner's rule: the
last half bar of every 8-bar intro carries a build-up), reusing the synthesized
``fx`` bank (see ``pick_riser``), levelled by ``riser_gain`` and ending exactly on
the cue frame.

Limits: every threshold is an engineering policy, not calibrated on a corpus; slot
hits are read through 46 ms analysis frames, so jitter in a real separated stem can
break the exact-slot similarity (the safe direction: generated intro); the loop phase
is extrapolated backwards from the reference stretch to the window
(``KICK_REF_MAX_GAP_BARS`` limits the distance); the tail of a reference kick that
crosses a bar line is part of that bar's audio; the vocal stem is a Demucs estimate
(leakage shows up as "vocal" and makes the check refuse, the safe direction); the
riser level is a sample-peak rule on the riser alone, so the summed peak may exceed
the song peak by a fraction of a dB (the mix limiter handles it). Scores here are
heuristics, not probabilities.
"""
from __future__ import annotations

import zlib

import numpy as np

from .grid import kick_strength
from .intro import LOOP_XFADE_BEATS, smooth_loop_seam
from .web.fullsongs import bar_levels_db, singing_ref_db

MIN_NATIVE_BARS = 4             # shortest passage that is accepted (a 4-bar loop block must exist); the rest is filled
INTRO_BARS = 8                  # window length (mix.deck.INTRO_BARS: every deck has an 8-bar intro)

# --- engineering policies, not calibrated on a corpus -------------------------------
VOCAL_CLEAN_REL_DB = -30.0      # window vocal bars <= singing ref + this (same rule as fullsongs.VOCAL_SILENT_REL_DB)
MIN_BAR_REL_DB = -30.0          # window mix bars >= median bar level + this (no dead air)
DRUM_PRESENT_REL_DB = -25.0     # a drum bar is "present" this far under the drum stem's p90 bar
MIN_DRUM_BARS = 7               # of the 8 window bars
ENTRY_LOOKAHEAD = 3             # bars after the entry bar that are also inspected
ENTRY_ACTIVE_MIN = 2            # of those, at least this many must be vocal-active
MAX_ENTRY_BAR = 100             # window must end (vocal entry) at or before this source bar

# --- kicks (engineering policies, not calibrated)
SLOTS_PER_BEAT = 4              # 16th-note slots of the regular bar grid
KICK_SLOT_REL = 0.4             # a slot is a hit at >= this x the song's p95 slot onset strength ...
KICK_CONTRAST = 3.0             # ... and >= this x the median slot strength (noise floor)
KICK_BAR_MIN_HITS = 1           # a window bar with at least this many hits "has kick": left untouched
KICK_LOOP_LENGTHS = (1, 2, 4)   # tried shortest first
KICK_STRETCH_BARS = 8           # stable stretch used to establish the loop (>= 2 repeats of 4)
KICK_LOOP_SIM = 0.8             # min Jaccard of the hit sets of bars i and i+L (0.75 = one of four kicks dropped)
KICK_MIN_HITS_PER_BAR = 2.0     # mean hits per loop bar: fewer is not a kick groove
KICK_REF_MAX_GAP_BARS = 32      # the stretch must start within this many bars after the vocal entry (a real song had
                                # a 17-bar drumless vocal section between the intro and its first groove)
KICK_PHASE_MAX_GAP_BARS = 4     # a 2- or 4-bar loop is phase-extrapolated back to the window only over this distance;
                                # beyond it the loop phase is not trusted (a 1-bar loop has no phase, any gap is fine)
KICK_LOWPASS_HZ = 150.0         # kick band (generative.leadsheet.KICK_MAX_HZ)
KICK_LOWPASS_ORDER = 4
KICK_FADE_S = 0.002             # equal-power edge fades of a laid bar
KICK_PAD_S = 0.1                # silence prepended before measuring (an onset at frame 0 stays visible)

# --- pickup before the entry (engineering policy: the owner's "last half bar" rule)
PICKUP_BAR_FRACTION = 0.5       # pickup zone = last beats_per_bar * this beats (the last half bar) of the final window bar
PICKUP_CONT_S = 0.15            # a pickup "runs on into the entry bar": stem above the clean level this long after the downbeat,
                                # or an ASR word that starts in the zone and ends after the downbeat
PICKUP_WINDOW_S = 0.05          # stem windows used to find where the pickup starts
PICKUP_MAX_OVER_DB = 6.0        # riser peak may exceed the pickup's peak by this much before it is lowered to -5 dB

# --- fills and speech-first cue (engineering policies, not calibrated)
FILL_DEFAULT_LOOP_BARS = 4      # loop length of a passage without a kick loop (>= MIN_NATIVE_BARS bars exist)
LOOP_COPY_SIM_MIN = 0.85        # mean log-mel similarity of bars j, j+L (ears.introcheck: < 0.85 = not a clean repeat)
GROOVE_MIN_KICKS = 2            # a bar with this many kick hits belongs to the groove
CUE_WINDOW_BARS = 4             # effective cue: a sustained vocal = >= CUE_ACTIVE_MIN of these bars vocal-active ...
CUE_ACTIVE_MIN = 3              # ... and at least one ASR word among them

# --- riser over the last half bar (owner's rule, level band -3..-5 dB under the song peak)
RISER_TARGET_REL_DB = -4.0      # riser-alone sample peak re the song's sample peak (default)
RISER_MIN_REL_DB = -5.0         # clamp band: never quieter than this ...
RISER_MAX_REL_DB = -3.0         # ... never louder than this
RISER_FAMILY = "uplifter"       # fx family: noise through a rising filter, anchored at its end


def _db(x: float) -> float:
    return float(20 * np.log10(max(float(x), 1e-12)))


# ---------------------------------------------------------------- kick loop

def kick_slots(drums, bar_frames: list[int], rate: int, beats_per_bar: int = 4) -> np.ndarray:
    """Low-band kick onset strength (``grid.kick_strength``) at every 16th-note slot of
    every bar: array (n_bars, SLOTS_PER_BEAT * beats_per_bar)."""
    n_bars, slots = len(bar_frames) - 1, SLOTS_PER_BEAT * beats_per_bar
    pad = int(KICK_PAD_S * rate)
    bar_s = float(np.median(np.diff(bar_frames))) / rate
    window = min(0.03, 0.25 * bar_s / slots)
    t = [(bar_frames[k] + (bar_frames[k + 1] - bar_frames[k]) * j / slots + pad) / rate
         for k in range(n_bars) for j in range(slots)]
    x = np.asarray(drums, np.float32)
    padded = np.concatenate((np.zeros((pad,) + x.shape[1:], np.float32), x))
    return kick_strength(padded, rate, np.asarray(t), window).reshape(n_bars, slots)


def kick_hits(strength: np.ndarray) -> np.ndarray:
    """Boolean (n_bars, slots) hit matrix from ``kick_slots`` (rule (g) in the module doc)."""
    ref, floor = float(np.percentile(strength, 95)), float(np.median(strength))
    return (strength > 0) & (strength >= KICK_SLOT_REL * ref) & (strength >= KICK_CONTRAST * floor)


def _jaccard(a: np.ndarray, b: np.ndarray) -> float:
    union = int(np.sum(a | b))
    return float(np.sum(a & b)) / union if union else 0.0


def find_kick_loop(hits: np.ndarray, first_bar: int) -> tuple[dict | None, str]:
    """The song's own kick loop in the first stable stretch starting at ``first_bar`` or
    later (<= ``KICK_REF_MAX_GAP_BARS`` after it): ``{"start_bar": R, "loop_bars": L,
    "min_similarity", "hits_per_bar"}`` or ``(None, reason)``. See module doc (g)."""
    last = min(first_bar + KICK_REF_MAX_GAP_BARS, len(hits) - KICK_STRETCH_BARS)
    best = 0.0
    for r in range(first_bar, last + 1):
        for length in KICK_LOOP_LENGTHS:
            if length > 1 and r - first_bar > KICK_PHASE_MAX_GAP_BARS:
                continue
            sim = min(_jaccard(hits[i], hits[i + length]) for i in range(r, r + KICK_STRETCH_BARS - length))
            best = max(best, sim)
            per_bar = float(hits[r:r + length].sum(axis=1).mean())
            if sim >= KICK_LOOP_SIM and per_bar >= KICK_MIN_HITS_PER_BAR:
                return {"start_bar": int(r), "loop_bars": int(length),
                        "min_similarity": round(sim, 3), "hits_per_bar": round(per_bar, 2)}, ""
    return None, (f"no repeating kick loop (best min-similarity {best:.2f} vs {KICK_LOOP_SIM}, "
                  f"or fewer than {KICK_MIN_HITS_PER_BAR:g} hits per bar) in {KICK_STRETCH_BARS}-bar "
                  f"stretches from bar {first_bar}")


def kick_layer(drums, bar_frames: list[int], bar: int, rate: int) -> np.ndarray:
    """The song's own kick for source bar ``bar``: its drum-stem audio low-passed at
    ``KICK_LOWPASS_HZ`` (zero-phase, order ``KICK_LOWPASS_ORDER``), gain 1, equal-power
    ``KICK_FADE_S`` edge fades. Shape (bar frames, channels)."""
    from scipy.signal import butter, sosfiltfilt     # deferred: scipy is heavy

    a, b = int(bar_frames[bar]), int(bar_frames[bar + 1])
    lo, hi = max(0, a - (b - a)), min(len(drums), b + (b - a))      # one bar of context each side
    sos = butter(KICK_LOWPASS_ORDER, KICK_LOWPASS_HZ, btype="low", fs=rate, output="sos")
    x = sosfiltfilt(sos, np.asarray(drums[lo:hi], np.float64), axis=0)[a - lo:a - lo + (b - a)]
    f = max(2, int(KICK_FADE_S * rate))
    ramp = np.sin(np.linspace(0.0, np.pi / 2, f)).reshape((-1,) + (1,) * (x.ndim - 1))
    x[:f] *= ramp
    x[-f:] *= ramp[::-1]
    return x.astype(np.float32)


# ---------------------------------------------------------------- window search

def bar_activity(vocals, bar_frames: list[int], rate: int,
                 word_spans: list[tuple[float, float]] | None = None) -> tuple[np.ndarray, np.ndarray, float]:
    """(vocal-active per bar, vocal-stem bar level dB, singing reference dB).

    A bar is vocal-active when its vocal-stem level is above the singing p90 +
    ``VOCAL_CLEAN_REL_DB`` OR any ASR word (``word_spans``, seconds) overlaps it."""
    n_bars = len(bar_frames) - 1
    sing = singing_ref_db(vocals, bar_frames, 0, n_bars)
    voc = bar_levels_db(vocals, bar_frames, 0, n_bars)
    active = voc > sing + VOCAL_CLEAN_REL_DB
    if word_spans:                                    # a bar with an ASR word is vocal, full stop
        ws = np.asarray(word_spans, np.float64).reshape(-1, 2)
        for k in range(n_bars):
            t0, t1 = bar_frames[k] / rate, bar_frames[k + 1] / rate
            if np.any((ws[:, 0] < t1) & (ws[:, 1] > t0)):
                active[k] = True
    return active, voc, sing


def bar_pickups(vocals, bar_frames: list[int], rate: int, word_spans: list[tuple[float, float]] | None,
                sing: float) -> list[dict | None]:
    """For every bar b: the pickup that sits in its last half bar and runs on into bar b + 1, else None.

    A pickup (owner's rule: a small word or the first vowel of a word the singer then extends)
    is vocal-stem energy above ``sing + VOCAL_CLEAN_REL_DB`` or an ASR word START inside the zone
    (the last ``PICKUP_BAR_FRACTION`` of bar b) that continues into bar b + 1 (an ASR word crossing
    the downbeat, or the stem staying above the clean level ``PICKUP_CONT_S`` after it), while the
    FIRST half of bar b is clean (stem <= the clean level, no ASR word overlapping it). Anything
    else in the zone that does not continue is a stray tag: no pickup. The record: ``start_frame``
    (source), ``frames`` (to the downbeat), ``ms``, ``rel_db`` (zone stem level re singing p90),
    ``kind`` ("word" | "stem")."""
    n_bars = len(bar_frames) - 1
    thr = sing + VOCAL_CLEAN_REL_DB
    ws = np.asarray(word_spans, np.float64).reshape(-1, 2) if word_spans else np.zeros((0, 2))
    out: list[dict | None] = [None] * n_bars
    for b in range(n_bars - 1):
        a, e = int(bar_frames[b]), int(bar_frames[b + 1])
        zs = e - int(round((e - a) * PICKUP_BAR_FRACTION))
        ta, tz, te = a / rate, zs / rate, e / rate
        if ws.size and np.any((ws[:, 0] < tz) & (ws[:, 1] > ta)):
            continue                                          # a word overlaps the first half
        if bar_levels_db(vocals, [a, zs], 0, 1)[0] > thr:
            continue
        zone_lvl = float(bar_levels_db(vocals, [zs, e], 0, 1)[0])
        zone_words = ws[(ws[:, 0] >= tz) & (ws[:, 0] < te)] if ws.size else ws
        if zone_lvl <= thr and not len(zone_words):
            continue                                          # nothing but leakage in the zone
        cont_end = min(len(vocals), e + int(PICKUP_CONT_S * rate))
        crossing = bool(len(zone_words) and np.any(zone_words[:, 1] > te))
        if not (crossing or (cont_end > e and bar_levels_db(vocals, [e, cont_end], 0, 1)[0] > thr)):
            continue                                          # a stray tag: it stops before the entry bar
        if len(zone_words):
            start, kind = max(zs, int(round(float(zone_words[:, 0].min()) * rate))), "word"
        else:
            w = max(1, int(PICKUP_WINDOW_S * rate))
            start, kind = zs, "stem"
            for f in range(zs, e - w + 1, w):
                if bar_levels_db(vocals, [f, f + w], 0, 1)[0] > thr:
                    start = f
                    break
        out[b] = {"start_frame": int(start), "frames": int(e - start), "ms": round((e - start) / rate * 1000, 1),
                  "rel_db": round(zone_lvl - sing, 1), "kind": kind}
    return out


def effective_cue(vocals, drums, bar_frames: list[int], rate: int, word_spans: list[tuple[float, float]] | None,
                  analysis_cue: int, *, beats_per_bar: int = 4, hits: np.ndarray | None = None) -> tuple[int, dict]:
    """The cue the NATIVE path leads into: the analysis cue, except for a speech-first song.

    Rule (pure; the analysis record is never changed): when the analysis cue lies before the
    song's groove starts -- no bar with >= ``GROOVE_MIN_KICKS`` kick hits yet (a spoken opening
    over a drumless pad: the analysis took the speech for the first vocal) -- the effective cue
    is the first bar b at or after the first groove bar that starts a sustained worded vocal:
    bar b vocal-active, >= ``CUE_ACTIVE_MIN`` of the ``CUE_WINDOW_BARS`` bars from b vocal-active
    (``bar_activity``; a bar whose only vocal is a pickup in its last half bar, ``bar_pickups``, is
    not vocal-active: the cue stays on the downbeat bar after the pickup) and at least one ASR word in them (same rule family as the engine's
    sustained-vocal cue). Otherwise the analysis cue. Returns ``(cue, info)``.

    Limit: a SUNG drumless opening followed by a clean rhythmic break and a later vocal looks the
    same by this rule; the deck then starts at the break (``dropped_s`` in the info says how
    much was skipped) -- the native path still needs >= ``MIN_NATIVE_BARS`` clean bars before it."""
    n_bars = len(bar_frames) - 1
    info = {"analysis_cue": int(analysis_cue), "effective_cue": int(analysis_cue)}
    if hits is None:
        hits = kick_hits(kick_slots(drums, bar_frames, rate, beats_per_bar))
    groove = np.flatnonzero(hits.sum(axis=1) >= GROOVE_MIN_KICKS)
    if not len(groove):
        return int(analysis_cue), {**info, "reason": "no kick bar in the song"}
    first = int(groove[0])
    info["first_groove_bar"] = first
    if analysis_cue >= first:
        return int(analysis_cue), {**info, "reason": "analysis cue is in or after the groove"}
    if not word_spans:
        return int(analysis_cue), {**info, "reason": "no ASR words to confirm a sung entry"}
    active, _, sing = bar_activity(vocals, bar_frames, rate, word_spans)
    pk = bar_pickups(vocals, bar_frames, rate, word_spans, sing)
    active = active & np.array([p is None for p in pk])        # a pickup bar is not the first vocal bar: the cue stays on the downbeat after it
    ws = np.asarray(word_spans, np.float64).reshape(-1, 2)
    word_in = np.array([bool(np.any((ws[:, 0] < bar_frames[k + 1] / rate) & (ws[:, 1] > bar_frames[k] / rate)))
                        for k in range(n_bars)])
    for b in range(first, n_bars - CUE_WINDOW_BARS + 1):
        w = slice(b, b + CUE_WINDOW_BARS)
        if active[b] and int(active[w].sum()) >= CUE_ACTIVE_MIN and word_in[w].any():
            return b, {**info, "effective_cue": int(b),
                       "reason": f"analysis cue {analysis_cue} precedes the groove (first kick bar {first})"}
    return int(analysis_cue), {**info, "reason": "no sustained worded vocal after the first kick bar"}


def passage_loop(hits: np.ndarray, s: int, e: int) -> tuple[int, str]:
    """Loop length L (bars) of the passage [s, e) that fills are cut from: the shortest of
    ``KICK_LOOP_LENGTHS`` (< passage length) whose bars repeat (min Jaccard of kick hit sets of
    bars i and i+L over the passage >= ``KICK_LOOP_SIM``, >= ``KICK_MIN_HITS_PER_BAR`` hits per
    bar); else ``FILL_DEFAULT_LOOP_BARS`` (4: a 4-bar block must exist, ``MIN_NATIVE_BARS``).
    Returns (L, "kick" | "default")."""
    for length in KICK_LOOP_LENGTHS:
        if length >= e - s:
            continue
        sim = min(_jaccard(hits[i], hits[i + length]) for i in range(s, e - length))
        if sim >= KICK_LOOP_SIM and float(hits[s:s + length].sum(axis=1).mean()) >= KICK_MIN_HITS_PER_BAR:
            return length, "kick"
    return FILL_DEFAULT_LOOP_BARS, "default"


def intro_equivalents(s: int, k: int, loop_bars: int) -> list[int]:
    """Source bar each of the 8 intro bars plays (or, for a fill bar, copies) when the passage
    is bars [s, s+k): ``g = 8 - k`` fill bars come first and sit in the loop phase of the passage,
    i.e. the bar ``i`` before the passage start is passage bar ``(-i) mod L``::

        k = 6, g = 2, L = 4        passage P0..P5 = source bars s..s+5
        intro bar :  0   1  | 2   3   4   5   6   7
        plays     : P2  P3  | P0  P1  P2  P3  P4  P5     (fill bars are copies)
    """
    g = INTRO_BARS - k
    return [s + ((i - g) % loop_bars) if i < g else s + (i - g) for i in range(INTRO_BARS)]


def find_native_intro(vocals, mix, drums, bar_frames: list[int], rate: int, *,
                      grid_regular: bool, beats_per_bar: int = 4, why: dict | None = None,
                      word_spans: list[tuple[float, float]] | None = None,
                      required_end_bar: int | None = None, hits: np.ndarray | None = None) -> dict | None:
    """The native passage, else ``None`` (reason in ``why["reason"]``).

    ``bar_frames``: source frame of every bar line (bar k = [bar_frames[k], bar_frames[k+1])),
    ``rate``: sample rate, ``word_spans`` (optional): ASR word (start s, end s) pairs; a bar any
    word overlaps is vocal-active, whatever the stem level (spoken voice-overs).
    ``hits``: optional precomputed ``kick_hits(kick_slots(...))``.

    * ``required_end_bar`` None: the earliest window of exactly 8 bars passing (a)-(g) that is
      followed by a sustained vocal (e); a window may start anywhere.
    * Pickup: the last half bar of the passage's final bar may hold a vocal pickup that runs on into the
      entry bar (``bar_pickups``); it is recorded, never counted as contamination.
    * ``required_end_bar`` = the cue (the engine's first-vocal bar, or ``effective_cue``): the
      passage is the longest run of k bars [cue - k, cue), ``MIN_NATIVE_BARS`` <= k <= 8, each
      bar clean (not vocal-active, mix not near-silent) and drums present (all k bars; for k = 8
      one may miss). A bar before the run that is vocal-active -- including a decaying
      reverb tail of a spoken word at -30..-20 dB -- ends the run: it is never loosened.
      The 8 - k missing bars become fill bars (see ``intro_equivalents``). The entry test (e) is not
      applied (the cue is given); ``why`` names the cue and the first rejecting bar.

    Returns ``{"start_bar", "end_bar" (passage), "passage_bars", "fill_bars", "loop_bars",
    "loop_source", "fill_source_bars", "pickup" (``bar_pickups`` record of the final passage bar, or
    None), measured numbers, "kick_bars_found", "kick_bars_added"
    (intro bar indices 0-7), "kick_reference_bar", "kick_loop_bars", "kick_loop_similarity",
    "kick_source_bars"}`` (the last: ``[(intro bar, source bar of the reference audio)]``).
    """
    why = {} if why is None else why
    n_bars = len(bar_frames) - 1
    if not grid_regular:
        why["reason"] = "irregular bar grid"
        return None
    if n_bars < INTRO_BARS + 1 + ENTRY_LOOKAHEAD:
        why["reason"] = "song too short"
        return None
    active, voc, sing = bar_activity(vocals, bar_frames, rate, word_spans)
    if sing <= -90:
        why["reason"] = "no vocal stem content: nothing to lead into"
        return None
    mx = bar_levels_db(mix, bar_frames, 0, n_bars)
    dr = bar_levels_db(drums, bar_frames, 0, n_bars)
    mix_floor = float(np.median(mx)) + MIN_BAR_REL_DB
    drum_floor = float(np.percentile(dr, 90)) + DRUM_PRESENT_REL_DB
    pk = bar_pickups(vocals, bar_frames, rate, word_spans, sing)

    def vocal_free(b: int, final: bool) -> bool:
        """Bar b is clean; the passage's final bar (e - 1) may hold a pickup in its last half bar."""
        return not active[b] or (final and pk[b] is not None)
    kick_reason = ""
    cue_msg = ""
    if required_end_bar is None:
        last_start = min(MAX_ENTRY_BAR - INTRO_BARS, n_bars - INTRO_BARS - 1 - ENTRY_LOOKAHEAD)
        cands = [(s, s + INTRO_BARS) for s in range(0, last_start + 1)]
    else:
        e = int(required_end_bar)
        cue_msg = f"engine cue bar {e}: "
        if e < MIN_NATIVE_BARS or e > n_bars - 1:
            why["reason"] = f"{cue_msg}fewer than {MIN_NATIVE_BARS} bars before it"
            return None
        run = 0
        while (run < INTRO_BARS and e - 1 - run >= 0 and vocal_free(e - 1 - run, run == 0)
               and mx[e - 1 - run] >= mix_floor):
            run += 1
        if run < MIN_NATIVE_BARS:
            b = e - 1 - run
            what = "vocal / ASR word" if active[b] else "near-silent mix"
            why["reason"] = (f"{cue_msg}only {run} clean bars before it (< {MIN_NATIVE_BARS}); first rejecting bar {b} "
                             f"({what}, vocal {voc[b] - sing:.1f} dB re singing)")
            return None
        cands = [(e - k, e) for k in range(run, MIN_NATIVE_BARS - 1, -1)]
    for s, e in cands:
        k = e - s
        if required_end_bar is None:
            if not all(vocal_free(b, b == e - 1) for b in range(s, e)) or (mx[s:e] < mix_floor).any():
                continue
            if not active[e] or int(np.sum(active[e + 1:e + 1 + ENTRY_LOOKAHEAD])) < ENTRY_ACTIVE_MIN:
                continue
        drum_bars = int(np.sum(dr[s:e] >= drum_floor))
        if drum_bars < k - (1 if k == INTRO_BARS else 0):
            why["reason"] = f"{cue_msg}drums present in only {drum_bars} of the {k} passage bars {s}-{e - 1}"
            continue
        if hits is None:
            hits = kick_hits(kick_slots(drums, bar_frames, rate, beats_per_bar))
        if k < INTRO_BARS:
            loop_bars, loop_src = passage_loop(hits, s, e)
        else:
            loop_bars, loop_src = None, None
        equiv = intro_equivalents(s, k, loop_bars or 1)
        found = [i for i in range(INTRO_BARS) if int(hits[equiv[i]].sum()) >= KICK_BAR_MIN_HITS]
        missing = [i for i in range(INTRO_BARS) if i not in found]
        loop, sources = None, []
        if missing:
            loop, kick_reason = find_kick_loop(hits, e)
            if loop is None:
                continue
            r, length = loop["start_bar"], loop["loop_bars"]
            sources = [(i, r + (equiv[i] - r) % length) for i in missing]   # same position in the loop
        why.pop("reason", None)
        return {"start_bar": int(s), "end_bar": int(e), "passage_bars": int(k), "fill_bars": INTRO_BARS - int(k),
                "loop_bars": loop_bars, "loop_source": loop_src,
                "fill_source_bars": [int(equiv[i]) for i in range(INTRO_BARS - k)],
                "max_vocal_rel_db": round(float(voc[s:e].max() - sing), 1),
                "min_mix_rel_db": round(float(mx[s:e].min() - float(np.median(mx))), 1),
                "drum_bars": drum_bars,
                "start_s": round(bar_frames[s] / rate, 3), "end_s": round(bar_frames[e] / rate, 3),
                "singing_ref_db": round(sing, 1), "pickup": pk[e - 1],
                "kick_bars_found": found, "kick_bars_added": missing,
                "kick_reference_bar": loop["start_bar"] if loop else None,
                "kick_loop_bars": loop["loop_bars"] if loop else None,
                "kick_loop_similarity": loop["min_similarity"] if loop else None,
                "kick_source_bars": sources}
    if kick_reason:
        why["reason"] = f"{cue_msg}kick pattern unreliable: {kick_reason}"
    elif "reason" not in why:
        why["reason"] = "no clean 8-bar instrumental window leading into the first vocal"
    return None


# ---------------------------------------------------------------- riser

def pick_riser(seed: int):
    """Deterministic riser preset: one of ``fx.PRESETS`` of family ``RISER_FAMILY``.

    Why this one: ``fx.sweep_for('intro_end')`` may pick a roll or a reverse "sucker",
    which are not build-ups; the ``uplifter`` family (noise through a rising band/high
    pass) is the bank's classic riser, anchored at its end (finishes on the boundary,
    8 ms fade-out so the last sample is 0), high-passed at 150+ Hz (no bass clash)."""
    from .fx import PRESETS      # deferred: fx imports scipy.signal

    pool = [p for p in PRESETS if p.family == RISER_FAMILY and p.anchor == "end"]
    return pool[int(seed) % len(pool)]


def riser_gain(riser: np.ndarray, song_peak: float, rel_db: float = RISER_TARGET_REL_DB) -> tuple[np.ndarray, float]:
    """Scale ``riser`` so ITS sample peak is ``rel_db`` under ``song_peak`` (sample peak of
    the source mix), clamped to the ``RISER_MIN_REL_DB..RISER_MAX_REL_DB`` band. Returns
    (scaled float32, applied rel dB)."""
    rel = float(np.clip(rel_db, RISER_MIN_REL_DB, RISER_MAX_REL_DB))
    peak = float(np.abs(riser).max()) if riser.size else 0.0
    if peak < 1e-12 or song_peak < 1e-9:
        return np.zeros_like(riser, dtype=np.float32), rel
    return (riser * (song_peak * 10 ** (rel / 20) / peak)).astype(np.float32), rel


def add_intro_riser(pm: np.ndarray, cue: int, half_frames: int, rate: int, beats_per_bar: int,
                    song_peak: float, seed: int, *, pickup_peak: float | None = None) -> dict:
    """Add the owner's riser IN PLACE to ``pm`` over the last half bar of an 8-bar intro:
    frames [cue - half_frames, cue), ending exactly on the cue frame (``pm[cue:]`` is never
    touched). Used for native and generated intros alike.

    The riser is ``pick_riser(seed)`` rendered by ``fx.render_fx`` (``beats_per_bar / 2``
    beats) and levelled by ``riser_gain``: the sample peak of the riser ALONE is
    ``RISER_TARGET_REL_DB`` under ``song_peak``, clamped to the band. ``song_peak`` is the
    sample peak of the SOURCE mix, which can exceed 0 dBFS (hot originals decode above full
    scale), so the rule is relative to that number, not to 0 dBFS. What already plays in the
    half bar (the generated bed and roll, or the source audio) does not change the riser's
    level (measured on real songs: the bed alone sits near the song peak, so any cap on the
    SUM silences the riser); the sum is reported as ``sum_peak_rel_db`` only and the master
    gain / limiter downstream handle it. ``pickup_peak`` (native intro with a vocal pickup in this
    half bar): sample peak of the pickup's vocal stem; when the riser alone would exceed it by more
    than ``PICKUP_MAX_OVER_DB`` the riser is lowered to the band's lowest edge (``RISER_MIN_REL_DB``),
    never below, and ``pickup_masked`` says whether it still exceeds the pickup by that much.
    Returns the record kept in ``deck.info["intro_riser"]``.
    """
    from .fx import render_fx       # deferred: fx imports scipy.signal

    n, a = int(half_frames), int(cue) - int(half_frames)
    preset = pick_riser(seed)
    riser, rel = riser_gain(render_fx(preset, n, rate, seed, beats=beats_per_bar / 2), song_peak)
    if riser.ndim != pm.ndim:
        riser = riser[:, 0]
    peak = float(np.abs(riser).max()) if riser.size else 0.0
    extra = {}
    if pickup_peak is not None and pickup_peak > 0 and peak > 0:
        extra = {"pickup_peak_db": round(_db(pickup_peak), 2), "lowered_for_pickup": False}
        if peak > pickup_peak * 10 ** (PICKUP_MAX_OVER_DB / 20):
            riser, rel = riser_gain(riser, song_peak, RISER_MIN_REL_DB)
            peak = float(np.abs(riser).max())
            extra["lowered_for_pickup"] = True
        extra["riser_minus_pickup_db"] = round(_db(peak) - _db(pickup_peak), 2)
        extra["pickup_masked"] = bool(peak > pickup_peak * 10 ** (PICKUP_MAX_OVER_DB / 20))
    pm[a:cue] += riser
    rel_peak = round(_db(peak) - _db(song_peak), 2)
    return {"source": "fx.render_fx", "kind": preset.name, "family": preset.family, "frames": n,
            "start_frame": int(a), "half_bar_start_frame": int(a), "end_frame": int(cue),
            "target_rel_db": RISER_TARGET_REL_DB, "applied_rel_db": rel,
            "song_peak_db": round(_db(song_peak), 2), "song_peak_is": "sample peak of the source mix (dB re full scale)",
            "riser_peak_db": round(_db(peak), 2), "riser_peak_rel_db": rel_peak, "peak_rel_db": rel_peak,
            "sum_peak_rel_db": round(_db(float(np.abs(pm[a:cue]).max())) - _db(song_peak), 2), **extra}


# ---------------------------------------------------------------- builder

class NativeIntroRefused(ValueError):
    """The assembled native intro would be audibly wrong (e.g. a harsh fill seam): use the generated intro."""


def measure_intro_seam(pm: np.ndarray, bars: list[int], seam_bar: int, rate: int, loop_bars: int) -> dict:
    """The fill->passage seam at intro bar line ``seam_bar``, by the rules of ``ears.introcheck``'s
    loop-seam critic (same primitives and thresholds):

    * ``seam_jump_excess_db``: |RMS of the 30 ms after - before| (``intro._edge_db``, as
      ``intro.loop_seam``) at the seam minus the median of the other bar lines 1-7;
    * ``seam_click_db``: 4 kHz high-passed peak (+-3 ms) at the seam over the loudest other bar line;
    * ``loop_copy_similarity``: mean log-mel similarity (``_bar_features``) of intro bar j and j + L
      for the fill bars j (the passage really repeats with period L), None when no pair exists.
    ``audible`` is True when the excess is > ``SEAM_JUMP_DB``, the click is > ``SEAM_CLICK_DB`` or the
    similarity is < ``LOOP_COPY_SIM_MIN``."""
    from .ears.common import SR, band, resample, to_mono       # deferred: the ears package is heavy
    from .ears.introcheck import SEAM_CLICK_DB, SEAM_JUMP_DB, _bar_features
    from .intro import EDGE_S, _edge_db

    x = to_mono(np.asarray(pm[:bars[INTRO_BARS] + int(EDGE_S * rate) + 1]))
    n = max(1, int(EDGE_S * rate))
    jumps = {i: abs(_edge_db(x, bars[i], n, True) - _edge_db(x, bars[i], n, False)) for i in range(1, INTRO_BARS)}
    excess = jumps[seam_bar] - float(np.median([v for i, v in jumps.items() if i != seam_bar]))
    xs = resample(x[:bars[INTRO_BARS]], rate, SR)
    hp = band(xs, SR, 4000.0, None, order=2)
    w = int(0.003 * SR)

    def pk(i):
        c = int(bars[i] / rate * SR)
        return float(np.abs(hp[max(0, c - w):c + w]).max())
    click = 20 * np.log10((pk(seam_bar) + 1e-9) / (max(pk(i) for i in range(1, INTRO_BARS) if i != seam_bar) + 1e-9))
    feats = _bar_features(xs, [b / rate for b in bars[:INTRO_BARS + 1]])
    pairs = [(j, j + loop_bars) for j in range(seam_bar) if j + loop_bars < INTRO_BARS]
    sim = float(np.mean([float(np.dot(feats[a], feats[b]) / len(feats[a])) for a, b in pairs])) if feats and pairs else None
    audible = bool(excess > SEAM_JUMP_DB or click > SEAM_CLICK_DB or (sim is not None and sim < LOOP_COPY_SIM_MIN))
    return {"seam_bar": int(seam_bar), "seam_jump_excess_db": round(excess, 2), "seam_click_db": round(float(click), 1),
            "loop_copy_similarity": None if sim is None else round(sim, 3), "audible": audible}


def build_native_intro(mix: np.ndarray, vocals: np.ndarray, drums: np.ndarray, bar_frames: list[int],
                       found: dict, rate: int, beats_per_bar: int, *, seed: int = 0,
                       riser: bool = True) -> tuple[dict, dict]:
    """Prepared PCM + timeline for the passage ``found`` by ``find_native_intro`` (same
    shapes as ``intro.prepare_track``).

    The 8-bar intro is ``g = 8 - k`` fill bars + the k passage bars (g = 0 for a full window):

    * fill bars are copies (mix and vocal stem, so the deck arrays stay aligned) of the passage
      bars named in ``found["fill_source_bars"]`` (loop phase kept, see ``intro_equivalents``);
      the seam fill -> passage is smoothed by ``intro.smooth_loop_seam`` (the engine's loop
      restart: ``LOOP_XFADE_BEATS`` equal-power crossfade into the source's own preceding audio,
      ending on the bar line; 3 ms ease when that audio carries vocals) and measured by
      ``measure_intro_seam``; an audible seam raises ``NativeIntroRefused``;
    * the passage and the body after it are the source from the passage start on, sample-identical
      (apart from the added layers below and the seam's 3 ms ease in the direct mode);
    * added: the song's own kick layer in intro bars of ``found["kick_source_bars"]``
      (``kick_layer``, same loop position) and, unless ``riser`` is False, the riser
      (``add_intro_riser``) in the last half bar, ending exactly on the cue frame. The vocal stem
      is untouched.

    Stereo (frames, channels) float arrays only; ``pm`` / ``pv`` are new float32 arrays that share no memory
    with the inputs.

    ``tl``: ``bar_frames`` with prepared bar 0 = first fill bar (or the passage start) and bar 8 =
    the cue; ``cue_bar_source = end_bar``; ``prefix_frames = 0``; ``pickup_frames`` = the pickup's
    frames before the cue (as ``intro.vocal_pickup``: the vocal stem before the cue that the mixer
    carries; here it is already part of the intro audio, kept sample-identical);
    ``intro_kind = "native"``; ``dropped_frames`` = source audio before the passage;
    ``kick`` / ``riser`` / ``seam`` = what was added; neutral donor/bed keys (no generated bed).
    """
    if np.ndim(mix) != 2 or np.ndim(vocals) != 2:
        raise ValueError("build_native_intro needs stereo (frames, channels) audio")    # the finder alone also takes mono
    start_bar = int(found["start_bar"])
    k = int(found.get("passage_bars", INTRO_BARS))
    fill_src = [int(b) for b in found.get("fill_source_bars", [])]
    g = INTRO_BARS - k
    a = int(bar_frames[start_bar])
    cue_src = start_bar + k
    fill_mix = [np.asarray(mix[bar_frames[x]:bar_frames[x + 1]], np.float32) for x in fill_src]
    fill_voc = [np.asarray(vocals[bar_frames[x]:bar_frames[x + 1]], np.float32) for x in fill_src]
    big_g = int(sum(len(f) for f in fill_mix))
    pm = np.concatenate(fill_mix + [np.asarray(mix[a:], np.float32)]) if g else np.array(mix[a:], np.float32, copy=True)
    pv = np.concatenate(fill_voc + [np.asarray(vocals[a:], np.float32)]) if g else np.array(vocals[a:], np.float32, copy=True)
    lens = np.cumsum([0] + [len(f) for f in fill_mix])
    bars = [int(v) for v in lens] + [big_g + int(b) - a for b in bar_frames[start_bar + 1:]]
    cue = bars[INTRO_BARS]
    seam = None
    if g:
        xf = int(round((bar_frames[start_bar + 1] - bar_frames[start_bar]) * LOOP_XFADE_BEATS / max(1, beats_per_bar)))
        pre = np.asarray(mix[a - xf:a], np.float32) if 0 < xf <= a else None
        if pre is not None:
            v = float(10 * np.log10(np.mean(np.square(np.asarray(vocals[a - xf:a], np.float64))) + 1e-12))
            if v > found.get("singing_ref_db", 0.0) + VOCAL_CLEAN_REL_DB:
                pre = None                                  # the audio before the passage carries a voice: ease instead
        seam = smooth_loop_seam(pm, big_g, pre, rate)
    added = []
    for i, src_bar in found.get("kick_source_bars", []):
        layer = kick_layer(drums, bar_frames, src_bar, rate)
        m = min(len(layer), bars[i + 1] - bars[i])
        pm[bars[i]:bars[i] + m] += layer[:m] if pm.ndim == layer.ndim else layer[:m, 0]
        added.append({"intro_bar": int(i), "source_bar": int(src_bar),
                      "layer_peak": round(float(np.abs(layer).max()), 4)})
    if g:
        seam = {**seam, **measure_intro_seam(pm, bars, g, rate, int(found.get("loop_bars") or FILL_DEFAULT_LOOP_BARS))}
        if seam["audible"]:
            raise NativeIntroRefused(
                f"fill seam audible (jump excess {seam['seam_jump_excess_db']} dB, click {seam['seam_click_db']} dB, "
                f"loop-copy similarity {seam['loop_copy_similarity']})")
    song_peak = float(np.abs(mix).max()) if len(mix) else 0.0
    pk = found.get("pickup")
    pk_peak = None
    if pk:                                      # the source's own pickup stays exactly as it is (it is part of the song)
        pk_peak = float(np.abs(vocals[pk["start_frame"]:pk["start_frame"] + pk["frames"]]).max())
    riser_rec = (add_intro_riser(pm, cue, (bars[INTRO_BARS] - bars[INTRO_BARS - 1]) // 2, rate,
                                 beats_per_bar, song_peak, seed, pickup_peak=pk_peak) if riser else None)
    tl = {
        "bar_frames": bars, "intro_bars": INTRO_BARS, "intro_kind": "native",
        "cue_bar_source": int(cue_src), "cue_frame_source": a + (cue - big_g),
        "prefix_frames": 0, "pickup_frames": int(pk["frames"]) if pk else 0, "dropped_frames": a,
        "pickup": ({**pk, "prepared_start_frame": int(cue - pk["frames"])} if pk else None),
        "passage_bars": k, "fill_bars": g, "fill_frames": big_g,
        "donor": {"bar": None, "frames": [], "metrics": {}, "bed_policy": None, "seam": {}},
        "intro_info": {"source": "native", "start_bar": start_bar, "passage_bars": k},
        "bed": None, "bed_effect": None, "bed_offsets": [], "bed_drums": None, "bed_other_prefix": None,
        "kick": {"found": list(found.get("kick_bars_found", [])), "added": added,
                 "reference_bar": found.get("kick_reference_bar"), "loop_bars": found.get("kick_loop_bars"),
                 "low_pass_hz": KICK_LOWPASS_HZ},
        "seam": seam,
        "riser": riser_rec,
    }
    return {"mix": pm, "vocals": pv}, tl


def asr_word_spans(work) -> list[tuple[float, float]] | None:
    """(start s, end s) of every ASR word of the track's work dir (``asr_mvsep.json`` first, as
    ``analyze`` reads it, else ``asr.json``); None when there is no transcription."""
    import json
    from pathlib import Path

    for n in ("asr_mvsep.json", "asr.json"):
        f = Path(work) / n
        if f.exists():
            words = json.loads(f.read_text(encoding="utf-8")).get("words") or []
            return [(float(w["start"]), float(w["end"])) for w in words]
    return None


def native_seed(name: str) -> int:
    """Stable riser seed from the song's name."""
    return zlib.crc32(name.encode("utf-8")) & 0xFFFFFFFF
