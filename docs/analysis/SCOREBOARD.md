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
| beat 1 correct | a predicted downbeat within 70 ms of the first labelled downbeat | same, with downbeats |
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
