# Staged terminal-event role policy, version 1

`tail_transition.py` is a pure metadata selector for an explicit opt-in policy:
`terminal_transition_event_roles_v1`. It performs no decoding, DSP, model/API
calls, rendering, mastering or file publication. It does not replace the legacy
selector or activate itself. The calling runner and workflow remain separately
owned integration work.

This source stage requires actual failure-origin confirmation, independent
controls, source review and a bounded cloud run before activation. Source syntax
and metadata checks are not an audio or musical pass.

## Public interface

```python
select_tail_transition(
    tail_report,
    bed_frames,
    *,
    bed_bar_offsets_frames,
    expected_source_frames,
    expected_rate,
    expected_vocal_pcm_sha256,
    expected_observed_downbeats_frames,
    maximum_end_fade_frames=4410,
)
```

The caller must obtain expected source frames and rate from the actual native
source, the vocal PCM hash from its actual saved vocal array, and the downbeats
from the admitted source-bound rhythm grid. It must not copy these expected
bindings out of an arbitrary tail report. Nine effective offsets describe the
actual eight-bar bed; a repeated four-bar donor must already have its second-half
offsets expanded by the caller.

The report must have the existing `observed-tail-bar-energy-v1` schema and
`tail_analysis_complete` status. It must match source geometry, saved-vocal PCM
identity, and the exact supplied observed downbeats. Every complete interval and
the separately measured EOF span must match those native frame bounds. Each must
contain exactly source/drums/other/vocals roles with finite nonnegative RMS/peak
measurements within the existing input PCM amplitude bound, optional in-span
native rise positions, and the explicit non-phonation evidence flag. Source RMS
must match its source-role measurement. An empty EOF span requires null RMS,
peak and rise values; a nonempty one must retain exact frame-derived duration.

These are shape/provenance checks, not an independent recomputation of the
measurements. The actual producer/reference check remains necessary afterward.

## The arrangement decision

The event predicate is unchanged from the reviewed legacy selector:

- Compare the complete interval's source RMS with the quadratic RMS reference of
  the immediately preceding two complete intervals.
- Require the same relative **-3 dB** threshold.
- Require all subsequent complete intervals and the measured nonempty EOF span
  to remain below that same reference threshold.
- Require at least two complete forward intervals, or one complete forward
  interval plus at least **400 ms** of measured EOF span.

Find the **first** qualifying event before checking fit. Assign that event to
`previous_bar_frame`, where the unchanged assembler begins the blend and sweep.
Assign only its immediately next **observed downbeat** to `entry_frame`, where
the counted eight-bar bed begins.

If this single pair cannot retain the complete original tail, refuse. There is
no later-candidate search, explicit diagnostic override, inferred constant-BPM
anchor, EOF-as-downbeat insertion, tail crop or bed stretch. The defensive
no-next-event refusal exists, but the present complete-forward confirmation
normally supplies a subsequent observed interval endpoint. A quiet average after
the final event alone does not create a terminal-decline event or a new entry.

Without a qualifying decline, the legacy energetic-ending semantics remain:
every measured interval and the nonempty EOF span must stay above the same -3 dB
relative floor, then choose the latest existing tail-fit-eligible observed entry.
Its immediate preceding event supplies the transition start. Unsupported terminal
geometry still refuses; there is no search for a different pair to evade it.

## Geometry and final taper

The eight-bar offsets and selected transition must meet the same geometry used by
the existing assembler/reference contract: nine increasing native offsets, a bed
of exactly that length, complete original tail fit, consecutive observed events,
and the reference's existing **3%** bar-width tolerance. This selector applies
those existing checks before rendering; it does not alter their thresholds.

The effective final taper is:

```python
min(maximum_end_fade_frames, entry_frame + bed_frames - expected_source_frames)
```

This preserves the existing generic caller's semantics, including a shorter or
zero taper when less post-EOF space exists. It never demands a new 4,410-frame
margin and never lets the taper touch original saved-vocal samples.

The assembler remains responsible for actual source-prefix identity, unchanged
unity saved-vocal contribution through original EOF, periodic bed phase and exact
eight-bar output. The actual reference helper must run before one final uniform
master and the existing saved-file/body/peak checks.

## Result fields and refusals

The result retains the legacy-compatible entry/previous, fade-confirmation,
selection-reason, no-override, no-constant-BPM and full-tail-fit fields. It adds:

- `policy: terminal_transition_event_roles_v1` and integer `policy_version: 1`;
- `terminal_decline_event_frame` and `terminal_decline_event_role`;
- `physical_fade_onset_established: false`;
- effective `end_fade_frames` and `end_fade_start_frame`;
- the checked native/vocal/grid `source_evidence_binding`;
- `musical_acceptance: false` and `professional_qualified: false`.

`fade_onset_frame` remains only a deprecated compatibility alias for the qualified
event. Its explicit alias flag prevents treating that field as measured physical
fade truth. Energetic fallback has no decline event and retains null event fields.

Malformed or unsupported inputs raise `ValueError` with one closed, source-owned
reason beginning `tail_transition_`. No input values, filenames, paths, lyrics or
exception text are interpolated into those reasons. The legacy selector and its
diagnostic-override behavior are not called or relabeled by this module.

## Expected evidence cases and limits

For unchanged case-10 metadata from run 38778282140, the proposed interpretation
is a transition at frame 9,546,768 (216.48 s), followed by the observed eight-bar
entry at 9,651,726 (218.86 s). The 837,900-frame bed ends at 10,489,626, beyond
original EOF 10,469,340; its ordinary 4,410-frame final taper can remain after EOF.
This is an expected test oracle, not a run result from this source stage.

Case 04 should still refuse: its immediate next observed event leaves too much
original tail for the bed and has an irregular transition interval. Case 06
should still refuse under the existing terminal-confirmation rules. No case IDs,
sample positions or song identities are hardcoded in the selector.

The first relative energy crossing is not necessarily the recording's physical
fade onset. In a gradual fade, starting a transition at that qualified event can
already be late perceptually. Saved-vocal preservation is not proof of a clean
instrumental outro, stem purity, correct lyrics or tasteful phrase selection.
Neither this policy nor its reference gate establishes professional listening.
