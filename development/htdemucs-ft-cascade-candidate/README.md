# Official four-target HTDemucs-FT to MDX: fixed reference comparison

This is an inactive research candidate based directly on `0d4bae0be29d1ee0a05ecb98d6487d1db41b591f`. The application121, permanent test134, historical comparisons and all original five-group criteria remain unchanged. No local application/test/audio/model execution has occurred. A source review or successful resource guard cannot establish clean instruments.

## One model-family comparison

Use the official `facebookresearch/demucs` source at `e976d93ecc3865e5757426930257e200846a520a`, checked out to `.runtime/htdemucs-ft-upstream`. Admit all four official `htdemucs_ft` checkpoints in bag order: drums `f7e0c4bc-ba3fe64a.th`, bass `d12395a8-e57c48e6.th`, other `92cfc3b6-ef3bcb9c.th`, vocals `04573f0d-f3cf25b2.th`. Each is84,141,271 bytes. `SOURCE.json` records the official HTTP MD5 and filename SHA256-prefix witnesses. Download each once, verify those three independent declared fields, and freeze the actual full SHA256 and original physical owner in `FT-ASSET-ADMISSION.json` before any tensor loading. These full digests are local observations, not invented publisher SHA256 checksums.

The official bag is a four-by-four one-hot selection. Process models sequentially; select only the drums head from its drums-finetuned model, bass from bass-finetuned, other from other-finetuned and vocals from vocals-finetuned. Four whole-source passes are declared; each pass internally uses the trained segment windows. Release each model/checkpoint state before the next, and all FT models before constructing MDX. This is not a two-model subset falsely claiming the complete bag.

Safe loading uses the canonical reviewed globals-name allowlist, with the original pinned official `demucs.htdemucs.HTDemucs` class instead of the canonical `demucs_infer` class alias. It uses explicit `weights_only=True,mmap=True`, exact package keys/class/source order/44100stereo and strict tensor state. New globals, quantization, unknown package schemas or incompatible safe loading refuse. No unrestricted pickle, patching installed modules, automatic downloads at inference, remote API or fallback model is allowed. All tracked author Python sources, original bag metadata and actual imported module origins are checked before/after processing. Model code is imported from the pinned checkout rather than copied.

## Frozen CPU recipe and actual PCM

Keep FP32/CPU2, deterministic `shifts=0`, overlap0.25, actual unchanged trained `model.segment` (require0<segment<=7.8s) and canonical `htdemucs_worker.stream_predictions` triangular overlap/add plus centered-tail semantics. Reuse unchanged `mono_statistics` on the complete saved original. Normalize by its shared mono mean and unbiased standard deviation plus1e-8; save/retain the actual FLOAT32 normalized input. Restore the same scale and mean to each selected target. There is no independent stem normalization, clipping, EQ, compressor or fitted gain/delay/permutation.

These deliberate choices differ from official default random-shift1 and its full-tensor float32 reduction; the receipt declares that difference. Official old requirements specify torchaudio<2.1; this comparison keeps the established Torch/torchaudio2.8 CPU environment as an explicit compatibility trial, not an assertion of prior support. Do not install the old requirements wholesale or silently downgrade. Dependencies are separately pinned in `SOURCE.json`.

Save/read back the four restored broad FLOAT32 files on the original44100Hz stereo/frame0 clock. The exact owned saved FT drums and decoded PCM digest pass to the existing unchanged MDX loader/session/adapter (batch1, overlap4). The adapter also receives the original canonical mixture for additive residual construction. Six drum heads, five requested groups and two explicit residuals are retained. Residuals can contain any source; they are never labeled clean bass or accompaniment. No BSR, SCNet or torchaudio HDEMUCS_HIGH inference occurs.

## Fixed cases, scores and total profile

Only V03 and V04 are measured, using the unchanged case-scoped acquisition and `fixture.build_fixture`. The raw inference function accepts only original PCM/native identity/physical owner, model admission, work root and original start; it accepts no gold references, support intervals or pass flags. Gold is used after inference by unchanged `teacher.measure_named` and `variety_runner.screen`, with the original `CRITERIA.json` held before any model call.

