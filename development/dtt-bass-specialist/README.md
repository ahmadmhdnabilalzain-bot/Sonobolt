# One fixed DTTNet bass specialist candidate

This is an inactive six-case research candidate, parent `0e00f66bbe4535a97b37802ef5295d48ffaf69f3`. It tests whether a separately trained bass target can address the measured SW/FT bass-versus-drums allocation errors. The earlier metadata review established a reproducible public pair, **not** an accuracy or resource advantage. No default, canonical separation, cue or intro pipeline is changed.

## Exact model and source

- MSST revision `5a3e16d1f7e6ac489bddbeb25069595527e170ce`, checkout `.runtime/dtt-upstream`.
- Actual imported `models.DTTNet.DPTDFNet(config)` and unchanged `utils.model_utils.demix(..., 'dttnet')`. No model or overlap-add implementation is copied into this candidate.
- Publisher release `v1.0.22`: `dttnet_bassg32_ep2935_fix.ckpt`, 16,906,251 bytes, SHA256 `962f69c09a7eaae92a2aa2c85430ac0f38d3765a240de6fe80b2994a9d9d4c09`; paired YAML 1,330 bytes, SHA256 `894aaab1822b52095b273156f25afb6aed19af93392f1154263a18e22fa4cfd9`.
- These are publisher-declared digests retained from official release metadata. Every acquired byte must be checked before loading; no checkpoint has been downloaded or inspected locally for this proposal.
- The paired config lists training instruments bass/other but `target_instrument=bass`; the published selector constructs exactly **one bass head**. No complementary other stem is fabricated.
- MSST code is MIT; original DTTNet author code is Apache-2.0. An explicit checkpoint commercial license and training-data manifest remain unestablished. This is not a production-rights claim.

The full source, exact Git blobs, imported class/kernel origin, checkpoint/config owners, and input/output file identities are checked before and after inference/publication. The model loader uses only CPU `torch.load(weights_only=True, mmap=True)`, a tensor-only state under the documented raw/state_dict/model_state_dict schema, exact namespace/shape/dtype/finite checks and strict assignment. There is no unsafe-pickle, custom-global, prefix-rewrite, partial-state or alternate-checkpoint fallback. Unsupported actual containers refuse rather than being guessed compatible.

## One predeclared recipe and budget

Published chunk **261,120 frames**, batch **8**, overlap **4** and author overlap-add are unchanged. Step is 65,280, fade 26,112, outer border 195,840; reflect/constant edge handling and native trim remain in the exact author kernel. CPU adaptations are explicit: device CPU, parameters FP32, two Torch/BLAS threads, and `training.use_amp=False`. No lower-batch fallback, compile, shifts, TTA, level conditioning, fitted gain, latency, EQ, residual or provider selection is applied. `inference.normalize` is absent and effectively disabled; no external normalization is introduced. DTT's trained BatchNorm and internal STFT remain part of the original architecture.

The published STFT uses n_fft6144 and dim_f864; its inverse zero-pads omitted higher bins (roughly above6.2kHz). This is an important inherited harmonic-band limitation, not an external EQ improvement or a claim of full-band recovery. Full-band original-unit reference metrics must expose any error. The inherited author kernel also calls nan_to_num; finite saved outputs do not prove that internal nonfinite values never occurred.

Every complete assets or measurement request remains under the original **600 seconds / 3072 MiB / CPU2 / available floor256 MiB / launch minimum1536 MiB** guard. The raw API carries the original caller monotonic start through admission, source checks, loading, inference, saving and publication. CPU time/peak fit and safe checkpoint schema are unmeasured; small checkpoint bytes do not establish memory fit.

## Interfaces

```text
runner.py --mode assets --work-root NEW_ASSET_DIRECTORY
runner.py --mode measure --work-root NEW_CASE_DIRECTORY --case V01|V03|V04|V06|ORION|WEB_CRAWLER --asset-work ADMITTED_ASSETS --acquisition-path EXACT_JSON
```

Assets emits `DTT-ASSET-ADMISSION.json`. Measure emits `DTT-BASS-RESULT.json` with status measured, fixed_denominator6, original native/recipe identity, raw-seal hash, raw bass metric, explicit off-support applicability, previous FT/SW outcomes and `assessment.bass_engineering_screen_pass`. Model calls are `{dttnet_bass:1, FT:0, SW6:0, BSR:0, MDX:0}`. A measured quality failure remains a measured result; the workflow must fail its quality gate rather than drop the case.

Reusable input-only API:

```text
run_inference(original, *, input_record, input_proof, admitted, work_root, started)
```

`original` is the actual saved finite FLOAT32 stereo native44100 input, with a positive variable frame count. Input source/file/physical/decoded-PCM association is re-read by the unchanged native binder. No gold/reference/support/case/grade is accepted by this API. Return keys are `outputs` (bass only), `records`, `provenance`, `raw_seal`, `source`, `original_proofs`, and `memory_check`. No resampling, trim/stretch, gain or clock offset is inserted. All saved bass bytes are checked against the unsaved returned FLOAT32 PCM before `DTT-BASS-RAW-SEALED.json` is published; original memory, raw memory, owners, assets and source are re-proved at terminal publication.

## Fixed six cases and original assessment

The denominator is fixed before execution: **V01,V03,V04,V06,ORION,WEB_CRAWLER**. The four original recorded-source constructions use the unchanged scoped variety acquisition/build helper. The two coherent public CC0 previews use the unchanged coherent acquisition/build helper. Every original media byte/native PCM/frame mapping/gain/schedule/support/reference-energy identity is bound in SOURCE.json and must replay exactly. There are no substitutions, remixes, trained-model baseline replays or chosen-case omissions. GT must exist to construct these controlled mixtures, but it is never passed to raw inference; no numeric reference scoring occurs before the owned raw output seal.

The frozen original bass assessment retains:

- Positive-reference unfitted native reconstruction SNR >=10dB.
- Zero-reference allocation <=1% of the actual saved mixture energy.
- Positive-reference off-support allocation <=1% of reference energy **where actual reference-absent frames exist**.

Full-support or zero-reference off-support is explicitly inapplicable with passed=null, never counted as a passed bleed test. Previous FT/SW measurements and known failures remain visible; they do not choose the candidate or tune its parameters. A bass-only applicable screen cannot establish clean drums, full five-group separation, professional listening quality, general music performance or commercial readiness.

## Prospective software controls

Twenty plain controls cover exact config/CPU-only override, malformed config, native variable-length single-head shape, tensor-only namespace/shape/dtype/finite state, real loader requests through explicit synthetic modules, no unsafe fallback, import origin, deadline boundary, exact input handoff/kernel cleanup, owned same-geometry foreign-source refusal, raw-seal-before-score, raw/gold/source mutation, fixed fixture support, and both real/nonvacuous assessment denominators. Synthetic learned-boundary doubles are marked as such; no test pretends to execute weights.

Future Ubicloud command (original guard; **not executed locally**):

```text
python -B scripts/run_guarded_check.py --minimum-launch-mib 1536 -- python -m pytest -q --import-mode=importlib -o addopts='' development/kit-stem-separation-candidate/test_teacher.py development/stem-variety-candidate/test_fixture.py development/coherent-cc0-preview-candidate/test_fixture.py development/dtt-bass-specialist/test_runner.py --junitxml=verification/dtt-bass-tests.xml
```

Root may add broader unchanged controls to the source job. Source/test code has only been parsed/read locally; no target imports, tests, DSP, media/weight GET, installation, inference, publication, dispatch or merge was performed by the author.
