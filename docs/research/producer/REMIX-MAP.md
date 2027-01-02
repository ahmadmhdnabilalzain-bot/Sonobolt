# Remix map: what a released remix takes from its original

Tool: `tools/analysis/remix_map.py`. **It is not listening.** It compares numbers; it does not say what sounds good.

    PYTHONPATH=src python tools/analysis/remix_map.py --original PATH --remix PATH --bpm B --t0 SECONDS --bars 1 \
        --out map.json [--original-voice PATH] [--remix-voice PATH] [--original-t0 SECONDS]

`--bpm` is the remix's tempo, `--t0` a bar start in the remix (that bar is 0), `--bars` the window (1 or 2).
Original bars are counted from `--original-t0` (default: the start of the file).

## What it measures
- **Tempo rate and pitch shift** of the singer, remix against original (rate 0.80 to 1.30, shift -5 to +5 semitones).
- **Per window of the remix:** the place of the original its sung line comes from, `unsure`, or `no voice`.
- **Runs** (2 bars or more read straight on) and **repeats** (a piece of the original used again).
- **Per bar:** level of the whole, under 120 Hz and over 5 kHz, relative to the loud bars.
- **Drops:** full bass back after a stretch with it at least 5 dB down; for the stretch, the bars without bass, the
  whole level below the drop, the treble rise, and the first sung bar after the drop.

## How
28 mel bands from 400 to 5000 Hz; the remix's 2-beat drum pattern is subtracted; each window is correlated with every
place of the original. A window is found when its peak stands 5.5 standard deviations above all other places.

## Limits
- The correlation threshold is a choice. Neither the score nor the peak height is a probability.
- `no voice` needs `--remix-voice` (a stem far below its loud level), except for plain silence. From full files, a bar
  without singing reads `unsure`; so does a new, replayed or heavily chopped line.
- A line the original repeats may be placed at either copy.
- One tempo and one bar grid, both given by the caller. A wrong `--bpm` or `--t0` spoils the map.
- Rate and shift are reported as `not found` when no window passes.
- The drop rule is a rule about bass only; a drop with no bass change is not seen.
- An input that does not decode, or is silent, gives `not read` (exit code 1), never an empty list.

## Checked
On three of the owner's original and remix pairs, whole files, 1-bar windows: the same answer as the study's first scripts
on 284 of 286 bars (1 January 2027). On a fourth pair with separated voices: 102 of 122; the rest are bars near the
threshold that only one of the two accepts, because each found a slightly different tempo rate. Agreement with our own
earlier scripts is not proof that a source bar is right; nobody has marked the true answers.

Tests: `tests/test_lean_remix_map.py` (a made song and a made remix with known answers).
