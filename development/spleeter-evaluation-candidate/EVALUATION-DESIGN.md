# Smallest installed-only CPU separation experiment

Design only. No environment, model, media, production module or inference driver
is changed by this document. The acquisition candidate is implemented after the
actual 48-case RED, with GREEN still pending. Actual model acquisition/setup/
execution remain separate parent-reviewed steps.

## Environment and boundary

Use an isolated **Python 3.11** environment with Spleeter **2.4.2**,
TensorFlow **2.12.1**, tensorflow-io-gcs-filesystem **0.32.0**, NumPy **<2**, and
the publisher's compatible dependency closure. Resolve and record a CPU-only
platform package inventory and download size before installation. Keep DJAI's
current NumPy 2.2.6 environment unchanged. Do not install the evaluation dataset
extra or invoke model providers that acquire files.

The eventual worker builds the graph only from reviewed publisher library code;
it does not execute `model.meta` or import a graph from an unverified path. It
restores the locally verified checkpoint after the complete installed inventory,
original notices and acquisition receipt have been checked. Disable GPU and
export multiprocessing, use one worker with two CPU threads, and record the
exact package/configuration fingerprints.

Use an installed-only provider that returns the exact verified model directory
and raises for any missing/stale member. Recheck source and model identities
after processing. The default upstream provider can download missing files;
environment flags alone are not proof of offline behavior. Tests must explicitly
show no transport call when an asset is missing/corrupt. A future outer network
restriction can add evidence; no OS network sandbox is claimed here.

## One source, one bounded worker

Choose **one** of these initial technical inputs, before inference:

1. Existing unchanged PJS `pjs100_song.wav`, 1599172 bytes, SHA-256
   `55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa`.
   The original has 531692 mono PCM24 frames at 48000 Hz, approximately
   11.0769167 seconds. Relative location:
   `benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav`.
   Reuse the existing publisher CC-BY-SA-4.0 notice and provenance from
   `../optional-adapter-evaluation/REAL-LYRIC-REFERENCE.md`; preserve the source
   bytes. Canonical stereo/44100 resampling is a separately recorded derivative.
   The record is a previously used development example from one singer and has
   no independent four-stem reference. It tests actual human-vocal execution,
   not four-stem separation accuracy or unseen-song generalization.
2. If that exact authorized source is unavailable, a deterministic short stereo
   tone/pulse fixture can test execution and output geometry. Record that choice
   as synthetic; do not substitute it silently for a promised human recording.

Do not supply lyrics, phoneme labels, score notes, expected instrument fractions
or listening judgments to the model. Do not acquire another dataset for this gate.

The outer parent guard remains **600 seconds / 3072 MiB process-tree RSS /
256 MiB available-RAM floor / at least 1536 MiB launch headroom**, with one
selected source and no retry loop that starts a fresh budget. These are proposed
existing guard limits, not predicted Spleeter consumption. Keep any future
connected automatic-analysis route within its original whole-job deadline and
render reserve. Do not reuse HDemucs memory measurements as Spleeter evidence.

## Required actual receipt

- Source-before/source-after hash and original/canonical frame geometry.
- Exact official archive and extracted-member identities, source-code/package
  identities and all configuration fields, including `F=1024`, two channels,
  44100 Hz, four named stems, no multichannel-Wiener refinement for this first run.
- Actual CPU attempt/completion, elapsed time, sampled process-tree RSS,
  available-memory minimum, guard identity, return code and preserved stderr.
- Four finite, aligned float stereo stem files, exact expected frame count,
  per-file hashes/peaks and independently computed reconstruction residual.
  Do not normalize each stem independently to make this check look better.
- Explicit errors for missing/corrupt assets, absent outputs, nonfinite audio,
  wrong channel/rate/frame counts, identity changes or exhausted resource bounds.
  Empty or uncertain model evidence is not vocal absence.

The default model omits frequencies above approximately 11 kHz, so a full-band
reconstruction residual can be nonzero by design. Record that loss; do not choose
a permissive error threshold after observing the result. This technical pilot
must not replace the renderer's full-band music with these stems or claim a
professional-quality separated output. Higher-band configurations and conversion
to ONNX are separate changes outside this candidate.

Only after acquisition, installed-only execution and resource/output receipts
exist should an adapter integration be proposed. No mixing-plan, automatic
selector, schema or production model registry change belongs in this experiment.
