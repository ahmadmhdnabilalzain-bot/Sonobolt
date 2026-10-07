# PANNs Cnn6 primary implementation review

Date: 2026-09-16. Scope: read-only architecture/frontend comparison following the six VocalSet protocol-positive clips returning weak vocal evidence. No numerical inference comparison, package installation, threshold change or shared-code edit was performed.

## Finding

No concrete architecture, STFT power, decibel conversion, batch normalization or pooling mismatch was found in `src/djai/tag_model.py` by source inspection. This is code-level correspondence, not a numerical parity certificate.

The concrete input-context difference is two-second local windows versus ten-second AudioSet training clips. It is a plausible explanation to test, not an established cause of the VocalSet result.

## Primary sources pinned for this review

- PANNs repository commit `d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4`: [Cnn6 and ConvBlock5x5](https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4/pytorch/models.py#L399), [training clip configuration](https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4/utils/config.py#L4).
- Torchlibrosa commit `d4e8add6c9ee49ae531c78a4901e4fdcc88c746a`: [STFT](https://github.com/qiuqiangkong/torchlibrosa/blob/d4e8add6c9ee49ae531c78a4901e4fdcc88c746a/torchlibrosa/stft.py#L155), [Spectrogram and LogmelFilterBank](https://github.com/qiuqiangkong/torchlibrosa/blob/d4e8add6c9ee49ae531c78a4901e4fdcc88c746a/torchlibrosa/stft.py#L634).

These are reviewed source versions, not a claim that the historical checkpoint was trained with these exact repository commits. The local adapter uses the checkpoint's saved Fourier and mel weights directly.

## Correspondence

| Stage | Local behavior and upstream comparison |
|---|---|
| STFT | 512-sample reflect padding on each side; stored real/imaginary 1024-tap convolution weights; stride320. Matches centered1024 STFT. |
| Spectrum | Real squared plus imaginary squared, with no magnitude square root. Matches upstream default power2. |
| Mel/log | Matrix multiplication by stored melW; minimum1e-10;10log10. Upstream ref1 subtracts zero; Cnn6 explicitly disables top_db clipping. Local absence of an80dB ceiling is correct. |
| Initial BN | Move mel dimension into channel position, inference batch normalization, transpose back. Local epsilon1e-5 matches normal BatchNorm2d defaults. |
| Convolution | Four5x5 biasless convolutions, padding2, BN, ReLU and2x2 average pooling. |
| Aggregation | Frequency mean, then temporal maximum plus mean, FC512/ReLU, FC527/sigmoid. |
| Training-only operations | Dropout, SpecAugmentation and mixup omitted locally; this matches upstream evaluation behavior. |

Local state reads include the learned convolution, BN statistics/affine weights and both dense-layer weights/biases. Label indexes are checked as0..526. Direct saved frontend filters avoid differences from regenerating Hann/mel filters with newer libraries. Shape/key manifest hardening is separate from whether the current fixed checkpoint follows the reviewed computation.

## Concrete context differences

`src/djai/sound_tags.py` takes64,000 samples at32kHz, classifies each independently, and zero-pads the final short window. The publisher configuration specifies320,000-sample ten-second clips. Upstream Cnn6 can accept variable durations, but its global temporal max/mean depends on supplied context.

Each local window also introduces new reflected STFT boundaries. Zero-padding a short tail changes its temporal average and maximum relative to full-clip evaluation. The classifier is clip-level; these two-second outputs are not a separately trained framewise vocalist detector.

The separate ontology-group issue is owned by the root task and not repaired here. Changes to grouping cannot establish frontend parity or calibration on their own.

## Next bounded experiment

1. Verify numerical output parity against an independently instantiated upstream eval-mode Cnn6 on the same decoded samples/checkpoint, without installing the full training dependency stack.
2. Freeze a paired2s-versus10s context experiment on unchanged VocalSet/GuitarSet sources with identical ontology groups and thresholds; report raw class scores as well as decisions.
3. Keep10s context scores labeled as clip/context evidence. Do not reinterpret them as exact2s vocal entrances or exits.

These comparisons can determine whether context changes evidence. They do not justify automatic threshold promotion, false-positive claims from positive-only clips, or general language/genre capability.
