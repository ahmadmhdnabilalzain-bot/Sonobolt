# Same saved FT drums: six-head versus five-head component diagnostic

This is an auxiliary research comparison on the fixed recorded-source fixtures V03 and V04. It changes no canonical application code, fixture, gold reference, source placement, gain, metric or original threshold. It does not evaluate a five-group application, bass extraction, an intro, natural-song quality or professional judgement.

## Fixed model boundary

The public API is `run_inference(original, *, input_record, input_proof, admitted, work_root, started)`. It accepts no gold, supports, case-specific model parameters, prior scores or acceptance flags. It uses the original input ownership/PCM admission and the original canonical whole-source mono statistics. Exactly one official selected **FT drums** model performs the unchanged centered triangular OLA and affine inverse. Bass, other and vocals FT models are neither acquired nor run.

The complete restored drums are saved once as FLOAT32 and read back. Both components consume copies of that exact owned PCM, in fixed order: original six-head MDX, release, then mirrored five-head MDX, release. No fake zero broad stems or the five-group adapter are used. Kick is copied; non-kick percussion sums all remaining named heads in FLOAT64 in the declared order. The saved FLOAT32 additive exports are explicitly distinct from the FLOAT64 arrays used by the historical metric arithmetic. The drum residual remains a separately named diagnostic; it is never assigned to bass or any clean group.

Each whole measurement has one `COMPONENT_PAIR900` profile: 900 seconds, 3,072 MiB process-tree memory, 256 MiB available-memory floor, 1,536 MiB launch headroom and two CPU threads. Original 600-second setup/source guards remain separate. The nine-hundred-second allowance is not an original-six-hundred qualification. No stage restarts the original measurement clock.

## New five-head pair and rights limit

`SOURCE.json` freezes the five-head checkpoint from HF `xavriley/source_separation_mirror` revision `da6dc5af5458a296e04cbf52b97babced90eb908`: 437,648,758 bytes, SHA-256 `1f8e636fb674b88a52c8399fde9a4ebe2b72b065ca07eed4e03ab1c9f0bfb2e0`. Its paired config is 1,284 bytes, SHA-256 `d2962f43d6682e8ea84e77fb50a2680e4641ba1749ee95f8ea6e96bba3278944`. An independently pinned mirror declares the same weight hash and has byte-identical config. The original author release is unavailable; mirror agreement is not an original-author signature or a commercial licence grant. These weights remain research-only with commercial eligibility unestablished.

Heads are `kick/snare/toms/hh/cymbals`; cymbals combines ride and crash. The original MDX implementation/class is reused with the exact new architecture and head order. Downloads are explicitly pinned and physically hashed before `torch.load(weights_only=True, mmap=True)` and strict tensor-state loading. There is no registry auto-download, unrestricted pickle fallback, permissive state load or output permutation.

The new config's inference batch size is two. This trial explicitly passes batch size one on CPU FP32 for both variants. Architecture, native geometry, chunk size 523,776, overlap four and disabled MDX normalization remain as paired. This batch resource override is disclosed; it is not evidence that the new checkpoint fits the guard. Existing upstream nonfinite-output sanitization remains a limitation.

## Baseline gate before a paired claim

Source metadata pins the two actual results of run **38677486986**, exact head `d2bddab77dde685be1e15d76039d2ec49d2db826`. The fresh original input PCM, normalized PCM, normalization scalars, once-saved FT drums, all six original head PCMs, kick/non-kick exported PCMs, complete old-six metric dictionaries, current FT proxy and criteria digest must reproduce exactly. Historical WAV-container hashes are deliberately not equality predicates: FLOAT WAV metadata can differ despite equal decoded PCM, and prior WAVs were not retained.

The old measured kick/non-kick SNRs were V03 **12.417270662511424 / 9.304128876081482 dB**, and V04 **14.990821000848875 / 6.529869517383322 dB**. The old five-group failures, including the V04 bass failure, remain failures. An unmatched baseline sets `paired_comparison_admitted=false`; no new performance claim is admitted even if a new component happens to score better.

