# M-DJCUE annotation-only preparation

## Acquisition and verification

Prepared from [M-DJCUE](https://github.com/MZehren/M-DJCUE) revision `7fd692c793a4a4744ab61e409854302269b0974c`. Downloaded 697,070 bytes in total, including publisher tree metadata, 134 JAMS files, README, namespace schema and GPL-3.0 LICENSE. This is below the 2 MiB transfer cap. No audio, model or package acquired; no inference. Each payload was checked against pinned Git tree size and Git blob SHA1; local SHA256 is recorded. A second run used zero network bytes and reproduced all outputs without modifying originals.

Files: `benchmarks/djcue-annotations/original`, `publisher-tree.json`, and `inventory.json`. Script: `scripts/prepare_djcue_annotations.py`. Acquisition uses 64 KiB reads, per-request timeout30 seconds, total600-second deadline, exact selected paths and no changed-file overwrite. Repository GPL-3.0 license/README attribution retained. No music rights are implied by annotation/code licensing.

## Audited inventory

- 134 tracks; 616,826 bytes of JAMS.
- 402 separate annotator sets, three per track; no empty sets in this release.
- 1,849 cues, including 589 OUT entries with nonzero duration.
- 81 tracks have publisher mirror metadata. Mirrors have not been fetched, probed or aligned.
- Five cue records have explicit validation issues: one nonzero IN duration (Cheek - Venus), and four out-of-track cue times/durations (Joint Venture - Master Blaster; Colonel Abrams - Victim Of Loving You; Rachid - Pride; The Brand New Heavies - Shelter). These are preserved, never silently clamped or corrected. Exact annotation/cue indexes are in inventory.

No physical audio duration verification was possible: these checks use publisher metadata. Separate per-cue same-label neighborhoods within0.5 seconds retain supporting annotator indexes and cue indexes, counting each annotator once and including self. This is a descriptive radius neighborhood, not transitive clustering or a consensus truth. Invalid cue entries are not included in neighborhoods. No minimum-agreement filter is imposed.

## Exact reference semantics

The publisher defines a cue as the time when the incoming track or upcoming track becomes prevalent during a crossfade. An OUT duration optionally describes the following allowed fade-out interval. Neither cue label identifies an arbitrary renderer's overlap start, source exit, incoming deck start or equal-power midpoint. A planner-to-reference mapping must explicitly identify the comparable prevalence event; it must not be guessed from variable names.

IN labels are limited to the intro through the first core beat. OUT labels exclude the intro. There is no independent numeric core-start field in these JAMS. The maximum IN or minimum OUT does not establish an exhaustive assessment boundary. Unmarked positions therefore remain unknown; `score_events` precision/false-positive metrics on the full timeline are inappropriate.

Alternative audio timeline formula from the publisher is `alternative_time = original_time * playbackSpeed - offset`. Positive OUT duration scales by `playbackSpeed`, with no offset applied to duration. Treat a mirror as a separate audio identity until actual file hash, mapping and bounds are verified. Preserve vinyl/master differences. No mapping was applied during this preparation.

## Next pure evaluator interface

The parsed `inventory.json` exposes:

- `tracks[].id`: stable hash of publisher path; `publisher_path`, `annotation_sha256`, full publisher `metadata`.
- `tracks[].annotators[]`: `annotation_index`, publisher `annotator`, and `cues[]`.
- Each cue: `cue_index`, `time_seconds`, `duration_seconds`, `label`, `comment`, original confidence, validation issues and descriptive neighbor identities.
- `tracks[].coverage`: semantic IN/OUT coverage, `core_start_seconds: null`, and explicit unknown unmarked regions.

Recommended next API (not implemented here): `observe_cue_proximity(track_record, events, *, timeline='original', tolerance_seconds=0.5)` where each event explicitly supplies label, finite original-timeline seconds and event semantic basis. Return nearest valid same-label cue distances separately for each annotator, matched cue identities, optional distance to the OUT fade interval as a **separate** quantity, and missing/invalid/unmapped statuses. No annotator cue of a given label means `no_reference_for_label`, not a zero distance or a negative. A missing annotator is different from an existing empty set. Preserve the denominator of valid annotator references and excluded records.

Until licensed audio identity and a comparable prevalence event exist, this helper can operate on reference timelines only as a proximity observation. It is not rendered transition-quality evaluation, a calibrated preference score or proof of a musically safe cut. Training overlap and exact applicability to our existing models remain unverified. The source is EDM with deliberately constrained cue coverage, not a universal music reference.
