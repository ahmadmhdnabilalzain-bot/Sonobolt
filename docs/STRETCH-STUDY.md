# Could something free of GPL replace Rubber Band? (DJAI-579), 27 December 2026

A study. Nothing is replaced: **Rubber Band stays** until something is at least as good. Its source was not opened.

## Why it is looked at
Rubber Band is GPL, or a paid commercial licence. The booth runs it as a separate program (bass) and through FFmpeg (voice,
melody).

## What was measured, and how far to trust it
Synthetic signals only, at 0.92, 0.94, 1.06 and 1.08 times the tempo and ±1 and ±3 semitones. No real stems (they are not
in this session) and no ear. Signalsmith Stretch: MIT (its `LICENSE.txt`, "Copyright (c) 2022 Geraint Luff / Signalsmith
Audio Ltd.", standard MIT text), through `python-stretch` 0.3.1, also MIT. It was installed in a scratch folder only.

| Stretcher | bass, cents off (tempo / key) | kick rise ms, source 2.0 (spread of its start, 95 %) | snare rise ms, source 1.9 | voice harmonics off, dB (tempo / key) | times faster than real |
|---|---|---|---|---|---|
| Rubber Band R3 (ours, bass) | 0 / 0 | 2.1 (0.3) | 2.1 | 1.3 / 1.8 | 16 |
| Rubber Band R2 crisp (ours, voice) | 144 / 266 | 2.0 (0.4) | 12.3 | 0.7 / 0.8 | 48 |
| Signalsmith, its preset (120 ms) | 27 / 64 | 7.2 (1.9) | 2.4 | 0.0 / 0.1 | 67 |
| Signalsmith, 240 ms block | 0 / 21 | 6.4 (1.8) | 2.6 | 0.3 / 0.3 | 49 |
| Signalsmith, 320 ms block | 0 / 15 | 6.3 (1.7) | 2.5 | not run | not run |
| Signalsmith, 480 ms block | 0 / 11 | 9.6 (2.1) | 4.6 | not run | not run |
| Plain phase vocoder (librosa, ISC) | 0 / 0 | 40.4 (36) | 49.8 | 1.6 / 1.6 | 58 |
| FFmpeg `atempo` (tempo only) | 144 / none | 2.7 (8.9) | 1.9 | 0.1 / none | 108 |

Bass: the worst of 41, 55, 82 and 110 Hz tones with overtones. A whole mix (bass, kick and voice added): the bass's second
harmonic was off 17 cents with R3, 16 with Signalsmith 240 ms, 53 with its preset, 144 with R2 crisp, 107 with `atempo`, 0
with the plain vocoder. Formants: none of these keeps them in a key move as run here (R3 has an option for it, not tried).

## What it says
- **Voice and melody:** Signalsmith is a real candidate: it kept the voice's harmonics closer than what we use, adds less
  between them, and is MIT. It must be heard on real stems first; chords (melody) were not measured separately.
- **Bass:** not yet. With a long block it holds tempo moves exactly, but a key move is still 11 to 21 cents off where R3 is 0,
  and a low hit starts about 4 ms later and less steadily.
- **Drums** are not stretched (record speed), so attack figures matter for whole mixes and bass notes.

## Bass split at 200 Hz (tried, study only)
Below 200 Hz a phase-locked vocoder of our own (identity phase locking, written from memory of the method, about 30 lines)
and plain resampling for pitch; above it Signalsmith with a 240 ms block.

| low band's window | bass cents off (tempo / key) | kick rise ms (spread) | snare rise ms |
|---|---|---|---|
| 8192 | 0.0 / 0.0 | 10.7 (2.5) | 2.9 |
| 16384 | 0.0 / 0.0 | 48.6 (68) | 2.7 |

It removes the 11 to 21 cents entirely, and pays for it in the attack: a kick-like hit rises in 10.7 ms against R3's 2.1.
The missing piece is the transient step (find the attack, reset the low band's phases there); without it, R3 stays.

## What our own version would take
From published methods as I remember them (the papers were not re-read for this note): a phase vocoder with identity phase
locking round the peaks (Laroche and Dolson 1999); transients found and their phases reset (Röbel 2003); long windows below
about 200 Hz and short ones above, joined without a seam; formants held by a spectral envelope taken from the cepstrum, for
voice in key moves. The plain vocoder above already holds pitch; what it lacks is exactly the attacks (40 to 50 ms smear),
which is the hard half. Each part would need the measures above plus listening.

## Next, if wanted
1. Run Signalsmith and R2 crisp on real voice and melody stems and have them listened to, side by side.
2. Bass: try Signalsmith's long block on real basses with the existing pitch script; keep R3 while it is better.
