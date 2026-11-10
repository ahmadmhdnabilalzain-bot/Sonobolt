# stembench: ground truth for the stem judge

`src/djai/lean/ears/stemcheck.py` judges drums / vocals / melody stems with no reference. This bench is
what its thresholds were calibrated on: mixes whose true stems are known. No audio is committed; everything
is built on demand into a scratch directory.

    python tools/qa/stembench/bench.py build $DJ/work/out/stc_bench          # 4 songs x 60 s, about 1 min
    python tools/qa/stembench/bench.py score $DJ/work/out/stc_bench/song0 SEPARATOR_DIR   # SDR, SI-SDR vs truth
    python tools/qa/stembench/calibrate.py $DJ/work/out/stc_bench --json out.json          # about 1 h on a shared CPU
    python tools/qa/stembench/real_songs.py out.json                                       # needs $DJ/work, $DJ/stemlab

## What the mixes are, and their limit

Drums: tempo-locked patterns from the CC0 sound library (every entry CC0-1.0, see its `manifest.json`).
Bass, pad and plucks: synthesised here. Per-stem reverb. One lookahead limiter gain (about 5.6 dB into it) is
applied to every stem alike, so `drums + vocals + melody == mix` exactly.

**The voice is a formant synth, not a recording.** No CC0 singing recording was found. VocalSet's Zenodo
record and JamendoLyrics were looked at: the first's data licence could not be confirmed from its pages,
the second has no true stems, and academic-only sets (MUSDB18, MoisesDB) were not used. Nothing was downloaded.
To offset this, `real_songs.py` also moves the real vocal stem of two CC songs into their drums at a known level.

Separators find these mixes easier than real songs: HTDemucs reaches about 16 dB SDR here and scores far
lower on real songs. Do not read a bench pass as a real-song pass.

## Real stems: the licence-safe set (DJAI-212)

Real multitracks with a commercial-OK licence (CC0, CC BY) live outside the repository; `licence_safe_index.json`
lists them (licence, attribution, sha256, the role of every file) and `licence_safe.py` reads them. The reference mix
is the sum of the stems. `calibrate_judge.py` (plan and results: docs/stems/JUDGE-CALIBRATION.md) and
`tools/qa/stems_heldout.py` use only this set. MUSDB18, DSD100, MedleyDB and MoisesDB are research-only or
non-commercial: those tools refuse a path that names them. What qualified and what did not:
docs/stems/LICENCE-SAFE-SET.md. Attributions: third_party/licence-safe-music/NOTICE.md.

    python tools/qa/stembench/calibrate_judge.py train ROOT OUT   # then select, bass_rule, test, finalize
    python tools/qa/stembench/licence_safe_build.py check ROOT    # sha256 of every file against the index
    python tools/qa/stembench/licence_safe_build.py notice        # rewrite the attribution file from the index
    python tools/qa/stembench/licence_safe_fetch.py fetch ROOT     # fetch every track from its public host, sha256-checked
    python tools/qa/stembench/licence_safe_fetch.py clips ROOT ROOT/_clips   # only the windows the tools read (~1 GB)
    bash tools/qa/stembench/grid2.sh ROOT OUT                     # stage C: second grid, then test read 3

## Calibration (4 songs, 60 s each)

Truth: 4/4 pass at 10.0, with and without word timings. Leaks are injected so the stems still sum to the mix.

Reads re the stem for an injected level (all four songs):

| injected dB | vocals>drums | melody>drums | vocals>melody | drums>melody |
|---|---|---|---|---|
| -45 | -45.3..-47.4 | -40.9..-46.2 | -46.8..none | -38.8..none |
| -35 | -35.6..-36.2 | -36.0..-37.3 | -36.0..-37.4 | -33.9..-39.4 |
| -30 | -30.6..-31.0 | -31.3..-32.5 | -30.9..-31.5 | -30.1..-34.5 |
| -25 | -25.7..-25.9 | -26.4..-27.8 | -25.8..-26.2 | -25.7..-29.4 |
| -20 | -20.7..-20.9 | -21.5..-23.1 | -20.7..-21.0 | -20.9..-24.3 |

So `coherent_leak` measures a level, with a noise floor of about -42 dB re the stem on truth.

Against truth, for a soft-mask separator made worse step by step (`mask_separator`, 4096-point STFT, mean of 4 songs):

| mask leak | drums / vocals / melody SDR | verdict | score |
|---|---|---|---|
| 0 | 11.4 / 18.5 / 10.5 | revise 4/4 | 7.7 |
| 0.03 | 11.2 / 18.0 / 10.3 | revise 4/4 | 6.6 |
| 0.1 | 10.4 / 15.0 / 9.5 | reject 4/4 | 3.5 |
| 0.2 | 8.7 / 11.0 / 8.0 | reject 4/4 | 2.2 |

Real separators on the same mixes, SDR / SI-SDR against truth:

