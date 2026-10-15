# Demixed Beat Transformer diagnostic: full tracks 12 and 17

This is an isolated development experiment. It produces raw model outputs, a threshold-only event hypothesis and vocal-cue diagnostics. It exports no audio and activates no renderer or default grid policy. A diagnostic finishing successfully establishes neither musical accuracy nor acceptance of an intro/outro.

## Publisher source and checkpoint

The MIT publisher repository is [Beat Transformer](https://github.com/zhaojw1998/Beat-Transformer/tree/063667fc9e4e11507f9d76dc1154d9db953a85eb), fixed at commit `063667fc9e4e11507f9d76dc1154d9db953a85eb`. The two vendored architecture files keep their complete publisher ASTs. Only trailing spaces, line endings and excess EOF whitespace were normalized. `DEMIXED-SOURCE.json` records both original and vendored identities, and the complete MIT license is retained. The published head6 key reuse bug remains because the checkpoint was trained with it.

The actual Git-tree path is **`checkpoint/fold_0_trf_param.pt`**, singular. The publisher test script spells a different local directory; that script is not download authority. The pinned Git-tree object has **37,235,863 bytes** and Git blob SHA-1 **`51a63b49cddfd4b295982cb6d6c80454754725a0`**. There is no claimed publisher SHA-256. The explicit cloud installer fetches only the immutable raw GitHub URL, accepts no redirect, uses no credentials or retries, enforces the exact byte count and Git blob identity, then records the observed SHA-256. This is a fixed artifact acquisition, not a package/model registry integration.

Loading requires `torch.load(..., map_location='cpu', weights_only=True)`. There is no unsafe fallback or allowlisted arbitrary class. The outer checkpoint must have exact type dict or collections.OrderedDict; subclasses and arbitrary Mapping implementations are refused. Its state_dict must have exact type dict or collections.OrderedDict and contain finite tensors, and the original architecture receives a strict state-dictionary load. Execution uses CPU float32, eval mode and inference_mode. It calls `forward()`, **never `inference()`**, which would construct cumulative square attention matrices. The auxiliary tempo output is discarded.

## Preprocessing authority and limits

The publisher's [preprocessing/demixing.py](https://github.com/zhaojw1998/Beat-Transformer/blob/063667fc9e4e11507f9d76dc1154d9db953a85eb/preprocessing/demixing.py) applies mel filtering to the magnitude squared of the **complex stereo mean** of each separated STFT. Its released body also has an `out={}` / `out.append(...)` inconsistency, so this diagnostic does not claim it reran that file or recovered the exact training dataset.

The independently read primary comparator is Spleeter v2.3.0, commit `e65ece883f429ca228f500a21e1d532ea1c3023e`, [separator._stft](https://github.com/deezer/spleeter/blob/e65ece883f429ca228f500a21e1d532ea1c3023e/spleeter/separator.py) and its [5stems configuration](https://github.com/deezer/spleeter/blob/e65ece883f429ca228f500a21e1d532ea1c3023e/spleeter/resources/5stems.json). The publisher did not pin its original Spleeter/librosa versions. This comparator is an explicit, inspected mathematical reproduction, not proof of the historical environment.

The feature steps are:

1. Preserve all seven saved native files, then use the existing whole-file normalizer. Each of source, vocals, drums, bass, piano, guitar and other must have identical 44,100 Hz stereo FLOAT geometry. Every complete normalized file has a byte identity and a streamed full-EOF float32 PCM hash. No crop, pad, time shift, gain or remix of the saved files is introduced by this diagnostic. Equal lengths are not semantic stem-alignment proof.
2. Use the Spleeter configuration's instrument order: **vocals, piano, drums, bass, other**. Our fifth input is explicitly **MVSEP other + guitar**, added without gain changes. The input separator and decomposition differ from Spleeter's training distribution. No separation-quality parity is claimed. Shared instrument layers and final averaging suggest instrument-order symmetry, but that is a source inference rather than an accuracy result.
3. For each input stream, reproduce the inspected `_stft`: prepend and append **4,096 zero samples**, use periodic Hann, FFT 4,096, hop 1,024, `center=False`, no amplitude scaling. This is not ordinary 2,048-sample centered padding. Bounded frame chunks read exactly their required source ranges. No decoded full-song stereo buffer or full-song complex STFT is allocated.
4. Compute the complex left/right mean, then absolute value squared; apply a Slaney-normalized, non-HTK 128-band mel bank at 44,100 Hz, 30-11,000 Hz. Float64 zero padding and arithmetic follow the inspected comparator; the mel bank is float32.
5. Measure each complete stem's power maximum before converting any window. Apply `power_to_db(ref=that_stem_full_track_max, amin=1e-10, top_db=80)`, then float32. This matches the test branch of the publisher's [spectrogram_dataset.py](https://github.com/zhaojw1998/Beat-Transformer/blob/063667fc9e4e11507f9d76dc1154d9db953a85eb/code/spectrogram_dataset.py). It does not normalize individual windows or share a maximum across stems. A completely silent stem has the same zero-dB relative result as the publisher formula; this is not proof of sound energy.

The feature count is `floor((native_frames+4096)/1024)+1`. The publisher quantizes annotations at `44100/1024` FPS without a visible padding-offset correction. Therefore outputs retain the **publisher activation clock `k*1024` native frames**. The distinct physical STFT window center is recorded as `k*1024-2048`. The diagnostic applies no automatic time correction. All padded-end logits remain in the retained arrays; only the event hypothesis excludes nominal output times at or beyond source EOF.

## Memory and inference windows

Power and dB features use owned NPY scratch files. They are removed after the case, while their identities and preprocessing report remain. Features are prepared over the full song before inference.

Each forward call contains at most a 1,024-frame output core plus 2,047 input frames of context on each side, clipped to the true feature-array boundaries. No synthetic mel frames are added at window boundaries. The source-derived maximum dependency radius is `4*(2**9-1)+3 = 2047` frames: nine dilated time-attention layers plus the temporal CNN. Instrument attention and normalization do not mix distant time frames. This covers the source-derived dependency; it does not assert bitwise equality with one full-song forward on every backend. Window-dependent global auxiliary tempo is discarded. The six controls test the wrapper's full-context indexing with an independent relative-dependency model, not the accuracy of learned weights.

The process uses the existing external **600-second / 3,072 MiB** guard, with the original launch/memory floor. A shared in-case clock covers restore, normalization, input hashing, features, all forward windows, cue comparison and final checks. CPU duration and peak memory of the learned model are unverified until guarded cloud execution. A deadline or memory refusal stays a failure.

## Event and cue diagnostics

The raw retained arrays are `RAW-LOGITS.npy` and `PROBABILITIES.npy`, shape `(feature_frames,2)` with beat/downbeat channels. Exact saved-array readback is checked. `POSTERIOR.json` binds the normalized source, checkpoint, architecture code and window intervals. Probabilities are uncalibrated estimates.

`PEAK-HYPOTHESIS.json` uses independent local maxima above 0.5. It enforces no tempo, meter, bar count or regular spacing. Each raw downbeat peak may associate with an existing actual beat peak within two feature frames; the complete association ledger retains raw and nearest peak indices and distances. An unsupported downbeat is omitted from the derived hypothesis, while its original probability remains untouched. This explicit quantization step is not independent phase evidence. No DBN or forced 3/4 spacing is used.

Both existing global and explicit local_observed grid checks receive that hypothesis without threshold changes. They may refuse it. The cue estimator receives the full unchanged vocal stem and emits detailed earlier-voice refusal evidence through the separately reviewed diagnostic callback; the same original refusal remains. Required dependency: the instrumented `runner.select_vocal_cue(..., diagnostic_sink=None)` from the separate diagnostics source packet. Neither this callback nor this pilot changes cue selection.

Optional `--reference-grid` accepts the exact retained old final0 GRID.json. It must match the freshly normalized source byte SHA, 44,100 Hz clock and strictly increasing in-range integer events with observed downbeats on beats. It is compared using the same current cue estimator and actual current vocal stem. No BeatThis inference is rerun. The old failed-run metadata is a reference hypothesis, never inherited acceptance.

## Cloud commands and explicit artifacts

Install dependencies from the project's existing pinned CPU stack, including torch 2.8 and librosa 0.11. No Spleeter/TensorFlow, provider client, madmom decoder or new separator is installed. The vendored architecture is loaded from this reviewed source tree. First run the six controls in `test_diagnose_demixed.py` under an existing guard.

One separate guarded acquisition, with no secret environment:

```sh
python -B development/playlist24-engine/diagnose_demixed.py --install-checkpoint "$RUNNER_TEMP/demixed-model/fold0.pt"
```

Then one guarded full-source diagnostic per order 12 and 17, using the admitted existing acquisition artifact, original-source pins and optional separately admitted reference compact:

```sh
python -B development/playlist24-engine/diagnose_demixed.py --artifact-root "$ACQUISITION_ROOT" --expected-sources "$EXPECTED_SOURCES" --order 12 --work-root "$CASE_ROOT" --checkpoint "$RUNNER_TEMP/demixed-model/fold0.pt" --reference-grid "$REFERENCE_GRID"
```

Neither GH_TOKEN, GITHUB_TOKEN nor MVSEP_API_KEY may be injected into a case. Acquisition is a separate fixed GitHub artifact admission step owned by the workflow. Model acquisition never uses those credentials.

Retain only these diagnostic leaves and the existing guard/cleanup/normalization evidence:

- `INPUTS.json`, `FEATURES.json`, `POSTERIOR.json`, `PEAK-HYPOTHESIS.json`.
- `DEMIXED-global-CUE.json`, `DEMIXED-local_observed-CUE.json`, `REFERENCE-CUE.json` when produced, and `CUE-COMPARISON.json`.
- `DEMIXED-RESULT.json`, `RAW-LOGITS.npy`, `PROBABILITIES.npy`.

No whole-case wildcard is appropriate. Private job/path manifests, normalized PCM, input recordings, model weights and feature scratch arrays are excluded. Case output status is either `demixed_diagnostic_complete` or `demixed_diagnostic_failed`. No acceptance flag becomes true. Unknown exception messages, local paths, tokens and URLs are not copied into failure metadata or console output.

## Cleanup after normal exit or external termination

The case finally calls the existing `batch_render.cleanup_owned_intermediates(case_root)` to remove its exact replayable normalized seven PCM paths and the existing generic replayable buffers, preserving native acquisition files and metadata. It then calls `diagnose_demixed.cleanup_scratch(case_root)`, whose only extension paths are **`feature-power.npy` and `features.npy` directly under the case root**. It rejects symlink roots/leaves and prevalidates both leaves before any removal. `RAW-LOGITS.npy` and `PROBABILITIES.npy` are deliberately retained.

After an external guard exit, the workflow must run both same cleanup functions in a separately guarded step on that exact case root, regardless of case success. This source owns no workflow, dispatch, branch or merge. All local preparation checks were source/AST/identity checks; no local target tests, audio processing, weights download or inference occurred.
