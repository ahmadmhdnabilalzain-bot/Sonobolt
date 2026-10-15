# Retained Demixed posterior threshold sensitivity

This is a source-only diagnostic proposal. It does not change the separator,
Demixed model, renderer, local grid, cue policy, earlier-voice guard, or a default.
It does not establish a rescued cue, musical phase, correct meter or first words.

## Scope and command

```text
python -B development/playlist24-engine/diagnose_demixed_threshold.py \
  --archive ORIGINAL-COMPACT.zip --work-root FRESH-DIAGNOSTIC-DIRECTORY
```

The only data input is the fixed 475,926-byte evidence artifact from successful
run 38815972828, head 224c6d80858a43709d45676eeaa8505aed268517. Its official
artifact ID, SHA256, exact 60 members and paths are checked before interpretation.
All member CRCs are checked. Nothing is extracted. No HTTP client, credentials,
audio file, checkpoint, feature matrix, inference or provider operation is used.
The workflow integrator must supply this exact original archive. This script
neither downloads it nor treats an arbitrary same-shaped NPY as admitted data.

Orders 12 (control) and 17 (early sparse-output target) are evaluated at all five
predeclared probability thresholds **0.1, 0.2, 0.3, 0.4, 0.5**. Every outcome is
saved; there is no best-threshold selection or automatic renderer connection.
Lower thresholds can produce additional spurious events and ambiguous meters.
The numbers are sensitivity coordinates, not newly calibrated probabilities.

## Exact reused logic and honest mask replay

The three reused module bytes must match the independently audited diagnostic
source pins in `THRESHOLD-SOURCE.json`. NumPy 2.2.6 and SciPy 1.15.3 are checked.

The original `D.peak_hypothesis` function AST is copied for this isolated probe.
Only its two `find_peaks(height=.5)` arguments and returned threshold label are
replaced with the supplied diagnostic threshold. Its local-maximum/plateau
behavior, native-EOF filtering, nearest actual beat choice, two-feature-frame
association and publisher `k*1024` clock are unchanged. All raw channel peak
indices, including after-EOF indices, are additionally retained separately.

The actual unchanged `R.grid_from_rhythm(..., grid_policy='local_observed')`
consumes each resulting event sequence. No forced meter, DBN, projected anchor,
new phase, uniform clock, event snapping or global-grid fallback is introduced.
All raw events, local run evidence and grid refusals remain visible.

The exact retained reference-refusal mask for each case supplies the native
50-ms Boolean activity cells, strongest RMS and original RMS threshold. Its
source file identity, native EOF, vocal-PCM frame count, run bounds, active-cell
count, clock and threshold relation are checked. If the original Demixed local
case also refused, its separately retained mask runs must match exactly.

No waveform is fabricated from this mask. Instead, the probe compiles the exact
unchanged AST continuation of `R.select_vocal_cue`, starting at `candidates=[]`
and ending at its original return. It supplies the original mask/thresholds,
anchors and hop directly. `range(frames)` supplies only the original EOF length
needed by the diagnostic callback; no samples are read from it. The complete
candidate loop, occupancy and pickup rules, unchanged local earlier-voice helper,
refusal callback and return semantics are retained. The original function AST
and continuation AST digests are recorded. This is a metadata replay of retained
producer activity decisions, not an independent vocal-activity measurement.

Before successful completion, each **0.5 baseline must exactly reproduce** the
original peak hypothesis, grid, cue/refusal and refusal diagnostics. A mismatch
fails the diagnostic; it cannot be described as sensitivity evidence.

## Outputs, limits and interpretation

Ten exclusive `CASE-<order>-THRESHOLD-<integer-tenths>.json` files retain all
candidate events, grid/local runs when available, cue or closed refusal reason,
earlier-activity diagnostic, and exact mask/vocal identities. Success adds
`THRESHOLD-RESULT.json`; failure adds a sanitized `THRESHOLD-FAILED.json` only
inside the same newly owned work directory. No arbitrary exception argument,
URL, key or input path is printed in the failure summary. Already written
observations survive a later refusal. The input archive is never modified.

An original outer **600-second / 3072-MiB** guard is required. In-process checks
share 600 seconds across archive checks, source imports and all ten comparisons;
they do not preempt a blocking native operation. The original archive is small,
and full source file identities are checked again at completion.

Required runtime is the existing pinned project renderer runtime (NumPy, SciPy,
soundfile and its canonical imports); no Torch/model installation is needed.
No tests or target execution have been performed locally. Independent source
review and future guarded cloud execution are required before any actual claim.
The separate retained order-12 engineering render must not wait on this probe.

Even if lower thresholds return an earlier cue, the result is only an unaccepted
sensitivity observation. The earlier-voice guard remains binding. Musical pulse,
bar phase, phonation, lyrics and perceptual quality still require independent
evidence; none follows from additional low-probability peaks alone.