| model | song | drums | vocals | melody | judge |
|---|---|---|---|---|---|
| HTDemucs | 0 | 16.28 / 16.19 | 15.29 / 15.16 | 14.95 / 14.85 | pass 10.0 |
| HTDemucs | 1 | 16.03 / 15.97 | 15.40 / 15.28 | 16.89 / 16.82 | pass 10.0 |
| HTDemucs | 2 | 15.45 / 15.33 | 16.58 / 16.48 | 14.84 / 14.70 | pass 9.8 |
| HTDemucs | 3 | 17.67 / 17.62 | 16.41 / 16.31 | 16.47 / 16.38 | pass 10.0 |
| BS-Roformer SW | 0 | 23.33 / 23.31 | 20.28 / 20.24 | 20.98 / 20.95 | pass 10.0 |

HTDemucs and SW both pass with 7 dB of SDR between them: **the judge reads leakage and listed artefacts, not
overall fidelity.** Use `bench.py score` for that, on the bench only.

## Thresholds and why

`(warn, fail)` in `stemcheck.THRESHOLDS`. Warn gives severity 0.25, fail 0.7. A finding blocks "pass" when
severity x confidence reaches 0.5. None of this has been checked by listening; the rationale is exposure and masking.

| measure | warn, fail | rationale |
|---|---|---|
| vocals in drums (re drums) | -38, -28 | Intros play this stem alone. The stem's own between-hit voice band sits about -16..-37 dB re the stem (bench and real). -28 is within about 8 dB of a typical gap, where masking stops hiding a harmonic ghost; -38 is about 18 dB under it, and just over the -42 noise floor. Finding from -35 injected on 4/4; verdict blocked at -25 on 4/4, at -30 on 2/4. |
| melody in drums | -38, -28 | Same exposure, plus a key under the outgoing song. |
| vocals in melody, drums in melody | -30, -20 | Melody plays under other music and is EQ'd in overlaps, so it has masking the solo intro lacks. |
| drums / melody in vocals | -30, -20 | Same. |
| vocal floor (unsung re sung p95) | -40, -30 | Read of a leak about 1.5 dB under its injected level. |
| ridge contrast, vocals in drums | 5, 8 dB | Phase-free. Truth reads at most 0.9. A phase-scrambled ghost, which the projection misses, gets this finding on 1/4 songs at -40, 2/4 at -30 and 3/4 at -20, and sustained partials add 4/4 from -25. Saturates with very clean drums, so a detector more than a level. |
| sustained partials in drums | -40, -30 | Truth reads -47 or lower. |
| sum residual | -30, -20 | MP3-decoded stems reach about -34 at best, so -30 leaves room for that; -20 means 1% of the song's power is missing. |
| lag | 0.5, 5 ms | Combing against the song below, flam above. |
| chopped hits | 5%, 20% | Truth 0. A 25% chop reads 10-25%, a 75% chop 28-72% (dense patterns under-read): flagged 4/4 either way. |
| gating | 5, 20 per min | Truth 0. A hard gate reads 14-29 on vocals, 63-104 on melody. |
| melody hit level | -15, -8 | Truth reads -21..-36 because on-grid plucks count, hence high. |
| sung vs unsung | 6, 12 dB, confidence 0.4 | Truth reads up to 2.3, a -25 dB ghost reads 3-15. Arrangement moves it: it cannot block alone. |
| pre-echo | 6, 12 dB, confidence 0.5 | Truth reads about -4. Weak: fires on 1 of 4 songs on mask and smear cases. |
| musical noise, vocals | 8, 9.5 dB, confidence 0.5 | Truth 6.6-6.8. Weak: heavy knock-out (SI-SDR 31 dB) only just reaches warn, on 3/4 songs; the lighter case is not flagged. |

## Real songs (same 60 s window per song; verdict and score out of 10)

| stems | 06 | 19 | 22 |
|---|---|---|---|
| MVSEP (BS-Roformer SW, not cleared) | revise 7.2 | pass 9.6 | revise 7.1 |
| local BS-Roformer SW | revise 7.3 | pass 9.8 | revise 7.6 |
| HTDemucs | revise 6.9 | revise 7.2 | revise 5.8 |
| Mega53 6-stem heads | revise 5.5 | revise 6.6 | revise 6.4 |
| stemlab chosen: BS-Roformer 4-stem drums, Mega53 vocals | revise 7.4 | pass 8.9 | revise 7.4 |
| stemlab: Mega53 subtraction | revise 6.8 | revise 7.2 | revise 7.4 |

Whole CC songs, HTDemucs (no MVSEP stems exist for them): 31 reject 3.9, 32 revise 4.1. Both raw stem sets are 1105
samples late (the MP3 delay the engine's `align_stems` already fixes), and 31 sums 1.5 dB low (peak rescale).
The judge independently reproduced known facts: MVSEP matches local SW, the Mega53 drum head is the weak one
(melody in drums -5 to -13 dB on 19 and 06), and the 25 ms lag. MVSEP is not truth: nothing here is.

## What the judge cannot catch

- Overall fidelity: thin or phasey stems that still sum to the song and leak nothing (table above).
- Content no other stem holds, such as a backing vocal only in the drums: only the partial and sung/unsung checks see it.
- A vocal entirely in the melody stem reads as a quiet vocal stem. With word timings an empty stem is flagged.
- Side-only leakage: analysis is on the mono mid channel.
- A truly correlated source pair reads as leak; tuned percussion reads as sustained partials.
- Sample-locked loops can correlate; the in-phase-only estimate reduces this and does not remove it.
