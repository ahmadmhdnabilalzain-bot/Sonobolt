# Analysis upgrade vs Rekordbox / Serato (DJAI-062) — 4 Nov 2026

Agreement-based diagnostics on the 30-song playlist (no human labels yet, so
these are detector/drum agreement figures, not accuracy). Raw data:
`work/diag/upgrade/{diagnostics.jsonl,table.md}`.

## Where we stand
- **Steady songs:** grid within 2.5–8 ms IQR of drum hits on 20/30 songs — on par
  with Rekordbox "Normal" grids.
- **Drifting/live songs:** the single-tempo fit sat 20–31 ms off the drums on 07,
  10, 21. New `grid.refine_grid` (tempo curve) brings held-out drum spread
  07 26→6 ms, 10 28→17, 21 20→3, 17 10→5, 29 17→9; median over 30 songs
  7.6→5.1 ms; songs > 15 ms 5→2. Comparable in concept to Rekordbox Dynamic /
  Serato variable grids, with a per-bar confidence they do not expose.
- **Downbeat (beat 1):** weakest area. madmom-DBN downbeats agree with < 80 % of
  our bar starts on 03, 17, 26, 27, 28, 29 (03 scores 0.15: the kick rule likely
  picked the wrong half bar).
- **Real tempo movement:** 26 (120–128), 28 (102–111), 29 (107–128), 17 (81–83).
- **Meter:** only 27 is 3/4 (DBN agrees).
- **Key:** Krumhansl profile method; behind Mixed In Key (published 2015
  comparison: MIK 86 % vs ~70 % for Serato/Rekordbox).
- **Waveform / phrases:** now available as data (below); not yet in the web player.

## Built
1. `grid.refine_grid(grid, beats, downbeats, onsets)` (opt-in, backward compatible):
   fuses Beat This! final0 + small0 + drum onsets, Kalman/RTS tempo curve
   (slow drift and tempo steps), constant-vs-curve choice by held-out drum hits,
   Viterbi bar-phase segments, per-bar confidence 0–1.
2. `waveform.py`: 3-band (<150 Hz / 150 Hz–2.5 kHz / >2.5 kHz) RMS+peak columns,
   overview (1200 cols) and detail (150 cols/s), compact JSON (≈6 B/column) and
   PNG rendering in Rekordbox (blue/amber/white) or Serato (RGB) colours with
   beat/bar grid, phrases and cues.
3. `phrases.py`: Intro / Verse / Chorus / Bridge / Up / Down / Outro spans with
   confidence and reason, automatic hot cues A–H and mix-in/mix-out points.
Tests: 57 passing (synthetic).

## Roadmap (by impact)
1. Wire `refine_grid`, phrases and waveform JSON into `analyze`, CLI and web player.
2. Beat-1 decision by weighted vote (final0, small0, madmom DBN, chord changes,
   kick) instead of kick alone.
3. Variable bar lengths at detected phase shifts (23, 25, 26, 28, 29).
4. Section model (SongFormer, or All-In-One once `natten` builds) instead of the
   chorus heuristic.
5. S-KEY (MIT) key model.
6. Proper 3/4 and 6/8; extend grids into beatless intros (17 starts at 30 s).
7. Hand-annotate ~10 songs so agreement numbers become accuracy.

Note: madmom (DBN, research use — check licence before shipping) was installed
into the dev venv for diagnostics only.
