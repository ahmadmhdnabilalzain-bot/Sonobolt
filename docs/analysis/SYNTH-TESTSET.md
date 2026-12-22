# Synthetic test songs (ground truth we generated)

Part of the analysis plan (`docs/analysis/ANALYSIS-SPEC.md`). **Implemented** (`tools/analysis/synth_testset.py`, tests in
`tests/test_analysis_synth.py`); **measured:** only that the labels match the generated audio (below); **not listened**.
The owner will not hand-label songs; this set has exact labels because the songs are made from them. It complements the public
datasets and label-free checks of PR-11, it does not replace them.

```
python -m tools.analysis.synth_testset --out /path/outside/git            # 120 tracks of 60-120 s, 20 with TTS words
python -m tools.analysis.synth_testset --out /path --ci                    # 6 short tracks (the tests use this)
    [--n 120] [--seed 20261203] [--words N|0] [--wordlist FILE] [--min-dur 60 --max-dur 120] [--jobs 2]
```

Output (never committed): `audio/<id>.wav` (stereo, 44.1 kHz, 16 bit), `labels/` (PR-11 owner CSVs: `tracks.csv`, `sections.csv`,
`explicit.csv`, `beats.csv`, `lyrics/<id>.txt`), `jams/<id>.jams` (tempo, key_mode, beat, segment_open), `truth/<id>.json`
(tempo curve, every kick time, chords, key per section, words), `manifest.json` (options, audio hashes, TTS engine and licence).
Score with `run_eval --tracks <out>/audio --labels <out>/labels --dataset-labels <out>/jams`; report it **separately** from
public-set and own-song results.

## What is in the default 120

| Group | Count | What it tests |
|---|---|---|
| constant tempo | 54 | 70-180 BPM in even steps; genre chosen among families whose `genre_rules.json` range holds the tempo |
| half-time prone | 12 | DnB 170-176 (snare on 3, kick on 1 and "and" of 3), dubstep 140 (one snare per bar), trap 140 (`half_time_trap`, sixteenth hats and rolls). Labelled BPM is the grid tempo; `bpm_alt` is half |
| tempo ramp / step / rubato | 12 / 8 / 10 | ramp 12-24 % over the song, 1-2 steps of 8-20 % at bar lines, rubato 3-4.5 % wander. Beat and downbeat times are exact for the moving grid. Ramp and step have **no** `bpm` label (no single answer); rubato's label is the mean |
| swing | 10 | eighth swing 0.57-0.66 (offbeat eighths late) on hats, bass, snare and kick syncopations |
| Arabic rhythm and maqam | 6 | maqsoum (from `genre_rules.json`), baladi, saidi, khaleeji, malfuf; maqam hijaz, rast, bayati, kurd, sikah, nahawand, with a tonic-and-fifth drone and a lead on the maqam scale, quarter tones included. The key is **not** labelled: `key_out_of_scope: true`, no `key_mode` in the JAMS, key empty in `tracks.csv`; maqam and tonic are in `truth/` (`maqam`, `tonic_pc`) and the notes column. The four rhythms besides maqsoum are our approximations in 4/4 from the usual dum/tek notation, not checked by a musician |
| modulating | 8 | key changes at the second chorus/drop (+1, +2, or relative major/minor); `section_keys` in truth and JAMS; `tracks.csv` key left empty, so the single-key metric skips them |

Every track has a key (all 24 appear, five times each at n=120), a bass line, chord changes every bar (verse `I IV I V` or
`i iv i V`, chorus `I V vi IV` or `i VII VI V`, pre-chorus on IV/V), a tonic pedal and tonic-tuned kicks. Structure is intro /
verse / pre-chorus / chorus / bridge / breakdown for songs and intro / build / drop / breakdown / outro for club genres, all
starting on bar lines. A build has a noise-and-sweep riser and a snare roll (1, 2, 4, 8 hits per beat over the last four bars);
a drop starts with an impact and a crash.

