# Veracity singing-presence adapter: acquisition and exact replay plan

## Verified state

The pinned author assets have been acquired and audited under [models/veracity-svd-audit](../models/veracity-svd-audit/). **No downloaded source was executed, checkpoint deserialized, model loaded or inference performed by this acquisition/review.** The implementation below is a contract for the next bounded probe; tensor contents and musical performance are still unverified.

| Identity | Verified value |
|---|---|
| Repository revision | `0983900f136173015f3c5d0b116be014edd33905` |
| Git tree | `ff1e9d66f1fcfa34d1291ed2c7ad371c01765915` |
| Local checkpoint | `models/veracity-svd-audit/dataset/jamendo/models/model_log_0mean/model.pt` |
| Checkpoint bytes | 7,433,173 |
| Local SHA256 | `f09cd6a55c83c13640622ce67480443ce282e3124dd22fccee8a898bb2ba9dee` |
| Publisher Git blob SHA1 | `6d8a4434482615b142e45b8220ff5a0462a9fee6` |
| Acquisition manifest SHA256 | `e3f1c95d85b8524a574240c2f86862f5587dbdf3f604cc8e144e78074952220f` |
| Retained inventory | 18 repository files, 3 metadata files and manifest; **7,540,748 bytes** total, within 16,777,216-byte cap |

All retained file sizes, local hashes and repository Git-object hashes passed a final disk audit. Original URLs and per-file identities are in [acquisition-manifest.json](../models/veracity-svd-audit/acquisition-manifest.json). A first commit-as-tree query echoed the commit identifier; acquisition resumed against the explicit verified tree SHA. That metadata observation remains preserved and is not an artifact mismatch.

