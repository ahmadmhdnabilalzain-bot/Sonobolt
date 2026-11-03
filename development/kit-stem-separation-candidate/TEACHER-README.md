# Recorded-source extraction check

This follows the executed Rxbyn pilot at source9e3716aa11f11278ca046ffe6825312c04f19f15. It tests the same trained separators against a known answer using CC0 recorded bass drum, snare, plucked double bass and bowed double bass. Vocal cue work remains paused.

The original files are pinned by publisher Git revision, byte size and Git blob identity. Fresh raw SHA256 and native geometry freeze before resampling, fixed event placement or inference. The complete recorded tails remain intact or the fixture refuses. Named kick, snare and bass references are saved before their sum becomes the actual model input. Gain, timing and model parameters are never fitted to the outputs.

## Predeclared engineering criteria

These finite criteria are declared before the first model measurement. They are an engineering screen, not certification of perceptual purity, professional judgment or broad music coverage.

- Named kick and bass raw SNR must each be at least10dB; no fitted delay, gain or target permutation.
- Kick SNR must improve by at least3dB over the broad drums signal explicitly used only as a kick proxy.
- Each named kick/bass absent-target energy must be at most1% of its reference energy over this fixed30second study.
- Every declared kick event must have a measured reference-relative attack crossing; its absolute crossing difference must be at most10ms. This simple energy crossing can be confounded by overlapping tails and does not establish semantic musical onset.
- The known mixture has no vocals or accompaniment. The total energy allocated to those empty targets must be at most1% of mixture energy.
- Original source/model/code identities, complete saved references, finite samples and original resource guards must pass independently of these scores.

Failure records the cause and holds clean-extraction acceptance. A successful workflow only means the measurement executed. A direct MDX forward on the true recorded drum mixture is a separate diagnostic if the cascade fails, under a fresh original guard; it must not be silently included in the one-forward budget or fitted to improve scores.

The fixture covers acoustic bass drum and double bass. It does not establish every kick style, bass instrument or genre, and does not supply a dedicated clap target. All original metadata and failures stay visible.
