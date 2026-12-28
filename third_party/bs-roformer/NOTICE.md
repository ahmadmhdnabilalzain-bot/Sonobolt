# BS-Roformer model code, and the Mega53 weights, for `src/djai/lean/stems_local.py`

Code: `src/djai/lean/bs_roformer/` comes from ZFTurbo Music-Source-Separation-Training (`LICENSE.ZFTurbo`, MIT), which derives from lucidrains BS-RoFormer (`LICENSE.lucidrains-BS-RoFormer`, MIT). Two changes in the model file: the `Attend` import is relative, and `beartype` is stubbed out. It needs lucidrains `rotary-embedding-torch` (`LICENSE.lucidrains-rotary-embedding`) and `einops`, plus `torch` and `PyYAML`, all imported only when real inference runs.

Weights: `python -m djai.lean.stems_local --fetch` at setup, or else the first job, downloads them from the pinned URLs and SHA-256 values in `MODELS` to `DJAI_STEM_WEIGHTS`. Never committed.

**The code's MIT licence is not the weights' licence.** The upstream `LICENSE` covers the repository. The release pages carry no licence file for the checkpoints, and upstream `docs/pretrained_models.md` (at the commit above) states no licence for any checkpoint. What the author has said, in issue comments on the upstream repository:

- Mega53 BS-Roformer `mvsep_mega_model_bs_roformer_53_stems_v1.ckpt`, release v1.0.21, issue 245: he released the weights under the MIT licence, does not hold copyright in all the training audio, gives no legal guarantee or indemnity, and says commercial integration is at your own risk. The training sets are undisclosed.

Those are comments, not a licence file next to the weights. Treat the weights as "licence stated by the author in an issue comment", not as covered by the repository's `LICENSE`.

Hashes: both SHA-256 values match GitHub's release digests.

A code licence is not a grant over training data. **The owner decided on 5 November 2026 that the service runs on these local stems, and accepted general weight-licence risk (DJAI-182, DJAI-185); this risk is his.** This is not legal advice. Mega53 is the only separation model the product runs (`src/djai/lean/splitter_service`). Notices of the models it replaced are at commit `cdbf8e9b`. No patent search was done.
