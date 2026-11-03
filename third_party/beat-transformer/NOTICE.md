# Beat Transformer source notice

Vendored from https://github.com/zhaojw1998/Beat-Transformer at immutable commit `063667fc9e4e11507f9d76dc1154d9db953a85eb` under its MIT license. The complete upstream license is adjacent in `LICENSE`.

`DilatedTransformer.py` and `DilatedTransformerLayer.py` have only whitespace normalization: trailing spaces, line endings and excess blank EOF lines. Their complete Python ASTs were compared to the pinned received originals and are unchanged. `DEMIXED-SOURCE.json` records both publisher and vendored byte identities. The trained head6 key reuse remains unchanged.

The diagnostic calls only the original forward path. The upstream inference method remains in the vendored source for provenance, but is never called. No training data, model checkpoint, song or other media is vendored. The separately acquired immutable fold0 checkpoint is never published in diagnostic artifacts.
