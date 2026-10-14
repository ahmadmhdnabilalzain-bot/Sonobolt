# PANNs framewise locality diagnostic

This is a two-view post hoc diagnostic, not a first-vocal detector or an intro acceptance rule. The existing production route already refuses the unsafe legacy ASR comparison. No rendered intro is approved by this experiment.

The fixed LAW recording (`jamendo:964542`) is the same source already bound in the V4 experiment. Only native frames 337050–778050 at 44100 Hz are used: ten seconds of the saved FFmpeg original canonical WAV and the existing separated vocal WAV. The source clock, entire decoded files, native PCM, arithmetic mono and 32 kHz resampled PCM must match the immutable V4 origins. No manual annotations enter inference.

`control.py prepare` freezes the source, protocol and actual two inputs without model inference. `control.py run` requires root publication authority and the complete runtime asset manifest. It executes functional and unchanged official forwards separately on each view, with the original 3072 MiB / 600-second / 1536 MiB launch guard. Each successful output retains all 527 class scores and raw arrays; all four forwards must finish before numerical equivalence is reported. The fixed tolerances are absolute 1e-6 and relative 1e-5. No threshold or onset is selected.

The official DecisionLevelMax checkpoint is 327428481 bytes, publisher MD5 `70539c43c18b6a289b3199c503a82c5a`, under CC BY 4.0. It is distinct from the same-sized Cnn14 clipwise checkpoint. Acquisition preserves the original failed 58,720,256-byte partial. The explicit range successor uses exact 206 ranges, byte counts, HEAD date checks and If-Unmodified-Since. ETag and range-response dates are absent; timestamps are supporting information only. The assembled complete publisher MD5, length and observed SHA256 are mandatory before restricted `weights_only` loading. No unrestricted pickle fallback or silent Hub download exists.

Reported 1001 rows at 10 ms spacing comprise 31 coarse classifier rows repeated 32 times and nine repeated tail rows. The coarse step is 320 ms; convolution, pooling context and window boundaries further limit interpretation. These curves cannot establish exact first phonation, lexical identity, DJ taste, smoothness or professional audio judgement.

Source, protocol and small dependencies are frozen before publication. The completed model's observed SHA256 and runtime manifest are bound by a separate root authority; source identity is never rewritten to adopt weights later. The torchlibrosa wheel is imported from the temporary asset directory. The base Python environment is unchanged.

## Attribution

Official PANNs inference source: [qiuqiangkong/panns_inference at f673f604](https://github.com/qiuqiangkong/panns_inference/tree/f673f604ec6f4805a61c5b3be087e24776ec5fda), MIT. The runtime asset folder retains unchanged `models.py` and `pytorch_utils.py`; their exact URLs, hashes and MIT notice are published in this source packet. These upstream files, the checkpoint and dependency wheel stay outside Git. The first packaging check found trailing whitespace in the unchanged upstream Python files; none was rewritten to pass that check.

Official weights: [Zenodo record 3987831](https://zenodo.org/records/3987831), CC BY 4.0, Kong et al., PANNs: Large-Scale Pretrained Audio Neural Networks for Audio Pattern Recognition. No claim of endorsement is made.

Temporary frontend dependency: [torchlibrosa 0.1.0](https://pypi.org/project/torchlibrosa/0.1.0/), pinned wheel SHA256 `89b65fd28b833ceb6bc74a3d0d87e2924ddc5a845d0a246b194952a4e12a38cb`; exact published source and dependency identities are in SMALL-ASSET-MANIFEST.json.
