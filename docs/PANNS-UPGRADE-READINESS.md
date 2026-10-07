# PANNs Cnn14 fallback readiness

Checked 16 September 2026 using publisher metadata and source code only. No checkpoint, audio, package or model was downloaded/installed. This is a fallback candidate if the ongoing Cnn6 context comparison remains inadequate; it is not a promoted solution.

## Exact checkpoint and license evidence

The [publisher Zenodo record](https://zenodo.org/api/records/3987831) identifies:

| Candidate | Bytes | Publisher MD5 | Published AudioSet mAP |
|---|---:|---|---:|
| `Cnn14_mAP=0.431.pth` | 327,428,481 | `541141fa2ee191a88f24a3219fff024e` | 0.431 |
| Existing `Cnn6_mAP=0.343.pth` | 23,698,321 | `e25e26b84585b14c7754c91e48efc9be` | 0.343 |

Candidate [publisher content endpoint](https://zenodo.org/api/records/3987831/files/Cnn14_mAP=0.431.pth/content). These are metadata file sizes, not a completed local acquisition. The record declares **CC-BY-4.0 for the uploaded pretrained models**. The code separately has an explicit [LICENSE.MIT](https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4/LICENSE.MIT), copyright Qiuqiang Kong. Earlier checks looking only for a file literally named `LICENSE` missed this filename; the actual license is now located. Preserve code-license notices and model attribution separately. Neither license re-licenses AudioSet's underlying third-party recordings.

Source inspection pinned commit `d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4`. The [publisher inference script](https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4/scripts/0_inference.sh) selects this exact standard Cnn14 checkpoint. Do not substitute Cnn14_16k, embedding variants or DecisionLevel models while calling it the same comparison.

## Architecture and weight compatibility

The [model implementation](https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4/pytorch/models.py) uses six blocks, each with two bias-free 3×3 convolutions and batch normalization, with output channels 64, 128, 256, 512, 1024 and 2048. The first five blocks use 2×2 average pooling, the sixth 1×1. Frequency averaging and temporal max-plus-mean pooling feed a 2048→2048 dense layer and a 2048→527 sigmoid classifier. The standard output is clipwise tags plus a 2048-dimensional embedding, not framewise event boundaries.

The [inference defaults](https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4/pytorch/inference.py) are 32 kHz, 1024-sample Hann FFT/window, hop 320, 64 mel bands, 50–14000 Hz. Spectrogram centering uses reflection; log-mel uses reference 1, minimum 1e-10 and no top-dB clipping. Evaluation mode disables dropout, spectrogram augmentation and mixup. Existing Cnn6's four 5×5 blocks cannot load these weights as an architecture-compatible replacement. Exact class order, frontend, batch normalization and pooling must be preserved in a new adapter; compare against publisher inference before trusting local classifications.

## Storage and static memory floor

The candidate requires **327,428,481 bytes (about 312.26 MiB)** of additional persistent checkpoint storage; retain existing Cnn6. A provisional acquisition reservation of **700 MiB** allows both staging and final copies plus manifest overhead. Verify publisher MD5, then record local SHA-256 and immutable source metadata before loading. No download is authorized by this readiness record alone.

Static arithmetic from the inspected layer definitions gives **80,753,615 trainable scalar parameters**. At FP32, their payload alone is **323,014,460 bytes (308.05 MiB)**. This excludes frozen Fourier/mel filters, batch-normalization buffers, checkpoint objects, Python/Torch, convolution workspaces, activations and temporary copies. It is a lower-bound accounting exercise, **not an inference RAM estimate**. Whole-process RAM and CPU time remain unknown until measured locally. Do not infer either from checkpoint size or published GPU training time.

A future smoke comparison should reuse the existing CPU runtime, one two-thread worker, 3 GiB process-tree cap, 256 MiB available-system-RAM floor and explicit deadline. Start with one bounded clip and preserve resource failure if it does not fit; do not weaken guards or close other applications. Loaded-state duplication should be assessed before implementation, including restricted `weights_only` loading rather than arbitrary pickle execution.

## Why published mAP does not answer the current voice failure

The [publisher README](https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4/README.md) describes AudioSet training across 527 sound classes and reports overall tagging mAP. Cnn14's 0.431 versus Cnn6's 0.343 is broader class-averaged ranking performance; it does not establish calibrated singing detection, vocal-only classification, Arabic performance or reliable instrument identity at DJAI's thresholds. VocalSet training overlap is unknown. The same ontology vocabulary will not gain missing Arabic instruments by increasing model size.

## Predeclared comparison if implemented

1. Preserve Cnn6 context results, corrected disjoint taxonomy and current thresholds. Do not overwrite prior failures.
2. Verify candidate adapter numerical behavior with the publisher implementation and fixed frontend/input configuration. Keep model/class/checkpoint identity in every result.
3. Use the six frozen VocalSet positives with identical context, padding and policy. Report per-clip raw voice scores, recognized-positive coverage, uncertainty and worker resources. Compare at fixed thresholds before any separate calibration work.
4. Add independently justified negative and mixed conditions before estimating false-positive rate, precision or balanced accuracy; six positives alone cannot provide those metrics. Separate context effects from architecture effects.
5. No automatic default promotion. A better positive result would be narrow development evidence only; broad held-out singing/instrument evaluation and resource cost still govern adoption.

**Readiness:** exact checkpoint, publisher digest, code/model licenses and architecture are identified. Acquisition/inference memory, local speed, adapter fidelity and task-specific quality remain unmeasured. Cnn14 is a testable fallback, not an established fix.
