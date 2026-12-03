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
