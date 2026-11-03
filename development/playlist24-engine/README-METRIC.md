# Official BeatThis minimal versus DBN comparison

Source-only pilot. No local installation, compilation, target tests, inference or
audio processing has run. Canonical model/renderer defaults remain unchanged.

## Exact official sources and cloud dependency recipe

- BeatThis `v1.1.0`, commit `ad7974846029835307ba19a3d5cefbf40b243041`:
  https://github.com/CPJKU/beat_this/tree/ad7974846029835307ba19a3d5cefbf40b243041
- Official Postprocessor: `beat_this/model/postprocessor.py`, `type='minimal'`
  versus `type='dbn'`, fps50. DBN uses madmom with joint three/four-beat states,
  min/max55/215BPM and transition_lambda100; no forced-four replacement.
- madmom pinned official commit `27f032e8947204902c675e5e341a3faf5dc86dae`:
  https://github.com/CPJKU/madmom/tree/27f032e8947204902c675e5e341a3faf5dc86dae

Upstream BeatThis explicitly recommends Git madmom for modern Python/NumPy;
the old PyPI release is incompatible with the documented modern environment.
Pinned madmom pyproject requires NumPy>2 and Cython, setup requires SciPy>=1.13.
Use the existing CPU torch/torchaudio matching versions from the working pipeline.
This proposed build recipe is not a claim of successful compatibility testing:

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3 Cython==3.1.4 setuptools==80.9.0 wheel==0.45.1 mido==1.3.3 pytest-runner==6.0.1
# Acquire sources at the exact commits above; verify SHA/commit and retain receipt.
# Clone madmom WITHOUT recursive submodules: DBN needs no madmom model weights.
# Before wheel build, add only the own code-only initializer below; no NC files.
python -m pip install --no-deps --no-build-isolation PATH_TO_PINNED_MADMOM_SOURCE
python -m pip install --no-deps PATH_TO_PINNED_BEAT_THIS_SOURCE
```

The official madmom initializer eagerly imports `.models`, whose original gitlink
is `7e3dc1b0cad499792767074d03c38b194b9b0a79`. That repository licenses ALL files,
including its registry loader, under CC-BY-NC-SA4.0. Acquire NONE of its files or
weights for this pilot. Do not silently replace those files with empty arrays.

Instead, create this four-line **own code-only packaging adaptation** at
`madmom/models/__init__.py` before the wheel build:

```python
"""DJAI code-only packaging adaptation; pretrained madmom models excluded."""

def __getattr__(name):
    raise RuntimeError('pretrained_madmom_models_not_installed')
```

Record its own exact SHA and the original excluded gitlink in the build receipt;
never describe the resulting wheel as an untouched upstream installation. No
upstream DBN/HMM algorithm is patched. Source inspection found model-constant
imports inside neural-network constructors, not the DBN path. The fourth genuine
installed-dependency control must prove official DBN import/decode works and an
attempt to request a pretrained registry constant fails explicitly. If import
requires another model constant, stop with that exact evidence; do not invent it.

Preserve MIT BeatThis notices and BSD madmom code notices. No NC loader code,
model registry, notices text or pretrained weights are copied into the adapted
package. The excluded registry license is documented as the reason for this
explicit packaging boundary, not misrepresented as BSD. Keep source/commit,
packaging-adaptation identity and compiled-extension identities in build receipts.

## Guarded invocation

Use the already known canonical small0 checkpoint via an explicit local path,
SHA256 `6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b`.
No automatic URL fallback is permitted. Run under the existing external
600-second/3072-MiB process guard after fresh normalized-input admission:

```sh
python -m pytest development/playlist24-engine/test_metric_decoder.py
python development/playlist24-engine/metric_decoder.py --source COMMON_SOURCE.wav --source-sha256 EXPECTED_COMMON_SHA --checkpoint SMALL0.ckpt --normalization NORMALIZATION-RESULT.json --work-root FRESH_OUTPUT
```

One official Audio2Frames forward pass supplies identical full-song raw logits to
both official postprocessors. Source is genuine44100stereo FLOAT on its normalized
clock, separately joined to original native geometry and identity through N.
`RAW-LOGITS.npz` retains unmodified logits; **do not upload it as a metadata artifact**.
Retain `METRIC-ANALYSIS.json` with its NPZ identity, both complete event lists/native
frames, descriptive tempo alternatives, downbeat spacing histograms and code/model
identities. Zero-origin frame conversion does not establish musical bar correctness.

The first three controls use synthetic inputs/mocked inference and processor seams;
they test source/model/clock binding, same-logit reuse and mutation/refusal behavior.
The fourth uses the real installed official DBN on synthetic logits; real model
forward behavior and song metric interpretation still require the genuine pilot.
DBN may infer different events or retain83/166 ambiguity. No result here selects
a meter, certifies eight bars, suppresses earlier vocals or authorizes rendering.
