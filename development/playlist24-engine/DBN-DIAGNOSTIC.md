# Paired full-source decoder diagnostic

## Scope and admission

This is a development diagnostic for authorized private corpus orders 12 and 27. It never creates a renderer grid, renders audio, modifies the source/stems, calls a separation provider, changes the canonical rhythm worker, changes a default model, or grants musical acceptance. A complete result means that the bounded measurement ran, not that either decoder found the true musical grid.

The caller must use the existing supervised process-tree boundary with **600 seconds and 3,072 MiB per case**, covering recovery, normalization, one inference, both decoders, evidence, and cleanup. The internal monotonic clock shares the same 600-second allowance, including recovery and cleanup. Internal budget checks alone cannot interrupt a hung library call. Setup and the already authorized fixed-artifact admission happen outside the case. Each case requires the existing 3-GiB scratch headroom. No threshold is reduced.

The artifact must already be admitted with its fixed metadata, full ZIP SHA, CRC, and path checks. The independent 30-row original-source pin manifest binds the selected source bytes and SHA. Output must be a fresh directory outside that artifact. No credentials may be injected into the diagnostic process. It performs no network requests; an in-process IPv4/IPv6 socket connection guard also makes accidental library downloads fail. This guard is defense in depth, not an operating-system network sandbox.

## Input and inference identity

Recovery and normalization reuse the existing reviewed `launch.py`, `normalize.py`, and `batch_render.py` helpers. Every normalized file is checked against its saved identity before work and again afterward. The whole native source clock is independently checked: stereo 44,100 Hz, exact common frame count, and at most 600 seconds. No source crop, padding, gain change, or model-specific silent-tail removal is introduced by this diagnostic.

The waveform passed to `Audio2Frames` uses **the same full canonical `djai.audio.load_audio` FFmpeg mono 22,050-Hz path as the current rhythm worker**. That waveform's float32 PCM SHA and exact length are recorded separately from the native source authority. Both come from this invocation. The diagnostic does not claim that these newly computed logits equal a previous run's exact posterior.

The installed final0 checkpoint is resolved by `installed_model(profile='final0')`, opened by its verified absolute local path, and used once with CPU float32 inference. Checkpoint, manifest, canonical audio/models source, and the invoked development helpers are read back and compared after decoding. Neural estimator buffers are released before the sequential DBN meter search. No model installation or short-name/URL checkpoint fallback is intentionally used; any accidental connection fails inside the guard.

`RAW-LOGITS.npy` contains the unaltered beat and downbeat float32 arrays, shape `(2,T)`, at 50 frames/second with time origin zero. It is saved exclusively and read back for exact dtype, shape, and values before either decoder. `POSTERIOR.json` binds its saved-file identity, raw-float32-logits digest, native clock, source identity, checkpoint, dependency code, and source provenance. Any nominal model frames beyond native EOF remain in the raw file and are counted explicitly. Decoders consume that full raw posterior; only their returned event lists are filtered to native EOF, with discarded counts retained.

## Two separate hypotheses

1. **Minimal:** the pinned official BeatThis 1.1.0 `Postprocessor(type='minimal', fps=50)` runs on the same retained raw logits. Its downbeat snapping and deduplication remain upstream behavior.
2. **DBN:** convert raw logits by the same mathematical sigmoid/epsilon/multiclass conversion described in BeatThis's pinned postprocessor, then call the code-only `madmom_infer.features.downbeats.DBNDownBeatTrackingProcessor`. Fixed settings: meters `[3,4]`, 55-215 BPM, 50 fps, transition lambda 100, observation lambda 16, activation threshold 0.05, correction enabled, one sequential meter worker, and soft-optional exact Numba Viterbi acceleration. No madmom RNN is instantiated and no madmom pretrained weights are used.

`MINIMAL-HYPOTHESIS.json` and `DBN-HYPOTHESIS.json` are separate typed hypotheses. DBN parameters and actual Numba telemetry are retained. The implementation may fall back to NumPy under its documented compile/import conditions; requested acceleration is not asserted successful acceleration or measured performance. All source code is pinned and read back before and after work.

