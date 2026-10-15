# Fixed SW six-stem bass probe

This inactive auxiliary experiment measures one alternative learned bass output
on the four known V01/V03/V04/V06 fixtures. It changes no application, permanent
test, original provider, source recording, gold, support or acceptance threshold.
It is not a production selection or evidence that this model is stronger.

## Model, code and rights

The public enerjazzer mirror revision
`a443a2985534b3bc815ef54a5d446c6a0390f974` supplies exactly:

- `BS-Rofo-SW-Fixed.ckpt`: 699,412,152 bytes;
  SHA256 `24e7d35ee9c64415673d3fd33e06a67cac2c103c5df6267ba1576459c775916e`.
- `BS-Rofo-SW-Fixed.yaml`: 4,613 bytes;
  SHA256 `f9fada9f94e5ba2d2e4600196299459294bc5f532b314c209cc156ac63e4329b`.

These are the [openmirlab registry](https://github.com/openmirlab/bs-roformer-infer/blob/main/src/bs_roformer/config/checkpoints.toml)
declared hashes, not independently obtained model-author checksums. The registry
labels the weights' licence **unknown** and records unavailable trainer provenance.
Commercial weight rights are not established. No default activation, user audio
delivery, learned-quality claim or published benchmark claim follows from access
to a mirror or a successful job.

Use the already inspected MSST revision
`5a3e16d1f7e6ac489bddbeb25069595527e170ce`, its existing `BSRoformer` class and
unchanged `utils.model_utils.demix` overlap-add kernel. Its clean Git inventory,
active model/kernel source hashes and actual imported symbol origins are checked
before and after inference. Every paired YAML model key exists in the inspected
constructor signature; actual strict checkpoint compatibility remains unmeasured.
No package/model/DSP import or local functional test was used to establish this
source-level compatibility.

## One fixed inference recipe

The original saved 44,100 Hz stereo FLOAT32 mixture is bound by file ownership,
PCM and native geometry. No new input conditioning is applied. The paired model
has dimension256/depth12/stereo/six heads in this exact order:
**bass, drums, other, vocals, guitar, piano**. Chunk588800, inference batch1,
overlap2 and normalizeFalse remain as published. Original flash-attention flag
True selects the existing Torch CPU SDPA route; no GPU/flash-attn install is used.
Only training.use_amp is changed to False for the declared CPU FP32 execution.
There is no TTA, compilation, shift, gain/delay fitting, EQ, residual selection or
head substitution. The model has one complete stream pass per fixture; its
internal chunk calls are not six separate model passes.

The config uses a SafeLoader with only the inert tuple tag added. Actual model
loading requires a ZIP checkpoint suitable for mmap and calls Torch with
`weights_only=True`, `mmap=True`, `map_location='cpu'`. A raw state dict or the
existing state_dict/model_state_dict wrapper is accepted only when the resulting
state is a complete, finite Tensor-only namespace with exact expected shape and
dtype. Strict assign-load and CPU FP32 parameters are required. Any unsafe-global,
schema, constructor, source, memory or geometry error refuses; there is no pickle,
partial-weight or alternative-checkpoint fallback. Model ownership is released
in success and failure paths.

The unchanged author kernel performs terminal `np.nan_to_num`. Returned finite
PCM therefore **does not prove absence of internal nonfinite sanitization**.
This inherited limitation is explicit in the raw seal and final report.

## Evidence and unchanged screen

Save all six returned native FLOAT32 heads and their pre-file PCM hashes. Verify
that each saved FLOAT WAV has exactly that PCM. Seal every head, full paired
recipe, source and asset provenance in `SW-SIX-RAW-SEALED.json` before any metric
call. The raw inference API accepts no case, gold, support, grade or head-choice
inputs. Afterwards, score **bass index0 only** against unchanged bass gold and
support using the existing teacher. Every other head remains an ungraded raw
prediction. No drums/kick, complete five-group or additive reconstruction claim
is made by this bass probe.

Exact original mixture/gold/support/source/native fixture identities must match
the four retained fixtures. This is a different model: FT output PCM and metrics
are not required or claimed to reproduce. Historical FT failures V01 and V04
remain recorded. Known V03/V06 FT passes are context, not predicted SW outcomes.
No case is unseen and no parameter was chosen from this probe's results.

The positive bass screen remains SNR at least10dB and outside-support energy at
most1% of reference. Zero-reference bass must allocate at most1% of the actual
saved mixture energy. All unfitted metric/event fields are retained, including
attack/envelope diagnostics. Technical execution and raw publication are distinct
from `assessment.bass_engineering_screen_pass`; a quality failure must not be
turned into a missing measurement or erased by a retry.

Input/gold/support memory, all six head memories, saved assets/reports/files and
source inventories are checked across owned terminal publication. A post-write
failure revokes only this owned completion, preserving the raw failure evidence.

## Separate resource profile and prospective checks

Declare **SW_SIX_BASS900_4096** before the first measurement: whole process-tree
900 seconds,4,096 MiB RSS,256 MiB running floor,1,536 MiB minimum launch, CPU2.
Root's separately reviewed guard must wrap the entire new measurement. The
callback deadline is supplementary and does not contain descendants or enforce
RSS. Asset setup and software controls retain the **original600s/3,072MiB** guard.
Original supervisors and old comparison limits are not modified. The new larger
profile is not an original600 pass, and feasible peak memory/time is unproven.

CLI: `runner.py --mode assets --work-root NEW`; then `runner.py --mode measure
--work-root NEW --case V01|V03|V04|V06 --asset-work ADMITTED --acquisition-path
SCOPED_JSON`. Asset output is `SW-SIX-ASSET-ADMISSION.json`. Measurement output
is `SW-SIX-BASS-RESULT.json`, status measured, with separate source/asset/raw seal,
all six output records, original fixture identity, bass metric and assessment.

Sixteen new plain controls plus original teacher17/fixture15 give **48** expected
source cases. They test safe config/state admission, exact ordered native heads,
CPU/weights-only/mmap/strict-load requests, original input forwarded unchanged,
model release, total-clock refusal, asset drift, full connected six-head seal
before scoring, original zero-target failure, changed fixture support, nonbass
head/gold memory mutation and owned completion revocation. Controlled fake model
and admission seams are explicitly synthetic; no model weights run in software
controls. All controls and actual learned outcomes are unexecuted at source
freeze. Root owns publication and any one bounded Ubicloud run after independent
review. No source author dispatch or automatic retry is permitted.
