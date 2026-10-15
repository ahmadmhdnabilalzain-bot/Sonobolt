# Staged terminal event with two bounded roles, version 2

`select_tail_candidates` proposes one source-bound outro position using the
earliest qualified terminal-decline event. Its policy identifier is
`terminal_event_two_roles_v2`, version `2`. The existing public
`select_tail_transition` policy remains unchanged. Neither function processes
audio, calls a model/provider, changes a gain or publishes a recording.

This is an explicitly staged policy. Its source syntax and metadata are not an
audio pass, professional judgment, or universal track support. Independent
controls, source review, and an actual guarded cloud run remain required. The
parent-owned renderer chooses whether to opt in; this module does not activate
itself or change the legacy default.

## Why two event roles

The same measured decline anchor can serve as the beginning of the eight-bar
bed, with the preceding observed interval carrying the transition, or as the
beginning of that transition interval, with the next observed anchor starting
the bed. Those are different constructions around one measured event.

The latest fixed transition-start policy refused previously generated orders
02 and 05 because their immediate following observed intervals were short:

| Retained case | Earliest event | Preceding anchor | Following anchor | Following interval | Bed median |
| --- | ---: | ---: | ---: | ---: | ---: |
| 02 | 5739174 | 5651856 | 5805324 | 66150 | 88200 |
| 05 | 10401426 | 10303524 | 10474632 | 73206 | 97902 |

These are source-clock sample positions from retained diagnostic metadata,
not reconstructed beat anchors or a listening assessment. The preceding
intervals have acceptable geometry; the following intervals are about 25%
shorter than the donor-bar median. Accepting either following interval by
relaxing the existing 3% geometry condition would hide the discrepancy.

V2 instead tests the event as a bed entry first. Only if that exact construction
fails full-tail fit or unchanged transition geometry does it test the same
event as transition start. The retained order-10 geometry motivates the second
role: the earliest event's remaining source tail does not fit the bed, but its
immediately following observed anchor can fit. The new policy does not search
for a later decline, select an arbitrary quiet anchor, crop the original tail,
or invent an anchor at EOF.

## Public interface and bindings

```python
select_tail_candidates(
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

The keyword arguments are identical to V1. The caller supplies source length
and rate from the actual decoded source, vocal PCM digest from its actual
aligned vocal array, donor offsets from the actual effective eight-bar bed,
and observed downbeats from the source-bound rhythm result. Copying expected
values from an untrusted tail report would not independently bind evidence.

The existing `_evidence` validator is shared without changes. It binds the
native clock, vocal identity, exact observed-anchor list, every complete
observed interval, all four role measurements, and the measured terminal
partial through the actual source EOF. The bed must have exactly nine integer
offsets defining eight positive intervals; their widths must remain within
3% of their median. There is no BPM-derived or fabricated EOF anchor.

## Decision order

1. Validate complete source-bound evidence and exact eight-bar bed geometry.
2. Find the earliest decline event without considering fit. Preserve V1's
   negative 3 dB RMS-amplitude threshold against the preceding two intervals,
   persistence across every later complete interval and nonempty EOF partial,
   and confirmation by either two complete intervals or one complete interval
   plus an EOF partial lasting at least 400 ms.
3. Test `bed_entry`: entry is that event and transition start is its preceding
   observed anchor. Require every original frame through EOF to fit in the bed
   and require the transition interval to satisfy the unchanged 3% geometry.
4. Only after that candidate is refused, test `transition_start`: transition
   begins at the same event and entry is the immediately following observed
   anchor, under the exact same checks.
5. If both fail, refuse with
   `tail_candidates_earliest_event_both_roles_refused`. Never search later.

When no qualifying decline exists, the existing energetic-ending fallback is
preserved: all later evidence including EOF partial must remain energetic;
choose the latest original-fit observed pair, then check the unchanged 3%
geometry. An invalid fallback interval is refused without searching backward
for another interval.

## Returned evidence

The result keeps V1-compatible entry, previous-bar, evidence-binding,
confirmation, and taper fields. It adds:

- `policy: terminal_event_two_roles_v2` and `policy_version: 2`;
- `terminal_decline_event_role`: `bed_entry`, `transition_start`, or `None`
  for the unchanged energetic fallback;
- `candidate_ledger`: one or two evaluated dictionaries containing
  `event_role`, `entry_frame`, `previous_bar_frame`, `status`, and
  `refusal_reason`. The first successful candidate stops evaluation. Every
  reason comes from closed source-owned constants, not provider content.

The full original source tail and aligned original vocals must remain in the
subsequent assembly. The final taper remains
`min(maximum_end_fade_frames, entry + bed_frames - source_frames)`, so it starts
at or after the source EOF and does not impose an extra post-EOF margin. The
assembler, source-reference checks, single uniform-gain master, saved-body
proof, and peak ceiling remain separate mandatory renderer responsibilities.
This selector does not relax, bypass, or attest to those checks.

`physical_fade_onset_established`, `musical_acceptance`, and
`professional_qualified` remain false. The first sustained threshold crossing
is an engineering event hypothesis; it is not proof of physical fade onset,
phrase semantics, vocal absence, or perceptual smoothness. The deprecated
`fade_onset_frame` field remains explicitly identified as an event alias.
