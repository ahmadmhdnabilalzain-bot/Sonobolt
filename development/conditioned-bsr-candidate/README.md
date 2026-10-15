# Fixed BSR-front-only peak-conditioning sensitivity trial

This is one explicit new model-input recipe, not a repair claim or a relabeling of
prior BSR, SCNet, direct-MDX, natural, or variety results. Only original recorded
fixture cases V01 and V03 are selected. Original source recordings, starts, gains,
full tails, gold references, paired model configurations and all five-group gates
remain unchanged. The only experimental variable is one input-derived scalar
before BSR, with its reciprocal applied to ALL FOUR broad outputs BEFORE MDX.

## Raw interface and immutable reuse

```
conditioned_front.run_inference(original, *, input_record, input_proof,
                               admitted, work_root, started)
```

No gold references, support intervals, transcript, pass flag or score is accepted.
This new orchestrator reuses the exact published reusable-inference primitives:
frozen, bind_input, admit_assets, broad_forward, kit_forward, environment_unchanged
and check_budget. It does not alter or monkeypatch their globals or duplicate model
construction/inference code. Exact helper file identities, original asset/source
admission and unchanged safe tensor-only loaders remain required. Original paired
BSR CPU FP32/batch1/SDPA/chunks and MDX CPU/batch1/overlap4 settings are retained.
There is one BSR forward and one MDX forward, no HDemucs or SCNet forward. Sequential
model release remains owned by the published primitives.

The original file/PCM/physical proof is validated before a private copy is used.
Compute p=max(abs(original)) over every frame and both channels. Reject exact
silence/nonfinite input. Freeze g=min(256,max(1,0.25/p)), its reciprocal, original
peak/RMS, current source identity and the actual saved conditioned input BEFORE
inference. No per-channel/window/head statistic, gold or model result chooses g.
The factor only boosts or stays1; loud inputs are not peak-limited. It is not the
author's optional mean/std normalizer or a proven training-level expectation.
Paired inference.normalize is absent/effectively off; stft_normalized is a separate
FFT setting. This external sensitivity policy does not rewrite either setting.

Save conditioned input as FLOAT32(FLOAT64(original)*g), reread every sample and
compare its PCM bits, then let BSR consume that actual saved array. Retain all four
raw model-domain BSR heads separately. Each restored broad array is exactly
FLOAT32(FLOAT64(saved model-domain head)/g), saved/read back and owner-bound. The
saved restored drums are the exact array supplied to unchanged MDX; ORIGINAL
canonical PCM is supplied for adapter residual construction. No inverse is applied
a second time to MDX heads/groups/residuals, which are already in original units.
No source frame, channel, origin0 or timing changes. Float32 roundtrip is not claimed
bit-exact; its actual error is recorded. All output boundaries compare expected PCM
bits, including signed zero. Residuals stay separate and are never called clean.

The return shape is broad, kit, conditioning, provenance, provenance_path,
output_records, original_proofs. Broad contains restored original-unit arrays.
Output records retain conditioned input, four conditioned BSR heads, four restored
broad heads, six MDX heads, five groups and two explicit residuals. The distinct
CONDITIONED-INFERENCE.json names the actual BSR input and MDX handoff domains;
it never pretends BSR consumed the original unconditioned file. Every retained
proof is revalidated through final return; terminal failure removes an owned success
receipt while retaining earlier diagnostic files.

## Driver, guard and unchanged decision criteria

```
python conditioned_runner.py --mode measure --case V01 --work-root NEW_ROOT --asset-work ADMITTED_BSR_MDX_ROOT --acquisition-path SCOPED_ACQUISITION_JSON
```

Root's workflow uses unchanged cascade_runner.py assets and case-scoped fixture.py
acquire. Run the entire measurement in ONE existing FULLCHAIN900 /3072-MiB process
tree /CPU2 /floor256/minimum-launch1536 guard. The same original started value covers
fixture construction, conditioning, both model calls, saving, scoring and terminal
proofs. No additional per-model deadline or split guard extends that budget.

The driver passes only original/input metadata to the raw API. After inference it
calls the exact original teacher.measure_named and variety_runner.screen against
ORIGINAL unconditioned five-group gold, support and unchanged CRITERIA.json. Every
positive group retains10dB raw SNR and1% outside-support bounds, combined zero
allocations retain1% actual ORIGINAL mixture energy, kick crossings retain10ms,
and kick improvement retains>=3dB over CURRENT RESTORED BSR drums when both kick and
nonkick are present. No metric gain/delay fit, new threshold or dropped failed check.

CONDITIONED-VARIETY-RESULT.json uses status measured, model_inference_calls
{bs_roformer:1,drumsep:1,hdemucs:0}, the original five metrics,
assessment.engineering_screen_pass, profile FULLCHAIN900, and false quality flags.
Execution and software-control success never establish engineering or professional
acceptance. The old failures remain immutable even if this trial improves them.

## Prospective validation and limits

Controls use toy PCM plus explicit software model/admission fixtures, never models
or recorded-media processing locally. They exercise peak/cap/antiphase/silence,
all-head inverse rounding, actual owned conditioned and restored handoff, original
MDX units, signed-zero crossswap/equal-byte owner replacement, shared-clock refusal,
real adapter session cleanup and result revocation. Driver controls use original
metrics/screen, retain the3dB condition, verify no GT argument reaches raw inference,
and reject cases outside V01/V03. They are prospective until executed on Ubicloud.

The complex-mask/RMSNorm BSR may already be approximately scale-equivariant; an
improvement is unproven. Boosting can amplify noise and change nonlinear/floating
point behavior. It preserves relative dynamics up to declared FLOAT32 rounding,
not semantic purity. Upstream sanitization, actual CPU/memory/deadline outcomes,
unknown training domains and unestablished commercial checkpoint rights remain.
No EQ, compressor, limiter, listening export, genre claim or production activation
is included. Existing author MIT notices remain with the reused published helpers;
trained-weight commercial permission is not asserted by this research trial.
