# BS-Roformer and Mel-Band Roformer model code and weights for `src/djai/lean/stems_local.py`

Code: `src/djai/lean/bs_roformer/` comes from ZFTurbo Music-Source-Separation-Training (`LICENSE.ZFTurbo`, MIT), which derives from lucidrains BS-RoFormer (`LICENSE.lucidrains-BS-RoFormer`, MIT). `mel_band_roformer.py` was added on 9 November 2026 from upstream commit `ab30c8d8f1d7579161ad097ba3a7c26a63329859`, whose `LICENSE` is byte-identical to `LICENSE.ZFTurbo`. Two changes in each model file: the `Attend` import is relative, and `beartype` is stubbed out. It needs lucidrains `rotary-embedding-torch` (`LICENSE.lucidrains-rotary-embedding`) and `einops`, plus `torch` and `PyYAML` (and `librosa`, already a core dependency, for the mel filter bank), all imported only when real inference runs.

Weights: `python -m djai.lean.stems_local --fetch` at setup, or else the first job, downloads them from the pinned URLs and SHA-256 values in `MODELS` to `DJAI_STEM_WEIGHTS`. Never committed.

**The code's MIT licence is not the weights' licence.** The upstream `LICENSE` covers the repository. The release pages carry no licence file for the checkpoints, and upstream `docs/pretrained_models.md` (at the commit above) states no licence for any checkpoint. What the author has said, in issue comments on the upstream repository:

- BS-Roformer 4-stem `model_bs_roformer_ep_17_sdr_9.6568.ckpt`, release v1.0.12, issue 254: he released this checkpoint under the MIT licence, as is and without warranty, and it was trained on MUSDB18-HQ; he does not know whether that dataset's licence restricts commercial use of models trained on it. MUSDB18-HQ's Zenodo page limits the dataset to educational use unless the copyright holders agree otherwise. He asks to be credited as ZFTurbo.
- Mega53 BS-Roformer `mvsep_mega_model_bs_roformer_53_stems_v1.ckpt`, release v1.0.21, issue 245: he released the weights under the MIT licence, does not hold copyright in all the training audio, gives no legal guarantee or indemnity, and says commercial integration is at your own risk. The training sets are undisclosed.

Those are comments, not a licence file next to the weights. Treat the weights as "licence stated by the author in an issue comment", not as covered by the repository's `LICENSE`.

The vocals model of the default recipe, SYH99999 Mel-Band Roformer Big v1, has its own notice: `third_party/syh-melband-big-v1/NOTICE.md`.

Hashes: Mega53's two SHA-256 values match GitHub's release digests. GitHub publishes no digest for the v1.0.12 assets (its API returns null), so the 4-stem checkpoint and config are pinned to what we downloaded on 4 November 2026. They protect against a later change, not against a bad first download. The publisher has confirmed no hash; another user's issue 254 quotes the same checkpoint value.

A code licence is not a grant over training data. **The owner decided on 5 November 2026 that the service runs on these local stems, and accepted general weight-licence risk (DJAI-182, DJAI-185); this risk is his.** Only explicitly non-commercial licences are excluded from the default. This is not legal advice. `local` is the default backend; `DJAI_STEMS_BACKEND=htdemucs` switches back. No patent search was done.