Genre is only the drum pattern, tempo range and bass/kick/snare style of the 15 families plus DnB and dubstep, so **a genre score
on this set is a weak test**: it shows the classifier reads our own rule table back, not that it recognises real songs.

## Realism layer

Synthetic reverb (seeded noise impulse response, 1-2.2 s) on pads, lead, vocal, snare and fx; sidechain ducking on club genres;
a four-band EQ with seeded random gains; room tone at -72 dBFS; loudness set to -16 dB rms and a 5 ms look-ahead limiter at -1 dBFS.
All randomness is seeded from `--seed` and the track index. Same arguments give the same labels everywhere and the same audio on
the same numpy/scipy build (the tests compare two runs).

## Words (optional)

Planted words come from the PR-8 list file (`src/djai/lean/analysis/wordlists/en.txt`, or `--wordlist`): single plain words
without `needs:`/`unless:` context flags, three per track, mixed with eight neutral words, one every half bar in verse / chorus /
pre-chorus / bridge / breakdown / drop sections. Each word is made alone by espeak-ng, trimmed (-30 dB of its own peak) and
placed at a beat, so `start_s`/`end_s` in `explicit.csv` and `truth/` are exact to the sample. No explicit word is spelled in
the code or the tests.

**TTS licence (checked 3 Dec 2026).** eSpeak NG 1.51 (Debian package) is **GPL-3.0-or-later**, program and voice data together;
it is formant synthesis with no recorded speaker, so there is no separate voice licence. That is not a permissive licence. It
is used only as an external process (nothing linked or copied into this repository), and its output is never committed. Piper
with a CC0 or CC BY voice would be the permissive choice; the voice host (huggingface.co) was not reachable from the session
that wrote this, so no voice licence could be checked and Piper is not used. The manifest records engine, version and licence.

## What the labels are checked against (tests)

Kick onsets found from the kick stem's click land within 3 ms of every labelled kick, on constant, ramp, step, rubato and swung
tracks; in the finished mix the 150 Hz low band jumps at each labelled kick (and not at control points between beats); section
starts are bar lines; the chroma of a labelled key section peaks on the tonic (all 24 keys, and each key of a modulating track);
word starts and ends match the vocal stem; the CI set loads with the PR-11 label loaders; two runs give identical audio hashes.

## Limits: what synthetic data cannot tell us

- It is clean, quantised and regular. Real recordings have sampled and layered drums, drifting live players, tuned vocals,
  noise and masking; a score here is a bug check, not an accuracy estimate for real songs.
- Beats sit exactly on a perfect grid, kicks are tuned to the key and bass is simple, so tempo and key are easier than in the
  wild. Real half-time ambiguity is a matter of taste; here it is only a pattern.
- Only 4/4, otherwise major and minor, only triads, one chord per bar; no 3/4, modes (maqams aside), key-less noise, or ambiguous chords. Instruments are numpy synthesis only; no soundfont is used (none was installed or fetched), so no timbre realism beyond the layer above. Arabic coverage is six tracks of simplified patterns, not the real groove.
- Section labels follow a fixed recipe, so a segmenter can learn the recipe; real boundaries are fuzzier.
- Words are robotic single words with silence around them, not sung or rapped lines; this tests word timing and list matching,
  not recognition of real vocals, accents, or lyrics in a mix at real levels. Arabic is not covered (decision 5).
- Heuristic genre scores are not probabilities, and genre here is weak, as said above.
- Audio is equal only on the same numpy/scipy build; the label files are identical everywhere.

## Hard cases (`synth_hard`)

**Implemented** (`tools/analysis/synth_hard.py`, tests in `tests/test_analysis_synth_hard.py`); **measured:** only that the
labels match the generated audio; **not listened**. The cases DJs meet, written as scoreboard cases
(`tools/analysis/cases.py`). Instruments, mixing and speech are those of the set above.

