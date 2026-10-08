# Source-bound clock quantization: supplemental RED

This is a new eight-case packet against the unchanged parser `0e1b713c` and
driver `55a1c95f`. The original ten cases already passed in guard
`380aef233cc04422afc786b01f51f9c4`; their source, fixture, test and freeze remain
byte-identical. No supplemental case has been executed locally. Implementation
must wait for the parent's actual RED result.

## Concrete admission gap

The fixed preparation metadata retains decoded 16 kHz clocks of 216.55525 and
233.63325 seconds. Its original 44.1 kHz header clocks are 216.555238 and
233.63322 seconds. Production `audio.load_audio` independently reports
`round(native_decoded_frames / native_sample_rate, 6)`; the production report
does not expose the frame count itself. The parser currently requires identical
floating-point durations, so the first authentic pair cannot satisfy that check.

These are source-bound preparation scalars, not proof that a future genuine
decoder will produce the expected clock. If that future report does not match
the expected original source SHA, native rate and native rounded clock, admission
must fail. No source search, replacement or reference-time adjustment is allowed.

## Small additive contract, earned by these tests only

An optional `descriptor.clock_metadata_reference` has the existing physical
`path`/`bytes`/`sha256` shape and points to the already retained `prepared.json`.
Its content is read and parsed only after both rendered predictions are frozen,
alongside the original publisher JSONL. Without this field the existing exact
clock rule and legacy derived-JSON route remain unchanged.

For each of the two original source rows, the proof must relate:

- The actual saved analysis report's SHA, `sample_rate_hz` and rounded duration.
- The preparation item's `original` and `canonical.original` source identity.
- Its `canonical.container_header` rate and duration, which are header evidence.
- Its `canonical.canonical_frames`, `canonical.canonical_sample_rate_hz`,
  `canonical.decoded_duration_seconds`, `canonical.decoded_minus_container_seconds`
  and `audio_duration_seconds`, without rebasing any value.

The native integer frame count must be uniquely inferable from the actual
six-decimal report clock and rate, with a verified round trip. It is explicitly
labelled **inferred**, not decoder-observed. The retained frame count must equal
the exact integer ceiling of the inferred native count rescaled to 16 kHz, and
its declared retained duration must equal frames/rate. A global epsilon is not
this contract. A coherent one-second change still fails.

The text-free result adds `provenance.clock_metadata_reference` and ordered
`provenance.source_clocks` rows containing the source SHA, both original clocks
and rates, retained frame count, explicitly inferred native frame count, and an
`unknown_tail` interval between the two declared endpoint clocks. That interval
is a conservative declared-clock discrepancy, not evidence of audible material,
silence, voice absence or actual decoder-frame observation. Original publisher
line times and retained reference duration stay unchanged. No inferred warp or
time shift is applied to annotations.

The connected driver must retain the original clock file's bytes and physical
identity through the existing final callback-free proof, and hand off the
original saved report rate as well as its SHA/duration. A post-publication change
to the clock file must retract all scores. The parser code and descriptor remain
part of the existing immutable authority; no policy, source pins, resource cap,
source pair, model or scoring changes are proposed.

## Eight cases and predicted RED

1. Both published clock pairs are admitted with original line times, both clocks
   and explicit unknown tails. **Expected failure:** current exact equality.
2. A close duration difference without bound preparation evidence is rejected.
   **Expected control pass.**
3. A material one-second retained-clock shift, even with reissued preparation
   bytes, is rejected. **Expected control pass.**
4–6. An explicit proof cannot be ignored even for exactly equal durations:
   wrong original source, inconsistent retained frame count and stale file bytes
   are rejected. **Expected failures:** current parser ignores the new field.
7. Genuine connected planning, selection and two render publications precede
   clock-file reads; the saved real fixture report rate is retained. **Expected
   failure:** no clock read/provenance in the current implementation.
8. A reached terminal callback changes the clock file after genuine two-render
   scoring and must retract scores. **Expected failure:** current driver omits
   the declared clock file from retained output authority.

The pure cases use invented metadata with the published numeric scalars; their
40-second synthetic source bytes do not establish authentic media geometry.
The connected cases use the owned actual 40-second/8 kHz WAV header and numerical
facade already declared by the original fixture. They retain the genuine shared
analysis context, planner, selector, controls and renderer publication checks.

Expected combined result before repair: **18 cases, 6 failures, 12 passes**.
This prediction is not an executed result. The parent runs the command under
the existing sampled 600-second/3072 MiB guard; no local project imports, tests,
audio reads, model execution or corpus acquisition were performed.

```text
PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/jam-alt-publisher-reference-candidate/test_publisher_reference.py development/jam-alt-publisher-reference-candidate/test_clock_quantization.py --junitxml=.runtime/cloud-reports/jam-alt-clock-quantization-red.xml
```

The separate launcher final-callback issue remains independent. This packet
does not authorize an authentic launch or establish music/transition quality.
