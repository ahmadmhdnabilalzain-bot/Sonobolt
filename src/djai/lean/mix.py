"""Plan and render a multi-track DJ mix (DJAI-002..005, 022..026, 032).

Timeline rules
--------------
* Every track enters with its prepared 8-bar intro (``intro.prepare_track``).
* Track i exits at the end of its 2nd chorus; track i+1's intro covers the
  final ``overlap`` (4–8) bars of that chorus, so the chorus finishes and the
  incoming song's first vocal bar lands on the next downbeat (DJAI-003).
* Only the outgoing song sings during the overlap; the intro is instrumental.
  If the incoming vocal pickup collides with outgoing singing, the outgoing
  vocal is faded just before the pickup (DJAI-004).
* Tempo (DJAI-053): the outgoing song ramps slowly (16 bars) to the midpoint
  BPM, reaching it exactly at the start of its 2nd chorus, and holds it through
  the overlap; the incoming song plays the overlap at the midpoint and ramps
  slowly back to its own BPM afterwards. Pairs more than 10 BPM apart are refused.
* Half/double time (``tempo_frames``): when |2a - b| (or |a - 2b|) <= 10 is the best
  relation, the slow song (70 BPM hip-hop/ballad) plays in the fast song's frame:
  each of its bars is split on beat 3 into two half bars, each one bar of the fast
  song, so slow downbeats fall on fast bars 1, 3, 5, 7 (slow 4-bar phrase = fast
  8-bar phrase). Midpoint, overlap (8 fast bars = 4 slow bars) and ramps count fast
  bars. A run of slow songs blended directly stays in the fast frame, so the tempo
  never switches frame in a song.
* Half/double-time handover (DJAI-076, "8 bars become 16 or 4"): the handover
  (outgoing gone, incoming body on its first line) is exactly the end of the
  outgoing mix chorus's last bar, in both directions. The overlap is the second
  half of the outgoing chorus in the outgoing song's own bars: a 138 BPM song's
  16-bar chorus -> its last 8 bars; a 72 BPM song's 8-bar chorus -> its last 4
  native bars (= 8 fast bars). The incoming 8-bar intro is placed so it ENDS on
  that same downbeat. Fast -> slow: the slow intro's 8 native bars are 16 fast bars,
  twice the outgoing half chorus, so only its second half (native intro bars 4-7,
  a 4-bar phrase starting on a slow downbeat) plays under the chorus. Chosen over
  starting the slow intro 16 fast bars early: that would lay the intro under the
  whole chorus (its first, peak half too) and move the bass swap off the chorus's
  second half; the 4-bar half intro keeps one phrase-aligned 8-fast-bar overlap
  for every join. Slow -> fast with a 16-native-bar slow chorus (16 fast-bar half):
  the fast intro is only 8 bars, so it covers the chorus's last quarter (4 native
  bars), still ending on the chorus end. Every bar-based move follows the
  outgoing chorus's own bar lines (``_join_units``): the bass swap points snap to
  the slower side's downbeats (start of native out-bars -4/-2 for a fast outgoing,
  -2/-1 for a slow one); the outgoing fade, echo-out and riser span its LAST NATIVE
  bar (one slow bar = 2 fast bars), ending on the handover; the intro fader eases
  back and the beat alignment stops at that bar's start. Half/double-time joins
  need an even overlap (a slow bar is 2 fast bars). The report's ``handovers``
  rows give ``handover_s``, ``outgoing_chorus_end_s``, ``incoming_body_start_s``,
  their differences (asserted 0 within 1 ms) and ``overlap_native_bars_out/in``.
* Bass exchange (DJAI-055): a 150 Hz zero-phase crossover acting as the mixer's
  bass knob. Bars 1–4: outgoing bass untouched, incoming intro at full fader with
  its bass at −12 dB. Bars 5–6: knobs cross (incoming up to 0 dB, outgoing down),
  so from bar 7 all bass is the incoming song's. The outgoing song keeps its vocals and
  mids at full through its last chorus line and fades out inside bar 8, gone
  exactly when the incoming intro ends.
* The last track ends with an 8-bar outro built from its intro bed after its
  3rd chorus when one is detected (DJAI-022/023), else plays to its end.
* Each deck gets one uniform channel trim so all songs play at the same
  integrated loudness (a DJ's gain knob); no per-section level changes.
* One uniform master gain then sets the true peak to ``ceiling_dbtp``; no compression or
  limiting (DJAI-026).
* Beat alignment (ears critique, 4 Nov 2026): before an incoming deck is summed,
  its 2-9 kHz onset envelope (hats/snares/claps: the drum part) in overlap bars
  1..N-1 is cross-correlated with the outgoing deck's as placed; the incoming deck
  is moved by that lag (``MAX_NUDGE_MS`` cap, 1 ms resolution) so the hits land
  together (a 10 ms flam was measured on 16 -> 19).
* Key rule (engineer, 4 Nov 2026): when the two decks' Camelot keys
  (``deck.info['camelot']``, from ``tracks/NN/profile.json``) are incompatible
  (``setplan.camelot_distance`` >= 2: not same, +-1 or relative major/minor), the
  outgoing mids are thinned as below and the melody is dipped harder (below). From
  ``KEY_HARD_DISTANCE`` (or ``key_rule`` force) the
  incoming intro plays the overlap as drums + bass (bass still under the knob
  swap) plus the OTHER's top (high-passed ``KEY_CLASH_OTHER_HP_HZ``, at
  ``KEY_CLASH_OTHER_HP_DB``: hats/percussion) with its harmonic OTHER pulled down ``KEY_CLASH_OTHER_DB``
  (``deck.intro_other``, the bed's OTHER component); the song's harmony comes in
  with the body at the handover downbeat. The outgoing song's instrument mids
  (300 Hz - 3 kHz) are also cut ``KEY_CLASH_OUT_MID_DB`` over the last 2 overlap
  bars. Overrides: ``key_rule`` auto|force|off, ``clash_other_db``, ``clash_mid_db``.
* Melody taming (DJAI-113, ``melody_dips``): the melody is the intro bed's OTHER
  (not drums, vocals or bass). Where the key rule leaves it in the overlap, its
  half-octave bands are measured per bar as played against the outgoing song as
  placed; a band that is one of the melody's own peaks, sticks out over the outgoing
  song and meets it there is dipped by a soft-edged dynamic EQ, more with more key
  distance, moving with the bars and easing to 0 across the outgoing song's last
  native bar, so the song ends the transition at its normal sound. Reported per join
  in ``melody_dips``. Override: ``melody_eq`` off.
* Per-deck overrides from the revise loop (``deck.info['overrides']``):
  ``nudge_ms`` (added to the measured lag; + = later), ``ride_db`` (intro fader
  boost delta), ``bass_min_db`` (incoming bass knob floor), ``riser_db``
  (outgoing riser: + raises the audibility target, - lowers its cap).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import SAMPLE_RATE
from .audio_io import encode_mp3, save_wav, true_peak_dbtp, write_json
from .intro import source_bar_to_prepared
from .manifest import run_manifest
from .stretch import warp

CROSSOVER_HZ = 150.0
BASS_KNOB_MIN_DB = -12.0  # incoming bass knob at minimum during overlap bars 1-4 (DJAI-055)
ECHO_SEND = 0.6           # echo-out return level on the outgoing song's last bar (DJAI-057)
RISER_PEAK_REL = 1.0      # riser peak = RMS of the outgoing song's previous bar (about -10 dB re its peaks)
MAX_NUDGE_MS = 30.0       # cross-correlation fallback: incoming deck moved by at most this
PHASE_NUDGE_MAX_MS = 100.0  # grid-phase alignment (primary): up to this
PHASE_PROM_MIN = 2.5      # beat-folded onset peak / mean of a 4-bar window to trust its phase (ears.beats)
PHASE_PROM_MIN_ALL = 1.6  # ... or of the whole window when no 4-bar window passes
PHASE_BARS = 8            # solo bars each side measured for the grid phase
NUDGE_MIN_MS = 2.0        # smaller lags are left alone
FX_TARGET_MARGIN_DB = 1.5 # risers/sweeps aimed this far over fills.AUDIBLE_TARGET_DB (limiter/ramps)
CUT_INTRO_BARS = 4        # tempo cut: the incoming song drops in on native intro bar 4 (its last 4-bar phrase)
CUT_SWEEP_BARS = 2        # tempo cut: the outgoing high-pass sweep spans its last 2 native bars
CUT_SWEEP_HZ = (40.0, 1800.0)   # ... cutoff rising from / to (the bass leaves first, the echo carries the rest)
CUT_SWEEP_XFADE_S = 0.02  # ... dry-to-wet at its start: the filtered start differs from the dry audio for ~15 ms
CUT_FADE_IN_S = 0.003     # tempo cut: incoming de-click
DIP_OUT_S = 0.005         # the lift guard's incoming dip is gone this long before the downbeat
RISER_KEEP_DB = 1.0       # ... and it leaves a riser at least this over the groove in its own band
LIFT_MAX_DB = 0.5         # join window (last beat / half beat before a handover): fill + riser + intro
                          # lift together at most this much new full-band energy over the groove
                          # (ears.fxcheck calls > FULLBAND_MAX_DB + 3 = +1 dB dominant)
RISER_TRIES = 5           # riser presets tried (the chosen one first) until one is audible
KEY_CLASH_DISTANCE = 2    # Camelot steps from which two keys rub (relative major/minor = 1)
KEY_CLASH_OTHER_DB = -20.0   # incoming intro OTHER during a clashing overlap (strongly reduced)
KEY_CLASH_OTHER_HP_HZ = 2000.0   # ... but its top (hats, shakers, percussion) is kept,
KEY_CLASH_OTHER_HP_DB = -8.0     # high-passed at 2 kHz, 8 dB down: the song is heard arriving
INTRO_TARGET_DB = -5.0    # incoming intro as played (bars 1-4: bass knob down) vs the outgoing song
SEAM_RIDE_MIN_LU = 1.0    # handover loudness step (incoming first bars vs outgoing solo) left alone
SEAM_RIDE_MAX_DB = 4.0    # post-handover fader ride cap, up
SEAM_RIDE_CUT_MAX_DB = 8.0  # ... and down: a song leaving through its quiet bars meets a chorus 7 LU over them
SEAM_OUT_S = 9.5          # the step is judged as the ear compares: median 3 s loudness of the outgoing
SEAM_IN_S = 11.5          # song's last solo seconds, and of the incoming song's first seconds
SEAM_RIDE_PEAK_DBFS = -3.3  # ... and the ridden deck's peaks stay under this (pre-master, -3 dBTP
SEAM_RIDE_MAX_GR_DB = 3.0   # with 0.3 dB inter-sample margin): a lift runs through the transparent
                            # per-song limiter (limiter.py), never more than this reduction
SEAM_RIDE_LEAVE_LU = 0.7    # a ride stops this short of level: part of the step is the song arriving
SEAM_RIDE_HOLD_S = SEAM_IN_S / 2 + 1.5  # held through the median 3 s window of the first SEAM_IN_S, no longer
SEAM_RIDE_BACK_BARS = 1     # ... then back on the channel trim on the first bar line this far on (a chorus must lift)
INTRO_BOOST_MAX_DB = 15.0 # intro fader boost cap (highs only), also capped by the outgoing peaks
INTRO_LIMIT_MAX_DB = 4.0  # ... beyond that peak cap, the boosted intro's peaks are limited (<= this)
KEY_CLASH_OUT_MID_DB = -4.0  # outgoing instrument mids over the last 2 overlap bars
KEY_HARD_DISTANCE = 6     # from this Camelot distance the melody leaves the overlap; closer: graded dips
MEL_BAND_HZ = np.geomspace(150.0, 9600.0, 13)   # melody bands: half octaves over the bass crossover
MEL_NFFT = 4096           # STFT of the dynamic EQ (hop = 1/4)
MEL_MASK_DB = 6.0         # a band this far under the outgoing song is masked: nothing to tame
MEL_PEAK_DB = 6.0         # full weight this far above the melody's own median band
MEL_OUT_RANGE_DB = 30.0   # the outgoing song counts in a band within this of its strongest band
MEL_DEADBAND_DB = 1.0     # smaller dips are left alone
# key distance -> (dip per dB of collision, deepest dip): graded, heavy clash means more dip
MEL_KEY_GRADE = ((0, 0.5, 4.0), (1, 0.5, 4.0), (2, 1.0, 8.0), (3, 1.25, 10.0), (5, 1.5, 12.0))


@dataclass
class Deck:
    name: str
    mix: np.ndarray            # prepared PCM (intro + body [+ outro])
    vocals: np.ndarray         # vocal-only PCM on the same timeline
    bar_frames: list[int]      # prepared bar starts
    bpm: float
    beats_per_bar: int
    exit_bar: int | None = None      # prepared bar where the deck hands over / ends
    trim_db: float = 0.0             # channel gain trim (loudness matching), uniform per deck
    info: dict = field(default_factory=dict)
    intro_other: np.ndarray | None = None   # OTHER (harmonic) part of the intro bed, frames from 0
    # half/double time (``tempo_frames``): bar k's tempo is ``bpm * bar_scale[k]`` (2 = a
    # slow song's half bar played as one bar of the fast song); ``bar_map[j]`` = bar index
    # of native prepared bar j. None = native bars throughout.
    bar_scale: list[int] | None = None
    bar_map: list[int] | None = None
    # entry / exit tempo (native BPM) for songs whose tempo changes: the tempo at the
    # incoming cue and over the outgoing overlap; None = measured from the bars
    # (``entry_exit_bpm``)
    bpm_in: float | None = None
    bpm_out: float | None = None


INTRO_BARS = 8   # every prepared deck starts with an 8-bar intro; its cue is native bar 8


def bar_scale(d: "Deck", k: int) -> int:
    if not d.bar_scale:
        return 1
    return int(d.bar_scale[min(max(k, 0), len(d.bar_scale) - 1)])


def bar_bpm(d: "Deck", k: int) -> float:
    """Tempo at which bar ``k`` of ``d`` is a ``beats_per_bar`` bar: the native BPM,
    doubled on bars that are a slow song's half bars (half/double-time blend)."""
    return d.bpm * bar_scale(d, k)


def vbar(d: "Deck", k: int) -> int:
    """Bar index of native prepared bar ``k`` (differs only on half/double-time decks)."""
    if not d.bar_map:
        return int(k)
    return int(d.bar_map[min(max(int(k), 0), len(d.bar_map) - 1)])


def cue_bar(d: "Deck") -> int:
    """Bar index where the deck's song proper starts (end of its 8-bar intro)."""
    return vbar(d, INTRO_BARS)


def join_relation(a: float, b: float, max_gap: float = 10.0, slack: float = 0.05
                  ) -> tuple[float, str]:
    """Best tempo relation of a blend a -> b: (gap, mode). ``direct`` = |a - b|;
    ``double`` = the outgoing a is the slow song, |2a - b| (a played in b's frame);
    ``half`` = the incoming b is the slow song, |a - 2b|. Gaps are measured in the
    fast frame (as ``setplan.bpm_gap``); a direct join within ``max_gap`` always wins."""
    direct = abs(a - b)
    if direct <= max_gap + slack:
        return direct, "direct"
    return min([(direct, "direct"), (abs(2 * a - b), "double"), (abs(a - 2 * b), "half")],
               key=lambda o: (o[0], o[1] != "direct"))