## Six unchanged applicable checks

Gold arrays/supports enter only the measurement driver after raw inference finishes. Both positive components must achieve raw unshifted/unscaled SNR at least 10 dB and off-support estimate energy at most 1% of their own reference energy. Every declared kick crossing must remain within 10 ms. Kick must improve at least 3 dB over the **current once-saved FT drums** proxy. These are six applicable component checks, with no invented absent bass/vocal/melodic metrics. Every component head also receives actual energy and descriptive errors/off-support energies against both known recorded component references to help localize leakage; those diagnostics are not pure individual-head ground truth.

`COMPONENT-PAIR-RESULT.json` always distinguishes measured execution, exact baseline reproduction and each component engineering screen. The Ubicloud workflow must retain the measurement even if the new five-head screen fails and must not make a green measurement gate from execution alone. It gates the new-five screen and baseline association; it does not require the known-failed old-six screen to pass. No fitted gain, time shift, EQ, limiter, post-hoc threshold change or source substitution is allowed.

## Runtime interface

```text
python pair_runner.py --mode assets --work-root ASSET_WORK
python pair_runner.py --mode measure --case V03 --work-root NEW_CASE_WORK --asset-work ASSET_WORK --acquisition-path CASE_SCOPED_ACQUISITION_JSON
```

V04 is a second independent fixed case. Setup acquires one official FT drums checkpoint, original six-head assets and the new five-head pair; it uses only the existing official Demucs and MDX upstream checkouts. `test_pair_runner.py` contains sixteen prospective model-free controls. No tests, audio operations, installations or model forwards have been executed locally while authoring this packet. Actual safe-load, CPU resource fit, baseline reproduction and separation quality remain unverified until the authorized Ubicloud run.

## Additional post-inference complement diagnostic

This successor is based on exact published pair head0435a6a261a0a33a0963534b112bf0fbe6128357. Every existing raw inference function, model/config/asset pin, native fixture, profile, original headsum metric, six-check assessment and seven-part original d2bd baseline association is unchanged. It adds post-inference measurements only; neither ground truth nor a diagnostic decision reaches the raw API.

For each old-six/new-five result, the complement is `FLOAT64(once_saved_FT_drums) - FLOAT64(isolated_kick)`. The total-drum reference is the FLOAT64 sum of the recorded kick and non-kick references. Full-drum support is the union of complete recorded event supports; the resulting merged support crossings are descriptive, not musical onset labels.

`residual_complement_diagnostics` records original headsum nonkick, complement nonkick, broad-drums versus the total-drum reference, actual residual energies, signed residual/reference and error/residual cross terms, and their off-support equivalents. With `e=headsum−nonkickGold` and `r=drumResidual`, complement error energy is `E(e)+E(r)+2*dot(e,r)` up to the separately reported FLOAT64 arithmetic differences. These are linear sample-squared units, not dB addition. No scalar equality is forced and no gain, delay, EQ or waveform fit is performed.

The complement receives only the two relevant original nonkick thresholds: raw SNR at least10dB and off-support energy at most1% of recorded reference energy. Its diagnostic status never replaces the old/new six-check status, bypasses baseline mismatch or approves any other group. Exact reconstruction is insufficient: broad-stage bass/melody bleed can simply move into this complement. No residual is presumed clean gold. Four new prospective tiny-array controls cover signed cross-term units, off-support cancellation, preservation/refusal and the counterexample that exact additive reconstruction can fail isolation.

The measured new-five V03 result still failed the original off-support and kick-improvement checks. V04 was reported to pass its component checks; independent actual closure remains external to this source packet. This diagnostic does not relabel either result. Since isolated kick is unchanged, a complement cannot itself repair V03's separate3dB kick-improvement failure, even if the complement's two nonkick checks pass. No additional forward pass, new model, fixture substitution or broad/five-group acceptance is introduced.
