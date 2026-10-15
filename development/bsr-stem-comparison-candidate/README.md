# Recorded-reference BS-RoFormer front-end trial

The original HDEMUCS-to-MDX cascade failed the frozen kick screen on the four
recorded acoustic sources: kick SNR 4.429 dB and four energy crossings outside
10 ms. Direct MDX on the known kick-plus-snare input subsequently reported
37.136 dB kick SNR and all twelve energy crossings at zero offset. These results
support an upstream input or cascade contribution on this fixture. They do not
establish the sole cause on all natural recordings.

This trial replaces the broad separation stage with the original author's
four-stem BS-RoFormer checkpoint and paired configuration from
[release v1.0.12](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.12).
It reuses the pinned author's model and overlap-add inference implementation.
The four outputs are drums, bass, other accompaniment and vocals. There is no
dedicated kick head in this first trial; individual kick separation is **not
measured** by the broad-drum score.

## Fixed comparison and predeclared screen

The same original CC0 recordings, reference constructor, complete tails, fixed
gain, event placement and measurement definitions remain in use. Fresh file and
decoded-PCM identities freeze before inference. Prior cross-job WAV/PCM equality
remains unverified because the first compact return omits audio and PCM hashes;
WAV container timestamps can change without changing samples.

The named drum reference is the actual saved FLOAT32 sum of known kick and
snare, with the union of their event supports. Comparing the complete drum
output only with a kick would count the intended snare as error, so that old
kick-proxy metric remains diagnostic only.

Before the first BS-RoFormer measurement, the following finite engineering
screen is declared:

- Named **combined drums** and **bass** raw, unshifted SNR each at least 10 dB.
- Each named target's absent-region energy at most 1% of its reference energy.
- Combined allocation to the known empty vocals/other targets at most 1% of the
  actual saved mixture energy, including overlap cross terms.
- Exact source/model/configuration/code identities, current reference owners,
  finite samples and original resource guards pass separately.

These are new combined-drum group measurements, not a replacement or relaxation
of the earlier individual-kick criteria. No gain, delay, target permutation,
EQ, clipping or output normalization is fitted to improve scores. Snare/kick
attack diagnostics remain distinct from semantic onset or isolated decay;
recorded tails overlap some following events.

## Faithful CPU inference and limits

The trained weights and original chunk length remain unchanged. The paired
configuration's `flash_attn: true` uses the author's PyTorch SDPA path, including
its CPU branch. No external GPU flash-attention package or GPU execution is
claimed. CPU device, FP32, disabled autocast and inference batch size one are
explicit runtime settings. The manual-attention alternative was rejected in
source preflight because its score and softmax tensors would exceed the
existing memory boundary; no observed OOM is claimed.

All functional execution occurs on Ubicloud under the original 600-second /
3,072-MiB guard, with original headroom checks. A resource failure stays a
failure. This first run makes one logical BS-RoFormer separation call and zero
HDEMUCS or MDX calls. Only after a useful front-end result will a separately
verified full cascade be evaluated.

The checkpoint is downloaded from its original public author release. Its
published size and paired configuration hash are checked, and a fresh raw
checkpoint hash freezes before restricted tensor-only loading. An original
publisher checkpoint SHA is not invented when one is unavailable. Code is MIT;
commercial eligibility of the checkpoint remains unverified. This is a research
trial, not production activation, commercial readiness or professional hearing.

The latest intro policy remains: preserve the song's drum/bass sound and groove,
remove vocals and check leakage, and subdue melodic accompaniment with gentle
level/EQ choices for blending. A blanket 30–500 Hz filter is not part of this
trial. Final delivered audio retains the user's −3 dB peak ceiling and preserves
dynamics; internal diagnostic outputs are not presented as mastered delivery.