The DBN enforces meter and tempo constraints. More regular spacing, a forced four-beat histogram, or more donor candidates cannot independently establish correct meter, cue phase, actual downbeat location, lyrics, or production quality. In particular, case 27 previously showed substantial 3/6 ambiguity; limiting the decoder to 3/4 does not resolve that ambiguity as a fact.

## Diagnostic comparisons and limits

Each hypothesis reports beat interval summaries and counts of decoded beats between successive decoded downbeats. Raw support reports uncalibrated sigmoid values, maxima in a seven-frame neighborhood, and distances to positive raw-logit local maxima. The source drums are streamed in exact native 10-ms blocks; positive RMS-rise local maxima provide a descriptive attack-distance summary. Hats, snares, syncopation, separation leakage, rests, and quiet attacks can all make that summary misleading. It is neither an independent neural model nor a downbeat oracle.

`DECODER-DISAGREEMENT.json` reports bidirectional nearest-event distances and counts within 70 ms. These are not one-to-one matching, recall, precision, calibrated confidence, or an accuracy gate. No numerical musical acceptance threshold is attached to any summary.

A useful next decision requires examining raw support, disagreement, drum attacks, plausible meter and phrase behavior together. A source12/27 grid becomes a renderer candidate only through a separately reviewed policy and fresh actual workflow; this diagnostic does not activate one.

## Dependency and license boundary

Install only in the cloud's existing reviewed CPU environment, before credential-free guarded cases:

```text
python -m pip install --no-deps "madmom-infer @ git+https://github.com/openmirlab/madmom-infer.git@bffead9be61857fd44b2e0d3a2510d9d94c8f2d2"
```

The existing canonical project environment supplies NumPy 2.2.6, SciPy 1.15.3, Numba 0.68.0, llvmlite 0.50.0, Torch 2.8.0 and Torchaudio 2.8.0; BeatThis remains 1.1.0. The no-dependencies install prevents replacement of those packages. Do not install the optional project `structure` extra: it requests a different madmom-infer version. This command is a pinned dependency requirement, not authorization for unrelated upgrades. `DBN-DEPENDENCY.json` records the exact commit, six critical source-file hashes, source license identity, and runtime version-reporting contract. The commit is the package-source authority; received TLS file hashes are not represented as publisher signatures. Runtime `direct_url.json` must identify this exact Git repository and commit. Transitive versions are recorded at runtime; this packet does not claim a complete independently locked environment.

The [madmom-infer source license](https://raw.githubusercontent.com/openmirlab/madmom-infer/bffead9be61857fd44b2e0d3a2510d9d94c8f2d2/LICENSE) is BSD-2-Clause. Retain its notices with the installed distribution and any redistribution. Its license expressly separates original madmom pretrained weights under noncommercial terms. This diagnostic uses none of those weights or convenience RNN pipelines. [BeatThis source](https://github.com/CPJKU/beat_this/tree/ad7974846029835307ba19a3d5cefbf40b243041) is MIT and already installed/pinned separately. The [BeatThis paper](https://arxiv.org/pdf/2407.21658) discusses the limits of strong DBN meter/tempo assumptions. No third-party implementation bodies are vendored into this packet.

## Interface and outputs

```text
python development/playlist24-engine/diagnose_dbn.py --artifact-root ADMITTED --expected-sources PINNED --work-root FRESH --order 12
```

API: `diagnose_case(artifact_root, expected_sources, work_root, *, order)`; only orders 12 and 27. Pure reporting seams: `joint_activations`, `event_support`, `hypothesis`, `disagreement`. A successful run writes `DIAGNOSTIC-RESULT.json` with `status=paired_decoder_diagnostic_complete`, one inference, the two hypothesis identities and disagreement identity, and explicit false musical/professional qualification. Failures retain a closed phase and exception type without copying provider data, paths, URLs, secrets, or arbitrary exception strings. Evidence already saved remains available on downstream failure.

Finally, the existing allowlisted cleanup removes replayable common/render PCM scratch only. Original saved stems, raw logits, and diagnostic reports remain. Cleanup failure or a shared deadline failure refuses the case. No successful diagnostic status overrides an unsupported production grid or failed renderer.

## Verification state

This packet was prepared using source-only AST, JSON, byte-identity, and whitespace checks. No local target import, test, inference, audio decoding, installation, model download, or cloud job was run. Independent controls and exact source review are required before the root publishes and decides a bounded cloud trial.