```
python -m tools.analysis.synth_hard --data /path/outside/git [--seed N] [--limit N]
```

Output: `cases/synth_hard/<id>.json` and `audio/synth_hard/<id>.wav` (stereo, 44.1 kHz). A directory inside a git repository
is refused. The default seed (20261222) gives 32 songs of 60-120 s, about 0.5 GB. In each case `_01`, `_03` are **tune** and
`_02`, `_04` **heldout** (`tools/analysis/splits/synth_hard.json`); tempos and keys differ within a case and do not depend on
the seed. Songs with speech need `espeak-ng` (apt); without it they are skipped with a message.

| Case (songs) | What happens |
|---|---|
| `beatless_intro` (2) | at least 30 s of pads and a quiet tonic pedal, a new chord on every bar line, before the first drum |
| `drum_dropout` (2) | no drums or bass for 8 bars (`_01`) / 12 bars (`_02`) in mid-song, pads stay, then the drums return |
| `offbeat_bass` (2) | four-on-the-floor, bass notes only on the "and" of each beat; a breakdown without drums |
| `halftime_section` (2) | the bridge (8 bars) is half-time: snare on 3. The beat grid and `bpm` do **not** halve |
| `extra_beat` (2) | one bar of 5 beats in the middle; the tempo does not change |
| `tempo_drift` (2) | gradual, linear change over the whole song: +4.5 % (`_01`), -4 % (`_02`); `bpm` is `null` |
| `six_eight` (2) | 6/8. **A beat is a dotted quarter: two beats per bar**, `bpm` = dotted quarters per minute (72, 88). Six hi-hats per bar mark the eighths; kick on beat 1, snare on beat 2. A tracker that reports the eighths is at three times this tempo |
| `three_four` (2) | 3/4, three quarter-note beats per bar, kick on 1 |
| `swing` (2) | the off-beat eighth sits at 2/3 of the beat; beats stay straight |
| `maqsum` (2) | the maqsum (dum tek - tek dum - tek -) in 4/4, minor key, no quarter tones |
| `dembow` (2) | kick on every beat, snare on the 4th, 7th, 12th and 15th sixteenth |
| `talk_intro` (2) | four spoken lines, then the music. Beats start with the music |
| `voice` (4) | ordinary songs with six spoken lines over verses and choruses |
| `control` (4) | plain 4/4 songs, nothing hard |

### What the labels mean

- `beats`, `downbeats`: the grid of the **music**, from its first bar to its last, including bars without any drum
  (beatless intro, dropout, breakdown). Nothing is labelled during the talk before the music or in the 2 s tail.
- `bpm`: the one tempo (beats as defined per case); `null` only for `tempo_drift`.
- `key`: one major or minor key per song.
- `sections`: `[start_s, label]`, engine vocabulary, always on a downbeat. In `talk_intro` the talk is an `intro` section from
  0 s and the music's own intro is a second `intro` section starting at the first beat.
- `vocal_spans`: one span per spoken line, from the first to the last sample of the line (its silence trimmed at -30 dB of
  its peak; reverb after it is not counted). `[]` = no voice. The lead synth is an instrument, not a voice, and there are no
  synthetic "vocal" tones in this set.
- `tags`: the case name; `talk_intro` also has `voice`.

### Limits

- The same clean, quantised synthesis as above; a score is a bug check, not an accuracy estimate on real songs. Two songs per
  case (four controls) is far too few for a percentage to mean much: read results song by song.
- The voice is robotic eSpeak **speech**, not singing or rap, about 4 dB under the music (measured on `voice_02`).
- Extra beat, drift, half-time and dropout are one fixed form each. Drift is perfectly smooth, unlike a live drummer.
- Intros and builds use the section levels of the main set, so they have no snare or bass even in groove cases.
- The 6/8, maqsum and dembow patterns are our simplified versions, not checked by a musician.
