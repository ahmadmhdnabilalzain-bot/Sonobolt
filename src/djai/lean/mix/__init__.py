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
* The mix is built under a -3 dBTP working ceiling (gain ride, DJAI-026/068), then ``mastering.master_buffer``
  masters the finished file to -6 dBTP and the genre family's PLR band (3 Dec 2026): one transparent
  look-ahead limiter plus gain, no other compression.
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
* The transition chooser (``lean.chooser.plan_transitions``, ``plan(techniques=...)``): one ``Shape`` per join, picked by
  rendering each candidate's window and judging it. Everything above about overlaps and tempo rides describes the
  fixed shapes; with a chooser no deck rides, see ``plan``.
* Per-deck overrides from the revise loop (``deck.info['overrides']``):
  ``nudge_ms`` (added to the measured lag; + = later), ``ride_db`` (intro fader
  boost delta), ``bass_min_db`` (incoming bass knob floor), ``riser_db``
  (outgoing riser: + raises the audibility target, - lowers its cap).
"""
from __future__ import annotations

from .. import SAMPLE_RATE
from ..loudness import (_lufs)
from ..transition_fx import (FX_TARGET_MARGIN_DB, _place_riser, RISER_TRIES)
from .deck import (bar_beats, bar_bpm, bar_scale, cue_bar, CUT_INTRO_BARS, CUT_SWEEP_BARS, Deck,
                   first_section_bars, INTRO_BARS, vbar)
from .buffer import (_last_sounding, open_wav_frames, release_pages, SIGNALS_F32_MAX_MIN,
                     STREAM_CHUNK, stream_master_limit, _wav_header, WAV_KEEP_MAX_S, WavBuffer)
from .tempo import (double_bars, entry_exit_bpm, join_relation, native_tempo, tempo_frames)
from .align import (deck_grid_phase, _grid_beats, grid_phase_ms, MAX_NUDGE_MS, NUDGE_MIN_MS, _onset_env,
                    onset_lag_ms, PHASE_BARS, PHASE_NUDGE_MAX_MS, PHASE_PROM_MIN, PHASE_PROM_MIN_ALL)
from .keyclash import (KEY_CLASH_DISTANCE, KEY_CLASH_OTHER_DB, KEY_CLASH_OTHER_HP_DB, KEY_CLASH_OTHER_HP_HZ,
                       KEY_CLASH_OUT_MID_DB, KEY_HARD_DISTANCE, key_rule, _mel_band_db, MEL_BAND_HZ,
                       MEL_DEADBAND_DB, MEL_KEY_GRADE, MEL_MASK_DB, MEL_NFFT, MEL_OUT_RANGE_DB, MEL_PEAK_DB,
                       _mel_stft, melody_dips)
from .effects import (CUT_SWEEP_HZ, CUT_SWEEP_XFADE_S, DIP_OUT_S, echo_out, ECHO_SEND, hp_sweep, _lift_guard,
                      LIFT_MAX_DB, _novelty, RISER_KEEP_DB, RISER_PEAK_REL)
from .seams import (cut_intro_ride, INTRO_LIMIT_MAX_DB, SEAM_IN_S, _seam_lufs, SEAM_OUT_S, seam_ride,
                    SEAM_RIDE_BACK_BARS, SEAM_RIDE_CUT_MAX_DB, SEAM_RIDE_HOLD_S, SEAM_RIDE_LEAVE_LU,
                    SEAM_RIDE_MAX_DB, SEAM_RIDE_MAX_GR_DB, SEAM_RIDE_MIN_LU, SEAM_RIDE_PEAK_DBFS,
                    _seam_shape)
from .overlap import (_active, BASS_KNOB_MIN_DB, CROSSOVER_HZ, CUT_FADE_IN_S, _deck_mix, INTRO_BOOST_MAX_DB,
                      INTRO_TARGET_DB, overlap_ride, RIDE_ALLOW_DB, RIDE_PEAK_HEADROOM_DB,
                      split_bands)
from .report import (_handover_row, HANDOVER_TOL_MS, song_loudness, vocal_overlap, vocal_overlap_spans)
from .plan import (add_outro, chorus_end_native, _join_units, plan, _span)
from .render import (render)

# everything callers imported from the old mix.py; they can move to the submodules at their own pace
__all__ = [
    "BASS_KNOB_MIN_DB", "CROSSOVER_HZ", "CUT_FADE_IN_S", "CUT_INTRO_BARS", "CUT_SWEEP_BARS", "CUT_SWEEP_HZ",
    "CUT_SWEEP_XFADE_S", "DIP_OUT_S", "Deck", "ECHO_SEND", "FX_TARGET_MARGIN_DB", "HANDOVER_TOL_MS",
    "INTRO_BARS", "INTRO_BOOST_MAX_DB", "INTRO_LIMIT_MAX_DB", "INTRO_TARGET_DB", "KEY_CLASH_DISTANCE",
    "KEY_CLASH_OTHER_DB", "KEY_CLASH_OTHER_HP_DB", "KEY_CLASH_OTHER_HP_HZ", "KEY_CLASH_OUT_MID_DB",
    "KEY_HARD_DISTANCE", "LIFT_MAX_DB", "MAX_NUDGE_MS", "MEL_BAND_HZ", "MEL_DEADBAND_DB", "MEL_KEY_GRADE",
    "MEL_MASK_DB", "MEL_NFFT", "MEL_OUT_RANGE_DB", "MEL_PEAK_DB", "NUDGE_MIN_MS", "PHASE_BARS",
    "PHASE_NUDGE_MAX_MS", "PHASE_PROM_MIN", "PHASE_PROM_MIN_ALL", "RIDE_ALLOW_DB", "RIDE_PEAK_HEADROOM_DB",
    "RISER_KEEP_DB", "RISER_PEAK_REL", "RISER_TRIES", "SAMPLE_RATE", "SEAM_IN_S", "SEAM_OUT_S",
    "SEAM_RIDE_BACK_BARS", "SEAM_RIDE_CUT_MAX_DB", "SEAM_RIDE_HOLD_S", "SEAM_RIDE_LEAVE_LU",
    "SEAM_RIDE_MAX_DB", "SEAM_RIDE_MAX_GR_DB", "SEAM_RIDE_MIN_LU", "SEAM_RIDE_PEAK_DBFS",
    "SIGNALS_F32_MAX_MIN", "STREAM_CHUNK", "WAV_KEEP_MAX_S", "WavBuffer", "_active", "_deck_mix",
    "_grid_beats", "_handover_row", "_join_units", "_last_sounding", "_lift_guard", "_lufs", "_mel_band_db",
    "_mel_stft", "_novelty", "_onset_env", "_place_riser", "_seam_lufs", "_seam_shape", "_span",
    "_wav_header", "add_outro", "bar_beats", "bar_bpm", "bar_scale", "chorus_end_native", "cue_bar",
    "cut_intro_ride", "deck_grid_phase", "double_bars", "echo_out", "entry_exit_bpm", "first_section_bars",
    "grid_phase_ms", "hp_sweep", "join_relation", "key_rule", "melody_dips", "native_tempo", "onset_lag_ms",
    "open_wav_frames", "overlap_ride", "plan", "release_pages", "render", "seam_ride",
    "song_loudness", "split_bands", "stream_master_limit", "tempo_frames", "vbar", "vocal_overlap",
    "vocal_overlap_spans",
]
