# Official FT bass-only mechanism probe — inactive research source

This proposal tests one already-admitted official HTDemucs fine-tuned **bass**
network on the unchanged V01, V03 and V06 recorded-source fixtures. It does not
implement a new default separator or qualify clean stems, a full song, a genre,
commercial deployment, or professional judgement. V01/V03/V06 original BSR
failures and the measured V04 FT bass failure remain in the evidence ledger.

## Exact scope and interface

Parent is `44701d3ee28d7b18ce6ae3e69645066dd246b76f`. Four auxiliary files are
proposed here; canonical source and permanent tests are unchanged. All work,
asset downloads, fixture construction, source controls and inference run on
Ubicloud. No target code, DSP, audio or models were executed locally.

```text
python -B development/ft-bass-only/runner.py --mode assets --work-root NEW_ASSETS
python -B development/stem-variety-candidate/fixture.py acquire --case V03 --output NEW_SOURCES
python -B development/ft-bass-only/runner.py --mode measure --case V03 --work-root NEW_CASE --asset-work NEW_ASSETS --acquisition-path NEW_SOURCES/ACQUISITION.json
```

Repeat the fixed source/measurement commands for V01 and V06 with exclusive new
paths. Run each whole operation under the **original** supervised
`scripts/run_guarded_check.py` limits: 600 seconds, 3072 MiB process tree,
256 MiB floor, minimum launch availability 1536 MiB. These are not the separate
900-second cascade profile. The internal `FT_BASS_ONLY600` name is an operation
description, not a guard modification. Actual bass-only resource fit is
unverified until the guarded cloud run.

The raw API is:

```python
run_inference(original, *, input_record, input_proof, admitted, work_root, started)
```

It accepts no reference arrays, support intervals, desired outcomes or fitted
parameters. `load_admission(asset_work)` retains the original dedicated asset
JSON and its physical owner; the raw path revalidates this exact original.

## One truthful asset and one targeted model pass

Only the official `d12395a8-e57c48e6.th` bass checkpoint is acquired:
84,141,271 bytes, observed full SHA-256
`e57c48e6b0e38af4f7118d7bd08c49f0a0c0edf7d09143bdd902ea0d237303e6`.
The full SHA comes from actual run 38677486986, not a publisher full checksum.
Official bytes, MD5 and filename SHA prefix are checked again. Official Demucs
source is pinned at `e976d93ecc3865e5757426930257e200846a520a` under
`.runtime/htdemucs-ft-upstream`. Its bag YAML, files table, original constructor,
license and every actually imported Demucs module are bound to original Git
bytes. The explicit observed bass constructor parameters are also pinned.

The parent447 FT loader has an obsolete five-key package gate and is **not
imported**. The exact six-key validator, constructor-metadata conversion,
Fraction segment geometry and selected affine inverse are copied from the
safe-compatible d2 source, with original full-file and function AST hashes in
SOURCE.json. The unused `metrics` tuple is checked only for its exact outer
type; its contents are not iterated, printed or used. Loading uses the existing
fixed globals-name allowlist, `weights_only=True`, `mmap=True`, strict tensor
state, CPU FLOAT32 and two CPU threads. No unrestricted pickle fallback or
automatic registry download exists.

Exactly one bass-target network processes the whole input through the original
native streaming triangle overlap-add schedule: 44.1 kHz stereo, trained segment
39/5 seconds (343980 frames), shifts zero, overlap .25. The network naturally
returns four heads, but only **head1, bass** is selected. No drum-, other- or
vocal-target network is loaded; BSR, MDX and HDemucs passes are zero. No fake
four-target admission or fake zero-valued broad stems are constructed.

The original source mono mean and unbiased standard deviation are measured
once by canonical `H.mono_statistics`; normalization and the shared affine
inverse match the previous actual FT execution. There is no fitted scale,
delay, EQ, limiter, output normalization, residual-as-bass or mixture addback.
The imported canonical worker's `load_htdemucs` function is not invoked, and an
actually imported `demucs_infer` module is refused. No BSR or MDX upstream
checkout or weight is needed: their local ownership/save helpers are reused
without calling model inventory, setup or forward functions.

## Frozen data, raw seal, then measurement

Each fixed fixture keeps all original native frames, source identities,
placements, gains, tail support and saved bass gold. Old all-source acquisition
snapshots are compared using the **used source IDs** from the original native
mapping, allowing the existing exact case-scoped acquisition without requiring
unrelated vocal archives. No sample, gain or event is substituted. File-container
hashes need not repeat because the FLOAT WAV PEAK chunk may contain a timestamp;
native decoded PCM and original raw source digests must repeat exactly.

Original source/rights files, acquisition, source code, official imports, model,
input, normalized input, gold and output owners remain held. The native raw
prediction is saved and `ft-bass-raw/FT-BASS-RAW-SEALED.json` is published and
reproved **before** gold measurement. No gold enters model inference. The raw
array, file digest and seal are rechecked before and after measurement.

`FT-BASS-RESULT.json` has `status="measured"`. Its
`assessment.bass_engineering_screen_pass` applies only the original relevant
bass criteria: positive-reference unfitted SNR at least 10 dB and outside-support
energy at most 1% of bass reference energy; V01 has exactly zero bass reference,
so SNR remains null and bass allocation alone must be at most 1% of actual mix
energy. Other absent groups and the full five-group screen are not measured.
All original criteria are retained verbatim in the result. Bass attack events
are diagnostics; no new bass attack gate is invented.

V03 requires exact reproduction of its prior input/gold/support, checkpoint,
raw bass decoded PCM and **every unfitted metric field**, including event
diagnostics. Its previous bass SNR is 11.913289447296423 dB. A mismatch is retained
as a measured result with `baseline_reproduction.passed=false`, then the
operation raises; it cannot support a comparison. V01 and V06 explicitly report
that no previous FT bass measurement exists. V04's 8.89625423432855 dB failure is
preserved; it is not rerun or silently excluded from a general claim.

Terminal JSON publication retains partial raw outputs but revokes its own
completion file if stdout, source/owner reproof or the original deadline fails.
An engineering-quality failure remains a measured result; the external workflow
must distinguish its quality gate from execution success.

## Prospective source controls and rights

There are **19 plain source control IDs**, with no skips or parametrization.
They cover safe schema/opaque metrics, exact Fraction bounds, fixed checkpoint
digests, actual safe-loader flags and constructor association, unknown-global
refusal, one-model native OLA and release, variable frames, original deadline,
input/asset owners, raw output geometry, zero-reference limits, exact V03
reproduction, terminal revocation and connected raw-seal-before-gold ordering.
Memory-only gold changes during scoring and gold/raw-array changes at terminal
publication must refuse even while the corresponding saved file hashes match.
Model loading/forward tests use explicit fake seams and do not qualify learned
separation. Tests load this candidate by file path; do **not** put its generic
`runner.py` directory first in PYTHONPATH and shadow legacy helper imports.

Official code is MIT. Checkpoint-specific commercial eligibility remains
unestablished; the retained official scientific-purpose statement is not a new
commercial permission. This proposal remains research-only and inactive.
