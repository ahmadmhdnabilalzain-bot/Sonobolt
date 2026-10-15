# Read-only tail endpoint diagnostic

This packet measures existing recordings without choosing a cue, changing a
policy, trimming a tail, running a model, rendering an arrangement, mastering,
or calling a provider. It addresses the nine retained tail refusals from run
`38787814013` at head `73e9122b121ad2419eb5d2483e351d96724edf77`.
It produces diagnostic JSON. No customer audio export or musical pass follows.

## Probe interface

```text
python -B development/playlist24-engine/tail_endpoint_probe.py \
  --job <normalized PRIVATE-RENDER-JOB.json> \
  --grid <retained GRID.json> \
  --tail <retained TAIL-MEASUREMENTS.json> \
  --donor <retained DONOR.json> \
  --work-root <fresh output directory>
```

The public Python function is
`probe(job_path, grid_path, tail_path, donor_path, work_root)`, with path arguments.
It returns the same dictionary it writes exclusively to
`ENDPOINT-MEASUREMENTS.json`. Every output directory must be fresh. It never
deletes or overwrites an input.

The job must declare the normalized five-role set. Only source, drums, other and
vocals are measured; bass is not needed for this endpoint question. Each measured
role must be its expected regular, nonsymlink `<role>.wav` beside that private
job, with the exact declared SHA-256. All four must be stereo, native 44.1 kHz,
equal length, and at most the existing 600-second pilot bound. No crop, padding,
sample-rate conversion, time shift, filter or gain is performed by the probe.

The retained grid must bind the actual normalized source file SHA-256 and exact
native sample rate. Downbeat anchors must be ordered actual members of the beat
list with their recorded indices. The tail must bind that same frame clock,
last 13 observed downbeats, exact EOF partial geometry, and a whole vocal PCM
SHA-256. The probe streams every original FLOAT32 frame and verifies that vocal
digest using the existing little-endian, interleaved FLOAT32 hash convention.
File identities are checked again after measurement. Report inputs and references
are represented by hashes and byte counts, never private file paths or URLs.

## Measurements

Each role is read in chunks of at most 4,410 frames (100 ms). This bounds probe
array memory independently of song length. The full original PCM is hashed,
while only the last `min(60 seconds, source duration)` is retained as statistics:

- Absolute native `start_frame`, `end_frame`, and exact frame count per bin;
- Combined and per-channel RMS and sample peak;
- Exact zero-sample count for each channel;
- Whole-original PCM SHA-256 and full decoded frame count.

The retained measurement interval ends at the actual full EOF, with at most
600 bins per role. The first measurement bin starts exactly at the selected
final-60-second window boundary; a final short bin remains short. No zero
padding or invented final anchor is introduced. Unexpected short reads,
nonfinite PCM, wrong native geometry or extra frames after the declared EOF
refuse publication.

The reference section records the endpoint of the last interval containing the
nominal observed number of beats, its preceding anchor, donor median width and
relative width discrepancy. It also records the final observed beat/downbeat,
last five interval beat counts and original EOF-partial duration. These facts
do not select that endpoint, certify its phase, call a malformed terminal
interval a complete bar, or extrapolate a new beat beyond the model output.

## Fixed nine-case wrapper

```text
python -B development/playlist24-engine/endpoint_case.py \
  --artifact-root <already verified saved-stem artifact> \
  --expected-sources <all30 independent original pins> \
  --baseline <ENDPOINT-BASELINE.json> \
  --order <04|06|14|15|20|21|22|28|30> \
  --work-root <fresh case directory>
```

The Python function is
`endpoint_case(artifact_root, expected_sources_path, baseline_path, order, work_root)`.
It accepts paths and an integer order. `load_adapter(name)` is the explicit
owned-module seam for launch, normalize, tail_endpoint_probe and batch_render.

The wrapper requires the exact 279,583-byte baseline bundle with SHA-256
`853ce87b529506f239d1295a40b1ee05c01884a2259fa58e82ede176b617793d`, its exact
run/head/schema and nine-case set. It validates all 30 independent original
source pins before selecting one of the fixed nine orders. Provider/GitHub
credentials must not be injected.

It reuses the existing seven-file byte-verified recovery into `case/analysis`,
then the existing whole-file normalizer into `case/analysis/common`. It writes
parsed baseline reports under `case/baseline` and calls the probe with the
new normalized private job. If the newly normalized source SHA-256 or vocal PCM
differs from the retained authority, measurement refuses. Reusing normalization
does not invoke the rhythm model or invent a grid. The normalizer's existing
whole-file diagnostics and memory requirements remain separate from the probe's
small chunk bound.

On normal success or a caught exception, `finally` invokes the unchanged
`cleanup_owned_intermediates(case)` allowlist. It removes only the established
replayable PCM buffers and retains native saved inputs, identity reports,
baseline copies, endpoint statistics, and the create-only cleanup plan. The
wrapper records free bytes before work, before cleanup and after cleanup, and
keeps the existing 3 GiB scratch admission floor. `CASE-RESULT.json` records the
fixed phase and exception type on failure, without exception messages, private
paths or provider payloads. Only complete measurements plus successful cleanup
produce `endpoint_diagnostic_complete`; failure returns CLI exit 2.

The caller must place the entire case under one 600-second/3,072-MiB supervisor.
There is no nested inference or separate per-step budget. A hard supervisor
kill cannot guarantee Python `finally` runs; the caller must invoke the same
idempotent owned cleanup after the guarded exit as recovery. The source does
not claim an internal deadline or a cleanup guarantee after process death.

Artifact publication must retain selected JSON diagnostics only. Recovered
private native recordings, intermediate PCM and private local manifests are
not customer exports and must not be included in a diagnostic artifact.

## Interpretation limits

Low RMS, an isolated sample peak, or even an exact-zero interval is not a lyric,
last-word, or voice-absence classifier. Whole-partial averages can hide a loud
beginning; the bins expose that timing for a subsequent decision. Separation
leakage and quiet sustained voice remain possible. A missing pulse after the
last model event is not itself evidence of a bad detector or a metrical bar.
This diagnostic cannot authorize deleting accompaniment, shortening a vocal,
changing the eight-bar policy, or claiming professional listening acceptance.

Local verification is limited to Python AST, interface/constant checks, file
identities and documentation whitespace. Independent controls and actual
supervised cloud measurements remain required; no target or audio execution is
performed during this source preparation.