def double_bars(d: "Deck", intro_scale: int, body_scale: int) -> "Deck":
    """Deck ``d`` with its intro (native bars < 8) and/or body (bars >= 8) split into
    half bars, each played as one bar of the fast song (scale 2). The slow song's
    downbeat therefore always starts an (odd-numbered, counted from 1) fast bar: its
    4-bar phrase is the fast song's 8-bar phrase. Every bar splits at its midpoint
    (beat 3 of a 4-beat bar), so each half holds as many fast beats as the native
    bar has slow beats (``bar_beats``). Audio arrays and the ``info`` dict are shared
    with ``d`` (render's info writes reach the caller)."""
    from dataclasses import replace
    bf = [int(b) for b in d.bar_frames]
    frames, scale, bmap = [], [], []
    for k in range(len(bf) - 1):
        s = intro_scale if k < INTRO_BARS else body_scale
        bmap.append(len(frames))
        frames.append(bf[k])
        if s == 2 and bf[k + 1] - bf[k] >= 2:
            frames.append(bf[k] + (bf[k + 1] - bf[k] + 1) // 2)
            scale += [2, 2]
        else:
            scale.append(1)
    bmap.append(len(frames))
    frames.append(bf[-1])
    return replace(d, bar_frames=frames, bar_scale=scale, bar_map=bmap,
                   exit_bar=None if d.exit_bar is None else bmap[min(d.exit_bar, len(bmap) - 1)])


def tempo_frames(decks: list["Deck"], max_gap: float = 10.0,
                 bpms: list[tuple[float, float]] | None = None,
                 allow_cuts: bool = False, short_joins: dict[int, str] | None = None
                 ) -> tuple[list["Deck"], list[dict]]:
    """Decks re-barred for half/double-time joins, plus one record per join.

    The slow side of a ``double``/``half`` join plays in the fast song's frame (its
    beat grid doubled, as a DJ doubles a hip-hop track's grid to mix it with house).
    Frames chain along the set: a slow song blended directly with another slow
    song puts that one in the fast frame too, so the frame never switches inside a
    song and ``tempo`` stays continuous (``whole_deck``). Only if that would need a
    4x frame (a set drifting through two doublings) does each deck switch frame at
    its cue instead (``regions``: a ``double`` join doubles the outgoing deck's body,
    a ``half`` join the incoming deck's intro; tempo is continuous in real time but
    reads as a 2x step in ``tempo``). Raises ValueError for a join > ``max_gap`` in
    every relation. ``bpms``: per deck (entry, exit) native BPM; a join compares the
    outgoing song's exit tempo with the incoming song's entry tempo (default: ``bpm``).

    ``allow_cuts``: a join no relation can blend, across different meters (a 3-beat
    bar cannot lie on a 4-beat bar without a third of stretch), or in ``short_joins``
    (join index -> why: a deck too short to blend, see ``plan``) becomes a tempo cut
    (``mode`` 'cut', see ``plan``) instead of a ValueError or a stretched blend; a cut
    ends the frame chain (each side keeps its own frame)."""
    bpms = bpms or [(d.bpm, d.bpm) for d in decks]
    joins = []
    for k, (a, b) in enumerate(zip(decks, decks[1:])):
        ao, bi = bpms[k][1], bpms[k + 1][0]
        gap, mode = join_relation(ao, bi, max_gap)
        meter = a.beats_per_bar != b.beats_per_bar
        short = (short_joins or {}).get(k)
        if allow_cuts and (gap > max_gap + 0.05 or meter or short):
            joins.append({"from": a.name, "to": b.name, "mode": "cut", "gap_bpm": round(abs(ao - bi), 2),
                          "best_relation": mode, "best_relation_gap_bpm": round(gap, 2),
                          "reason": short or (f"different meters ({a.beats_per_bar} vs {b.beats_per_bar} beats per bar)"
                                              if meter and gap <= max_gap + 0.05 else
                                              f"{abs(ao - bi):.1f} BPM apart (best relation {mode}: {gap:.1f})")})
            continue
        if gap > max_gap + 0.05:
            raise ValueError(f"{a.name}→{b.name}: {abs(ao - bi):.1f} BPM apart (exit {ao:.1f} -> "
                             f"entry {bi:.1f}; half/double: {min(abs(2 * ao - bi), abs(ao - 2 * bi)):.1f}); "
                             f"blending allows at most {max_gap:g} BPM")
        if mode != "direct" and meter:
            # a 3/4 slow bar is 1.5 bars of a 4/4 fast song: no phrase-aligned mapping
            raise ValueError(f"{a.name}→{b.name}: half/double-time blend needs the same meter "
                             f"({a.beats_per_bar} vs {b.beats_per_bar} beats per bar)")
        joins.append({"from": a.name, "to": b.name, "mode": mode, "gap_bpm": round(gap, 2)})
    e = [0]
    for j in joins:
        e.append(e[-1] + (1 if j["mode"] == "half" else -1 if j["mode"] == "double" else 0))
    # a tempo cut ends the frame chain: every blend-connected run is normalised on its own
    seg0 = 0
    for k in range(len(decks)):
        if k == len(decks) - 1 or joins[k]["mode"] == "cut":
            lo = min(e[seg0:k + 1])
            e[seg0:k + 1] = [x - lo for x in e[seg0:k + 1]]
            seg0 = k + 1
    policy = "whole_deck" if max(e) <= 1 else "regions"
    if policy == "whole_deck":
        frames = [(2 ** x, 2 ** x) for x in e]
    else:
        frames = [(2 if i > 0 and joins[i - 1]["mode"] == "half" else 1,
                   2 if i < len(decks) - 1 and joins[i]["mode"] == "double" else 1)
                  for i in range(len(decks))]
    out = []
    for d, (si, sb) in zip(decks, frames):
        d.info.pop("tempo_frame", None)          # stale from an earlier revise round
        if si == sb == 1:
            out.append(d)
            continue
        out.append(double_bars(d, si, sb))
        d.info["tempo_frame"] = {"native_bpm": d.bpm, "policy": policy,
                                 "intro_bars_per_native_bar": si, "body_bars_per_native_bar": sb,
                                 "note": "2 = each native bar plays as 2 bars of the fast frame"}
    for k, j in enumerate(joins):
        fa, fb = frames[k][1], frames[k + 1][0]
        ao, bi = bpms[k][1], bpms[k + 1][0]
        if j["mode"] == "cut":
            j.update({"policy": policy, "exit_entry_bpm": [round(ao, 2), round(bi, 2)],
                      "frame_bpm": [round(ao * fa, 2), round(bi * fb, 2)], "meet_bpm": None,
                      "slow_song": None})
            continue
        j.update({"policy": policy, "exit_entry_bpm": [round(ao, 2), round(bi, 2)],
                  "frame_bpm": [round(ao * fa, 2), round(bi * fb, 2)],
                  "meet_bpm": round((ao * fa + bi * fb) / 2, 3),
                  "slow_song": decks[k].name if j["mode"] == "double" else
                  decks[k + 1].name if j["mode"] == "half" else None})
    return out, joins


def native_tempo(d: "Deck", rate: int = SAMPLE_RATE) -> np.ndarray:
    """Tempo of every bar of ``d`` as recorded (its own length), in that bar's frame
    (x ``bar_scale``), counting a re-barred bar's beats against the deck's typical bar.
    A bar within 2 frames of the length ``d.bpm`` implies reads exactly ``d.bpm`` (a
    steady grid stays steady). If the bars do not fit ``rate`` at all (more than 25 %
    off ``d.bpm``: synthetic decks at another rate), lengths are read relative to the
    deck's median bar instead."""
    bf = np.asarray(d.bar_frames, np.float64)
    L = np.diff(bf)
    if len(L) == 0 or d.bpm <= 0:
        return np.full(len(L), float(d.bpm))
    sc = np.array([bar_scale(d, k) for k in range(len(L))], np.float64)
    nl = np.maximum(L * sc, 1.0)                     # native-bar-equivalent length
    bpb = d.beats_per_bar
    ref = rate * 60.0 * bpb / d.bpm                  # native bar length at d.bpm
    typ = float(np.median(nl[:-1] if len(nl) > 2 else nl))
    if not 0.75 < typ / ref < 1.25:
        ref = typ
    nb = np.clip(np.round(bpb * nl / ref), 1, 2 * bpb)
    per_beat = nl / nb                                # native frames per beat
    t = d.bpm * (ref / bpb) / per_beat
    t[np.abs(per_beat * bpb - ref) <= 2.0] = d.bpm
    return t * sc


def entry_exit_bpm(d: "Deck", overlap: int = 8, rate: int = SAMPLE_RATE) -> tuple[float, float]:
    """(entry, exit) native BPM of a prepared deck: median tempo of the 8 bars after
    the intro (the song at the incoming cue) and of the last ``overlap`` bars before
    its exit (the outgoing overlap of the mix window). ``d.bpm_in``/``bpm_out`` win
    when set. A song that speeds up (Tití Me Preguntó: 103 -> 111 BPM) is joined at
    the tempo actually played at each end."""
    nat = native_tempo(d, rate) / np.array([bar_scale(d, k) for k in range(len(d.bar_frames) - 1)] or [1])
    def med(a, b):
        seg = nat[max(0, a):max(0, min(b, len(nat)))]
        return float(np.median(seg)) if len(seg) else float(d.bpm)
    c = cue_bar(d)
    b_in = d.bpm_in if d.bpm_in is not None else med(c, vbar(d, INTRO_BARS + 8))
    e = d.exit_bar if d.exit_bar is not None else len(d.bar_frames) - 1
    b_out = d.bpm_out if d.bpm_out is not None else med(e - overlap, e)
    return b_in, b_out


def _lufs(x: np.ndarray, rate: int) -> float | None:
    """BS.1770 loudness of a stereo segment (None when shorter than 0.4 s or silent)."""
    import pyloudnorm
    x = np.asarray(x, np.float64)
    if len(x) < int(0.4 * rate):
        return None
    v = float(pyloudnorm.Meter(rate).integrated_loudness(x))
    return v if np.isfinite(v) and v > -70 else None


def first_section_bars(d: "Deck") -> int:
    """Native bars of the incoming deck's first section after its cue: up to its next
    DJ-edit join (the chorus copy's end), else 8."""
    segs = ((d.info.get("djedit") or {}).get("plan") or {}).get("segments") or []
    nxt = [int(sg["out_start_bar"]) for sg in segs if int(sg.get("out_start_bar", 0)) > INTRO_BARS]
    return int(np.clip(min(nxt) - INTRO_BARS, 4, 16)) if nxt else 8


def _seam_lufs(x: np.ndarray, rate: int) -> float | None:
    """Median short-term loudness (R128 3 s, ungated): what one level sounds like. An integrated
    figure hides a song falling 6 LU in its last bars (39's: -17.3 LUFS, played at -20.2)."""
    from .ears.common import short_term_lufs
    if len(x) < int(3.5 * rate):
        return _lufs(x, rate)
    v = short_term_lufs(x, rate)[1]
    v = v[np.isfinite(v) & (v > -70)]
    return float(np.median(v)) if len(v) else None


def _seam_shape(n: int, a: int, h: int, m: int, e: int, G: float) -> np.ndarray:
    """Fader curve: 1 -> G over [a, h) (cosine), G until m, back to 1 by e."""
    g = np.ones(n, np.float32)
    g[a:h] = 1 + (G - 1) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, max(1, h - a))))
    g[h:m] = G
    g[m:e] = 1 + (G - 1) * (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, max(1, e - m))))
    return g


def seam_ride(out_ref: np.ndarray, y: np.ndarray, local: np.ndarray, overlap: int, d: "Deck",
              rate: int) -> tuple[np.ndarray | None, dict]:
    """Engineer's post-handover fader ride for an incoming deck (gain only).

    Measures the loudness (``_seam_lufs``) of the outgoing song's last ``SEAM_OUT_S`` before
    the overlap (``out_ref``, the mix as summed so far: what the critic and the floor
    compare) against the incoming deck's first ``SEAM_IN_S`` after the handover. A step over
    ``SEAM_RIDE_MIN_LU`` is ridden to within ``SEAM_RIDE_LEAVE_LU`` (capped at
    ``SEAM_RIDE_CUT_MAX_DB`` down and ``SEAM_RIDE_MAX_DB`` up; a lift keeps the deck's peaks under
    ``SEAM_RIDE_PEAK_DBFS`` through the transparent per-song limiter, at most
    ``SEAM_RIDE_MAX_GR_DB`` of reduction): the fader moves over the 2 bars before the handover,
    holds only as long as the ear compares levels (``SEAM_RIDE_HOLD_S``) and returns to the channel
    trim on the first bar line ``SEAM_RIDE_BACK_BARS`` on, or on the first section's end when half a
    bar or more away, so the song's own dynamics are back within its first phrases. Returns
    (gain curve over the deck span or None, report row)."""
    # ponytail: the whole step is ridden on the incoming deck, so a big one rises about 2.5 dB/s.
    # Lifting a quiet outgoing tail instead needs a limiter: its hits already reach the peak ceiling.
    h = int(local[overlap])
    nb = len(local) - 1
    l_out = _seam_lufs(out_ref[-int(SEAM_OUT_S * rate):], rate)
    l_in = _seam_lufs(y[h:h + int(SEAM_IN_S * rate)], rate)
    row = {"outgoing_lufs": None if l_out is None else round(l_out, 2),
           "incoming_lufs": None if l_in is None else round(l_in, 2), "gain_db": 0.0, "applied": False}
    if (d.info.get("overrides") or {}).get("seam_ride") is False:
        row["disabled"] = True
        return None, row
    if l_out is None or l_in is None:
        return None, row
    step = l_in - l_out
    row["step_lu"] = round(step, 2)
    if abs(step) <= SEAM_RIDE_MIN_LU:
        return None, row
    gain_db = float(np.clip(np.sign(step) * SEAM_RIDE_LEAVE_LU - step, -SEAM_RIDE_CUT_MAX_DB, SEAM_RIDE_MAX_DB))
    sec = first_section_bars(d) * max(1, bar_scale(d, cue_bar(d)))
    m = min(h + int(SEAM_RIDE_HOLD_S * rate), int(local[nb]))
    hold = float(np.interp(m, local, np.arange(nb + 1))) - overlap
    back = int(np.ceil(hold + SEAM_RIDE_BACK_BARS))
    if hold + 0.5 <= sec < back:
        back = sec
    e = int(local[min(nb, overlap + back)])
    a = int(local[max(0, overlap - 2)])
    lim = None
    if gain_db > 0:
        # songs already peak at -3 dBTP: a lift goes through the transparent per-song
        # limiter (as the channel trims do), backed off until it needs <= SEAM_RIDE_MAX_GR_DB
        from .limiter import gain_curve
        ceil = 10 ** (SEAM_RIDE_PEAK_DBFS / 20)
        for _ in range(4):
            G = 10 ** (gain_db / 20)
            gs = _seam_shape(len(y), a, h, m, e, G)[a:e]
            lim = gain_curve(np.asarray(y[a:e]) * gs[:, None], ceil, rate)
            # the ride never makes a bar quieter than it was (peaks over the ceiling
            # before the handover come from the intro ride and stay the master's job)
            lim = np.maximum(lim, 1.0 / gs).astype(np.float32)
            gr = -20 * np.log10(max(float(lim[h - a:].min(initial=1.0)), 1e-9))
            if gr <= SEAM_RIDE_MAX_GR_DB + 0.05:
                break
            row["peak_capped"] = True
            gain_db = max(0.0, gain_db - (gr - SEAM_RIDE_MAX_GR_DB))
        else:
            gain_db, lim = 0.0, None
        row["limiter_gr_db"] = round(gr, 2) if lim is not None else None
    if abs(gain_db) < 0.05:
        return None, row
    g = _seam_shape(len(y), a, h, m, e, 10 ** (gain_db / 20))
    if lim is not None:
        g[a:e] *= lim
    row.update(applied=True, gain_db=round(gain_db, 2), ramp_in_bars=int(overlap - max(0, overlap - 2)),
               hold_bars=round(hold, 2), back_at_bar_after_handover=back)
    return g, row


def cut_intro_ride(out_ref: np.ndarray, y: np.ndarray, body: np.ndarray | None, hc: int, beat: int,
                   row: dict, rate: int) -> np.ndarray | None:
    """Fader over the intro phrase a tempo cut drops into, ``y[:hc]`` (gain only).

    Nothing overlaps at a cut, so the intro bed alone is what the floor hears after the
    outgoing song: ``seam_ride`` judges the body behind it, and a bed sits 4-5 LU under
    its song (33's: -20 LUFS against -14.5). Judged on the bed itself: a step over
    ``SEAM_RIDE_MIN_LU`` against the outgoing bars ``out_ref`` is ridden out, through the
    per-song limiter (at most ``INTRO_LIMIT_MAX_DB`` of reduction, as a blend's intro ride)
    and landing on the body's fader (``body``) over the intro's last beat. Returns the
    gain curve over the deck span (or ``body`` when the intro is left alone)."""
    l_out, l_in = _lufs(out_ref, rate), _lufs(y[:hc], rate)
    row.update(intro_lufs=None if l_in is None else round(l_in, 2), intro_gain_db=0.0)
    gain_db = 0.0
    if l_out is not None and l_in is not None and abs(l_in - l_out) > SEAM_RIDE_MIN_LU:
        peak_db = 20 * np.log10(max(float(np.abs(y[:hc]).max()), 1e-9))
        gain_db = float(np.clip(l_out - l_in, -SEAM_RIDE_MAX_DB, SEAM_RIDE_PEAK_DBFS + INTRO_LIMIT_MAX_DB - peak_db))
    if body is None and abs(gain_db) < 0.05:
        return None
    from .limiter import gain_curve
    G = 10 ** (gain_db / 20)
    # the ride never makes a bar quieter than it was
    lim = np.maximum(gain_curve(np.asarray(y[:hc]) * G, 10 ** (SEAM_RIDE_PEAK_DBFS / 20), rate), min(1.0, 1.0 / G))
    g = np.ones(len(y), np.float32) if body is None else body
    g[:hc] = G * lim
    r = min(hc, beat)
    g[hc - r:hc] *= (10 ** (row["gain_db"] / 20) / G) ** np.linspace(0.0, 1.0, r, dtype=np.float32)
    row.update(intro_gain_db=round(gain_db, 2), intro_limiter_gr_db=round(-20 * np.log10(float(lim.min())), 2))
    return g


def bar_beats(d: "Deck", k: int, rate: int = SAMPLE_RATE) -> int:
    """Beats in prepared bar ``k`` of deck ``d``, from its length at the deck's tempo:
    re-barred songs (phase shifts) have 3/5/6-beat bars, which must be warped as
    that many beats, not as ``beats_per_bar``. Half/double-time half bars count
    beats of the fast frame (``bar_bpm``)."""
    if k + 1 >= len(d.bar_frames) or d.bpm <= 0:
        return d.beats_per_bar
    beat = rate * 60.0 / bar_bpm(d, k)
    nb = int(round((d.bar_frames[k + 1] - d.bar_frames[k]) / beat))
    return int(np.clip(nb, 1, 2 * d.beats_per_bar))


def _rdb(x) -> float:
    x = np.asarray(x, dtype=np.float64)
    return float(10 * np.log10(np.mean(x * x) + 1e-12)) if x.size else -120.0


