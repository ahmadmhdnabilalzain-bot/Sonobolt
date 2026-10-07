# HDemucs MUSDB checkpoint and implementation notices

Reviewed 7 October 2026. This notice preserves the distinction between source
code and pretrained weights. It does not grant additional rights.

## Exact asset and origin

- Publisher bundle: TorchAudio `HDEMUCS_HIGH_MUSDB`.
- Publisher asset: https://download.pytorch.org/torchaudio/models/hdemucs_high_musdbhq_only.pt
- Local name: `models/hdemucs-musdb/checkpoint.pt`.
- Size: 334697255 bytes.
- SHA-256: `85ce4420e0852344b816487b4c4bb821bd406376b93bf684b2b76aa56404c46a`.
- No checkpoint modifications were performed in this review. The local manifest
  records a TLS acquisition digest, not an independently published checksum.
- Publisher model description:
  https://docs.pytorch.org/audio/2.8/generated/torchaudio.pipelines.HDEMUCS_HIGH_MUSDB.html

The publisher describes training in the original HDemucs repository using the
MUSDB-HQ training set. This is the training-only model, distinct from the PLUS
model and from Hybrid Transformer Demucs.

## Pretrained weights: scientific-purpose statement, not MIT

Alexandre Defossez (`adefossez`), 23 May 2022:

> The model weights are not covered by the MIT license, and are provided only for scientific purposes.

Original author statement:
https://github.com/facebookresearch/demucs/issues/327#issuecomment-1134828611

The exact public GitHub API response is preserved in
`publisher-weight-scope-comment.json`, retrieved from
https://api.github.com/repos/facebookresearch/demucs/issues/comments/1134828611.
The comment's author, identifier, timestamp and unchanged body are retained.

TorchAudio 2.8 also distinguishes pretrained-model terms from its code license:
https://github.com/pytorch/audio/blob/v2.8.0/README.md#pre-trained-model-license

These sources do not establish a blanket commercial-use or redistribution
license for this exact checkpoint. A private copy is not, by itself, proof that
an activity falls within scientific purposes. The accompanying review records
the remaining scope question; do not label the weights MIT or BSD.

## Source-code notices

- `LICENSE.TORCHAUDIO.BSD-2-Clause`: exact license bytes from the installed
  `torchaudio-2.8.0+cpu` wheel. Publisher source:
  https://github.com/pytorch/audio/blob/v2.8.0/LICENSE
- `LICENSE.HDEMUCS-IMPLEMENTATION.MIT.txt`: exact first 23 lines, including the
  original MIT notice, from the installed TorchAudio `_hdemucs.py` implementation.
  Publisher version:
  https://github.com/pytorch/audio/blob/v2.8.0/src/torchaudio/models/_hdemucs.py
- `LICENSE.DEMUCS.MIT`: exact original Demucs repository license retrieved from
  https://raw.githubusercontent.com/facebookresearch/demucs/main/LICENSE.

Preserve applicable notices and disclaimers with code copies. These code
licenses do not replace the separate weight statement above. Installed PyTorch
and other dependencies retain their own original package licenses/notices.

## Recordings and evaluation

MUSDB-HQ recording terms are separate:
https://sigsep.github.io/datasets/musdb.html.
No MUSDB audio was acquired in this review. The dataset includes separately
licensed sources and the publisher describes academic access. This notice does
not infer a new weight restriction from those recording terms and does not
license user uploads, benchmark audio or derived recordings.

