# BS-Roformer model code and weights for `src/djai/lean/stems_local.py`

Code: `src/djai/lean/bs_roformer/` comes from ZFTurbo Music-Source-Separation-Training (`LICENSE.ZFTurbo`), which derives from lucidrains BS-RoFormer (`LICENSE.lucidrains-BS-RoFormer`). Two changes: the `Attend` import is relative, and `beartype` is stubbed out. It needs lucidrains `rotary-embedding-torch` (`LICENSE.lucidrains-rotary-embedding`) and `einops`, plus `torch` and `PyYAML`, all optional and imported only when real inference runs.

Weights: `python -m djai.lean.stems_local --fetch` at setup, or else the first job, downloads them from the pinned release URLs and SHA-256 values in `MODELS` to `DJAI_STEM_WEIGHTS`. Never committed.

- BS-Roformer 4-stem, release v1.0.12: the author states an MIT release of this checkpoint and that it was trained on MUSDB18-HQ, whose Zenodo page limits it to educational use unless the copyright holders agree otherwise.
- Mega53 BS-Roformer, release v1.0.21: the author states an MIT release, says he does not hold copyright in all the training audio and gives no guarantee; the training sets are undisclosed.

Hashes: Mega53's two SHA-256 values match GitHub's release digests. GitHub publishes no digest for the v1.0.12 assets (its API returns null), so the 4-stem checkpoint and config are pinned to what we downloaded on 4 November 2026. They protect against a later change, not against a bad first download. The publisher has confirmed no hash; another user's issue 254 quotes the same checkpoint value.

A code licence is not a grant over training data. **The owner decided on 5 November 2026 that the service runs on these local stems; this risk is his.** This is not legal advice. `local` is the default backend; `DJAI_STEMS_BACKEND=htdemucs` switches back. Author statements: issues 245 and 254 on the upstream repository. No patent search was done.
