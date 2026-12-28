# Lyric alignment weights (downloaded on first use, never in Git)

Pinned by commit and SHA-256 in `src/djai/lean/structure/acoustic.py` and `align_models.json`. Licences as read on
the publishers' pages on 27 and 28 Dec 2026; the terms of the training data were not checked.

- Meta Omnilingual ASR CTC 300M, int8 ONNX export published by sherpa-onnx (`csukuangfj/...`): Apache-2.0 (the
  repository's LICENSE file).
- `jonatasgrosman/wav2vec2-large-xlsr-53-{english,french,german,spanish,arabic}`: model cards say `apache-2.0`.
- `skylord/wav2vec2-large-xlsr-hindi`: model card says `apache-2.0`.
- `mpoyraz/wav2vec2-xls-r-300m-cv7-turkish` by mpoyraz: model card says `cc-by-4.0`. Credit: "Turkish speech model
  wav2vec2-xls-r-300m-cv7-turkish by mpoyraz, CC BY 4.0, used unchanged."

The voice separator of the test command `structure.answer` is not one of these: see `../hdemucs-musdb/NOTICE.md`
(scientific use only).
