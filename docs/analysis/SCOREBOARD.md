# Analysis scoreboard (DJAI-491)

One command that says how accurate the engine's track analysis is, so an upgrade is proven by numbers. It measures the
analysis record the product builds; it does not change the product.

## Run it

```sh
python3.11 -m venv VENV && VENV/bin/pip install -c constraints-lean.txt numpy scipy librosa soundfile soxr pyloudnorm \
    matplotlib requests fastapi uvicorn python-multipart torch torchaudio beat-this demucs faster-whisper mido pytest
export PYTHONPATH=src:.
# 1. data (outside git)
VENV/bin/python -m tools.analysis.prepare_data --data DATA aam guitarset candombe groove jamendo
VENV/bin/python -m tools.analysis.synth_hard --data DATA            # needs espeak-ng for the speech cases
# 2. independent programs, in their own environment (test tools only)
python3.11 -m venv CMP && CMP/bin/pip install -r tools/analysis/requirements-compare.txt
# 3. the scoreboard
VENV/bin/python -m tools.analysis.scoreboard --data DATA --out RESULTS \
    --limit aam=12 guitarset=24 candombe=6 groove=10 --compare librosa essentia aubio --compare-python CMP/bin/python
```

- Writes `RESULTS/scoreboard.md` and `RESULTS/scoreboard.json` (every song, its scores, step times and errors).
- **Resumable:** a song already analysed by the same engine code on the same audio is skipped. Stop it and start it again.
- **After an engine change** run the same command: the engine fingerprint changes and every song is analysed again.
  Stems and transcripts are reused from `RESULTS/cache`.
- `--split tune` while choosing thresholds; report `heldout`. `--score-only` re-scores without analysing.
- Time: about 4 to 5 minutes per song and worker on 4 CPU cores with no GPU (stem separation and speech recognition).

## What runs as "the engine"

The product's order flow (`djai.lean.web.engine`): analyze, v2 upgrade and promote, structure, profile, then
`analysis_record.json`. One difference: structure runs offline (no reference-lyrics request). Files under
23 bars have no chorus search: the engine says so in the record and finishes (the report counts them).

## Metrics