def _smooth(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def echo_out(x: np.ndarray, delay: int, rate: int, feedback: float = 0.5, repeats: int = 8,
             tail: int = 0) -> np.ndarray:
    """Feedback delay ("echo out"): repeats of ``x`` every ``delay`` frames, each
    ``feedback`` quieter, high-passed at 250 Hz so the repeats don't muddy the
    incoming bass. Output length = len(x) + tail."""
    from scipy.signal import butter, sosfilt

    hp = sosfilt(butter(2, 250, "high", fs=rate, output="sos"), x.astype(np.float64), axis=0)
    out = np.zeros((len(x) + tail, 2))
    for k in range(1, repeats + 1):
        a = k * delay
        if a >= len(out):
            break
        seg = hp[:len(out) - a]
        out[a:a + len(seg)] += (feedback ** k) * seg
    return out.astype(np.float32)


def noise_riser(frames: int, rate: int, seed: int = 0, f0: float = 400.0, f1: float = 9000.0
                ) -> np.ndarray:
    """Synthesized riser (copyright-free): stereo white noise through a band-pass
    whose centre sweeps exponentially f0 -> f1, with a rising level; unit peak."""
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((frames, 2))
    n_fft, hop = 2048, 512
    win = np.hanning(n_fft)
    out = np.zeros((frames + n_fft, 2))
    norm = np.zeros(frames + n_fft)
    freqs = np.fft.rfftfreq(n_fft, 1 / rate)
    for start in range(0, frames, hop):
        t = start / max(1, frames - 1)
        fc = f0 * (f1 / f0) ** t
        mask = np.exp(-0.5 * (np.log2(np.maximum(freqs, 1) / fc) / 0.6) ** 2)
        seg = noise[start:start + n_fft]
        if len(seg) < n_fft:
            seg = np.concatenate((seg, np.zeros((n_fft - len(seg), 2))))
        spec = np.fft.rfft(seg * win[:, None], axis=0) * mask[:, None]
        out[start:start + n_fft] += np.fft.irfft(spec, n=n_fft, axis=0) * win[:, None]
        norm[start:start + n_fft] += win ** 2
    out = out[:frames] / np.maximum(norm[:frames], 1e-3)[:, None]
    env = np.linspace(0, 1, frames) ** 2.5
    out *= env[:, None]
    return (out / (np.abs(out).max() + 1e-12)).astype(np.float32)


def hp_sweep(x: np.ndarray, rate: int, f0: float = CUT_SWEEP_HZ[0], f1: float = CUT_SWEEP_HZ[1],
             curve: float = 1.6) -> np.ndarray:
    """The DJ's high-pass filter knob turned up across ``x`` (a tempo cut's last
    bars): STFT mask of a 4th-order-like high-pass whose cutoff rises
    exponentially f0 -> f1 (``curve`` > 1: slow start, the bass leaves first and the
    mids at the end). The reflect padding plus the mask leave the first ~15 ms off
    the dry signal (80 Hz at 0.4: 0.13 at sample 0), so it starts dry and crossfades
    to the filtered audio over ``CUT_SWEEP_XFADE_S``: the first sample is ``x[0]``."""
    x = np.asarray(x, np.float32)
    n = len(x)
    if n < 4096:
        return x.copy()
    n_fft, hop = 2048, 512
    win = np.hanning(n_fft)
    pad = np.pad(x.astype(np.float64), ((n_fft, n_fft), (0, 0)), mode="reflect")
    out = np.zeros_like(pad)
    norm = np.zeros(len(pad))
    f = np.maximum(np.fft.rfftfreq(n_fft, 1 / rate), 1.0)
    for a in range(0, len(pad) - n_fft + 1, hop):
        u = float(np.clip((a + n_fft // 2 - n_fft) / max(1, n - 1), 0.0, 1.0))
        fc = f0 * (f1 / f0) ** (u ** curve)
        mask = 1.0 / np.sqrt(1.0 + (fc / f) ** 8)
        seg = pad[a:a + n_fft] * win[:, None]
        out[a:a + n_fft] += np.fft.irfft(np.fft.rfft(seg, axis=0) * mask[:, None], n=n_fft, axis=0) * win[:, None]
        norm[a:a + n_fft] += win ** 2
    out = (out / np.maximum(norm, 1e-6)[:, None])[n_fft:n_fft + n].astype(np.float32)
    w = np.linspace(0, 1, int(CUT_SWEEP_XFADE_S * rate), endpoint=False, dtype=np.float32)[:, None]
    out[:len(w)] = (1 - w) * x[:len(w)] + w * out[:len(w)]     # linear: dry and wet are coherent here
    return out


def _onset_env(x: np.ndarray, rate: int) -> np.ndarray:
    """2-9 kHz attack envelope at 1 ms resolution (the ears' beat critic uses the same band)."""
    from scipy.signal import resample_poly, sosfilt

    x = np.asarray(x, np.float64)
    x = x.mean(axis=1) if x.ndim == 2 else x
    sr = 22050
    y = resample_poly(x, 1, 2) if rate == 44100 else resample_poly(x, sr, rate)
    y = sosfilt(butter(4, [2000.0, 9000.0], "bandpass", fs=sr, output="sos"), y)
    hop = sr // 1000
    n = len(y) // hop
    p = np.mean((y[:n * hop] ** 2).reshape(n, hop), axis=1)
    k = np.ones(3) / 3
    e = np.log10(np.convolve(p, k, "same") + 1e-10)
    return np.maximum(np.diff(e, prepend=e[:1]), 0.0)


def onset_lag_ms(outgoing: np.ndarray, incoming: np.ndarray, rate: int,
                 max_ms: float = MAX_NUDGE_MS) -> tuple[float, float]:
    """(lag ms, + = incoming late; correlation gain over lag 0) of two
    output-aligned signals of the same span, by cross-correlating their 2-9 kHz
    onset envelopes within +-``max_ms``."""
    a, b = _onset_env(outgoing, rate), _onset_env(incoming, rate)
    n = min(len(a), len(b))
    a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    m = int(max_ms)
    if n <= 2 * m + 10:
        return 0.0, 0.0
    cs = np.array([float(np.dot(a[m:n - m], b[m + k:n - m + k])) for k in range(-m, m + 1)])
    k = int(np.argmax(cs))
    den = float(np.sqrt(np.dot(a, a) * np.dot(b, b))) + 1e-12
    return float(k - m), float((cs[k] - cs[m]) / den)


def grid_phase_ms(x: np.ndarray, beats: np.ndarray, rate: int, half_ms: int = 80
                  ) -> tuple[float | None, float]:
    """(phase ms, prominence) of signal ``x``'s 2-9 kHz hits against the beat grid
    ``beats`` (frames into ``x``): the onset envelope is folded over every beat
    (+-``half_ms``), its peak offset is the phase (+ = hits after the grid). The
    critic (``ears.beats``) measures a flam as the difference of two songs' phases,
    so lining the phases up is what makes their hits land together (a 43 ms flam on
    40 -> 37 had a 0.02 overlap cross-correlation: too weak to trust, phase is not)."""
    e = _onset_env(x, rate)
    step_ms = (22050 // 1000) * 1000.0 / 22050      # _onset_env hop: 22 samples at 22.05 kHz
    idx = np.round(np.asarray(beats, np.float64) * 1000.0 / rate / step_ms).astype(np.int64)
    h = int(round(half_ms / step_ms))
    idx = idx[(idx >= h) & (idx < len(e) - h - 1)]
    if len(idx) < 8:
        return None, 0.0
    prof = np.sum([e[b - h:b + h + 1] for b in idx], axis=0)
    prof = np.convolve(prof, np.ones(3) / 3, "same")
    k = int(np.argmax(prof))
    return float(round((k - h) * step_ms, 1)), float(prof[k] / (np.mean(prof) + 1e-12))


def deck_grid_phase(x: np.ndarray, x0: int, bounds: np.ndarray, gbeats: np.ndarray, g0: int, g1: int,
                    rate: int) -> tuple[float | None, float, int]:
    """Grid phase of a deck signal ``x`` (output frame ``x0`` = its index 0) over
    global bars [g0, g1): the median of the 4-bar windows whose fold is prominent
    (as ``ears.beats.deck_phase`` measures), else the whole span's fold if it is
    prominent enough. Returns (phase ms | None, prominence, windows used)."""
    e_ph = []
    for g in range(g0, g1 - 3, 4):
        b = _grid_beats(bounds, gbeats, g, g + 4) - x0
        ph, pr = grid_phase_ms(x, b[(b >= 0) & (b < len(x))], rate)
        if ph is not None and pr >= PHASE_PROM_MIN:
            e_ph.append(ph)
    b = _grid_beats(bounds, gbeats, g0, g1) - x0
    ph, pr = grid_phase_ms(x, b[(b >= 0) & (b < len(x))], rate)
    if e_ph:
        return float(np.median(e_ph)), pr, len(e_ph)
    return (ph if ph is not None and pr >= PHASE_PROM_MIN_ALL else None), pr, 0


def _grid_beats(bounds: np.ndarray, gbeats: np.ndarray, g0: int, g1: int) -> np.ndarray:
    """Output frames of every beat of global bars [g0, g1) (plan grid)."""
    out = []
    for g in range(max(0, g0), min(g1, len(bounds) - 1)):
        nb = max(1, int(gbeats[g]) if g < len(gbeats) and gbeats[g] else 4)
        a, b = float(bounds[g]), float(bounds[g + 1])
        out += [a + k * (b - a) / nb for k in range(nb)]
    return np.asarray(out)


def key_rule(outgoing: "Deck", incoming: "Deck") -> dict:
    """Key-clash decision for one handover (see module doc)."""
    ov = incoming.info.get("overrides") or {}
    mode = str(ov.get("key_rule", "auto"))
    ka, kb = outgoing.info.get("camelot"), incoming.info.get("camelot")
    dist = None
    if ka and kb:
        from .setplan import camelot_distance
        try:
            dist = int(camelot_distance(ka, kb))
        except (ValueError, TypeError):
            dist = None
    apply = mode == "force" or (mode == "auto" and dist is not None and dist >= KEY_CLASH_DISTANCE)
    return {"keys": [ka, kb], "distance": dist, "mode": mode, "apply": bool(apply),
            "other_db": float(ov.get("clash_other_db", KEY_CLASH_OTHER_DB)),
            "other_hp_db": float(ov.get("clash_other_hp_db", KEY_CLASH_OTHER_HP_DB)),
            "other_hp_hz": KEY_CLASH_OTHER_HP_HZ,
            "hard": bool(apply and (mode == "force" or dist >= KEY_HARD_DISTANCE)),
            "outgoing_mid_db": float(ov.get("clash_mid_db", KEY_CLASH_OUT_MID_DB))}


def _mel_stft(x: np.ndarray, rate: int):
    from scipy.signal import stft
    return stft(np.asarray(x, np.float64).T, rate, nperseg=MEL_NFFT, noverlap=MEL_NFFT * 3 // 4)


def _mel_band_db(f: np.ndarray, Z: np.ndarray, spans: list[np.ndarray]) -> np.ndarray:
    """Band x bar dB (stereo power): STFT ``Z`` (channels, freqs, frames), ``spans`` = frames per bar."""
    P = np.mean(np.abs(Z) ** 2, axis=0)
    idx = [(f >= lo) & (f < hi) for lo, hi in zip(MEL_BAND_HZ, MEL_BAND_HZ[1:])]
    return 10 * np.log10(np.array([[P[m][:, s].sum(axis=0).mean() if s.any() else 0.0 for s in spans]
                                   for m in idx]) + 1e-12)


def melody_dips(mel: np.ndarray, mel_bars, outgoing: np.ndarray, out_bars, distance: int | None,
                rate: int, gain_db=0.0, off_from: int | None = None) -> tuple[np.ndarray, dict]:
    """What to take out of the melody: (signal to subtract from it, report row).

    ``mel``: the melody, stereo, with its overlap bar frames ``mel_bars``; ``gain_db``: fader
    and trim on it (per bar); ``outgoing``: the outgoing song as placed, ``out_bars`` its
    frames of the same bars. Per bar and band (dB): ``M - O + MEL_MASK_DB`` (how far the
    melody sticks out over the outgoing song, masked below 0) x weight of the band as one of
    the melody's own peaks (over its median band) x weight of the outgoing song being there
    (within ``MEL_OUT_RANGE_DB`` of its strongest band in the overlap), scaled and capped by
    the key distance (``MEL_KEY_GRADE``). The dips follow the bars (bar centres, linear) and
    ease to 0 from ``off_from`` to the last bar line; bands meet in soft triangles.

    ponytail: stationary band levels per bar, no pitch or genre model.
    """
    from scipy.signal import istft
    mel_bars = np.asarray(mel_bars, np.int64)
    n = int(mel_bars[-1])
    f, t, Zm = _mel_stft(mel[:n], rate)
    fr = t * rate
    M = _mel_band_db(f, Zm, [(fr >= a) & (fr < b) for a, b in zip(mel_bars, mel_bars[1:])]) + gain_db
    fo, to, Zo = _mel_stft(outgoing[:int(out_bars[-1])], rate)
    fro = to * rate
    O = _mel_band_db(fo, Zo, [(fro >= a) & (fro < b) for a, b in zip(out_bars, out_bars[1:])])
    peak = np.clip((M - np.median(M, axis=0)) / MEL_PEAK_DB, 0.0, 1.0)
    there = np.clip((O - (O.max() - MEL_OUT_RANGE_DB)) / 10.0, 0.0, 1.0)
    collision = np.maximum(M - O + MEL_MASK_DB, 0.0) * peak * there
    _, scale, cap = MEL_KEY_GRADE[1] if distance is None else [g for g in MEL_KEY_GRADE if g[0] <= distance][-1]
    dips = np.minimum(collision * scale, cap)
    dips[dips < MEL_DEADBAND_DB] = 0.0
    if dips.shape[1] > 2:               # a fader, not a switch
        dips = np.apply_along_axis(lambda x: np.convolve(np.pad(x, 1, mode="edge"), (0.25, 0.5, 0.25), "valid"), 1, dips)
    centre = 0.5 * (mel_bars[:-1] + mel_bars[1:])
    D = np.array([np.interp(fr, centre, d) for d in dips])
    off_from = int(mel_bars[-2]) if off_from is None else int(off_from)
    D *= np.clip((n - fr) / max(1, n - off_from), 0.0, 1.0)
    centres = np.sqrt(MEL_BAND_HZ[:-1] * MEL_BAND_HZ[1:])
    lf, c = np.log2(np.maximum(f, 1.0)), np.log2(centres)
    tri = np.array([np.interp(lf, c, np.eye(len(c))[k], left=0.0, right=0.0) for k in range(len(c))])
    gain = 10 ** (-(tri.T @ D) / 20)
    _, cut = istft(Zm * (1.0 - gain), rate, nperseg=MEL_NFFT, noverlap=MEL_NFFT * 3 // 4)
    change = 10 * np.log10(np.sum(np.abs(Zm * gain) ** 2) / max(np.sum(np.abs(Zm) ** 2), 1e-12) + 1e-12)
    return np.asarray(cut, np.float32).T[:n], {
        "band_hz": [int(round(x)) for x in centres], "key_distance": distance,
        "dip_db_by_band": [round(float(x), 1) for x in dips.max(axis=1)],
        "dip_db_by_bar": [round(float(x), 1) for x in dips.max(axis=0)],
        "max_dip_db": round(float(dips.max()), 1), "bands_dipped": int((dips.max(axis=1) > 0).sum()),
        "melody_level_change_db": round(float(change), 2),
        "collision_db_by_band": [round(float(x), 1) for x in collision.max(axis=1)],
        "melody_db_by_band": [round(float(x), 1) for x in np.median(M, axis=1)],
        "outgoing_db_by_band": [round(float(x), 1) for x in np.median(O, axis=1)],
        "method": "per bar: melody as played vs outgoing as placed, half-octave bands"}


def _deck_mix(m, v, low_gain, rel, ride, vrel, trim, rate: int, mid_cut=None, ride_lo=None):
    """One deck's output (float32) from its warped mix/vocals and gain curves, in
    chunks: (y, 50 ms low-band dB, 50 ms full-band dB, mono vocal).

    Per chunk (+0.5 s context each side, so the zero-phase filters match the
    whole-array result): instruments and vocals are split at ``CROSSOVER_HZ``; the
    bass knob (``low_gain``), outgoing release (``rel``/``vrel``) and intro fader
    (``ride``; ``ride_lo`` on the instrument bass, default ``ride``) are applied; ``mid_cut`` = (a, e, depth) subtracts a 300 Hz-3 kHz
    band of the instruments over [a, e) (key rule)."""
    from scipy.signal import sosfiltfilt
    L = len(m)
    w = int(0.05 * rate)
    C = max(w, (STREAM_CHUNK // w) * w)
    P = int(0.5 * rate)
    sos_lo = butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos")
    sos_mid = butter(2, [300.0, 3000.0], "bandpass", fs=rate, output="sos") if mid_cut else None
    y = np.empty((L, 2), np.float32)
    vv = np.empty(L, np.float32)
    low_db, full_db = [], []
    for a in range(0, L, C):
        b = min(L, a + C)
        a0, b0 = max(0, a - P), min(L, b + P)
        s = slice(a - a0, b - a0)
        vc = np.asarray(v[a0:b0], np.float64)
        inst = np.asarray(m[a0:b0], np.float64) - vc
        lo_i = sosfiltfilt(sos_lo, inst, axis=0)
        hi_i = inst - lo_i
        if mid_cut is not None:
            am, em, depth = mid_cut
            c0, c1 = max(a, am), min(b, em)
            if c1 > c0:
                mid = sosfiltfilt(sos_mid, hi_i, axis=0)
                hi_i[c0 - a0:c1 - a0] -= mid[c0 - a0:c1 - a0] * depth[c0 - am:c1 - am, None]
        lo_v = sosfiltfilt(sos_lo, vc, axis=0)
        hi_v = vc - lo_v
        g_lo = (low_gain[a:b] * rel[a:b] * (ride if ride_lo is None else ride_lo)[a:b])[:, None]
        g_hi = (rel[a:b] * ride[a:b])[:, None]
        g_v = vrel[a:b, None]
        lo_c = (lo_i[s] * g_lo + lo_v[s] * (low_gain[a:b, None] * g_v)) * trim
        yc = (lo_i[s] * g_lo + hi_i[s] * g_hi + (lo_v[s] * low_gain[a:b, None] + hi_v[s]) * g_v) * trim
        y[a:b] = yc
        vv[a:b] = ((vc[s] * g_v).mean(axis=1) * trim)
        k = (b - a) // w
        if k:
            low_db.append(10 * np.log10(np.mean(lo_c[:k * w].reshape(k, w, 2) ** 2, axis=(1, 2)) + 1e-12))
            full_db.append(10 * np.log10(np.mean(yc[:k * w].reshape(k, w, 2) ** 2, axis=(1, 2)) + 1e-12))
    cat = (lambda x: np.concatenate(x).astype(np.float32) if x else np.zeros(0, np.float32))
    return y, cat(low_db), cat(full_db), vv


def split_bands(pcm: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    sos = butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos")
    low = sosfiltfilt(sos, pcm.astype(np.float64), axis=0)
    return low.astype(np.float32), (pcm - low).astype(np.float32)


def add_outro(deck: Deck, timeline: dict, chorus3_end_source_bar: int, rate: int) -> None:
    """Cut after chorus 3 and append the intro bed as an 8-bar outro (DJAI-022..024)."""
    cut_bar = source_bar_to_prepared(timeline, chorus3_end_source_bar)
    cut = deck.bar_frames[cut_bar]
    bar_len = deck.bar_frames[cut_bar] - deck.bar_frames[cut_bar - 1]
    body = deck.mix[:cut].copy()
    vocals = deck.vocals[:cut].copy()
    # sweep in the second half of chorus 3's final bar, from the song's own drums
    # half-bar sweep from the FX bank ending exactly at the cut (DJAI-022/058)
    from .fills import AUDIBLE_TARGET_DB, JOIN_FULLBAND_MAX_DB, SWEEP_LEVEL_DB, place_fill
    from .fx import sweep_for
    lift, preset = sweep_for("outro_start", bar_len, rate, body[cut - bar_len:cut],
                             seed=len(deck.name), half_bar=True,
                             beats_per_bar=deck.beats_per_bar)
    # levelled like the fills: audible over what the groove led the ear to expect
    # (the same half bar 1-2 bars earlier), under the music overall
    n = len(lift)
    expect = [np.array(body[cut - k * bar_len - n:cut - k * bar_len]) for k in (1, 2)
              if cut - k * bar_len - n >= 0]
    sweep_info = place_fill(body, (lift, {"frames": n, "length_beats": deck.beats_per_bar / 2,
                                          "kind": "sweep"}), cut, SWEEP_LEVEL_DB, None, rate=rate,
                            hp_hz=0.0, expect=expect or None, target_db=AUDIBLE_TARGET_DB + FX_TARGET_MARGIN_DB,
                            fullband_max_db=JOIN_FULLBAND_MAX_DB)
    bed = timeline["bed"].astype(np.float32).copy()
    effect = timeline["bed_effect"].astype(np.float32)
    # level-match the outro bed to the last two bars before the cut, without vocals
    def _rdb(x):
        return float(10 * np.log10(np.mean(x.astype(np.float64) ** 2) + 1e-12))
    # match the outro to the song as heard (full mix of the last 2 bars) minus 3 dB:
    # the vocal leaves, the groove keeps its energy
    ref = deck.mix[cut - 2 * bar_len:cut]
    out_gain_db = float(np.clip(_rdb(ref) - 3.0 - _rdb(bed), -15.0, 9.0))
    song_peak = float(np.abs(deck.mix[:cut]).max())
    bed_peak = float(np.abs(bed + effect).max())
    if bed_peak > 0:   # the loop may not peak above the original song
        out_gain_db = min(out_gain_db, 20 * np.log10(song_peak / bed_peak) - 1.5)
    g = np.float32(10 ** (out_gain_db / 20))
    bed, effect = bed * g, effect * g
    outro = bed + effect
    # bed enters with a 10 ms fade; the last bar fades to silence inside bar 8
    n_in = int(0.01 * rate)
    outro[:n_in] *= np.linspace(0, 1, n_in)[:, None]
    final_bar = len(bed) - (timeline["bed_offsets"][-1] - timeline["bed_offsets"][-2])
    w = len(bed) - final_bar
    outro[final_bar:] *= np.cos(np.linspace(0, np.pi / 2, w))[:, None]
    # body instruments release over the last 1/8 beat before the cut so the bed's
    # first hit is not summed with the song's; the vocal tail fades over 60 ms
    beat = bar_len // bar_beats(deck, cut_bar - 1, rate)
    r = beat // 8
    inst_tail = body[cut - r:cut] - vocals[cut - r:cut]
    body[cut - r:cut] = vocals[cut - r:cut] + inst_tail * (
        0.5 + 0.5 * np.cos(np.linspace(0, np.pi, r)))[:, None]
    vt = deck.vocals[cut:cut + int(0.06 * rate)]
    vt = vt * np.linspace(1, 0, len(vt))[:, None]
    outro[:len(vt)] += vt
    bed_bars = [cut + o for o in timeline["bed_offsets"][:4]] + \
               [cut + timeline["bed_offsets"][-1] + o for o in timeline["bed_offsets"][:4]]
    deck.mix = np.concatenate((body, outro)).astype(np.float32)
    deck.vocals = np.concatenate((vocals, np.zeros_like(outro)))
    deck.vocals[cut:cut + len(vt)] = vt
    deck.bar_frames = deck.bar_frames[:cut_bar] + bed_bars + [cut + len(bed)]
    deck.vocals = deck.vocals[:len(deck.mix)]
    deck.exit_bar = cut_bar + 8
    deck.info["outro"] = {"cut_prepared_bar": cut_bar, "cut_frame": cut,
                          "bars": 8, "bed_gain_db": out_gain_db, "sweep": preset.name,
                          "sweep_gain_db": sweep_info.get("gain_db"), "sweep_limit": sweep_info.get("limit")}


def _span(i: int, d: Deck, overlap: int) -> tuple[int, int]:
    """Prepared bars [first, end) a deck renders. Incoming decks start so that
    the overlap is always the *last* ``overlap`` intro bars (cue = native bar 8;
    a half-time intro has 16 fast bars, so the overlap is its last 4 native bars)."""
    first = 0 if i == 0 else cue_bar(d) - overlap
    end = d.exit_bar if d.exit_bar is not None else len(d.bar_frames) - 1
    return first, end


def _join_units(out_d: Deck, out_span: tuple[int, int], in_d: Deck, in_span: tuple[int, int],
                overlap: int) -> dict:
    """Bar-line units of one join (DJAI-076), in global (fast) bars: ``out`` = one
    native bar of the outgoing song at its exit (2 for a slow song in the fast
    frame), ``join`` = the slower side's bar (both songs' downbeats fall on it), and
    the bass-knob points ``k4``/``k6`` (overlap-relative bar indices, DJAI-055's
    bars 5 and 7) snapped to ``join`` multiples."""
    uo = bar_scale(out_d, out_span[1] - 1)
    u = max(uo, bar_scale(in_d, in_span[0]))
    r4, r6 = 4 * overlap / 8, round(6 * overlap / 8)
    k4 = int(round(r4)) if u == 1 else int(u * np.floor(r4 / u + 1e-9))
    k6 = int(min(overlap, max(k4 + u, u * np.ceil(r6 / u - 1e-9))))
    return {"out": int(uo), "join": int(u), "k4": max(0, k4), "k6": k6}


def chorus_end_native(d: Deck) -> tuple[int | None, str]:
    """Native prepared bar where the outgoing mix chorus ends, from the edit / exit
    record (independent of ``exit_bar``), and the handover rule: ``chorus_end`` (the
    next song takes over on it) or ``outro`` (an outro bed follows the chorus)."""
    if d.info.get("outro"):
        return int(d.info["outro"]["cut_prepared_bar"]), "outro"
    ex = d.info.get("exit") or {}
    if ex.get("prepared_bar") is not None:
        return int(ex["prepared_bar"]), "chorus_end"
    if d.bar_map and d.exit_bar is not None:
        return (d.bar_map.index(d.exit_bar) if d.exit_bar in d.bar_map else None), "chorus_end"
    return d.exit_bar, "chorus_end"


def plan(decks: list[Deck], overlap: int = 8, ramp: int = 16,
         max_tempo_gap_bpm: float = 10.0, rate: int = SAMPLE_RATE, allow_cuts: bool = False) -> dict:
    """Assign every deck bar to a global output bar and a tempo (DJAI-053).

    The outgoing song ramps slowly (``ramp`` bars) to the midpoint BPM, arriving
    exactly at the start of its 2nd chorus (``info['tempo_hold_bar']``, prepared
    bar) and holding it through the overlap. The incoming song plays the overlap
    at the midpoint, then ramps slowly back to its own BPM after the transition.

    Entry/exit tempos (``entry_exit_bpm``): a join compares and meets the outgoing
    song's exit tempo (its last ``overlap`` bars) with the incoming song's entry tempo
    (the 8 bars after its intro). Outside the overlaps every bar keeps its own
    recorded tempo times a ratio (``p['ratio']``, NaN in overlap bars): 1 = the bar is
    copied natively; the ramps and the hold move that ratio, so a song's own tempo
    change is carried through (never flattened). Overlap bars play at the meet tempo.

    Half/double time (``tempo_frames``): a join whose best relation is |2a - b| (or
    |a - 2b|) <= ``max_tempo_gap_bpm`` is blended in the fast song's frame. The slow
    song's bars are split in half bars, so one slow bar spans two fast bars, its
    downbeat on a fast downbeat; the midpoint, the overlap (``overlap`` fast bars =
    overlap/2 slow bars), the ramps and every bar-based effect count fast bars.
    ``tempo`` is per global bar in that bar's frame (a 72 BPM song read as 144),
    each song's recorded tempo median-smoothed over 5 bars (the report value; bar
    lengths come from ``ratio``). The re-barred decks are in ``p['decks']``.

    Tempo cut (``allow_cuts``, DJAI-064: every client song plays): a join no tempo
    relation can blend (> ``max_tempo_gap_bpm`` even in half/double time), between
    different meters, or next to a deck too short for its overlaps (a 4-bar hook as
    mix chorus: its outgoing join first, then its incoming one) is not
    beat-matched. Nothing overlaps: the outgoing song plays at its own tempo to its
    mix-out chorus end with a high-pass sweep over its last ``CUT_SWEEP_BARS`` native
    bars, the echo-out and riser on its last bar (all silent at the cut), and the
    incoming song starts exactly there, on the one, at its own tempo, from native
    intro bar ``8 - CUT_INTRO_BARS`` (the last 4-bar phrase of its intro). Neither
    song ramps toward the other; two beats never play at once. ``p['cuts']`` flags
    each join, ``p['join_overlap']`` is its overlap in bars (0 for a cut).

    Bridge (DJAI-091, ``bridge.py``): such a join normally gets a generated instrumental
    bridge in its own global bars, between the same outgoing exit and incoming drop
    (``p['bridges'][k]``); a deck with no stem to build it from keeps the tempo cut.
    """
    if not 4 <= overlap <= 8:
        raise ValueError("overlap must be 4..8 bars")
    # 0.05 BPM slack: the planner works on rounded profile tempos, the decks on
    # the fitted grid tempo (e.g. 97.98 vs 98.0), so a planned 10.0 gap may read 10.02
    bpms = [entry_exit_bpm(d, overlap, rate) for d in decks]
    for d, (bi, bo) in zip(decks, bpms):
        d.info["tempo_in_out"] = {"bpm": round(float(d.bpm), 3), "in": round(bi, 3), "out": round(bo, 3)}
    src, short_joins = decks, {}
    while True:
        decks, joins = tempo_frames(src, max_tempo_gap_bpm, bpms, allow_cuts=allow_cuts, short_joins=short_joins)
        cuts = [j["mode"] == "cut" for j in joins]
        spans = []
        for i, d in enumerate(decks):
            f, e = _span(i, d, overlap)
            spans.append((vbar(d, INTRO_BARS - CUT_INTRO_BARS) if i > 0 and cuts[i - 1] else f, e))
        if not allow_cuts:
            break
        for i, (f, e) in enumerate(spans):
            blend_in, blend_out = i > 0 and not cuts[i - 1], i < len(cuts) and not cuts[i]
            if e - f < overlap * (blend_in + blend_out):
                short_joins[i if blend_out else i - 1] = f"{decks[i].name}: {e - f} bars, too short to blend"
                break
        else:
            break
    if overlap % 2 and any(j["mode"] not in ("direct", "cut") for j in joins):
        # a slow bar is 2 fast bars: an odd overlap would start the slow song on beat 3
        raise ValueError(f"half/double-time joins need an even overlap (got {overlap} bars)")
    for d in decks[:-1]:
        if d.exit_bar is None:
            raise ValueError(f"{d.name} has no exit bar")
    jov = [0 if c else int(overlap) for c in cuts]          # overlap bars per join
    for k, j in enumerate(joins):
        # the overlap in each song's own bars (DJAI-076): 8 fast bars = 4 slow bars
        so = bar_scale(decks[k], spans[k][1] - 1)
        si = bar_scale(decks[k + 1], spans[k + 1][0])
        j.update({"transition": "cut" if cuts[k] else "blend",
                  "overlap_fast_bars": jov[k], "overlap_native_bars_out": int(jov[k] // so),
                  "overlap_native_bars_in": int(jov[k] // si),
                  "incoming_intro_native_bars": CUT_INTRO_BARS if cuts[k] else INTRO_BARS})
    counts = [e - f for f, e in spans]
    # DJAI-091: a tempo cut becomes a generated bridge in its own global bars (bridge.py);
    # a bridge that can't be built leaves the tempo cut, with the reason on the join
    bridges: list = [None] * len(cuts)
    if any(cuts):
        from .bridge import plan_bridges
        bridges = plan_bridges(decks, joins, cuts, bpms, rate)
    starts = [0]
    for k, n in enumerate(counts[:-1]):
        starts.append(starts[-1] + n - jov[k] + (len(bridges[k].bar_lens) if bridges[k] else 0))
    total_bars = starts[-1] + counts[-1]
    tempo = np.zeros(total_bars)
    ramps, ratios, nats, pitches = [], [], [], []
    for i, (d, n) in enumerate(zip(decks, counts)):
        first = spans[i][0]
        # blend joins only: a tempo cut leaves both songs at their own tempo
        incoming, outgoing = i > 0 and not cuts[i - 1], i < len(decks) - 1 and not cuts[i]
        need = max(1, overlap * (int(incoming) + int(outgoing)))
        if n < need:
            raise ValueError(f"{d.name}: only {n} bars between entry and exit; needs at least {need}")
        nat_all = native_tempo(d, rate)
        nat = nat_all[first:first + n]
        if len(nat) < n:
            nat = np.concatenate((nat, np.full(n - len(nat), nat[-1] if len(nat) else d.bpm)))
        sc = np.array([bar_scale(d, first + j) for j in range(n)], dtype=np.float64)
        r = np.ones(n)
        fixed = np.full(n, np.nan)                   # overlap bars: one meet tempo
        in_end = overlap if incoming else 0          # first bar after the incoming overlap
        info = {"in": 0, "out": 0, "hold_from": None}
        if incoming:
            prev = decks[i - 1]
            pl = spans[i - 1][1] - 1                  # previous deck's last overlap bar
            meet = (bpms[i - 1][1] * bar_scale(prev, pl) + bpms[i][0] * sc[0]) / 2   # fast frame
            fixed[:overlap] = meet
            r_in = meet / (bpms[i][0] * sc[min(overlap, n - 1)])   # ratio leaving the overlap
        if outgoing:
            nxt = decks[i + 1]
            meet_out = (bpms[i][1] * sc[n - 1] + bpms[i + 1][0] * bar_scale(nxt, spans[i + 1][0])) / 2
            fixed[n - overlap:] = meet_out
            r_out = meet_out / (bpms[i][1] * sc[n - 1])
            hold = d.info.get("tempo_hold_bar")
            hold = n - overlap if hold is None else min(max(vbar(d, hold) - first, in_end), n - overlap)
            r[hold:] = r_out
            info["hold_from"] = int(hold)
        # incoming return ramp, then outgoing approach ramp; split the room if both
        room_end = info["hold_from"] if outgoing else n
        room = max(0, room_end - in_end)
        in_r = min(ramp, room // 2 if outgoing else room) if incoming else 0
        out_r = min(ramp, room - in_r) if outgoing else 0
        if incoming and in_r:
            r[in_end:in_end + in_r] = r_in + (1.0 - r_in) * (np.arange(1, in_r + 1) / (in_r + 1))
        if outgoing and out_r:
            r0 = info["hold_from"] - out_r
            r[r0:info["hold_from"]] = 1.0 + (r_out - 1.0) * (np.arange(1, out_r + 1) / (out_r + 1))
        info.update(**{"in": int(in_r), "out": int(out_r)})
        if d.bar_scale:
            info["bar_scale"] = {"intro": bar_scale(d, 0), "body": bar_scale(d, cue_bar(d))}
        ramps.append(info)
        # the DJ's pitch on this deck per bar (1 = native), constant through each overlap
        pitch = r.copy()
        if incoming:
            pitch[:overlap] = meet / (bpms[i][0] * sc[:overlap])
        if outgoing:
            pitch[n - overlap:] = meet_out / (bpms[i][1] * sc[n - overlap:])
        pitches.append(pitch)
        r = np.where(np.isnan(fixed), r, np.nan)
        # reported tempo: the song's recorded tempo (5-bar median: no grid jitter) x ratio
        pad = np.pad(nat, 2, mode="edge")
        smooth = np.median(np.lib.stride_tricks.sliding_window_view(pad, 5), axis=1)
        t = np.where(np.isnan(fixed), smooth * np.nan_to_num(r, nan=1.0), fixed)
        ratios.append(r)
        nats.append(nat)
        g = starts[i]
        seg = tempo[g:g + n]
        # in overlaps both decks agree on the meet tempo by construction
        tempo[g:g + n] = np.where(seg > 0, seg, t[:len(seg)])
    for k, br in enumerate(bridges):
        if br:
            tempo[starts[k + 1] - len(br.tempo):starts[k + 1]] = br.tempo
    return {"starts": starts, "spans": spans, "counts": counts, "tempo": tempo,
            "overlap": overlap, "cuts": cuts, "join_overlap": jov, "bridges": bridges,
            "ramp": ramp, "ramps": ramps, "total_bars": int(total_bars),
            "joins": joins, "decks": decks, "ratio": ratios, "native_tempo": nats,
            "pitch": pitches}


HANDOVER_TOL_MS = 1.0     # handover vs chorus end vs incoming body start (DJAI-076)


def _handover_row(hp: dict, d: Deck, first: int, local: np.ndarray, o0: int, overlap: int,
                  rate: int) -> dict:
    """One join's handover record (DJAI-076), all in output seconds.

    ``handover_s``: where the outgoing deck's release reaches 0 (its fade end; nothing
    of it -- fade, echo, riser -- sounds after it); ``outgoing_gone_measured_s``: the
    first frame from which the rendered outgoing deck is silent; ``outgoing_chorus_end_s``:
    the outgoing mix chorus's last-bar end, from the edit/exit record (native bar,
    mapped through the fast frame); ``incoming_body_start_s``: the incoming cue (native
    bar 8, its body's first line) on the grid both decks share. The incoming audio is
    then moved by ``incoming_beat_align_ms`` (hits lined up with the outgoing's, as
    measured) -- reported, not counted in the differences. Raises AssertionError
    when a chorus-end handover misses by more than ``HANDOVER_TOL_MS``."""
    od, lo, n = hp["deck"], hp["local"], hp["n"]
    ms = lambda f: round(1000.0 * f / rate, 3)
    ho = hp["o0"] + int(lo[n])
    j_ce = None if hp["ce_nat"] is None else vbar(od, hp["ce_nat"]) - hp["first"]
    ce = hp["o0"] + int(lo[j_ce]) if j_ce is not None and 0 <= j_ce < len(lo) else None
    grid0 = hp["o0"] + int(lo[n - overlap])       # incoming span start, outgoing's grid
    j_cue = cue_bar(d) - first
    body = grid0 + int(local[j_cue])
    uo = hp["units"]["out"]
    si = bar_scale(d, first)
    # the outgoing song's native bar lines through its overlap (output frames)
    lines = {hp["o0"] + int(lo[vbar(od, k) - hp["first"]])
             for k in range(len(od.bar_map) if od.bar_map else len(od.bar_frames))
             if 0 <= vbar(od, k) - hp["first"] <= n}
    hold = hp["hold_nat"]
    ch_bars = None if (hold is None or hp["ce_nat"] is None) else int(hp["ce_nat"] - hold)
    k4, k6 = hp["units"]["k4"], hp["units"]["k6"]
    row = {"from": hp["name"], "to": d.name, "rule": hp["rule"],
           "handover_s": round(ho / rate, 5),
           "outgoing_chorus_end_s": None if ce is None else round(ce / rate, 5),
           "incoming_body_start_s": round(body / rate, 5),
           "handover_minus_chorus_end_ms": None if ce is None else ms(ho - ce),
           "body_start_minus_handover_ms": ms(body - ho),
           "outgoing_gone_measured_s": round(hp["gone"] / rate, 5),
           "gone_minus_handover_ms": ms(hp["gone"] - ho),
           "incoming_beat_align_ms": ms(o0 - (hp["o0"] + int(lo[n - overlap]))),
           "overlap_fast_bars": int(overlap),
           "overlap_native_bars_out": int(overlap // uo), "overlap_native_bars_in": int(overlap // si),
           "incoming_intro_native_bars": INTRO_BARS,
           "incoming_intro_native_bars_played": int(overlap // si),
           "outgoing_chorus_native_bars": ch_bars,
           "overlap_is_outgoing_chorus_second_half": None if ch_bars is None else
           bool(2 * (overlap // uo) == ch_bars),
           "bass_swap_s": [round((hp["o0"] + hp["knob"][0]) / rate, 5), round((hp["o0"] + hp["knob"][1]) / rate, 5)],
           "bass_swap_out_native_bars_before_end": [(overlap - k4) / uo, (overlap - k6) / uo],
           "fade_echo_riser_s": [round((hp["o0"] + hp["fx"][0]) / rate, 5), round((hp["o0"] + hp["fx"][1]) / rate, 5)],
           "fx_out_native_bars": (n - int(np.searchsorted(lo, hp["fx"][0]))) / uo,
           "on_outgoing_bar_lines": bool(all(hp["o0"] + x in lines for x in (*hp["knob"], hp["fx"][0], int(lo[n])))
                                         and grid0 in lines)}
    row["ok"] = bool(row["rule"] != "chorus_end" or (
        ce is not None and abs(ho - ce) <= HANDOVER_TOL_MS * rate / 1000
        and abs(body - ho) <= HANDOVER_TOL_MS * rate / 1000
        and hp["gone"] <= ho + HANDOVER_TOL_MS * rate / 1000 and row["on_outgoing_bar_lines"]))
    if not row["ok"]:
        raise AssertionError(f"DJAI-076 handover {hp['name']}->{d.name} off the chorus end: {row}")
    return row


def _place_riser(out: np.ndarray, rz: dict, rate: int) -> dict:
    """Place one join riser so it lands audible but not dominant (as ``ears.fxcheck``
    hears it, on the global grid's bars and beats: a slow song's native bar is 2 of
    them): the chosen preset first, then the other ``mix_last_bar`` presets from
    the brightest down (a dark whoosh over a chorus whose mids are thinning cannot
    reach +5 dB in its band under the full-band cap: 34 -> 36 measured -5.9 dB), each
    tried on a copy of the last bars; the first audible one is placed, else the one
    with the best novelty SNR. Returns the riser report row (``added`` = the placed
    pcm, for the lift guard)."""
    from .fills import AUDIBLE_TARGET_DB, FULLBAND_MAX_DB, place_fill
    from .fx import CONTEXT_FAMILIES, PRESET_BY_NAME, PRESETS, place_fx, render_fx
    end, bpb, rdb = rz["end"], rz["bpb"], rz["rdb"]
    bar_n, beat = rz["grid_bar"], rz["grid_bar"] / rz["grid_beats"]
    n = len(rz["pcm"])
    meta = {"frames": n, "length_beats": n / beat, "kind": "sweep"}
    first = PRESET_BY_NAME.get(rz["preset"])
    fam = CONTEXT_FAMILIES["mix_last_bar"]
    others = sorted((p for p in PRESETS if p.family in fam and p is not first),
                    key=lambda p: (-p.bright, p.name))
    cands = ([first] if first else []) + others[:max(0, RISER_TRIES - 1)]
    a0 = max(0, end - 2 * bar_n - n)
    kw = dict(rate=rate, target_db=float(np.clip(AUDIBLE_TARGET_DB + FX_TARGET_MARGIN_DB + rdb, 0, 12)),
              fullband_max_db=FULLBAND_MAX_DB + min(0.0, rdb))

    def expect_of(buf, e):
        return [np.array(buf[e - k * bar_n - n:e - k * bar_n]) for k in (1, 2) if e - k * bar_n - n >= 0] or None

    def score(r):
        nov = ((r.get("audibility") or {}).get("novelty") or {})
        return min(nov.get("region_snr_db", -99.0), nov.get("phone_region_snr_db", -99.0))
    best = None
    for k, pr in enumerate(cands):
        pcm = rz["pcm"] if k == 0 else place_fx(render_fx(pr, n, rate, rz["seed"], beats=float(bpb)),
                                                 rz["ref"], rate)
        scratch = np.array(out[a0:end], np.float32)
        r = place_fill(scratch, (pcm, meta),
                       end - a0, -15.0 + rdb, None, expect=expect_of(scratch, end - a0), **kw)
        cand = (bool(r.get("audible")), score(r), -k, pr.name, pcm)
        if best is None or cand[:3] > best[:3]:
            best = cand
        if r.get("audible"):
            break
    _, _, _, name, pcm = best
    before = np.array(out[a0:end], np.float32)
    r = place_fill(out, (pcm, meta), end,
                   -15.0 + rdb, None, expect=expect_of(out, end), **kw)
    added = np.array(out[a0:end], np.float32) - before
    return {"end_s": round(end / rate, 2), "preset": name, "gain_db": r.get("gain_db"),
            "limit": r.get("limit"), "audible": r.get("audible"), "tried": k + 1,
            "novelty_snr_db": score(r), **({"override_db": rdb} if rdb else {}),
            "added": (a0, added)}


def _novelty(out: np.ndarray, end: int, win: int, bar_n: int, rate: int) -> dict | None:
    """``ears.fxcheck``'s estimate of what a join window adds over the groove: the
    window [end - win, end) against the same window one and two bars earlier."""
    from .fills import novelty_audibility
    if end - 2 * bar_n - win < 0 or win < 256:
        return None
    exp = [np.array(out[end - k * bar_n - win:end - k * bar_n]) for k in (1, 2)]
    if min(float(np.mean(np.square(e, dtype=np.float64))) for e in exp) < 1e-7:
        return None           # (near) silent groove: nothing to judge against
    under = np.array(out[end - win:end])
    return novelty_audibility(np.zeros_like(under), under, exp, rate, window=win)


def _lift_guard(out: np.ndarray, k: int, end: int, bar_n: int, bpb: int, rate: int,
                riser_added, in_window) -> dict:
    """Fill + riser + the incoming intro's own end lift share the join's last beat
    (the critic cannot tell them apart: a +4.2 dB "fill" at 8:51 was the three
    stacked). When their full-band novelty over the groove exceeds ``LIFT_MAX_DB``
    in the last beat or half beat, the incoming deck's fader is dipped over the shortest of
    those spans that is over (<= 9 dB, for as long as that helps; eased in and back out, so the
    downbeat is clean), then the riser is pulled down over the same span, never under
    ``RISER_KEEP_DB`` in its own window, the last beat (DJAI-085: audible and a flavour). A dip can
    take away what the riser's audibility leaned on (it was placed over the deck's own lift): its
    head, before the last half beat, then comes back up as far as the limit allows. Judged after
    the overlap ride, whose release rises under this very window."""
    from .fills import AUDIBLE_MIN_DB
    beat = max(256, bar_n // max(1, bpb))
    half = max(256, beat // 2)
    wins = (beat, half)

    ends = [end] + ([in_window[2]] if in_window is not None and abs(in_window[2] - end) > 2 else [])

    def worst(ws=wins):
        r = [_novelty(out, e, w, bar_n, rate) for w in ws for e in ends]
        r = [x for x in r if x]
        return max((max(x["fullband_db"], x["phone_fullband_db"]) for x in r), default=-99.0)
    row = {"join": int(k), "end_s": round(end / rate, 3), "before_db": round(worst(), 2),
           "riser_cut_db": 0.0, "incoming_dip_db": 0.0}
    cur = row["before_db"]
    if cur <= LIFT_MAX_DB:
        row["after_db"] = cur
        return row
    dip = {"g": 1.0}
    span = beat if worst((beat,)) > LIFT_MAX_DB else half

    def heard():
        """What the effect's own window, the last beat, still adds over the groove."""
        r = _novelty(out, end, beat, bar_n, rate)
        return min(r["region_snr_db"], r["phone_region_snr_db"]) if r else 99.0

    def dip_to(db_):
        """Incoming deck fader over [span, cue) at -db_ (eased in over 10 ms)."""
        if in_window is None:
            return False
        s0, yin, _ = in_window
        a, b = max(s0, min(ends) - span), min(max(ends), s0 + len(yin))
        if b - a <= 256:
            return False
        seg = yin[a - s0:b - s0]
        r = min(b - a, int(0.01 * rate))
        q = min(b - a, int(DIP_OUT_S * rate))
        g = 10 ** (-db_ / 20)

        def shape(gv):
            sh = np.full(b - a, gv, np.float32)
            sh[:r] = 1.0 - (1.0 - gv) * np.linspace(0, 1, r)
            sh[-q:] = gv + (1.0 - gv) * np.linspace(0, 1, q)     # a level step on the one clicks
            return sh
        out[a:b] += (seg * (shape(g) - shape(dip["g"]))[:, None]).astype(out.dtype)
        dip["g"] = g
        row["incoming_dip_db"] = db_
        return True
    # 1. the incoming intro's own lift/fill ridden down, the riser kept
    was = 0.0
    for db_ in (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.5, 9.0):
        if not dip_to(db_):
            break
        prev, cur = cur, worst()
        if cur > prev - 0.03:             # the excess isn't this deck's: leave it alone
            dip_to(was)
            cur = prev
            break
        was = db_
        if cur <= LIFT_MAX_DB:
            break
    # 2. then the riser, 1 dB at a time, as far as it stays audible
    if cur > LIFT_MAX_DB and riser_added is not None:
        a0, add = riser_added
        g_prev = 1.0
        ease = np.zeros(len(add), np.float32)
        k0 = max(0, len(add) - span)
        ease[k0:] = 1.0
        ease[k0:k0 + int(0.01 * rate)] = np.linspace(0, 1, len(ease[k0:k0 + int(0.01 * rate)]))
        add = add * ease[:, None]
        for k_db in range(1, 13):
            g = 10 ** (-k_db / 20)
            out[a0:a0 + len(add)] -= (add * (g_prev - g)).astype(out.dtype)
            if heard() < RISER_KEEP_DB:
                out[a0:a0 + len(add)] += (add * (g_prev - g)).astype(out.dtype)
                break
            g_prev = g
            row["riser_cut_db"] = float(k_db)
            cur = worst()
            if cur <= LIFT_MAX_DB:
                break
    # 3. the riser's head back up to be heard, if the dip left it short
    elif riser_added is not None and row["incoming_dip_db"] > 0:
        a0, add = riser_added
        head = np.zeros(len(add), np.float32)
        k1 = max(0, len(add) - half)
        head[:k1] = 1.0
        head[max(0, k1 - int(0.01 * rate)):k1] = np.linspace(1, 0, k1 - max(0, k1 - int(0.01 * rate)))
        add = add * head[:, None]
        for k_db in range(1, 13):
            if heard() >= AUDIBLE_MIN_DB:
                break
            step = (add * (10 ** (k_db / 20) - 10 ** ((k_db - 1) / 20))).astype(out.dtype)
            out[a0:a0 + len(add)] += step
            cur = worst()
            if cur > LIFT_MAX_DB:
                out[a0:a0 + len(add)] -= step
                cur = worst()
                break
            row["riser_cut_db"] = -float(k_db)
    row["after_db"] = round(cur, 2)
    return row


def render(decks: list[Deck], p: dict, out_dir: str | Path, *, rate: int = SAMPLE_RATE,
           ceiling_dbtp: float = -3.0) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if p.get("decks") is not None and len(p["decks"]) == len(decks):
        decks = p["decks"]          # half/double-time decks re-barred by plan (tempo_frames)
    overlap = p["overlap"]
    cuts = list(p.get("cuts") or [False] * (len(decks) - 1))
    bridges = list(p.get("bridges") or [None] * len(cuts))
    tempo = p["tempo"]
    # global bar lengths: native bars are copied exactly, others follow the tempo
    lens = np.zeros(len(tempo), dtype=np.int64)
    owner_native = {}
    gbeats = np.zeros(len(tempo), dtype=np.int64)    # beats of every global bar
    gratio = np.zeros(len(tempo))
    beat_warnings = []
    for i, d in enumerate(decks):
        first, _ = p["spans"][i]
        for j in range(p["counts"][i]):
            g = p["starts"][i] + j
            src_len = d.bar_frames[first + j + 1] - d.bar_frames[first + j]
            nbt = bar_beats(d, first + j, rate)
            if gbeats[g] and gbeats[g] != nbt:
                beat_warnings.append({"global_bar": int(g), "deck": d.name, "beats": nbt,
                                      "other_beats": int(gbeats[g])})
            else:
                gbeats[g] = nbt
            rr = p["ratio"][i][j] if "ratio" in p else np.nan
            if np.isfinite(rr):
                # solo bar: its own recorded length / the plan ratio (1 = native copy)
                lens[g] = src_len if rr == 1.0 else int(round(src_len / rr))
            elif abs(tempo[g] - (p["native_tempo"][i][j] if "native_tempo" in p else bar_bpm(d, first + j))) < 1e-9:
                owner_native.setdefault(g, src_len)
            elif not lens[g]:
                # overlap bar at the meet tempo; a 3/5/6-beat bar (re-barred song) is
                # warped as that many beats
                lens[g] = int(round(rate * 60.0 * nbt / tempo[g]))
    for g, L in owner_native.items():
        if lens[g] == 0:
            lens[g] = L
    for k, br in enumerate(bridges):
        if br:
            g = p["starts"][k + 1] - len(br.bar_lens)
            lens[g:g + len(br.bar_lens)] = br.bar_lens
            gbeats[g:g + len(br.bar_lens)] = br.beats
    # DJ pitch per global bar, chained across handovers: each deck's pitch (1 = native,
    # constant in overlaps) scaled so the curve is continuous where the next deck takes
    # over (the tempo is: both decks hold the meet tempo). Steps = the DJ's pitch moves.
    pitch_decks = []
    if "pitch" in p:
        K = 1.0
        for i in range(len(decks)):
            pi = np.asarray(p["pitch"][i], float)
            cut_in = i > 0 and cuts[i - 1]
            if i > 0:
                prev_pi = np.asarray(p["pitch"][i - 1], float)
                K *= prev_pi[-1] / pi[0 if cut_in else overlap - 1]
            g0, n = p["starts"][i], p["counts"][i]
            j0 = overlap if (i > 0 and not cut_in) else 0   # the overlap belongs to the outgoing deck
            gratio[g0 + j0:g0 + n] = K * pi[j0:n]
            pitch_decks.append({"name": decks[i].name, "global_bar": int(g0),
                                "pitch": [round(float(x), 5) for x in pi]})
        for k, br in enumerate(bridges):
            if br:     # no song's pitch moves in a bridge: the DJ ratio holds, the tempo is the bridge's
                g = p["starts"][k + 1] - len(br.bar_lens)
                gratio[g:g + len(br.bar_lens)] = gratio[g - 1]
    bounds = np.concatenate(([0], np.cumsum(lens)))
    total = int(bounds[-1])
    # the render buffer is mix.wav itself (float32 WAV/RF64 on disk, memory-mapped):
    # RAM holds one deck's span at a time, whatever the set length (DJAI-064 3-4 h sets)
    wav = out_dir / "mix.wav"
    buf = WavBuffer(wav, total + int(rate * 4), rate)
    out = buf.data
    sig_dir = out_dir / "deck_signals"
    sig_dir.mkdir(exist_ok=True)
    spans = []             # per-deck output-aligned mono span files (ears, vocal overlap)
    # long sets: half-precision diagnostics (a 4 h set's two mono tracks: 1.3 GB, not 2.5)
    sig_dtype = np.float32 if total < rate * 60 * SIGNALS_F32_MAX_MIN else np.float16
    prev_track = None      # previous deck's (offset, mono) for the beat alignment
    prev_tail = None       # previous deck's (offset, stereo tail) for the intro ride
    events = []
    env = []
    overlaps = []          # (start, end, reference start) per handover, output frames
    risers = []            # (pcm, end frame) placed once every deck is in
    rules = [None] + [key_rule(a, b) for a, b in zip(decks, decks[1:])]
    for k, c in enumerate(cuts):
        if c:     # nothing overlaps at a tempo cut: no key-clash cuts
            rules[k + 1] = dict(rules[k + 1], apply=False, hard=False, reason="tempo cut: no overlap")
    cut_rows = []          # per tempo cut: what each side did (report "tempo_cuts")
    bridge_rows = []       # per bridge: the same plus style, bars, tempo, level (report "bridges")
    # per join: the outgoing song's native bar and the knob points, in global bars (DJAI-076)
    units = [_join_units(decks[k], p["spans"][k], decks[k + 1], p["spans"][k + 1], overlap)
             for k in range(len(decks) - 1)]
    handovers = []         # per join: handover / chorus end / body start (DJAI-076)
    lift_windows = {}      # join k -> (abs start, incoming deck pcm before its cue, cue frame)
    cue_windows = []       # tempo-cut decks: (cue frame, bar, beats, window, deck index)
    ho_prev = None         # outgoing side of the pending join
    seam_rows = []         # post-handover fader rides (seam_ride)
    melody_rows = []       # per blend join: the melody's band dips (melody_dips)
    for i, d in enumerate(decks):
        first, end = p["spans"][i]
        n = p["counts"][i]
        g0 = p["starts"][i]
        cut_in = i > 0 and cuts[i - 1]                    # enters on a tempo cut
        cut_out = i < len(decks) - 1 and cuts[i]          # leaves on a tempo cut
        bridge_bars = len(bridges[i - 1].bar_lens) if cut_in and bridges[i - 1] else 0
        # incoming/outgoing = blend joins (beat-matched overlap)
        incoming, outgoing = i > 0 and not cut_in, i < len(decks) - 1 and not cut_out
        # render one extra bar (if present) for the outgoing release
        extra = 1 if (outgoing and end + 1 < len(d.bar_frames)) else 0
        src_b = d.bar_frames[first:end + 1 + extra]
        out_l = [int(lens[g0 + j]) if g0 + j < len(lens)
                 else int(src_b[j + 1] - src_b[j]) for j in range(n + extra)]
        kr, io = None, None
        if i > 0:
            kr = dict(rules[i])
            kr["other_applied"] = False
            if not cuts[i - 1] and d.intro_other is not None and first + overlap <= cue_bar(d):
                io = np.asarray(d.intro_other[:src_b[overlap]], np.float32)   # the melody, native frames
        src_mix = d.mix
        if kr is not None and kr["hard"] and io is not None:
            # clashing keys: the intro under the outgoing song is drums + bass; its OTHER
            # (harmony) is pulled down until the body starts on the one. On the native
            # frames, before the warp: Rubber Band is not linear, a stretched stem does
            # not cancel inside the stretched mix (it would add a decorrelated copy)
            taken = io * np.float32(1.0 - 10 ** (kr["other_db"] / 20))
            if kr["other_hp_db"] > -60:
                # keep the OTHER's top (hats/shakers/percussion, little pitch) so the
                # incoming song is heard arriving without its clashing harmony
                sos_hp = butter(4, kr["other_hp_hz"], "high", fs=rate, output="sos")
                taken -= (sosfiltfilt(sos_hp, np.asarray(io, np.float64), axis=0)
                          * 10 ** (kr["other_hp_db"] / 20)).astype(np.float32)
            src_mix = np.array(d.mix[:int(src_b[-1]) + int(rate)], np.float32)
            src_mix[:len(taken)] -= taken
            kr["other_applied"] = True
            io = None
        m = warp(src_mix, src_b, out_l, rate)
        v = warp(d.vocals, src_b, out_l, rate)
        if kr is not None:
            d.info["key_rule"] = kr
        o0 = int(bounds[g0])
        length = len(m)
        idx = np.arange(length)
        ride = np.ones(length, np.float32)      # incoming intro fader (instruments only)
        ride_lo = None                          # its bass: no boost (the knob decides)
        low_gain = np.ones(length, np.float32)
        rel = np.ones(length, np.float32)       # outgoing instrument release
        vrel = np.ones(length, np.float32)      # outgoing vocal release
        pickup_gate = None                      # output-local frame where an incoming pickup starts
        intro_limit = None                      # (end frame, ceiling): boosted intro peaks limited
        local = np.concatenate(([0], np.cumsum(out_l)))
        u_in = units[i - 1] if incoming else None       # join with the previous deck
        u_out = units[i] if (outgoing or cut_out) else None   # join with the next deck
        if incoming:
            bar4, bar6 = local[u_in["k4"]], local[u_in["k6"]]
        if incoming:
            # DJAI-055: fader fully up from bar 1 (1-beat fade-in only to avoid a
            # click); bass knob at minimum (BASS_KNOB_MIN_DB) for bars 1-4, then turned
            # up to centre across bars 5-6, so from bar 7 all bass is this song's
            beat_in = max(1, local[1] // max(1, bar_beats(d, first, rate)))
            ride = np.ones(length, np.float32)
            # fader ride, judged on the intro as it actually plays in bars 1-4 (after
            # the key-rule cut, bass knob at its minimum, channel trim) against the
            # outgoing song as placed: the incoming highs are lifted to
            # ``INTRO_TARGET_DB`` under it (the bass stays on its knob), capped at
            # ``INTRO_BOOST_MAX_DB`` and at the outgoing song's peaks there (+2 dB); eased back
            # to unity across bar 8 so the song itself enters at its own level
            dov = d.info.get("overrides") or {}
            kmin = 10 ** (float(dov.get("bass_min_db", BASS_KNOB_MIN_DB)) / 20)
            trim_in = 10 ** (d.trim_db / 20)
            # stereo power, as the critic hears it (deck_envelopes): a mono fold-down
            # under-reads a wide outgoing chorus against a centred drums+bass intro bed
            # (key rule) by up to 3 dB -- the intros came out 8-9 dB under, not 5
            seg = np.asarray(m[:bar4], np.float64) * trim_in
            lo_s = sosfiltfilt(butter(4, CROSSOVER_HZ, btype="low", fs=rate, output="sos"), seg, axis=0) \
                if len(seg) > 64 else np.zeros_like(seg)
            hi_s = seg - lo_s
            ref = None
            if prev_tail is not None:
                pt0, pty = prev_tail
                a_o = o0 - pt0
                if a_o >= 0 and a_o + bar4 <= len(pty):
                    ref = np.asarray(pty[a_o:a_o + bar4], np.float64)
            boost_db, cap_db, diff0, ref_peak = 0.0, INTRO_BOOST_MAX_DB, None, None
            if ref is not None and len(hi_s) and np.mean(hi_s ** 2) > 1e-12:
                p_out = float(np.mean(ref ** 2))
                p_hi, p_lo = float(np.mean(hi_s ** 2)), float(np.mean((lo_s * kmin) ** 2))
                diff0 = 10 * np.log10((p_hi + p_lo + 1e-12) / (p_out + 1e-12))
                p_t = p_out * 10 ** ((INTRO_TARGET_DB + float(dov.get("ride_db", 0.0))) / 10)
                g2 = (p_t - p_lo) / p_hi
                boost_db = 10 * np.log10(g2) if g2 > 1.0 else 0.0
                pk_hi = float(np.abs(hi_s).max())
                if pk_hi > 0:
                    # peaks may reach the outgoing song's + the brickwall headroom the
                    # overlap ride leaves (RIDE_PEAK_HEADROOM_DB)
                    cap_db = min(cap_db, 20 * np.log10(max(float(np.abs(ref).max()), 1e-9) / pk_hi)
                                 + RIDE_PEAK_HEADROOM_DB)
                # past the peak cap the intro's transients go through the per-song
                # limiter (at most INTRO_LIMIT_MAX_DB of reduction) instead of the level
                # stopping short of the target
                boost_db = float(np.clip(boost_db, 0.0, max(0.0, cap_db + INTRO_LIMIT_MAX_DB)))
                ref_peak = float(np.abs(ref).max())
            boost = np.ones(length, np.float32) * np.float32(10 ** (boost_db / 20))
            # eased back across the outgoing song's last native bar (2 fast bars if slow)
            r0, r1 = local[overlap - u_in["out"]], local[overlap]
            boost[r0:r1] = np.linspace(boost[0], 1.0, r1 - r0)
            boost[r1:] = 1.0
            ride_lo = ride.copy()
            ride *= boost
            d.info["intro_fader_boost_db"] = round(boost_db, 2)
            d.info["intro_ride"] = {"as_played_vs_outgoing_db": None if diff0 is None else round(float(diff0), 2),
                                    "target_db": INTRO_TARGET_DB, "boost_db": round(boost_db, 2),
                                    "cap_db": round(float(cap_db), 2), "applies_to": "highs (> 150 Hz)",
                                    "measure": "stereo power, bars 1-4"}
            intro_limit = None
            if ref_peak is not None and boost_db > cap_db + 0.05:
                intro_limit = (int(r1), ref_peak * 10 ** (RIDE_PEAK_HEADROOM_DB / 20))
            ride[:beat_in] *= np.linspace(0.0, 1.0, beat_in).astype(np.float32)
            ride_lo[:beat_in] *= np.linspace(0.0, 1.0, beat_in).astype(np.float32)
            x = np.clip((idx - bar4) / max(1, bar6 - bar4), 0, 1)
            knob_db = float(dov.get("bass_min_db", BASS_KNOB_MIN_DB)) * (1 - _smooth(x))
            low_gain *= (10 ** (knob_db / 20)).astype(np.float32)
        if outgoing:
            # DJAI-055: outgoing bass untouched for bars 1-4, knob turned down across
            # bars 5-6 (gone from bar 7)
            # bars 5-6 (snapped to the slower song's downbeats, ``_join_units``), on this
            # deck's own overlap bars
            s0 = n - overlap
            a, b = local[s0 + u_out["k4"]], local[s0 + u_out["k6"]]
            knob_out = (a, b)
            low_gain *= np.cos(0.5 * np.pi * np.clip((idx - a) / max(1, b - a), 0, 1)).astype(np.float32)
            e = local[n]
            # outgoing plays at full through its last chorus line and fades only
            # inside its final NATIVE bar (one slow bar = 2 fast bars), gone exactly
            # when the intro ends
            f0 = local[n - u_out["out"]]
            fade = np.ones(length, np.float32)
            fade[f0:e] = (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, e - f0))).astype(np.float32)
            fade[e:] = 0
            rel *= fade
            vrel *= fade
            vf = int(0.06 * rate)
            # incoming pickup collision: fade outgoing vocal just before the pickup
            nxt = decks[i + 1]
            pickup = nxt.info.get("pickup_frames", 0)
            if pickup:
                nc = cue_bar(nxt)
                scale = (local[n] - local[n - 1]) / (nxt.bar_frames[nc] - nxt.bar_frames[nc - 1])
                ps = e - int(round(pickup * scale))
                # any outgoing singing over the incoming pickup is faded out before it
                if _active(v[max(0, ps - vf):e], rate) > 0.02:
                    f0 = max(0, ps - vf)
                    vrel[f0:ps] = np.minimum(vrel[f0:ps], np.linspace(1, 0, ps - f0))
                    vrel[ps:] = 0
                    pickup_gate = ps          # the echo-out must not repeat over the pickup
                    events.append({"deck": d.name, "event": "outgoing_vocal_faded_for_pickup",
                                   "output_s": (o0 + ps) / rate})
        elif cut_out:
            # tempo cut: no bass swap (nothing overlaps); the song plays to its last native
            # bar, which fades out under the echo-out, silent exactly at the cut
            e = local[n]
            f0 = local[n - u_out["out"]]
            fade = np.ones(length, np.float32)
            fade[f0:e] = (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, e - f0))).astype(np.float32)
            fade[e:] = 0
            rel *= fade
            vrel *= fade
        else:          # last song: short fade at the very end of the file
            f = min(length, int(0.05 * rate))
            rel[length - f:] *= np.linspace(1, 0, f)
            vrel[length - f:] *= np.linspace(1, 0, f)
        if cut_in:
            # tempo cut: the song drops in on the one at full level (3 ms de-click only)
            f = max(1, int(CUT_FADE_IN_S * rate))
            rel[:f] *= np.linspace(0.0, 1.0, f, dtype=np.float32)
            vrel[:f] *= np.linspace(0.0, 1.0, f, dtype=np.float32)
        trim = np.float32(10 ** (d.trim_db / 20))
        mid_cut = None
        if outgoing and rules[i + 1]["apply"] and rules[i + 1]["outgoing_mid_db"] < 0:
            # clashing keys: thin the outgoing harmony (instrument mids) in the last 2
            # overlap bars, eased in over one beat, so the incoming song can take over
            a_m, e_m = int(local[max(0, n - 2)]), int(local[n])
            bt = max(1, (e_m - a_m) // (2 * bar_beats(d, first + n - 1, rate)))
            gm = 10 ** (rules[i + 1]["outgoing_mid_db"] / 20)
            cut = np.full(e_m - a_m, 1.0 - gm)
            cut[:bt] *= np.linspace(0, 1, min(bt, len(cut)))
            mid_cut = (a_m, e_m, cut)
            d.info["key_rule_outgoing_mid_db"] = rules[i + 1]["outgoing_mid_db"]
        if incoming:
            mel_row = {"from": decks[i - 1].name, "to": d.name, "key_distance": rules[i]["distance"],
                       "applied": False}
            melody_rows.append(mel_row)
            if io is None:
                mel_row["reason"] = "key rule: drums + bass intro" if kr["other_applied"] else "no melody stem"
            elif not np.any(io):
                mel_row["reason"] = "no melody in this intro bed"
            elif str((d.info.get("overrides") or {}).get("melody_eq", "auto")) == "off":
                mel_row["reason"] = "melody_eq off"
            elif prev_tail is not None and 0 <= o0 - prev_tail[0] <= len(prev_tail[1]):
                # as played: the intro fader and trim are on the melody; the outgoing deck's
                # fades, knobs and mid cut are in its tail. The dip goes in on the native
                # frames and the deck is warped again (a stretched stem would not cancel)
                bl = np.asarray(local[:overlap + 1], np.int64)
                ref = np.zeros((int(bl[-1]), 2), np.float32)
                tail = prev_tail[1][o0 - prev_tail[0]:o0 - prev_tail[0] + len(ref)]
                ref[:len(tail)] = tail
                played_db = [20 * np.log10(max(float(np.mean(ride[a:b])), 1e-6) * float(trim))
                             for a, b in zip(bl, bl[1:])]
                nb = np.asarray(src_b[:overlap + 1], np.int64)
                cut_m, row = melody_dips(io, nb, ref, bl, rules[i]["distance"], rate, np.asarray(played_db),
                                         int(nb[overlap - u_in["out"]]))
                mel_row.update(row, applied=bool(row["max_dip_db"] > 0))
                d.info["melody_eq"] = mel_row
                if mel_row["applied"]:
                    src_mix = np.array(d.mix[:int(src_b[-1]) + int(rate)], np.float32)
                    src_mix[:len(cut_m)] -= cut_m
                    m = warp(src_mix, src_b, out_l, rate)
                del cut_m, ref
        # bass knobs, fader rides and releases applied chunk by chunk (one deck span,
        # never the whole set, in RAM; zero-phase band split with 0.5 s context)
        y, env_low, env_full, vv_full = _deck_mix(m, v, low_gain, rel, ride, vrel, trim, rate, mid_cut, ride_lo)
        del idx
        if intro_limit is not None:
            from .limiter import gain_curve
            r_end, ceil = intro_limit
            gl = gain_curve(y[:r_end], float(ceil), rate)
            y[:r_end] *= gl[:, None]
            vv_full[:r_end] *= gl
            w = int(0.05 * rate)
            k = min(len(env_full), r_end // w)
            if k:
                gdb = 10 * np.log10(np.mean(gl[:k * w].reshape(k, w).astype(np.float64) ** 2, axis=1) + 1e-12)
                env_full[:k] += gdb.astype(np.float32)
                env_low[:k] += gdb[:len(env_low[:k])].astype(np.float32)
            d.info["intro_ride"]["peak_limit_db"] = round(float(-20 * np.log10(max(float(gl.min()), 1e-9))), 2)
            del gl
        if (incoming or cut_in) and prev_track is not None and not bridge_bars:
            # beat alignment: line the incoming hits up with the outgoing ones as placed.
            # Primary: each deck's 2-9 kHz grid phase (its solo bars next to the join plus,
            # for a blend, the overlap), the measure the critic uses; the incoming deck is
            # moved by phase_out - phase_in. Fallback (a phase not prominent): the
            # cross-correlation of the two onset envelopes in the overlap. At a tempo cut
            # nothing overlaps; the incoming downbeat is still put on the outgoing's one.
            po, py = prev_track
            ov_in = 0 if cut_in else overlap
            u_last = units[i - 1]["out"]
            # the windows are 4-bar multiples ending at the outgoing's last full bar / starting
            # at the incoming's first, like the critic's
            ph_out, pr_out, nw_out = deck_grid_phase(py, po, bounds, gbeats,
                                                     g0 + ov_in - u_last - 4 * ((PHASE_BARS + ov_in) // 4),
                                                     g0 + ov_in - u_last, rate)
            yin = y.mean(axis=1)
            ph_in, pr_in, nw_in = deck_grid_phase(yin, o0, bounds, gbeats, g0, g0 + ov_in + PHASE_BARS, rate)
            del yin
            lag, gain = 0.0, 0.0
            if incoming:
                a_out = o0 + local[0] - po
                # bars before the outgoing song's last native bar (that one fades/echoes)
                span = int(local[overlap - u_in["out"]])
                if a_out >= 0 and a_out + span <= len(py) and span > rate:
                    lag, gain = onset_lag_ms(py[a_out:a_out + span], y[:span], rate)
            dov = d.info.get("overrides") or {}
            method = "none"
            auto = 0.0
            if ph_out is not None and ph_in is not None:
                auto = float(np.clip(ph_out - ph_in, -PHASE_NUDGE_MAX_MS, PHASE_NUDGE_MAX_MS))
                method = "grid_phase"
                if abs(auto) < NUDGE_MIN_MS:
                    auto = 0.0
            elif abs(lag) >= NUDGE_MIN_MS and gain > 0.02:
                auto, method = -lag, "xcorr"
            shift_ms = float(np.clip(auto + float(dov.get("nudge_ms", 0.0)),
                                     -PHASE_NUDGE_MAX_MS, PHASE_NUDGE_MAX_MS))
            sh = int(round(shift_ms * rate / 1000))
            if cut_in:
                # the outgoing deck ends where its own alignment put it, off the plan grid:
                # starting later than that would leave digital silence at the cut
                sh = min(sh, prev_end - o0)
            if sh < 0 and o0 + sh < 0:
                sh = -o0
            o0 += sh
            d.info["beat_align"] = {"method": method, "phase_out_ms": ph_out, "phase_in_ms": ph_in,
                                    "phase_prominence": [round(pr_out, 2), round(pr_in, 2)],
                                    "phase_windows": [nw_out, nw_in],
                                    "measured_lag_ms": lag, "corr_gain": round(gain, 4),
                                    "auto_shift_ms": auto, "override_ms": float(dov.get("nudge_ms", 0.0)),
                                    "applied_shift_ms": round(sh * 1000 / rate, 2)}
            events.append({"deck": d.name, "event": "beat_align", "shift_ms": round(sh * 1000 / rate, 2),
                           "measured_lag_ms": lag, "method": method})
        if incoming or cut_in:
            # post-handover fader ride (loudness step at the seam), gain only. Tempo cut:
            # judged on the 4 outgoing bars before its sweep, against the incoming song's
            # first 4 body bars and, separately, the intro phrase it drops into
            if cut_in:
                sw = CUT_SWEEP_BARS * units[i - 1]["out"] + bridge_bars
                gb, ga = int(bounds[max(0, g0 - sw)]), int(bounds[max(0, g0 - sw - 4)])
                j_cue = cue_bar(d) - first
            else:
                gb = int(bounds[g0])                     # overlap start (unshifted grid)
                ga = max(0, gb - int(SEAM_OUT_S * rate))
                j_cue = overlap
            gcurve, srow = seam_ride(out[ga:gb], y, local, j_cue, d, rate)
            if cut_in and not srow.get("disabled"):
                gcurve = cut_intro_ride(out[ga:gb], y, gcurve, int(local[j_cue]),
                                        int(local[j_cue] - local[j_cue - 1]) // bar_beats(d, first + j_cue - 1, rate),
                                        srow, rate)
            srow.update({"from": decks[i - 1].name, "to": d.name})
            seam_rows.append(srow)
            d.info["seam_ride"] = srow
            if gcurve is not None:
                y *= gcurve[:, None]
                vv_full *= gcurve
                w = int(0.05 * rate)
                gdb = (20 * np.log10(gcurve[:len(env_full) * w:w] + 1e-12)).astype(np.float32)
                env_full[:len(gdb)] += gdb
                env_low[:len(gdb)] += gdb[:len(env_low)]
                del gcurve
            if bridge_bars:
                # the bridge sits in the bars before this drop, leveled to what it hands over
                # from (the outgoing song's last full bars) and to (this intro)
                from .bridge import level_bridge
                pcm, lvl = level_bridge(bridges[i - 1].pcm, out[ga:gb], y[:local[cue_bar(d) - first]], rate, bridges[i - 1])
                a0 = int(bounds[g0 - bridge_bars])
                out[a0:a0 + len(pcm)] += pcm
                bridge_rows[-1]["level"] = lvl
        if incoming and ho_prev is not None:
            handovers.append(_handover_row(ho_prev, d, first, local, o0, overlap, rate))
            ho_prev = None
        if cut_out:
            # tempo cut: the high-pass filter knob turned up over the last native bars
            # (the bass leaves first), the echo-out on the last bar carries it out
            s_f = int(local[max(0, n - CUT_SWEEP_BARS * u_out["out"])])
            y[s_f:local[n]] = hp_sweep(y[s_f:local[n]], rate)
        if (cut_in or i == 0) and cue_bar(d) > first:
            # after a tempo cut, or opening the set, the intro plays alone: its cue fill is judged against it
            jc = cue_bar(d) - first
            hl = int(local[jc])
            bl = int(local[jc] - local[jc - 1])
            wl = int(bl // max(1, bar_beats(d, first + jc - 1, rate)) + 0.1 * rate)
            cue_windows.append((o0 + hl, bl, bar_beats(d, first + jc - 1, rate),
                                (o0 + hl - wl, np.array(y[max(0, hl - wl):hl], np.float32), o0 + hl), i))
        if incoming:
            # the incoming deck's last beat (+ margin) before its cue: the lift guard may
            # ride it down when fill + riser + the intro's own lift dominate the join
            hl = int(local[overlap])
            wl = int(max(1, (local[overlap] - local[overlap - 1]) // max(1, bar_beats(d, first + overlap - 1, rate)))
                     + 0.1 * rate)
            lift_windows[i - 1] = (o0 + hl - wl, np.array(y[max(0, hl - wl):hl], np.float32), o0 + hl)
        out[o0:o0 + length] += y[:len(out) - o0]
        if outgoing or cut_out:
            # measured: the frame from which this deck is silent (its release reached 0)
            nz = np.flatnonzero(np.any(y != 0, axis=1))
            gone_local = int(nz[-1] + 1) if len(nz) else 0
            del nz
            # DJAI-057: echo-out on the last bar + a small riser through it -- the
            # outgoing song's last NATIVE bar (DJAI-076: a slow song's is 2 fast bars),
            # counted in its own beats
            uo = u_out["out"]
            b8, e8 = local[n - uo], local[n]
            bpb8 = max(1, int(round(sum(bar_beats(d, first + n - k, rate) for k in range(1, uo + 1)) / uo)))
            beat = (e8 - b8) // bpb8
            dry = y[b8:e8]
            # DJAI-058: every effect ends exactly at the transition downbeat -- the
            # echo repeats decay inside the last bar and are silent at the cue
            wet = echo_out(dry, beat // 2, rate, feedback=0.5, tail=0)
            fade_t = np.cos(np.linspace(0, np.pi / 2, len(wet))).astype(np.float32) ** 0.5
            fade_t[-int(0.01 * rate):] = np.linspace(fade_t[-int(0.01 * rate)], 0, int(0.01 * rate))
            wet *= (ECHO_SEND * fade_t)[:, None]
            if pickup_gate is not None and pickup_gate - b8 < len(wet):
                # incoming vocal pickup: the echoes are gone (60 ms fade) when it starts
                q1 = max(0, pickup_gate - b8)
                q0 = max(0, q1 - int(0.06 * rate))
                wet[q0:q1] *= np.linspace(1, 0, q1 - q0, dtype=np.float32)[:, None]
                wet[q1:] = 0
            a0 = o0 + b8
            out[a0:a0 + len(wet)] += wet[:max(0, len(out) - a0)]
            # riser from the synthesized FX bank (fx.py), one bar long, ending exactly
            # on the handover downbeat (DJAI-057/058), leveled under the music
            from .transition_fx import effect_for      # DJAI-090: varied across the set
            rise, preset, fx_keys = effect_for(decks, cuts, i, e8 - b8, rate, y[b8 - (e8 - b8):b8], bpb8)
            # placed after all decks are summed so its level is set against the
            # real overlap (both songs), audible but under the music (fills.place_fill)
            risers.append({"pcm": rise, "end": o0 + e8, "bpb": bpb8,
                           "rdb": float((d.info.get("overrides") or {}).get("riser_db", 0.0)),
                           "preset": preset.name, "seed": i, "ref": np.array(y[b8 - (e8 - b8):b8]),
                           "join": i, "bar_n": e8 - b8, "grid_bar": int(local[n] - local[n - 1]),
                           "grid_beats": bar_beats(d, first + n - 1, rate), **fx_keys})
            events.append({"deck": d.name, "event": "echo_out_and_riser", "riser": preset.name,
                           "output_s": a0 / rate, "bar_s": (e8 - b8) / rate})
        # diagnostics: 50 ms RMS of this deck's low band and full band in output time
        env.append({"start_s": o0 / rate, "low_db": env_low, "full_db": env_full})
        vv = vv_full[:max(0, len(out) - o0)]
        yy = y.mean(axis=1)[:max(0, len(out) - o0)].astype(np.float32)
        stem = f"{i + 1:02d}_{d.name}"
        np.save(sig_dir / f"{stem}_track.npy", yy.astype(sig_dtype))
        np.save(sig_dir / f"{stem}_vocal.npy", vv.astype(sig_dtype))
        spans.append({"index": i, "name": d.name, "offset_frames": int(o0), "frames": int(len(yy)),
                      "track": f"deck_signals/{stem}_track.npy", "vocal": f"deck_signals/{stem}_vocal.npy"})
        prev_track = (o0, yy)
        prev_end = o0 + int(local[n])
        if outgoing:
            # stereo tail (8 bars before the overlap + the overlap) for the next intro ride
            t0l = int(local[max(0, n - overlap - PHASE_BARS)])
            prev_tail = (o0 + t0l, np.array(y[t0l:], np.float32))
        else:
            prev_tail = None
        del vv, vv_full, m, v, y, low_gain, rel, ride, vrel, ride_lo
        buf.drop()
        events.append({"deck": d.name, "event": "enter", "output_s": o0 / rate,
                       "global_bar": g0, "first_prepared_bar": first})
        if cut_out:
            nxt = decks[i + 1]
            cut_t = (o0 + local[n]) / rate
            br = bridges[i]
            # with a bridge the next song takes over on its own bar line, the bridge's end
            hand_t = float(bounds[p["starts"][i + 1]]) / rate if br else cut_t
            row = {"from": d.name, "to": nxt.name, "rule": "bridge" if br else "tempo_cut",
                   "transition": "bridge" if br else "cut",
                   "cut_s": round(cut_t, 5), "handover_s": round(hand_t, 5),
                   "outgoing_gone_measured_s": round((o0 + gone_local) / rate, 5),
                   "gone_minus_cut_ms": round(1000.0 * (o0 + gone_local - (o0 + local[n])) / rate, 3),
                   "sweep_s": [round((o0 + local[max(0, n - CUT_SWEEP_BARS * u_out["out"])]) / rate, 5),
                               round(cut_t, 5)], "sweep_hz": list(CUT_SWEEP_HZ),
                   "echo_out_s": [round((o0 + b8) / rate, 5), round(cut_t, 5)],
                   "riser": preset.name, "overlap_bars": 0,
                   # the songs' own tempo: ``tempo`` is in each bar's frame (a doubled 72 reads 144)
                   "exit_bpm": round(float(tempo[g0 + n - 1]) / bar_scale(d, first + n - 1), 2),
                   "entry_bpm": round(float(tempo[min(p["starts"][i + 1], len(tempo) - 1)]) / bar_scale(nxt, p["spans"][i + 1][0]), 2),
                   "incoming_from_native_intro_bar": INTRO_BARS - CUT_INTRO_BARS, "ok": True}
            row["note"] = (f"\"{d.name}\" and \"{nxt.name}\" are too far apart in tempo to blend "
                           f"({row['exit_bpm']:.0f} -> {row['entry_bpm']:.0f} BPM), so " + (
                               "a short instrumental bridge made for this join carries the set from one "
                               "tempo to the other and the next song comes in on the beat." if br else
                               "the first song echoes out and the next one drops in cleanly on the beat."))
            if br:
                row.update(bridge=br.info, tempo=br.tempo, bars=len(br.bar_lens))
                bridge_rows.append(row)
            else:
                if p["joins"][i].get("bridge_fallback"):
                    row["bridge_fallback"] = p["joins"][i]["bridge_fallback"]
                cut_rows.append(row)
            handovers.append(row)
            events.append({"deck": d.name, "event": "bridge" if br else "tempo_cut", "output_s": cut_t, "to": nxt.name})
            # the critic's seam: zero-bar overlap at a cut; a bridge spans the transition
            events.append({"deck": d.name, "event": "exit_after_chorus2", "output_s": hand_t,
                           "overlap_start_s": cut_t, "transition": row["transition"]})
        if outgoing:
            ce_nat, rule = chorus_end_native(d)
            ho_prev = {"name": d.name, "deck": d, "o0": int(o0), "local": local, "n": n, "first": first,
                       "gone": int(o0 + gone_local), "ce_nat": ce_nat, "rule": rule,
                       "hold_nat": d.info.get("tempo_hold_bar"), "units": u_out,
                       "knob": (int(knob_out[0]), int(knob_out[1])), "fx": (int(b8), int(e8))}
            bar_len = int(local[n] - local[n - u_out["out"]])
            overlaps.append((o0 + int(local[n - overlap]), o0 + int(local[n]) + bar_len,
                             max(0, o0 + int(local[n - overlap]) - 2 * bar_len)))
            events.append({"deck": d.name, "event": "exit_after_chorus2",
                           "output_s": (o0 + local[n]) / rate,
                           "overlap_start_s": (o0 + local[n - overlap]) / rate, "transition": "blend"})
    prev_track = None
    out = out[:_last_sounding(out, buf) + 1]
    rides = []
    for a, b, r in overlaps:
        rides.append(overlap_ride(out, a, b, r, rate, ceiling_dbtp))
        buf.drop()
    riser_levels = []
    lift_rows = []
    for rz in risers:
        end = rz["end"]
        if end - len(rz["pcm"]) < 0 or end > len(out):
            continue
        from .transition_fx import place_join_effect
        row = place_join_effect(out, rz, rate)
        riser_levels.append(row)
        if row.get("preset") != rz["preset"]:
            for ev in events:
                if ev.get("event") == "echo_out_and_riser" and ev["deck"] == decks[rz["join"]].name:
                    ev["riser"], ev["riser_first_choice"] = row["preset"], rz["preset"]
            for cr in cut_rows + bridge_rows:
                if cr["from"] == decks[rz["join"]].name:
                    cr["riser"] = row["preset"]
        lift_rows.append(_lift_guard(out, rz["join"], end, rz["grid_bar"], rz["grid_beats"], rate, row.get("added"),
                                     lift_windows.get(rz["join"])))
        row.pop("added", None)
    for end, bar_n, bpb, win, k in cue_windows:
        if end <= len(out):
            lift_rows.append({**_lift_guard(out, k - 1, end, bar_n, bpb, rate, None, win),
                              "at": "cue after tempo cut" if k else "first cue"})
    buf.drop()
    # DJAI-068: songs arrive peak-normalised to -3 dBTP; the master is a true-peak
    # brickwall at the same ceiling (no make-up gain, no compression)
    lim = stream_master_limit(out, rate, ceiling_dbtp, buf)
    gain_db = 0.0
    master = out
    n_frames = len(out)
    del out, master
    buf.finalize(n_frames)            # mix.wav is complete on disk (header + trimmed length)
    mp3 = out_dir / "mix.mp3"
    encode_mp3(wav, mp3)
    mp3_tp = true_peak_dbtp(mp3)
    wav_tp = true_peak_dbtp(wav)
    worst = max(mp3_tp, wav_tp)
    if worst > ceiling_dbtp:   # encoder/inter-sample overshoot: one small trim, re-encode
        extra = (worst - ceiling_dbtp) + 0.05
        gain_db -= extra
        scale_wav(wav, float(10 ** (-extra / 20)))
        encode_mp3(wav, mp3)
        mp3_tp = true_peak_dbtp(mp3)
        wav_tp = true_peak_dbtp(wav)
    master = open_wav_frames(wav)
    report = {
        "duration_s": n_frames / rate, "events": events,
        "transition_fx": [r["effect"] for r in riser_levels],
        "master": {"uniform_gain_db": gain_db, "wav_true_peak_dbtp": wav_tp,
                   "mp3_true_peak_dbtp": mp3_tp, "ceiling_dbtp": ceiling_dbtp,
                   "compression": False, "limiting": True, "limiter": lim,
                   "overlap_rides": rides, "risers": riser_levels, "join_lift_guard": lift_rows},
        # each bar's planned tempo: the song's recorded tempo (5-bar median) x the DJ's
        # pitch ratio, so a song's own tempo changes show here; the DJ's moves alone
        # (1 = native copy; ramps/holds/overlaps) are tempo_ratio_per_global_bar
        "tempo_per_global_bar": [round(float(t), 3) for t in tempo],
        "tempo_ratio_per_global_bar": [round(float(x), 5) for x in gratio],
        "tempo_ratio_note": "chained DJ pitch (relative steps only); per deck, 1 = native: tempo_ratio_per_deck",
        "tempo_ratio_per_deck": pitch_decks,
        "seam_ride": seam_rows,
        "melody_dips": melody_rows,
        # 4 except at re-barred phase shifts (3/5/6-beat bars): bar length = beats x 60/tempo
        "beats_per_global_bar": [int(b) for b in gbeats],
        **({"bar_beat_warnings": beat_warnings[:50]} if beat_warnings else {}),
        "bar_bounds_s": [round(float(b) / rate, 5) for b in bounds],
        "ramps": p["ramps"],
        # per join: direct, or half/double time (slow song's half bars = fast bars)
        "tempo_frames": p.get("joins", []),
        # per join (DJAI-076): handover = outgoing chorus end = incoming body start
        "handovers": handovers,
        # per join: 'blend' (beat-matched overlap) or 'cut' (tempo cut, DJAI-064)
        "transitions": [{"from": a.name, "to": b.name, "transition": "bridge" if br else "cut" if c else "blend"}
                        for a, b, c, br in zip(decks, decks[1:], cuts, bridges)],
        "tempo_cuts": cut_rows,
        "bridges": bridge_rows,
        "client_notes": [r["note"] for r in bridge_rows + cut_rows],
        "vocal_overlap": vocal_overlap_spans(
            [(sp["offset_frames"], (lambda f=out_dir / sp["vocal"]: np.load(f))) for sp in spans], rate),
        "song_loudness_lufs": song_loudness(master, decks, p, bounds, rate),
        "deck_signals": {"format": f"per-deck span files: mono {np.dtype(sig_dtype).name} .npy, "
                                   "output-aligned from offset_frames (deck_spans.json)",
                         "index": "deck_spans.json"},
    }
    del master
    write_json(out_dir / "deck_spans.json", {"rate": rate, "frames": n_frames,
                                             "dtype": np.dtype(sig_dtype).name, "decks": spans})
    if n_frames < rate * 60 * 15:   # the old full-length matrices too, for short mixes
        for kind, fname in (("vocal", "vocal_tracks.npy"), ("track", "deck_tracks.npy")):
            full = np.lib.format.open_memmap(out_dir / fname, mode="w+", dtype=np.float32,
                                             shape=(len(spans), n_frames))
            for k, sp in enumerate(spans):
                seg = np.load(out_dir / sp[kind], mmap_mode="r")
                o = sp["offset_frames"]
                seg = seg[:max(0, n_frames - o)]
                full[k, o:o + len(seg)] = seg.astype(np.float32)
            full.flush()
            del full
    np.savez(out_dir / "deck_envelopes.npz",
             **{f"deck{i}_{k}": e[k] for i, e in enumerate(env) for k in ("low_db", "full_db")},
             starts=np.array([e["start_s"] for e in env]))
    if n_frames > rate * WAV_KEEP_MAX_S:
        # long sets deliver the MP3 only (a 4 h float WAV is 5 GB of disk)
        wav.unlink(missing_ok=True)
        report["master"]["wav_kept"] = False
    report["manifest"] = run_manifest({"rate": rate, "ceiling_dbtp": ceiling_dbtp, "overlap": overlap})
    write_json(out_dir / "mix_report.json", report)
    return report


# --------------------------------------------------------------------- disk-backed master
WAV_KEEP_MAX_S = 3600.0   # mix.wav is kept up to this length; longer sets keep mix.mp3 only
STREAM_CHUNK = 1 << 20    # frames per chunk of every whole-mix pass
SIGNALS_F32_MAX_MIN = 15  # per-deck diagnostic spans are float32 below this length, float16 above


def _wav_header(frames: int, rate: int, rf64: bool) -> bytes:
    """Header of a float32 stereo WAV (RF64 when the data passes 4 GB)."""
    import struct
    data = frames * 8
    fmt = b"fmt " + struct.pack("<IHHIIHH", 16, 3, 2, rate, rate * 8, 8, 32)
    if not rf64:
        return b"RIFF" + struct.pack("<I", 36 + data) + b"WAVE" + fmt + b"data" + struct.pack("<I", data)
    ds64 = b"ds64" + struct.pack("<IQQQI", 28, 72 + data, data, frames, 0)
    return b"RF64" + struct.pack("<I", 0xFFFFFFFF) + b"WAVE" + ds64 + fmt + b"data" + struct.pack("<I", 0xFFFFFFFF)


class WavBuffer:
    """The render buffer: a float32 stereo WAV file, memory-mapped (``data``).

    The OS pages it to disk, and ``drop()`` releases this process's mapped pages
    (``MADV_DONTNEED``; the data stays in the page cache / on disk), so the
    resident set stays at about one deck's working arrays for any set length.
    ``finalize(frames)`` writes the final header and truncates the file."""

    def __init__(self, path: Path, frames: int, rate: int):
        self.path, self.rate = Path(path), int(rate)
        self.rf64 = frames * 8 > 0xFFFFFFFF - 1024
        self.hdr = len(_wav_header(frames, rate, self.rf64))
        with open(self.path, "wb") as f:
            f.write(_wav_header(frames, rate, self.rf64))
            f.truncate(self.hdr + frames * 8)          # sparse: zeros cost no disk until written
        self.data = np.memmap(self.path, dtype="<f4", mode="r+", offset=self.hdr, shape=(frames, 2))

    def drop(self) -> None:
        import mmap
        mm = getattr(self.data, "_mmap", None)
        if mm is None:
            return
        try:
            self.data.flush()
            mm.madvise(mmap.MADV_DONTNEED)
        except (AttributeError, OSError, ValueError):
            pass

    def finalize(self, frames: int) -> None:
        self.data.flush()
        self.data = None
        with open(self.path, "r+b") as f:
            f.write(_wav_header(frames, self.rate, self.rf64))
            f.truncate(self.hdr + frames * 8)


def release_pages(arr) -> None:
    """Release this process's resident pages of a memory-mapped array (no-op otherwise)."""
    import mmap
    mm = getattr(arr, "_mmap", None)
    if mm is not None:
        try:
            mm.madvise(mmap.MADV_DONTNEED)
        except (AttributeError, OSError, ValueError):
            pass


def open_wav_frames(path: Path) -> np.ndarray:
    """Read-only memory map of a float32 stereo WAV/RF64 written by ``WavBuffer``."""
    import soundfile as sf
    info = sf.info(str(path))
    hdr = Path(path).stat().st_size - info.frames * 8
    return np.memmap(path, dtype="<f4", mode="r", offset=hdr, shape=(info.frames, 2))


def scale_wav(path: Path, gain: float) -> None:
    """Uniform gain on a ``WavBuffer`` WAV in place, chunk by chunk."""
    import soundfile as sf
    info = sf.info(str(path))
    hdr = Path(path).stat().st_size - info.frames * 8
    mm = np.memmap(path, dtype="<f4", mode="r+", offset=hdr, shape=(info.frames, 2))
    for a in range(0, len(mm), STREAM_CHUNK):
        mm[a:a + STREAM_CHUNK] *= np.float32(gain)
        if (a // STREAM_CHUNK) % 16 == 15:
            mm.flush()
            release_pages(mm)
    mm.flush()
    del mm


def _last_sounding(out: np.ndarray, buf: "WavBuffer | None" = None, thr: float = 1e-6) -> int:
    """Index of the last frame above ``thr`` (scanned from the end in chunks)."""
    for b in range(len(out), 0, -STREAM_CHUNK):
        a = max(0, b - STREAM_CHUNK)
        nz = np.nonzero(np.abs(out[a:b]).max(axis=1) > thr)[0]
        if len(nz):
            return a + int(nz[-1])
    return len(out) - 1


def stream_master_limit(out: np.ndarray, rate: int, ceiling_dbtp: float, buf: "WavBuffer | None" = None,
                        margin_db: float = 0.1) -> dict:
    """``levels.master_limit(verify=False)`` in chunks, releasing mapped pages after
    each one (same true-peak block gains, same result)."""
    from .levels import BLOCK, _chunk_tp, _db, block_gains
    ceiling = float(10 ** ((ceiling_dbtp - margin_db) / 20))
    n = len(out)
    nb = -(-n // BLOCK)
    peaks = np.zeros(nb, np.float32)
    ch = (STREAM_CHUNK // BLOCK) * BLOCK
    for a in range(0, n, ch):
        b = min(n, a + ch)
        tp = _chunk_tp(out, a, b)
        k = -(-len(tp) // BLOCK)
        pad = np.zeros(k * BLOCK, np.float32)
        pad[:len(tp)] = tp
        peaks[a // BLOCK:a // BLOCK + k] = pad.reshape(k, BLOCK).max(axis=1)
        if buf is not None and (a // ch) % 16 == 15:
            buf.drop()
    before = _db(peaks.max(initial=0.0))
    g = block_gains(peaks, ceiling, rate)
    worst_at = round(int(np.argmin(g)) * BLOCK / rate, 2) if len(g) else None
    limited = float(np.mean(g < 0.999))
    if limited > 0:
        for a in range(0, n, ch):
            b = min(n, a + ch)
            x = (np.arange(a, b) + 0.5) / BLOCK - 0.5
            gf = np.interp(x, np.arange(nb), g).astype(np.float32)
            seg = out[a:b]
            pk = np.abs(seg).max(axis=1)
            over = pk * gf > ceiling
            gf[over] = ceiling / pk[over]
            seg *= gf[:, None]
            if buf is not None and (a // ch) % 16 == 15:
                buf.drop()
    if buf is not None:
        buf.drop()
    est = _db(float((peaks * g).max(initial=0.0)))
    return {"ceiling_dbtp": ceiling_dbtp, "input_true_peak_dbtp": round(before, 2),
            "output_true_peak_dbtp_estimate": round(est, 2),
            "max_gain_reduction_db": round(-_db(float(g.min(initial=1.0))), 2), "max_reduction_at_s": worst_at,
            "fraction_limited": round(limited, 5)}


RIDE_ALLOW_DB = 1.0     # an overlap may sit at most this much above the solo song


RIDE_PEAK_HEADROOM_DB = 2.0   # leave at most this much for the brickwall in overlaps


def overlap_ride(out: np.ndarray, a: int, b: int, ref_a: int, rate: int,
                 ceiling_dbtp: float = -3.0) -> dict:
    """Constant-energy master fader ride over one handover (DJAI-068 "play smart").

    Two songs at -3 dBTP sum louder than either; a DJ rides the faders so the
    room level stays put. Short-term RMS (400 ms) of the summed overlap is held
    to the outgoing song's solo level (the 2 bars before the overlap) + 1 dB with a
    slow (1/4 s smoothed) gain, so the true-peak limiter only catches transients.
    Applied in place; returns what it did.
    """
    if b <= a or a - ref_a < rate // 2:
        return {"applied": False}
    ref = float(np.sqrt(np.mean(np.square(out[ref_a:a], dtype=np.float64)) + 1e-12))
    win, hop = int(0.4 * rate), int(0.1 * rate)
    seg = out[a:b]
    starts = np.arange(0, max(1, len(seg) - win + 1), hop)
    rms = np.array([np.sqrt(np.mean(np.square(seg[k:k + win], dtype=np.float64)) + 1e-12)
                    for k in starts])
    allow = ref * 10 ** (RIDE_ALLOW_DB / 20)
    g = np.minimum(1.0, allow / rms)
    # two beat-matched kicks sum: keep the overlap's peaks within a couple of dB
    # of the ceiling so the brickwall only shaves, never squashes
    pk = np.array([float(np.abs(seg[k:k + win]).max(initial=0.0)) for k in starts])
    pk_allow = 10 ** ((ceiling_dbtp + RIDE_PEAK_HEADROOM_DB) / 20)
    g = np.minimum(g, np.minimum(1.0, pk_allow / np.maximum(pk, 1e-9)))
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    g = minimum_filter1d(g, size=5, mode="nearest")
    g = uniform_filter1d(g, size=5, mode="nearest")
    g[0] = g[-1] = 1.0                            # start and end of the window at unity
    centres = starts + win // 2
    gf = np.interp(np.arange(len(seg)), np.concatenate(([0], centres, [len(seg) - 1])),
                   np.concatenate(([1.0], g, [1.0]))).astype(np.float32)
    seg *= gf[:, None]
    return {"applied": True, "start_s": round(a / rate, 2), "end_s": round(b / rate, 2),
            "max_cut_db": round(float(-20 * np.log10(gf.min())), 2)}


def song_loudness(master: np.ndarray, decks: list[Deck], p: dict, bounds: np.ndarray,
                  rate: int) -> dict:
    """Integrated loudness (BS.1770) of each song's solo part of the finished mix
    (between overlaps) -- the check that no song dominates another (DJAI-057)."""
    import pyloudnorm

    meter = pyloudnorm.Meter(rate)
    res = {}
    ov = p["overlap"]
    for i, d in enumerate(decks):
        g0 = p["starts"][i] + (ov if i > 0 else 0)
        g1 = p["starts"][i] + p["counts"][i] - (ov if i < len(decks) - 1 else 0)
        a, b = int(bounds[g0]), int(bounds[min(g1, len(bounds) - 1)])
        seg = np.array(master[a:b], np.float32)
        res[d.name] = round(float(meter.integrated_loudness(seg)), 2) if len(seg) > rate * 3 else None
        del seg
        release_pages(master)
    vals = [v for v in res.values() if v is not None]
    res["spread_lu"] = round(max(vals) - min(vals), 2) if vals else None
    return res


def _active(v: np.ndarray, rate: int, floor_db: float = -40.0) -> float:
    if len(v) == 0:
        return 0.0
    win = int(0.05 * rate)
    m = v.mean(axis=1) if v.ndim == 2 else v
    n = len(m) // win
    if n == 0:
        return 0.0
    db = 10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    return float(np.mean(db > floor_db))


def vocal_overlap_spans(spans: list[tuple[int, np.ndarray]], rate: int) -> dict:
    """Pairwise vocal overlap of adjacent decks, using only their shared span."""
    total, windows = 0.0, []

    def get(x):                       # an array, or a callable loading it (long sets: two at a time)
        return np.asarray(x() if callable(x) else x, np.float32)
    loaded = ((o, get(x)) for o, x in spans)
    prev = next(loaded, None)
    for nxt in loaded:
        (oa, va), (ob, vb) = prev, nxt
        prev = nxt
        a0, a1 = max(oa, ob), min(oa + len(va), ob + len(vb))
        if a1 <= a0:
            continue
        pad = int(2 * rate)                  # context so the activity reference is the deck's own
        ref_a = va[:]
        ref_b = vb[:]
        r = vocal_overlap([np.concatenate((np.zeros(0, np.float32), x)) for x in
                           (va[a0 - oa:a1 - oa], vb[a0 - ob:a1 - ob])], rate,
                          refs=[ref_a, ref_b])
        total += r["seconds"]
        windows += [round(a0 / rate + w, 2) for w in r["windows"]]
    return {"seconds": total, "windows": windows[:50],
            "method": "50 ms vocal-stem RMS > deck p95-15 dB and > -45 dBFS on two decks"}


def vocal_overlap(tracks: list[np.ndarray], rate: int, win_s: float = 0.05,
                  refs: list[np.ndarray] | None = None) -> dict:
    """Seconds where two or more decks' vocal stems are simultaneously active.

    Activity = 50 ms RMS above (track 95th percentile - 15 dB) and above -45 dBFS.
    Stem bleed and the threshold make this an estimate, not phonation truth.
    """
    win = int(win_s * rate)
    acts = []
    for k, t in enumerate(tracks):
        n = len(t) // win
        db = 10 * np.log10(np.mean(t[:n * win].reshape(n, win).astype(np.float64) ** 2, axis=1)
                           + 1e-12)
        src = refs[k] if refs is not None else t
        m = len(src) // win
        rdb = 10 * np.log10(np.mean(src[:m * win].reshape(m, win).astype(np.float64) ** 2, axis=1)
                            + 1e-12) if m else db
        ref = np.percentile(rdb[rdb > -90], 95) if np.any(rdb > -90) else -90
        acts.append((db > ref - 15) & (db > -45))
    n = min(len(a) for a in acts)
    both = np.sum(np.stack([a[:n] for a in acts]), axis=0) >= 2
    idx = np.nonzero(both)[0]
    return {"seconds": float(both.sum() * win_s),
            "windows": [round(float(i * win_s), 2) for i in idx[:50]],
            "method": "50 ms vocal-stem RMS > p95-15 dB and > -45 dBFS on two decks"}
