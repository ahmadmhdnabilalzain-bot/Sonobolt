# Controlled SCNet → unchanged DrumSep trial

Inactive auxiliary research candidate, direct parent `f815cd2ab9caad39714c1fc13ffd6befdeebee56`. It leaves all previous comparisons, canonical source and tests unchanged. This is the second bounded front-end candidate; no model shopping, tuning or stronger-than-BSR claim is inferred from a filename or published benchmark.

## Exact source and assets

Use ZFTurbo/Music-Source-Separation-Training at `5a3e16d1f7e6ac489bddbeb25069595527e170ce`, cloned at `.runtime/scnet-upstream`. `inventory()` checks the entire tracked `models/scnet` directory, `utils/model_utils.py` and LICENSE against pinned Git bytes before/after execution, with clean checkout and actual imported `SCNet`/`demix` file origins. SCNet is constructed directly from the author class; no new inference wrapper or custom separator is installed.

The paired v1.0.15 checkpoint `model_scnet_ep_36_sdr_10.0891.ckpt` is214063778 bytes, SHA256 `ac25975f0f5704f3d1a3c3c251505b7a0f417a22eafe82773440ee4f7e14b74f`. Paired config `config_musdb18_scnet_xl_more_wide_v5.yaml` is5906 bytes, SHA256 `54ddcb8aeeae85c8d0e148741e7d87b0fbd38bd21cffa5d59ba124fe1e672f40`. Both digests were provided by the official GitHub release API and checked against the retrieved configuration bytes. Only model/config acquisition occurs on Ubicloud; no model has been acquired by source authoring.

The original recipe remains four named drums/bass/other/vocals,44100-Hz stereo, chunk485100, overlap4, dimensions4/64/128/256, eight dual-path layers and trained STFT normalization=True. Training and inference waveform normalization remain False. Only explicit CPU/FP32, inference batch1 and noAMP overrides apply. No added filtering, waveform normalization, per-stem rescaling, TTA, fitted gain/latency or permutation. Tuple-safe YAML admits only the paired config's tuple tag, not arbitrary Python objects.

Original trained MDX six-head model/config/revision remain identical, with restricted `torch.load(weights_only=True,mmap=True,map_location=cpu)` and strict tensor-state loading for both models. No arbitrary-pickle fallback. Code is MIT; preserve author source LICENSE and original SCNet attribution. No checkpoint-specific commercial grant is established, so this remains research-only. Published training-data scores are not current-fixture or professional-quality evidence.

## One complete measurement

```
python -B development/scnet-cascade-candidate/scnet_runner.py --mode assets --work-root PATH
python -B development/kit-stem-separation-candidate/teacher.py --mode sources --work-root PATH
python -B development/scnet-cascade-candidate/scnet_runner.py --mode measure --work-root PATH
```

Root wraps the final command ONCE in the existing named `FULLCHAIN900` guard: total900 seconds,3072MiB,CPU2,floor256,min-launch1536. Setup acquisition guards confer no extra inference allowance. The same monotonic start covers admission, fixture construction, SCNet, release/gc, MDX, scoring, saves and final proof checks. CPU time/memory fit is unknown until measured; no chunk/config/budget change hides failure. Earlier600-second profiles remain unchanged.

The original teacher constructor and four raw/native/protocol pins build the same30-second saved mixture and kick/snare/bass truth before models. Whole prior WAV/PCM equality is unverified; current complete file/PCM hashes and original owners are retained. The same author demix runs one logical SCNet separation, then its model/state/predictions are released before constructing MDX. Multiple internal author chunks remain one logical call.

Raw SCNet drums are saved/read back, frozen by original current owner plus file and decoded PCM hash, and passed unchanged to the existing handoff/session/adapter code. That retained library has legacy BSR wording in an error message; its successful metadata is model-neutral. This candidate's source, admission, broad-stage receipt and final `mdx_input.origin` explicitly identify SCNet. No BSR/HDEMUCS model or receipt is manufactured. Logical calls: SCNet1,DrumSep1,BSR0,HDEMUCS0.

Result: `SCNET-CASCADE-RESULT.json`, status measured, quality_acceptance_claimed=False, complete source/assets/native input/reference/SCNet-drums ownership, raw output identities, seven named metrics and explicit profile. Store all six drum heads, five groups and two separate residuals, validating additive reconstruction. Residuals may contain any instrument and never become clean ground truth. No mastered/listening export; raw FLOAT peaks may exceed full scale.

## Seven criteria frozen before measurement

Final kick: raw SNR≥10dB; improvement≥3dB over THIS run's SCNet-drums-as-kick proxy; absent-region energy≤1% of reference kick energy; all12 declared attack crossings present and within10ms. Bass: SNR≥10dB and absent-region energy≤1% of reference bass energy. Combined empty vocals+other energy≤1% actual saved mixture energy. Do not drop a criterion after observing a failure. Scoring uses the unchanged unshifted/unscaled teacher metric; snare and combined-drums results remain diagnostics. Kick tail windows overlap subsequent attacks and do not establish isolated-decay quality.

Three prospective controls cover CPU recipe preservation, exact full-band SCNet handoff with sequential model/session release and adverse input/failure, and true named metrics versus the current SCNet proxy. They execute only on Ubicloud; source/AST checks are not actual passes. Upstream nonfinite sanitization, recorded source noise, natural-song transfer, weight rights and professional listening remain explicit limits.