The repository is MIT, copyright 2021 Institute of Computational Perception. The checkpoint is distributed there with no separate model-card/license declaration found in the complete tree. Preserve the license and attribution; do not invent an additional restriction or relicense the training recordings. [Retained LICENSE](../models/veracity-svd-audit/LICENSE), [publisher repository](https://github.com/CPJKU/veracity/tree/0983900f136173015f3c5d0b116be014edd33905).

## Required configuration

Read the entire **published `model.vars`**, retaining its hash and all values. Training-only settings do not become inference augmentation. Generic `svd/default.vars` is not a substitute: its log transform and first-convolution choices differ. The predictor automatically checks `model.pt.vars`, whereas this distributed companion is named `model.vars`; select it explicitly.

Inference settings from [model.vars](../models/veracity-svd-audit/dataset/jamendo/models/model_log_0mean/model.vars):

| Setting | Value |
|---|---|
| sample_rate / frame_len / fps | 22050 / 1024 / 70 |
| filterbank / mel_bands | `mel_orig` / 80 |
| mel_min / mel_max / magscale | 27.5 / 8000 / `log` |
| blocklen | 115 |
| arch / arch.batch_norm | `ismir2015` / 1 |
| arch.convdrop / arch.firstconv_zeromean | `none` / `0mean` |

[prep_net_config](../models/veracity-svd-audit/svd/train.py) maps these to `n_mels=80`, `n_stft=513`, `f_min`, `f_max` and the original key names. The predictor's `spec_len = 513*2*8000//22050 = 372`. The original frontend's final `[:spec_len]` slices the first dimension, not frequency; it has no effect for the declared single-file batch of one. Do not accidentally crop the 513-bin spectrum to 372 bins. This adapter should support only the pinned profile and batch size one initially.

## Audio and feature operations

The source [audio loader](../models/veracity-svd-audit/svd/core/audio.py) calls `librosa.load(path, sr=22050)` and torchaudio `Spectrogram(n_fft=1024, hop_length=315, power=1)`, then transposes frequency/time to `(T,513)`. The published environment uses librosa 0.8.0, whose defaults are mono FLOAT32 and `res_type='kaiser_best'`, backed by resampy; modern librosa defaults must not be inherited silently. The old loader tries SoundFile before audioread. Its codec and resampler can differ from DJAI's FFmpeg path. [Versioned librosa source](https://github.com/librosa/librosa/blob/0.8.0/librosa/core/audio.py).

Torchaudio 0.7.2 supplies a 1,024-point periodic Hann window, centered STFT, reflection padding, no normalization, and one-sided output. Magnitude is `sqrt(real²+imag²)` rather than power. A modern explicit implementation should retain these choices and compare its intermediate arrays; do not assume library-version parity. For `N` canonical samples, expected centered frame count is `floor(N/315)+1`, subject to a valid reflection-padding input length. Reject too-short/invalid audio explicitly rather than switch padding. [Versioned transform defaults](https://github.com/pytorch/audio/blob/v0.7.2/torchaudio/transforms.py), [versioned STFT and magnitude implementation](https://github.com/pytorch/audio/blob/v0.7.2/torchaudio/functional.py).

The [author predictor](../models/veracity-svd-audit/svd/predict.py) prepends and appends **57 zero magnitude-spectrogram frames**, forming `(1,1,T+114,513)`, before mel/log/normalization. This is separate from STFT reflection padding. It performs no pitch shifting or loudness change under defaults. Do not pad the waveform, repeat music or inject zero *logged* mel values as a substitute.

The custom [mel implementation](../models/veracity-svd-audit/svd/core/model.py) constructs a FLOAT32 `(513,80)` matrix through NumPy's initial FLOAT64 arithmetic. It spaces 82 edges in `1127*log1p(f/700)` between 27.5 and 8,000 Hz, finds FFT indices with `searchsorted`, fills triangles using the source's bin-distance denominators, and normalizes each populated column by its sum. This is not a generic Slaney/HTK replacement. Multiply magnitude by that matrix, then apply `ln(max(value,1e-7))`. Zero border rows consequently become `ln(1e-7)`, approximately −16.1181, before normalization.

`freq_norm` is `BatchNorm1d(80, eps=1e-4, affine=False)` using saved running mean/variance in evaluation mode. It is **not normalization from the current file's statistics**. The zero-mean operation also applies to convolution kernels, not to the recording or whole spectrogram. No per-file centering, peak/RMS normalization, augmentation or clipping belongs in this replay.

## Network shape and operation contract

Let `L=T+114` after explicit spectrogram padding. Every convolution has stride one and no padding; every listed BN has epsilon `1e-4`. Convolution BN is affine. Each convolution through `fc2` is followed by its BN and leaky ReLU slope 0.01. Dropout is disabled by evaluation mode. The following shapes are **derived from source**, not yet verified by loading checkpoint tensors:

| Stage | Weights `(out,in,time,freq)` / operation | Output `(channels,time,freq)` |
|---|---|---|
| Mel/log/frequency BN | As above | `(1,L,80)` |
| conv1 | `(64,1,3,3)`; subtract each spatial kernel mean, then functional convolution **without bias** | `(64,L−2,78)` |
| conv2 | `(32,64,3,3)` | `(32,L−4,76)` |
| max pool 1 | kernel `(3,3)`, stride `(1,3)`, dilation 1 | `(32,L−6,25)` |
| conv3 | `(128,32,3,3)`, dilation `(3,1)` | `(128,L−12,23)` |
| conv4 | `(64,128,3,3)`, dilation `(3,1)` | `(64,L−18,21)` |
| max pool 2 | kernel `(3,3)`, stride `(1,3)`, dilation `(3,1)` | `(64,L−24,7)` |
| fc1 | `(256,64,11,7)`, dilation `(9,1)` | `(256,L−114,1)` |
| fc2 | `(64,256,1,1)` | `(64,T,1)` |
| fc3 | `(1,64,1,1)`; no BN/activation before output | `(1,T,1)` |

Flatten to `T` logits; apply one sigmoid to obtain `T` model scores. Raw logits and sigmoid scores should remain separate. The repository's method names say “probabilities”, but DJAI must describe their calibration as unknown.

**Serialization traps:** `conv1.bias` exists in the module/state dictionary but is not used by its custom forward call. Also, `conv_16` weight `(128,64,3,18)`, bias `(128,)` and `bn_16` are instantiated even though the selected `ismir2015` forward path never uses them. Preserve these unused keys for strict loading. Do not “repair” the convolution by adding its bias or silently accept only a subset of checkpoint keys.

Expected source-level inventory: eight weight/bias pairs; seven affine BNs (`bn1/2/3/4/_16/_d1/_d2`) with weight, bias, running mean, running variance and scalar batch counter; and frequency BN with its two running vectors plus counter. That is **54 state entries**. Derived trainable scalars total **1,852,193**; expected FLOAT32 running buffers total 1,632 scalars plus eight INT64 counters. Their arithmetic payload is **7,415,364 bytes**. These numbers are shape/type expectations, not evidence that this checkpoint already passed validation.

## Timing, short inputs and source bandwidth

The effective network support is 115 spectrum frames. Author labels assign frame `j` to `j/70` seconds with no additional network-delay shift because 57 spectrum frames are padded at either side. Preserve frame centers and source duration; if a center equals duration, distinguish that terminal point from a positive-length half-open interval. No frame-timing accuracy claim follows from matching this grid.

Current Jam-ALT inputs are already **16 kHz mono FLOAT32 crops**, not the original higher-rate MP3s. Resampling them to 22.05 kHz cannot restore discarded bandwidth; their Nyquist limit is 8 kHz, exactly the model's configured upper filter edge. Previous low-pass transition/decoder behavior can affect upper bands. Record original prepared rate, actual resampler/version, output sample count and canonical hash. A later original-source 22.05 kHz comparison would need its own frozen crop/decode protocol.

The 1.51-second clip has only about 106 centered spectrum frames after resampling, fewer than 115. It can still produce scores under the author's explicit border protocol, but **every score uses some artificial context**. Record per-frame observed versus padded support and the fact that these are isolated line crops, not full-song context. Even longer clips have border-affected frames. Model zero padding is not evidence of actual silence outside a crop. Do not present the probe as native full-band or full-song evaluation.

## Exact optional author postprocessing

[eval.py](../models/veracity-svd-audit/svd/eval.py) uses a 56-frame temporal filter by default. It pads scores by replication, **28 left / 27 right**, and selects `kthvalue(29)` from each 56-element window. This is an **upper median**, not the average of the middle two values or PyTorch's lower median. It preserves output length, including the short-input path; a single score is passed through unchanged. Preserve finite raw scores before this diagnostic.

The comparison is strictly `score > threshold`, not `>=`. Without a specified threshold the author evaluator searches its fixed grid to maximize validation accuracy, then applies that value to test data. The paper's **0.51** was optimized on its own dataset; it is not calibrated for DJAI. If shown in a probe, name it `author_threshold_diagnostic`, hold smoothing/threshold fixed before predictions, and report raw, smoothed and thresholded evidence separately. Do not transfer PANNs' 0.2 cutoff, optimize against the inspected Jam-ALT clips, or connect this diagnostic to production lyric gating. [Published experimental context](https://archives.ismir.net/ismir2021/paper/000066.pdf).

## Restricted loading and resource gate

[Author I/O](../models/veracity-svd-audit/svd/utils/io.py) saves `net.state_dict()`. This makes a CPU `torch.load(..., map_location='cpu', weights_only=True)` route plausible with installed Torch, but **restricted-load success remains untested**. The future worker must hash the checkpoint before/after, require a plain expected state mapping with exact keys/shapes/dtypes, validate finite floats and nonnegative BN variance, then load strictly and enter evaluation mode. No unrestricted-pickle fallback, remote fetch, custom object allowlisting, random initialization after partial load or automatic alternate checkpoint is permitted.

The source constructor runs orthogonal initialization before loading, including a large dense-equivalent convolution. A purpose-built constructor may omit that disposable initialization only when all expected tensors load strictly before any forward call; test failure prevents inference. Retain the exact unused state entries.

Start with one **at most 30-second** source in a serial CPU worker, two Torch threads, 3 GiB process-tree cap, 600-second deadline and existing 256 MiB available-memory floor. Use batch one and no data-loader processes. The roughly 7 MiB state payload is not whole-process memory: imports, activations and convolution workspaces require actual measurement. Full-song/chunk inference and default promotion are outside this first probe.

Required recorded outputs: source/checkpoint/config hashes; full source-code inventory fingerprint; decoder/resampler identities; canonical sample count/hash; exact frame grid; raw logits/scores; optional fixed postprocessing; border support; finite checks; limits/resources; and explicit error or unavailable fields. The previous Jam-ALT global-fingerprint limitation means all `src/djai/*.py` names and contents consumed by `cache.fingerprint()` must be frozen before the experiment and preserved afterward.

## Validation before musical interpretation

1. Synthetic frontend checks: independent Hann/centered-spectrum reference, constant/impulse/tone/silence cases, exact mel matrix/log floor, and explicit 16→22.05 kHz sample-count/identity handling. These test arithmetic, not singing recognition.
2. Shape/key checks using source-derived synthetic states: unused first bias and 2016 branch retention; saved BN statistics; strict failure on missing/extra/wrong/nonfinite tensors; no fallback or inference after load failure.
3. Compare finite synthetic-array outputs against the reviewed author operation sequence, with exact first-kernel mean subtraction and time-dilated pooling. Check `T` outputs from padded inputs; keep declared numerical tolerances and library identities.
4. Verify even-width upper-median behavior, asymmetric replicated edges and strict threshold equality; preserve short-file support limits and source-time origins.
5. After coordinator release and successful resource smoke, freeze a separate development cohort. Positive-only results cannot estimate false positives; existing guitar/silence controls are necessary but narrow. Independent frame references, faint/backing voices, speech/rap/nonlexical vocals, processed voices and voice-like instruments are still required before production decisions.

The trained class follows `sing` annotations. The source corpus's voice description includes sung/spoken material, while no separate speech/rap/vocalization taxonomy is exposed here. This is a singing-presence research detector, not validated coverage of every human vocal event; absence remains uncertain outside measured conditions. Its output also says nothing by itself about accompaniment, lyric intelligibility, authentic acapella or stem purity.