The same applicable criteria remain: every positive group raw SNR>=10dB and off-support energy<=1% of its reference; combined zero-target output energy<=1% of actual mixture; every kick attack crossing within10ms; and, when both kick and nonkick references are present, final kick improvement>=3dB over the CURRENT FT drums-as-kick proxy. Proxy and explicit residuals remain diagnostics. No thresholds may be removed or tuned after an observed failure.

One named **FT4CHAIN900** profile contains fixture construction, all four FT passes, MDX, saves, scoring and final owner/source/deadline verification:900seconds total,3072MiB process tree,CPU2,256MiB floor,1536MiB launch minimum. It is a new full-chain profile, not original600-second qualification. Time and memory remain unverified until the actual guard. No stage split hides a total failure.

```sh
python development/htdemucs-ft-cascade-candidate/ft_runner.py --mode assets --work-root "$ASSET_ROOT"
python development/htdemucs-ft-cascade-candidate/ft_runner.py --mode measure --work-root "$NEW_CASE_ROOT" --case V03 --asset-work "$ASSET_ROOT" --acquisition-path "$CASE_ACQUISITION"
```

Results: `FT-CASCADE-RESULT.json`, `status=measured`, model calls `{htdemucs_ft:4,drumsep:1,bs_roformer:0,scnet:0,hdemucs_high:0}`, original five metrics/proxy/assessment and false quality-acceptance flag. A failing engineering assessment remains a failure even when execution completes. Metadata records fresh source/raw/reference/normalized/restored/MDX origin and current physical proofs. Finality failure removes only the still-owned completion JSON, preserving diagnostic originals.

## Prospective software controls and rights

Twenty-six source-counted controls cover each one-hot head/shared affine inverse, invalid geometry/nonfinite/restoration, exact safe schema and quantization refusals, typed Fraction metadata, exact7.8s Fraction acceptance and greater-than-bound refusal, three checksum gates, real canonical OLA/tail with variable23-frame software predictions, sequential model release, unchanged original deadline, early case refusal and frozen criterion membership. Their tensor seam is explicitly synthetic; these tests need no weights or Torch installation and cannot claim learned separation quality. They are unexecuted locally. Root owns the actual source/guard/workflow/publication and cloud run after independent review.

Official Demucs code is MIT. The maintainer's scientific-purpose weights statement predates HT FT; no asset-specific later commercial grant was established. MDX weight commercial terms are likewise unestablished. This is research-only evidence, not product/commercial activation or a promise that another model will repair the observed failure.


## Actual package-schema compatibility correction

Original trial38675159000 refused before any learned forward. The restricted metadata-only probe38676414890 at02c9230d inspected ALL4 original packages: exact six keys `klass,args,kwargs,state,training_args,metrics`; `metrics` is a built-in tuple. The expected official class, empty positional tuple, dictionary kwargs/training metadata,533/533 tensor state and nonquantized shape passed. SOURCE.json binds the actual report/source/run/independent review and locally observed checkpoint hashes. These hashes are actual file witnesses, not newly claimed publisher fullSHA checksums.

This successor requires exactly those SIX keys and `type(metrics) is tuple`; missingmetrics, othermetrics types and any additional field refuse. The tuple's contents are never inspected, iterated, serialized, used for scoring or passed to the constructor. Nested metrics schema is UNKNOWN and unnecessary. All original globals/class/args/kwargs/training/state safety checks, weights_only/mmap/strictload, models/math/chunks/normalization/native proofs/criteria/resource profile remain unchanged. Admission records keynames, literal unusedtuple type and nonconsumption, never tuple values. Two additional prospective controls test ignored opaque metrics and strict missing/type/unknown-field refusal; combined original102 plus26 is128. They are unexecuted locally. This corrects a witnessed loading-schema incompatibility, not a separation-quality failure or a claim of future success.
