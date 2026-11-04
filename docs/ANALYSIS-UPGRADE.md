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

## Analysis v2 (4 Nov 2026) — wired, not yet switched over
`djai.lean.upgrade.upgrade_analysis(work_dir)` (or `cli analyze --v2`, or
`python -m djai.lean.upgrade tracks/NN … --alt-beats diag/upgrade/bt/{dir}.json`)
writes `analysis_v2.json` + `waveform_v2.json` next to the untouched
`analysis.json`: v1 schema recomputed on the v2 grid, plus `grid_v2` (tempo
curve, bar confidence, phase vote with per-16-bar sections), `bar_offset_vs_v1`
and `bar_map_v1_to_v2`, `phrases`, `hot_cues`, `key`, `waveform`, `qa`.
Beat 1 = weighted vote (`downbeat.py`): Beat This final0/small0 downbeats,
kick, bass flux, OTHER-stem chord change, 8-bar-periodic stem changes. Vocal
phrase starts and aligned LRCLIB line starts are computed but weighted 0: on
the 29 songs where three trackers agree they matched the one on 9 and 11
songs (chance ≈ 7) — singers start on pickups and beat 2/3.
Result on the 30 songs: phase changes only on 03 (v1's kick override reversed,
2 beats); suspected mid-song phase shifts on 28 (from 171 s, one beat, strong),
26, 29, 17, 25 (weak); no song is re-barred yet (one phase per song).

## v2 canonical + phrase-consistent sections (DJAI-063, 4 Nov 2026)
- **Switch-over:** `python -m djai.lean.upgrade --promote tracks/*` (`upgrade.promote_v2`)
  backs up `analysis.json` -> `analysis_v1.json` and `structure.json` ->
  `structure_v1.json` (once), writes the v2 record as `analysis.json` (`version: 2`,
  `canonical`), recomputes `bar_map_v1_to_v2` (a v1 downbeat within 1/4 beat of a v2
  downbeat is the same bar) and remaps structure bars (song 03, the only phase change,
  is re-snapped from first-word times). `upgrade_analysis` now reads its v1 input from
  `analysis_v1.json` when present (`read_v1`). Done for all 30 songs; the DJ-edit
  loaders (`djedit.load_structure` / `plan_edit`) load all 30.
- **Phrase-consistent sections:** `structure.phrase_snap` (see the module doc, step 5)
  puts every lyric section start on the phrase downbeat of a band-derived 4-bar
  lattice (`phrases.phrase_lattice`, evidence `sections.boundary_strength`: band
  chroma/MFCC novelty + drum/bass/other level steps at beat resolution, vocals
  excluded), merges a one-line chorus lead-in when that makes the chorus
  phrase-aligned (19: 105 -> 104), chooses chorus occurrences
  jointly with a bar-similarity consistency term, sets chorus ends to 8/16 bars
  where the lyrics allow (longer ones split 16 + rest) and writes per-section `qa`
  (phrase_aligned + clarity, first-word relation, repeat_consistent, length_ok),
  `candidates` and a song-level `qa` (status, confidence, flags). Band features are
  cached per track in `structure_features.json`.
- Pickup / late-entry caps (after critic regression on 16->19->04, 7.4 -> 3.9 with
  2.8-beat "pickups"): a first word may lead its downbeat by <= 1.5 beats; a longer
  lead puts the start on the earlier downbeat; a word on beat 4 counts as a pickup,
  not a late entry; band evidence never moves a start past those two bars, and the
  chorus-consistency term only acts on clear (>= 0.1) similarity differences. Critic
  A/B, back-to-back renders: 16->19->04 9.2 vs old 9.2, 13->02->26 9.2 vs old 8.4
  (no entry-off-the-one / chopped-word / first-word-late / intro-vocal findings).
- Summary of the 30 songs vs the previous structure: `work/diag/structure2/table.md`;
  every moved start with its reason: `work/diag/structure2/moves.md`.
- Limits: heuristics without labelled section starts; flat arrangements (08, 10)
  give low lattice clarity; 27 (verse-refrain), 30 (all lines repeat), 04 (which
  repeated block is "the" chorus) are labelling questions; 28/29 tempo or phase
  shifts are flagged, not re-barred.
