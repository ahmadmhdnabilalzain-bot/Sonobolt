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
`analysis_record.json`. Two differences: structure runs offline (no reference-lyrics request), and files under about
23 bars are analysed with the chorus search skipped, because the engine refuses them (the report counts them).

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

## Before and after the key, beat grid, phrase and song-record upgrades (in progress)

**2 of 6 sets so far (synthetic and AAM, 44 songs); Candombe, Groove, GuitarSet and JamendoLyrics are still running.**
Both engines were run on the same day, machine, audio, splits and scoring: `778f9b4` (engine fingerprint
`9cdc401773e92593`, the baseline's) and `2580e10` (`dfc21d6442716b3f`). The harness already calls the upgraded path
(`upgrade_analysis`, `promote_v2`, then the record), so there is no second entry to score. The `2580e10` column does
not include the later drum-snap change (`d087b94`). The old re-run differs a little from the baseline table above
(for example synthetic grid offset 11.8 ms against 11.5 ms).

### Cause of the largest loss: `synth_hard/six_eight_02` (held-out, 6/8)

Downbeat F 98.9 -> 11.4. The tracker's beats change counting level partway through the song. The new piecewise
constant grid (`grid.piecewise_segments`) takes that for a tempo change (anchors 87.99 BPM at 0.4 s and 131.97 BPM at
27.0 s, a ratio of 3:2, on a song with one tempo), while the bar stays 3 beats long, so bars in the first piece are 1.5
times too long. The old grid kept one level (132 BPM, also not the labelled 88) and so had correct bar starts. Not
fixed: the song is held-out, so a rule must be justified and checked on tuning songs and tempo-change songs.

Each cell is `778f9b4 -> 2580e10` (songs counted). Rates are in percent.

| metric | all | heldout | aam | synth_hard |
|---|---|---|---|---|
| tempo within 0.05 BPM | 74.3 -> 74.3 (35) | 82.4 -> 82.4 (17) | 20.0 -> 20.0 (5) | 83.3 -> 83.3 (30) |
| tempo within 4 % | 85.7 -> 85.7 (35) | 88.2 -> 88.2 (17) | 40.0 -> 40.0 (5) | 93.3 -> 93.3 (30) |
| half/double tempo errors | 8.6 -> 8.6 (35) | 5.9 -> 5.9 (17) | 60.0 -> 60.0 (5) | 0.0 -> 0.0 (30) |
| beat F 70 ms | 91.3 -> 92.3 (44) | 91.5 -> 93.1 (22) | 84.3 -> 86.5 (12) | 93.9 -> 94.5 (32) |
| beat F 20 ms | 83.0 -> 87.1 (44) | 84.4 -> 88.0 (22) | 63.1 -> 77.1 (12) | 90.4 -> 90.9 (32) |
| grid offset, median abs ms | 12.6 -> 0.5 (44) | 12.6 -> 0.6 (22) | 15.9 -> 1.8 (12) | 11.8 -> 0.5 (32) |
| grid drift, median abs ms | 3.3 -> 4.5 (44) | 2.0 -> 2.6 (22) | 3.9 -> 4.8 (12) | 3.2 -> 3.8 (32) |
| beat 1 correct | 97.7 -> 97.7 (44) | 95.5 -> 95.5 (22) | 91.7 -> 91.7 (12) | 100.0 -> 100.0 (32) |
| downbeat F 70 ms | 93.3 -> 91.5 (44) | 93.4 -> 90.0 (22) | 83.5 -> 84.4 (12) | 96.9 -> 94.2 (32) |
| key exact | 76.9 -> 97.4 (39) | 75.0 -> 100.0 (20) | 57.1 -> 85.7 (7) | 81.2 -> 100.0 (32) |
| key MIREX weighted | 81.3 -> 98.2 (39) | 79.0 -> 100.0 (20) | 64.3 -> 90.0 (7) | 85.0 -> 100.0 (32) |
| phrase boundary F 0.5 s | 45.9 -> 65.9 (44) | 45.0 -> 62.1 (22) | 31.3 -> 71.1 (12) | 51.4 -> 63.9 (32) |
| phrase boundary F 1 bar | 52.1 -> 68.7 (44) | 52.3 -> 66.7 (22) | 34.8 -> 71.1 (12) | 58.6 -> 67.8 (32) |
| phrase label accuracy (time) | 15.8 -> 17.2 (32) | 16.3 -> 16.7 (16) | – | 15.8 -> 17.2 (32) |
| vocal position F (10 ms frames) | 91.4 -> 91.4 (6) | 91.8 -> 91.8 (3) | – | 91.4 -> 91.4 (6) |
| vocal line starts found (0.5 s) | 61.1 -> 61.1 (6) | 63.9 -> 63.9 (3) | – | 61.1 -> 61.1 (6) |
| voice claimed on voiceless songs, s | 4.3 -> 4.1 (38) | 4.7 -> 4.7 (19) | 4.0 -> 3.7 (12) | 4.4 -> 4.4 (26) |

### Songs that got worse on at least one metric (16 of 44)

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
