# Reusable BSR four-stem -> five-head drum provider

This is an opt-in, source-only research proposal on exact parent
`44701d3ee28d7b18ce6ae3e69645066dd246b76f`. It does not change canonical
`src`, permanent tests, default stem selection, cue logic or acceptance limits.
No local model/audio/target test execution was performed.

## Raw API and stage boundary

```python
admitted = provider.load_admission(asset_work_root)
result = provider.run_inference(
    original_float32_stereo,
    input_record=original_saved_file_record,
    input_proof=original_retained_owner_proof,
    admitted=admitted,
    work_root=new_exclusive_case_root,
    started=original_monotonic_whole_request_start,
)
```

The signature accepts no gold references, transcript, score, quality flag or
per-case model selector. Input is the actual saved finite FLOAT32 `(frames,2)`
PCM at 44100 Hz, full native frame count, origin frame zero. The existing
reusable input binder verifies its original file/physical owner, native header,
whole-file hash and bit-sensitive supplied/saved PCM hashes, including signed
zero. Encoded-source acquisition and encoded/native clock association remain
the caller's responsibility; this function does not invent that mapping.

Only `reusable_inference.broad_forward` is called. Its complete `run_inference`,
old-six asset admission and kit forward are not called. The original BSR
architecture/config/checkpoint, author demix, CPU FP32, batch one, original
SDPA branch and chunk/overlap recipe remain unchanged. BSR is released before
constructing five-head MDX. No FT or HDEMUCS model is acquired or executed.

The provider saves the full four BSR outputs and retains their original
physical/file/PCM proofs. The once-saved unfiltered BSR drums go to exactly
one five-head session. The ready five-head model must have the exact order
`kick,snare,toms,hh,cymbals`; strict tensor-only `weights_only=True,mmap=True`
loading has no full-pickle or registry-download fallback. Actual runtime batch
one is an explicit resource override of the paired config's batch two; overlap
four and the other architecture/recipe values remain unchanged. The MDX
installed package is verified against the exact upstream Git source through
`C.upstream_inventory`, and actual imported class paths must lie inside it.

The config, tensor-state and output predicates are narrow adaptations of
the published `0435a6a261a0a33a0963534b112bf0fbe6128357` pair module. Their
original source/function identities are recorded in SOURCE.json; the original
texts are preserved outside this four-file packet for review. The pair module
does not exist in the parent and is never imported. Its FT/old-six orchestration,
admission and baselines are not imitated or fabricated.

## Truthful asset admission

```text
python development/five-head-reusable-candidate/provider.py --mode assets --work-root NEW_ASSET_ROOT
```

Run asset setup on Ubicloud under the original 600-second setup guard. It
acquires exactly two BSR and two five-head assets from their already-pinned
URLs, sizes and raw SHA-256 values, with no automatic retry. The BSR digest is
a retained actual acquisition witness; the five-head digest is the pinned
mirror artifact identity. Neither is promoted to an original author's
commercial licence grant.

`FIVE-ASSET-ADMISSION.json` has its own schema and original physical owners.
It binds actual BSR/MDX source inventories, provider/SOURCE hashes and precisely
the four declared assets. The raw call reopens and validates the original
admission rather than recapturing replaced assets or disguising a five-head
asset as an old-six/FT record. Source and asset proofs are rechecked between
stages and before final publication.

The complete caller operation must use one external `FIVE_HEAD900` guard with
the existing numeric limits: 900 seconds, 3072 MiB process tree, 256 MiB available
floor, 1536 MiB launch minimum and two CPU threads. The original monotonic
clock is shared; the function does not grant another allowance. No guard or
workflow is part of this proposal. Actual feasibility still requires a fresh
guarded cloud run.

## Outputs and preservation

The return structure is `broad`, `kit`, `provenance`, `provenance_path`,
`output_records` and retained `original_proofs`. There are 16 raw WAV records:
four broad stems, five component heads, five requested groups and two explicit
residuals. Each record includes full native geometry, saved FLOAT32 PCM hash,
whole-file hash and physical owner. The exclusive case directory is
`five-raw-inference`; its terminal metadata is `INFERENCE.json`.

Groups are:

- Vocals, melodic accompaniment and bass: exact copies of the corresponding
  BSR outputs (`vocals`, `other`, `bass`).
- Kick: the five-head kick output, copied without fitted gain or filtering.
- Non-kick percussion: the float64 sum of snare, toms, hi-hat and cymbals.

Drum residual is full-band BSR drums minus all five component heads. Broad
residual is original minus all four BSR outputs. These remain separate; they
are never automatically added to kick/percussion or described as isolated
instruments. The reconstructed sum is an arithmetic preservation check,
not an isolation-quality check. Additive sums/residuals remain float64 in
memory and have explicit single FLOAT32 rounding for saved records; native
files are read back and checked. The natural-preview adapter's existing
`group-*`, `head-snare`, `head-hh`, and two `residual-*` keys remain usable.

There is no EQ, new input conditioning, delay/gain fit, per-stem normalization,
time shift, resampling or master/delivery processing. Raw peaks may exceed
full scale. A future delivery adapter must use the separately verified common
gain/complete-file meter policy rather than changing raw isolation metrics.

## Prospective controls and limits

```text
python -m pytest -q --import-mode=importlib -o addopts='' development/five-head-reusable-candidate/test_provider.py --junitxml=verification/five-head-provider.xml
```

Controls use real temporary native WAVs, real existing input/ownership/budget
checks and explicitly synthetic source/asset/model seams. They cover variable
frames, exactly one broad and one five-head call, four-asset membership,
unchanged broad groups/signed zero, bad heads/geometry, stale assets/source,
model input mutation, terminal proof revocation, original deadline and absence
of gold/pass parameters. They never load a checkpoint. Actual learned source,
model and resource validation remains a separate future cloud operation.

No thresholds or original results change. The prior five-head FT-drums V03
still failed non-kick off-support and kick improvement checks; V04 passed its
six component checks. Those two cases do not establish BSR->five-head behavior,
five-group quality, natural-song purity or professional isolation. All original
eight variety recipe outcomes and earlier premodel failures remain. Future
fixed V08 and public Rxbyn30s trials are not included or launched here.
Checkpoint-specific commercial rights remain unestablished; this provider
remains default-off and unqualified for commercial or professional use.