| Metric | Definition | Labels from |
|---|---|---|
| tempo within 0.05 BPM | record `bpm` against the one labelled tempo; songs that change tempo are not counted | synth, AAM, GuitarSet, Groove |
| tempo within 4 %, half/double | MIREX tolerance; share of songs off by exactly x2 or /2 | same |
| beat F 70 ms / 20 ms | mir_eval definition, first 5 s ignored | synth, AAM, GuitarSet, Candombe, Groove (part) |
| grid offset, drift | median signed error of matched beats; slope of that error times the matched span; median of the absolute values over songs | same |
| beat 1 correct | a predicted downbeat within 70 ms of the first labelled downbeat (the second, if that one is on the file's first sample and no beat was found there) | same, with downbeats |
| downbeat F | as beat F, on downbeats | same |
| key exact, MIREX | exact 1, fifth 0.5, relative 0.3, parallel 0.2 | synth, AAM (constant-key songs), GuitarSet |
| phrase boundary F | section starts within 0.5 s / one bar, first boundary dropped | synth, AAM |
| phrase label accuracy | share of time with the right label | synth only (public labels use other names) |
| vocal position F, line starts | word timings merged into lines (gap under 1 s) against labelled voice; 10 ms frames | synth speech, JamendoLyrics |
| voice claimed on voiceless songs | seconds of words reported where nobody sings | synth, AAM |

A program that gives a kind of value but none for a song scores a miss. A program that never gives it shows "–".

## Splits

Lists of ids in `tools/analysis/splits/<dataset>.json`. GuitarSet held-out players never appear in tune. Choose
thresholds on tune only; report held-out.

## Comparison programs

librosa (ISC: tempo, beats), Essentia (AGPL-3.0: tempo, beats, key; no pretrained models), aubio (GPL-3.0: tempo,
beats). Test tools only, never installed with or shipped in the product. None gives downbeats, sections or vocals.

## What the numbers do not cover

- **rekordbox:** there is no rekordbox output to compare with. Nothing here says the engine matches rekordbox.
- **Real Arabic and commercial pop, EDM and hip-hop:** there is no openly licensed, labelled audio. AAM and the hard
  set are synthetic (cleaner than real mixes); GuitarSet is solo acoustic guitar; Candombe and Groove are drums only.
- **Real singing:** 4 JamendoLyrics songs only. The synthetic voice is speech (eSpeak), not singing.
- **Sections on real music, cues, fills, mood, waveform bands:** not measured.
- Nobody has listened to the hard set. Two songs per hard case: read them song by song, not as percentages.
- Heuristic confidences in the record are not probabilities and are not scored.

## Baseline

Run 2026-12-22. Engine analysis at commit `778f9b4`, engine fingerprint `9cdc401773e92593`, ASR `large-v3-turbo`,
CPU only. Scored with the beat-1 rule above, which was corrected after the run (no song was re-analysed). 88 songs:
synth_hard 32, GuitarSet 24, AAM 12, Groove 10, Candombe 6, JamendoLyrics 4. The `(n)` in each cell is the songs with a
label for that metric. 24 short files were analysed without the chorus search. No single number here is a pass mark.

#### Engine, by dataset

| metric | all | heldout | aam | candombe | groove | guitarset | jamendo | synth_hard |
|---|---|---|---|---|---|---|---|---|
| tempo within 0.05 BPM | 52.2 % (69) | 50.0 % (34) | 20.0 % (5) | – | 60.0 % (10) | 16.7 % (24) | – | 83.3 % (30) |
| tempo within 4 % | 84.1 % (69) | 85.3 % (34) | 40.0 % (5) | – | 80.0 % (10) | 83.3 % (24) | – | 93.3 % (30) |
| half/double tempo errors | 11.6 % (69) | 8.8 % (34) | 60.0 % (5) | – | 20.0 % (10) | 12.5 % (24) | – | 0.0 % (30) |
| beat F 70 ms | 90.8 % (82) | 90.0 % (42) | 84.3 % (12) | 100.0 % (6) | 99.6 % (8) | 84.6 % (24) | – | 93.9 % (32) |
| beat F 20 ms | 74.5 % (82) | 74.9 % (42) | 62.8 % (12) | 53.8 % (6) | 79.1 % (8) | 61.7 % (24) | – | 91.3 % (32) |
| grid offset, median abs ms | 12.5 (82) | 12.7 (42) | 16.1 (12) | 20.4 (6) | 8.7 (8) | 8.9 (24) | – | 11.5 (32) |
| grid drift, median abs ms | 5.1 (82) | 4.0 (42) | 4.0 (12) | 1.4 (6) | 6.7 (8) | 12.8 (24) | – | 3.2 (32) |
| beat 1 correct | 87.5 % (80) | 85.4 % (41) | 91.7 % (12) | 100.0 % (6) | 100.0 % (6) | 62.5 % (24) | – | 100.0 % (32) |
| downbeat F 70 ms | 86.8 % (80) | 85.4 % (41) | 83.5 % (12) | 100.0 % (6) | 99.4 % (6) | 68.3 % (24) | – | 96.9 % (32) |
| key exact | 61.9 % (63) | 56.2 % (32) | 57.1 % (7) | – | – | 37.5 % (24) | – | 81.2 % (32) |
| key MIREX weighted | 70.0 % (63) | 65.3 % (32) | 64.3 % (7) | – | – | 51.7 % (24) | – | 85.0 % (32) |
| phrase boundary F 0.5 s | 45.9 % (44) | 45.0 % (22) | 31.3 % (12) | – | – | – | – | 51.4 % (32) |
| phrase boundary F 1 bar | 52.1 % (44) | 52.3 % (22) | 34.8 % (12) | – | – | – | – | 58.6 % (32) |
| phrase label accuracy (time) | 15.8 % (32) | 16.3 % (16) | – | – | – | – | – | 15.8 % (32) |
| vocal position F (10 ms frames) | 89.5 % (10) | 91.8 % (4) | – | – | – | – | 86.6 % (4) | 91.4 % (6) |
| vocal line starts found (0.5 s) | 46.2 % (10) | 52.5 % (4) | – | – | – | – | 28.0 % (4) | 58.3 % (6) |
| voice claimed on voiceless songs, s | 4.5 (48) | 4.3 (24) | 5.1 (12) | – | 4.8 (10) | – | – | 4.1 (26) |

#### All songs: engine against independent programs

| metric | engine | librosa | essentia | aubio |
|---|---|---|---|---|
| tempo within 0.05 BPM | 52.2 % (69) | 0.0 % (69) | 20.3 % (69) | 0.0 % (69) |
| tempo within 4 % | 84.1 % (69) | 69.6 % (69) | 79.7 % (69) | 75.4 % (69) |
| half/double tempo errors | 11.6 % (69) | 11.6 % (69) | 10.1 % (69) | 8.7 % (69) |
| beat F 70 ms | 90.8 % (82) | 67.9 % (82) | 72.7 % (82) | 60.5 % (82) |
| beat F 20 ms | 74.5 % (82) | 9.0 % (82) | 45.3 % (82) | 47.7 % (82) |
| grid offset, median abs ms | 12.5 (82) | 33.2 (78) | 13.6 (76) | 8.2 (82) |
| grid drift, median abs ms | 5.1 (82) | 3.3 (77) | 3.3 (69) | 6.6 (79) |
| beat 1 correct | 87.5 % (80) | – | – | – |
| downbeat F 70 ms | 86.8 % (80) | – | – | – |
| key exact | 61.9 % (63) | – | 79.4 % (63) | – |
| key MIREX weighted | 70.0 % (63) | – | 84.0 % (63) | – |
| phrase boundary F 0.5 s | 45.9 % (44) | – | – | – |
| phrase boundary F 1 bar | 52.1 % (44) | – | – | – |
| phrase label accuracy (time) | 15.8 % (32) | – | – | – |
| vocal position F (10 ms frames) | 89.5 % (10) | – | – | – |
| vocal line starts found (0.5 s) | 46.2 % (10) | – | – | – |
| voice claimed on voiceless songs, s | 4.5 (48) | – | – | – |

### Weakest areas, worst first

Ranked by judgement of what a DJ would notice, not by one formula.

1. **Key.** Exact on 62 % of 63 songs; Essentia gets 79 % on the same songs. On the hard set all 6 errors are a minor
   song reported as the major on the same tonic. GuitarSet is 38 % (Essentia 54 %) with fifth, relative and other errors.
2. **Phrases.** Boundary F at 0.5 s is 46 % (AAM 31 %, 12 songs). Label accuracy of 16 % is from the hard set, whose
   songs have no singing, so verse/chorus truth is harsher there than on a real song.
3. **Tempo level.** 8 of 69 songs are off by exactly x2 or /2: AAM 3 of 5, Groove 2 of 10, GuitarSet 3 of 24. Both 6/8
   songs on the hard set come out at 1.5 times the labelled tempo.
4. **Bar phase on guitar.** GuitarSet beat 1 is correct on 63 %, downbeat F 68 %.
5. **Vocal line starts.** 46 % within 0.5 s (10 songs; 28 % on the 4 real-singing ones).
6. **Beat precision.** F at 20 ms is 75 % against 91 % at 70 ms. Beats are late on the hard set (median +11.5 ms,
   32 of 32 songs), AAM (+15 ms, 11 of 12) and Candombe (+20 ms, 6 of 6), but not on Groove (-7 ms) or GuitarSet
   (+3 ms). Part of this may be how each set places its labels.
7. **Short files.** The engine refuses files under about 23 bars.

Against the comparison programs the engine leads on beat F at 70 and 20 ms over all songs and ties librosa on half/double
errors (Essentia and aubio have fewer). Essentia leads on key; aubio has a smaller grid offset (8 ms against 13 ms).

`tempo within 0.05 BPM` on GuitarSet and Groove compares against the session's nominal tempo, on short excerpts in the
GuitarSet case, so it includes how the players kept time.

## Before and after the key, beat grid, phrase and song-record upgrades

All 88 songs, same splits, scoring unchanged. Both engines were run on the same day, machine and audio: `778f9b4`
(engine fingerprint `9cdc401773e92593`, the baseline's) and `2580e10` (`dfc21d6442716b3f`). The harness already calls
the upgraded path (`upgrade_analysis`, `promote_v2`, then the record), so there is no second entry to score. The
`2580e10` column does not include the two later fixes on this branch (drum snap `d087b94`, counting change
`b6b1e06`, both measured further down). The old re-run differs a little from the baseline table above (for example synthetic grid offset 11.8 ms
against 11.5 ms). Nothing here has been listened to.

**Held-out, main changes:** key exact 56.2 -> 96.9 %, phrase boundary F 0.5 s 45.0 -> 62.1 %, grid offset 12.3 ->
2.0 ms, beat F 20 ms 74.9 -> 77.6 %. Worse: grid drift 3.9 -> 5.0 ms, and on Groove beat F 20 ms 79.2 -> 64.5 %
(all four worse songs are one held-out drummer, whose beats now come earlier).

### Cause of the largest loss: `synth_hard/six_eight_02` (held-out, 6/8)

Downbeat F 98.9 -> 11.4. The tracker's beats change counting level partway through the song. The piecewise grid
(`grid.piecewise_segments`) took that for a tempo change (87.99 BPM at 0.4 s, 131.97 BPM at 27.0 s, 3:2, on a
one-tempo song) while the bar stayed 3 beats long, so bars in the first piece were 1.5 times too long. `b6b1e06`
keeps one level when both pieces' downbeats keep the same bar. Of the 88 songs' cached tracker beats only this song
is affected. Its scores with the fix are below.

Each cell is `778f9b4 -> 2580e10` (songs counted). Rates are in percent.

| metric | all | heldout | aam | candombe | groove | guitarset | jamendo | synth_hard |
|---|---|---|---|---|---|---|---|---|
| tempo within 0.05 BPM | 52.2 -> 52.2 (69) | 50.0 -> 50.0 (34) | 20.0 -> 20.0 (5) | – | 60.0 -> 60.0 (10) | 16.7 -> 16.7 (24) | – | 83.3 -> 83.3 (30) |
| tempo within 4 % | 82.6 -> 82.6 (69) | 82.4 -> 82.4 (34) | 40.0 -> 40.0 (5) | – | 80.0 -> 80.0 (10) | 79.2 -> 79.2 (24) | – | 93.3 -> 93.3 (30) |
| half/double tempo errors | 13.0 -> 13.0 (69) | 11.8 -> 11.8 (34) | 60.0 -> 60.0 (5) | – | 20.0 -> 20.0 (10) | 16.7 -> 16.7 (24) | – | 0.0 -> 0.0 (30) |
| beat F 70 ms | 90.9 -> 91.4 (82) | 90.2 -> 91.0 (42) | 84.3 -> 86.5 (12) | 100.0 -> 99.3 (6) | 99.6 -> 99.6 (8) | 85.1 -> 85.0 (24) | – | 93.9 -> 94.5 (32) |
| beat F 20 ms | 74.4 -> 78.8 (82) | 74.9 -> 77.6 (42) | 63.1 -> 77.1 (12) | 54.1 -> 98.3 (6) | 79.2 -> 64.5 (8) | 62.2 -> 63.6 (24) | – | 90.4 -> 90.9 (32) |
| grid offset, median abs ms | 12.4 -> 1.8 (82) | 12.3 -> 2.0 (42) | 15.9 -> 1.8 (12) | 20.4 -> 2.2 (6) | 8.8 -> 10.7 (8) | 8.7 -> 9.2 (24) | – | 11.8 -> 0.5 (32) |
| grid drift, median abs ms | 4.4 -> 6.1 (82) | 3.9 -> 5.0 (42) | 3.9 -> 4.8 (12) | 1.3 -> 1.3 (6) | 6.7 -> 6.7 (8) | 14.0 -> 16.0 (24) | – | 3.2 -> 3.8 (32) |
| beat 1 correct | 87.5 -> 90.0 (80) | 85.4 -> 85.4 (41) | 91.7 -> 91.7 (12) | 100.0 -> 100.0 (6) | 100.0 -> 100.0 (6) | 62.5 -> 70.8 (24) | – | 100.0 -> 100.0 (32) |
| downbeat F 70 ms | 86.8 -> 86.7 (80) | 85.4 -> 85.3 (41) | 83.5 -> 84.4 (12) | 100.0 -> 99.3 (6) | 99.4 -> 99.4 (6) | 68.3 -> 71.6 (24) | – | 96.9 -> 94.2 (32) |
| key exact | 61.9 -> 90.5 (63) | 56.2 -> 96.9 (32) | 57.1 -> 85.7 (7) | – | – | 37.5 -> 79.2 (24) | – | 81.2 -> 100.0 (32) |
| key MIREX weighted | 70.0 -> 92.7 (63) | 65.3 -> 98.4 (32) | 64.3 -> 90.0 (7) | – | – | 51.7 -> 83.8 (24) | – | 85.0 -> 100.0 (32) |
| phrase boundary F 0.5 s | 45.9 -> 65.9 (44) | 45.0 -> 62.1 (22) | 31.3 -> 71.1 (12) | – | – | – | – | 51.4 -> 63.9 (32) |
| phrase boundary F 1 bar | 52.1 -> 68.7 (44) | 52.3 -> 66.7 (22) | 34.8 -> 71.1 (12) | – | – | – | – | 58.6 -> 67.8 (32) |
| phrase label accuracy (time) | 15.8 -> 17.2 (32) | 16.3 -> 16.7 (16) | – | – | – | – | – | 15.8 -> 17.2 (32) |
| vocal position F (10 ms frames) | 88.7 -> 88.7 (10) | 91.7 -> 91.8 (4) | – | – | – | – | 84.6 -> 84.7 (4) | 91.4 -> 91.4 (6) |
| vocal line starts found (0.5 s) | 49.3 -> 48.4 (10) | 54.7 -> 52.5 (4) | – | – | – | – | 31.5 -> 29.3 (4) | 61.1 -> 61.1 (6) |
| voice claimed on voiceless songs, s | 4.4 -> 4.3 (48) | 4.5 -> 4.5 (24) | 4.0 -> 3.7 (12) | – | 4.9 -> 4.9 (10) | – | – | 4.4 -> 4.4 (26) |

### Songs that got worse on at least one metric (26 of 88)

Listed from beat F 70 ms: 0.02, grid offset, median abs ms: 3, voice claimed on voiceless songs, s: 1 (same margins for metrics of the same kind).

| song | split | metric | old | new |
|---|---|---|---|---|
| aam/2260 | tune | grid drift, median abs ms | 1.0 | 4.9 |
| aam/2346 | tune | beat F 70 ms | 71.1 | 66.5 |
| aam/2346 | tune | grid drift, median abs ms | -5.0 | -8.1 |
| aam/2346 | tune | downbeat F 70 ms | 71.2 | 57.3 |
| aam/2346 | tune | phrase boundary F 0.5 s | 66.7 | 57.1 |
| aam/2346 | tune | phrase boundary F 1 bar | 66.7 | 57.1 |
| aam/2435 | tune | key MIREX weighted | 50.0 | 30.0 |
| groove/drummer7_session2_123 | heldout | beat F 20 ms | 44.6 | 8.9 |
| groove/drummer7_session2_123 | heldout | grid offset, median abs ms | -22.2 | -35.8 |
| groove/drummer7_session3_108 | heldout | beat F 20 ms | 84.1 | 41.5 |
| groove/drummer7_session3_108 | heldout | grid offset, median abs ms | -10.6 | -21.5 |
| groove/drummer7_session3_132 | heldout | beat F 20 ms | 50.1 | 30.5 |
| groove/drummer7_session3_132 | heldout | grid offset, median abs ms | -21.3 | -30.3 |
| groove/drummer7_session3_65 | heldout | beat F 20 ms | 95.4 | 75.8 |
| groove/drummer7_session3_65 | heldout | grid offset, median abs ms | 0.5 | -12.2 |
| guitarset/00_Funk1-97-C_solo | tune | key MIREX weighted | 30.0 | 0.0 |
| guitarset/00_Funk2-108-Eb_comp | tune | key MIREX weighted | 50.0 | 30.0 |
| guitarset/00_Rock2-85-F_comp | tune | tempo within 0.05 BPM | 100.0 | 0.0 |
| guitarset/04_Jazz3-150-C_comp | heldout | beat F 20 ms | 99.0 | 93.2 |
| guitarset/04_Rock3-117-Bb_solo | heldout | grid offset, median abs ms | -6.7 | -11.2 |
| guitarset/04_Rock3-117-Bb_solo | heldout | grid drift, median abs ms | -10.0 | 19.4 |
| jamendo/cortez_feel_stripped | heldout | vocal line starts found (0.5 s) | 27.3 | 18.2 |
| synth_hard/beatless_intro_01 | tune | beat F 20 ms | 98.3 | 75.8 |
| synth_hard/control_01 | tune | grid drift, median abs ms | -3.2 | -6.2 |
| synth_hard/drum_dropout_02 | heldout | phrase boundary F 0.5 s | 88.9 | 80.0 |
| synth_hard/drum_dropout_02 | heldout | phrase boundary F 1 bar | 88.9 | 80.0 |
| synth_hard/drum_dropout_02 | heldout | phrase label accuracy (time) | 35.5 | 26.6 |
| synth_hard/extra_beat_01 | tune | phrase boundary F 0.5 s | 57.1 | 44.4 |
| synth_hard/extra_beat_02 | heldout | grid drift, median abs ms | 6.8 | 15.0 |
| synth_hard/offbeat_bass_01 | tune | phrase boundary F 0.5 s | 88.9 | 44.4 |
| synth_hard/offbeat_bass_01 | tune | phrase boundary F 1 bar | 88.9 | 44.4 |
| synth_hard/offbeat_bass_02 | heldout | grid drift, median abs ms | 3.0 | 9.3 |
| synth_hard/offbeat_bass_02 | heldout | phrase boundary F 0.5 s | 61.5 | 50.0 |
| synth_hard/offbeat_bass_02 | heldout | phrase boundary F 1 bar | 76.9 | 50.0 |
| synth_hard/six_eight_01 | tune | grid drift, median abs ms | 3.9 | 11.1 |
| synth_hard/six_eight_02 | heldout | grid drift, median abs ms | -0.2 | 4.3 |
| synth_hard/six_eight_02 | heldout | downbeat F 70 ms | 98.9 | 11.4 |
| synth_hard/six_eight_02 | heldout | phrase boundary F 0.5 s | 57.1 | 0.0 |
| synth_hard/six_eight_02 | heldout | phrase boundary F 1 bar | 57.1 | 44.4 |
| synth_hard/swing_01 | tune | grid drift, median abs ms | 5.1 | 10.1 |
| synth_hard/tempo_drift_02 | heldout | phrase label accuracy (time) | 22.0 | 12.1 |
| synth_hard/three_four_01 | tune | grid drift, median abs ms | 3.8 | 7.7 |
| synth_hard/voice_03 | tune | grid drift, median abs ms | 7.3 | 18.9 |
| synth_hard/voice_03 | tune | phrase boundary F 0.5 s | 57.1 | 54.5 |
| synth_hard/voice_03 | tune | phrase boundary F 1 bar | 57.1 | 54.5 |

## Late beats (beats 10 to 20 ms late on synthetic, AAM and Candombe)

**Cause.** The drum snap (`analyze.snap_grid_to_drums`, `upgrade.snap_offset`) timed hits at the peak of an onset
strength envelope (`grid.drum_onsets`). On signals with known onsets that peak sits 4 to 15 ms after the start of the
hit, depending on attack shape and noise floor. Median signed beat error on the 32 synthetic songs: tracker `final0`
+5.1 ms, `small0` +10.4 ms, analyze-only grid (v1) +11.3 ms, scored grid (v2) -0.3 ms. So v2 is not late any more
(`analysis/beat_grid.py` `align_offset` removes it when the drum hits are tight); the analyze-only grid still is.

**Fix tried, then reverted** (`d087b94`, reverted by `10d3f39`): time each hit at its 10 % energy rise
(`analysis.attack.attack_times`), no constant offset. Measured on all 88 songs together with the 6/8 fix
(`six_eight_02` left out below, so this is the drum snap alone).

| median signed beat error, analyze-only grid (ms, + = late) | before | with fix |
|---|---|---|
| synthetic (32) | 11.3 | -0.9 |
| AAM (12) | 15.8 | 0.8 |
| Candombe (6) | 20.6 | 8.4 |
| Groove (8) | -2.8 | -9.6 |
| GuitarSet (24) | 4.1 | 4.1 |

| scored grid (v2), beat F 20 ms, % | tune | held-out |
|---|---|---|
| synthetic | 91.0 -> 92.6 (16) | 93.0 -> 95.2 (15) |
| AAM | 73.5 -> 78.0 (6) | 80.7 -> 80.7 (6) |
| Groove | 94.1 -> 91.6 (3) | 46.7 -> 42.9 (5) |
| Candombe, GuitarSet | unchanged | unchanged |
| all | 80.2 -> 81.3 (40) | 78.1 -> 78.4 (41) |

It fails the rule "nothing else gets clearly worse": held-out Groove fell (one song 76.6 -> 59.2 %, offset -8.4 ->
-17.5 ms). The new timing reads synthetic drum hits -0.5 ms from the label and Groove hits -14.4 ms (10 songs, median
of per-song medians; drum-only audio): those drummers play ahead of the labelled click, so a grid placed on the hits
moves away from the labels. To restore the fix: `git revert 10d3f39`.

## 6/8 counting change (`b6b1e06`, `d25f03d`), kept

Final state of the branch (drum snap reverted), synthetic set re-run: of 32 songs only `six_eight_02` (held-out)
differs from `2580e10`. The other sets were not re-run; the rule reads only the cached tracker beats and downbeats,
and on all 88 songs it fires only for this one. Scores on it, before and with the fix: downbeat F 11.4 -> 97.9 %, phrase boundary F 0.5 s 0.0 -> 60.0 %, 1 bar 44.4 -> 60.0 %, beat F 70 ms
57.0 -> 38.8 %, grid drift 4.3 -> 15.9 ms. The beat score falls because the labels count 88 BPM and the grid now
counts 132 for the whole song, as the old engine did; the bar starts are what the fix restores.

## Pulse level wired in (synthetic subset, speech recognition off)

`analysis/tempo_level` now chooses the beat level in `analyze`. Run on 11 public synthetic songs, at `55cbd70c` and
with the wiring (and the counting-change rule). Only tempo, beats and downbeats were scored; not the full set.

| Song | Split | Tempo (label: before -> after) | Beat F 70 ms | Downbeat F | Beat 1 |
|---|---|---|---|---|---|
| six_eight_01 | tune | 72: 108.0 -> 72.0 | 0.49 -> 0.98 | 0.97 -> **0.64** | 1 -> 1 |
| six_eight_02 | held-out | 88: 115.2 -> 88.0 | 0.57 -> 0.98 | 0.11 -> 0.66 | 1 -> **0** |
| six_eight_12 | held-out | 64: 96.0 -> 64.0 | 0.49 -> 0.98 | 0.97 -> **0.64** | 1 -> 1 |
| six_eight_16 | held-out | 84: 106.7 -> 84.0 | 0.60 -> 0.98 | 0.75 -> **0.65** | 0 -> 1 |
| three_four_02 | held-out | 138: 138.0 -> 138.0 | 0.65 -> 0.98 | 0.66 -> 0.98 | 1 -> 1 |
| three_four_16 | held-out | 132: 132.0 -> 132.0 | 0.65 -> 0.98 | 0.65 -> 0.97 | 1 -> 1 |

Unchanged: three_four_01, control_01, control_02, halftime_section_01, tempo_drift_01.

Open: a 6/8 counted at its dotted beat gets bars of 4 dotted beats (`grid._meter` turns 2 into 4), so only every
other labelled bar start is marked. That explains the downbeat F near 0.65.


### The same change on 104 labelled recordings, 22 December 2026

The change only touches tempo and beats, so it was measured on that stage alone: the tracker's beats once per
recording, then `grid.build_grid` as before and with the chosen level. No drum snap, no v2 refinement, so the numbers
are not comparable with the baseline table above, only with each other. 60 GuitarSet recordings (real playing, 30 s),
32 of the hard synthetic set, 12 AAM.

| | all, before | all, after | held-out (42), before | held-out, after |
|---|---|---|---|---|
| tempo within 0.05 BPM | 56.8 % | 60.0 % | 59.5 % | 64.9 % |
| tempo within 4 % | 83.2 % | 87.4 % | 86.5 % | 91.9 % |
| half/double tempo | 10.5 % | 8.4 % | 2.7 % | 0.0 % |
| beat F 70 ms | 84.8 % | 86.4 % | 82.4 % | 84.5 % |
| beat 1 correct | 79.8 % | 79.8 % | 81.0 % | 81.0 % |
| downbeat F 70 ms | 79.3 % | 78.9 % | 76.2 % | 76.2 % |

No recording lost tempo or beats. One guitar recording improved (131 BPM, read as 65.5 before), none got worse in
tempo. The downbeat figure falls on 6/8 for the reason given above. On the hard set all 30 songs with one labelled
tempo are now within 0.05 BPM; the guitar recordings that miss it by 0.05 to 0.25 BPM last 30 seconds.

## Re-run of all 88 songs, 27 December 2026 (DJAI-538)

Engine at branch commit `cecf111` (fingerprint `e6b670aab6893710`), **before** the round-tempo change of the same day.

| metric | 22 Dec baseline | this run | held-out, this run |
|---|---|---|---|
| beat 1 correct | 87.5 % | 87.5 % (80) | 82.9 % |
| key exact | 61.9 % | 87.3 % (63) | 93.8 % |
| phrase label accuracy (time) | 15.8 % | 17.6 % (32) | 17.7 % |
| tempo within 0.05 BPM | 52.2 % | 53.6 % (69) | 52.9 % |
| beat F 20 ms | 74.5 % | 81.2 % (82) | 80.5 % |
| phrase boundary F 0.5 s | 45.9 % | 67.7 % (44) | 66.6 % |

The independent comparison programs were not re-run.

### With the grid rules (`b750cc6`, 28 December)

No real-audio set (AAM, Candombe, Groove, GuitarSet, JamendoLyrics) has a song worse than in the run above. Tempo within
0.05 BPM 53.6 -> 58.0 %, beat F 20 ms 81.2 -> 82.1 %, grid offset 1.8 -> 1.5 ms, drift 6.4 -> 4.1 ms; synthetic drift
3.8 -> 0.0 ms. Three synthetic songs are worse: `beatless_intro_02` phrase boundary F 0.75 -> 0.67 and label 30 -> 25 %
(so synthetic boundary F 66.8 -> 66.7, held-out label 17.7 -> 17.4), `control_01` and `voice_03` offset +0.3 and +0.7 ms.

### Same section finder both sides (28 December)

All 88 again: main `fd2b28c` against the merged branch head `d0b0501`. Same result: no real-audio song worse; worse only
`beatless_intro_02` (phrase boundary F 0.75 -> 0.67, label 30 -> 25 %), `control_01` and `voice_03` (offset +0.3, +0.7 ms).
Tempo within 0.05 BPM 53.6 -> 58.0 %, beat F 20 ms 81.2 -> 82.1 %, grid offset 1.8 -> 1.5 ms, drift 6.4 -> 4.1 ms.
