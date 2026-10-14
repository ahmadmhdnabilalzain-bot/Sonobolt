# Kit separation pilot attribution

The auxiliary pilot clones and installs OpenMIRLab mdxnet-infer revision `cb4779eedeca4f55ba498df8e234e2b5f4b90aaf` on the Ubicloud runner. The original source and MIT license remain intact in that checkout. Its MDX23C architecture derives from ZFTurbo Music-Source-Separation-Training and KUIELab TFC-TDF v3; preserve their copyrights.

The six-head DrumSep checkpoint was trained by aufr33 and jarredou. Its pinned original SHA256 is `d2a4aa53eb584d21eead358a4e66d1882ad182911be018f052b5da73be9096d0`. The original model license is not documented. This pilot is a research evaluation; it does not establish eligibility to distribute or deploy the weights commercially. The code license is not a weight-license grant. No checkpoint is committed to Git.

The original broad separator remains the previously approved PyTorch HDEMUCS_HIGH_MUSDB model, loaded through DJAI's existing stem worker and original source/resource guard. It has no dedicated kick head.

The test recording is Rxbyn — Bad Side, Jamendo track1556580, CC BY3.0. The source is pinned by dataset revision, byte size and SHA256. The returned files include publisher attribution, the license link and a statement of the separation/crop/common attenuation modifications.

The five delivered groups are vocals, melodic accompaniment, bass, kick and non-kick percussion. Other remains broad accompaniment; no dedicated clap head is asserted. Separate residuals preserve unassigned material. Timing, finite samples and reconstruction checks do not establish semantic purity, professional judgment or universal musical acceptance.
