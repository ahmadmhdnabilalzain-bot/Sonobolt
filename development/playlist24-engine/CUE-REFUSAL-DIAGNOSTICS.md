# Local vocal-guard refusal evidence

Source proposal only. No target was imported or executed locally. Parent47c064c3ee5ede3aacf008f7143af40dcb12950c; canonical source and tests are unchanged.

## Behavior

`select_vocal_cue(vocals, grid, rate=RATE, *, diagnostic_sink=None)` keeps the existing candidate order, thresholds, onset and pickup calculation, earlier-voice guard and exact refusal. Only when the existing local earlier-voice guard rejects does it invoke the optional sink, once, before raising the same `ValueError('earlier_sustained_voice_precedes_supported_local_cue')`.

The report contains the proposed first candidate, actual earlier-guard result and audit window fractions, candidate count, strongest and threshold RMS, source hash/native frames/rate,50ms hop, and compact runs of the exact existing Boolean activity mask. Runs are zero-based half-open activity-window indices. Together with window count and final-window frames, these reconstruct the existing mask without adding an audio analysis or changing its threshold. They do not contain PCM, lyrics, source filenames or provider URLs. Renderer duration admission already bounds this to at most24,000 activity windows.

The local renderer saves `CUE-REFUSAL-DIAGNOSTICS.json` with current source/vocal file identities and the saved GRID byte identity. Successful and global calls remain unchanged; unrelated cue failures do not produce this specific report. A failed diagnostic write propagates and cannot turn refusal into admission. The diagnostic is retained before any donor, render or master work.

## Why needed

Actual628820b run38808454280 refused03/11/12/17/25 before saving CUE.json. Consequently no selected onset, earlier onset/window fractions or exact active mask survived. The new evidence lets the next bounded cloud replay determine whether refusal describes sustained early activity, a short tag coupled to later activity, or threshold leakage. This proposal does not choose among them, suppress the guard or claim verified first words.

Three controls exercise the real earlier-voice refusal with exact mask reconstruction and unchanged input, unchanged success/other refusal behavior, and the connected pre-master file/GRID identity binding. Controls must run on Ubicloud; no local target-test result is claimed.
