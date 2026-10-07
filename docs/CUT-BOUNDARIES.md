# Shared observations at proposed source cuts

## Purpose and interface

The planner can now inspect existing note and word timing at an explicitly proposed source cut, using the same interval and coverage rules as loop analysis. This is a pure observation over saved estimates. It does not infer chorus/phrase boundaries, read source audio, select a transition, or establish that a cut is musically suitable.

Implementation: [cut_boundaries.py](../src/djai/cut_boundaries.py). Tests: [test_cut_boundaries.py](../tests/test_cut_boundaries.py). Existing [loop_regions.py](../src/djai/loop_regions.py) imports the shared helpers; it does not retain a second implementation of their rules.

```python
context = prepare_cut_evidence(report)
result = observe_cut_boundaries(context, [
    {"id": "source_entry", "time_seconds": source_start},
    {"id": "source_exit", "time_seconds": source_start + source_duration},
])
```

Prepare each source context once and reuse it across candidate plans. A context is a snapshot with read-only interval arrays, source identity/duration, consumed-input digest and implementation identity. The source needs SHA256 and duration; a source path and rhythm branch are not required. Prepare a new context when consumed note/word estimates or provenance change.

Each query accepts 1–128 unique named cuts, with finite times in the closed source interval `[0, duration]`. IDs are nonempty strings of at most 128 characters. Times stay as provided on the **original source timeline**; the helper does not quantize to 44.1 kHz, snap to beats, apply a margin or transform by tempo.

## Four actual source cuts

For the existing two-deck plan, the relevant source positions are:

| Source | Entry | Exit |
|---|---|---|
| Outgoing A | `first_start` | `first_start + first_duration` |
| Incoming B | `second_start` | `second_start + second_duration` |

The incoming exit **does not divide duration by `second_tempo`**. That division belongs to output-duration accounting. For example, source start 5 s plus source duration 4 s exits at source time 9 s even when tempo is 1.25.

The overlap-region comparison in `passages.py` serves a different purpose: A's overlap start is an automation boundary, and B's overlap end is a point where B continues playing. Neither should automatically be treated as a source cut or rejected because a note/word crosses it. The shared helper observes whatever positions the caller explicitly supplies; caller integration is responsible for distinguishing cuts from automation boundaries.

These are proposed source positions. Actual decoder trimming, resampling, time-stretch mapping and rendered frame accounting require their separate execution checks.

## Per-cut result and uncertainty

`result["cuts"]` preserves query order. Every cut contains `id`, `time_seconds`, and separate `notes`/`words` observations:

- `status`: `estimated` or `unknown`.
- `count`: total observed intersecting predictions, or `null` when timing coverage is unknown.
- `event_indices`: at most 128 source-order references.
- `reported_limit`: 128.
- `omitted_count`: known count beyond the reported indices, or `null` for unknown coverage.

An interval crosses only when **`event.start < cut < event.end`**. A cut exactly at an event onset or end does not intersect its interior. Polyphonic notes remain separate observations. Words use the existing windows/segments/words traversal order. Overlapping or repeated predictions are not silently deduplicated, so counts are not necessarily counts of unique real-world events.

The existing loop coverage policy is preserved:

- A missing note or lyric branch is unknown.
- A present note branch must be complete, source-matched and contain an explicit bounded `note_events` list. A complete empty list yields zero **observed note predictions**, not proof of no audible notes.
- Word coverage requires a segment with explicit word timing and accepted status, or the legacy unspecified-status form. Skipped windows, uncovered gaps and empty word output remain unknown.
- Word segment coverage includes its exact endpoints, as in the pre-existing loop helper. A zero there still describes retained predictions, not guaranteed recognition of every word on either side.
- Existing incomplete, malformed or source-mismatched evidence raises `ValueError`; it is not silently relabelled as an empty successful analysis.

Per-cut status is authoritative. The older loop object has a coarse top-level status that can say `estimated` when a particular boundary is unknown; the new interface deliberately maps the boundary-specific status/count instead.

`status: complete` on the outer result means the query was evaluated. It does not make its notes/words known, verified or absent. There is no automatic preservation, rejection, scoring or threshold policy in this helper. A planner can use observed intersections as explicit evidence while retaining unknown coverage independently.

## Bounds and provenance

Sources are limited to 1,200 seconds, matching analysis reports. Note and flattened word intervals are each capped at 100,000; lyric window/segment counts are bounded too. Interval counts are checked before unused pitch-bend arrays are copied. The shared projection retains interval times, word text, segment/window coverage/status and estimator provenance. Unused activations, note bends, worker-resource arrays and unrelated rhythm data are excluded from cut contexts.

The existing projection limits remain: up to 1 MiB of branch provenance and 32 MiB of projected serialized inputs. Counts/indices are bounded independently of transcript language; original-script text participates in identity without transliteration. Branch duration agreement allows the existing 1 ms tolerance, and interval validation preserves its existing end tolerance. Requested cuts themselves are not silently clamped beyond source duration.

The result retains source SHA256/duration, `analysis_inputs_sha256`, a query SHA256 binding source/input identity and ordered named cuts, and an implementation fingerprint. The module reads its own code for that fingerprint and records the NumPy version in the hash. It does not rehash source audio, download models, run inference or modify a report.

## Loop compatibility and verification

The shared extraction retains the legacy helper behavior and default rhythm-inclusive loop input projection. Existing loop output fields, the strict crossing predicate, word coverage semantics, index ordering, per-boundary nullable counts and persisted loop validator remain unchanged. Generic cut contexts use the same projection with rhythm explicitly excluded; loop contexts still include rhythm. Implementation fingerprints naturally change with code changes, while identical consumed loop data retain the same input digest.

Focused verification passed **74 tests in 24.02 seconds**, exit 0: **35 new cut-boundary tests and 39 existing loop tests**. New tests include explicit old-helper output and input-digest parity, absent/empty/partial coverage, overlapping notes, original-script text, immutable snapshots, provenance changes, bounded index truncation, malformed source/event/query inputs, unrounded times, and the incoming source-end/tempo distinction.

Only lightweight synthetic cut/loop checks ran in this step. Candidate integration and the subsequent complete project test suite belong to the parent task. These tests establish the exercised interval arithmetic and provenance behavior; they do not establish transcription accuracy, musical phrase protection or artistic transition quality.
