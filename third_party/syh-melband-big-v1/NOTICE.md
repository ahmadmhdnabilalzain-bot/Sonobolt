# SYH99999 Mel-Band Roformer Big v1 weights, the vocals model of `src/djai/lean/stems_local.py`

Source: https://huggingface.co/SYH99999/MelBandRoformerBigSYHFTV1Fast at commit `96f4ae8e3f690e51ef26b3bef84531c944f5341b`.
Files: `MelBandRoformerBigSYHFTV1.ckpt` (1,479,738,496 bytes, SHA-256
`e2327e3e81f19e67c307f8c830c54267c09ecb0e9c6ad2b40a80c310899c955f`, Hugging Face's own LFS hash) and `config.yaml`
(SHA-256 `2e62059b2cca71f6ef6f71a8202e979acc8008593c1fc75035663d1c750a4b7b`, as downloaded on 9 November 2026).
Fetched by `python -m djai.lean.stems_local --fetch`. Never committed.

## The licence, as written

The repository holds four files: `.gitattributes`, the checkpoint, `config.yaml` and `README.md`. The whole README,
24 bytes, is the model card's metadata block:

```
---
license: mit
---
```

That tag is the only licence statement. There is no LICENSE file, no licence text, no copyright holder named, and no
statement of what the model was trained on. We read the tag as the uploader releasing the weights under MIT, which
allows commercial use. MIT's own text is not reproduced by the uploader; the standard text is at
https://opensource.org/license/mit.

## Code

The weights run on `src/djai/lean/bs_roformer/mel_band_roformer.py`, vendored from ZFTurbo
Music-Source-Separation-Training at commit `ab30c8d8f1d7579161ad097ba3a7c26a63329859` (MIT, derived from lucidrains
BS-RoFormer, MIT). Its licences and changes are in `third_party/bs-roformer/NOTICE.md`.

## Risk

Training data undisclosed. A code or weights licence is not a grant over training audio. The owner accepted general
weight-licence risk (DJAI-182, DJAI-185). Only explicitly non-commercial licences are excluded from the default. This
is not legal advice.
