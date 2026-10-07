# Automatic analysis candidate: publication regressions

## Status and ownership

This candidate initially copied the three preserved files from
`development/staged-auto-analysis` byte-identically. Parent reported actual
remote RED: all four new cases failed, with 34 deselected, in 0.24 seconds. The
candidate implementation was repaired only after that evidence. DESIGN remains
byte-identical to its preserved original; the original test file is an unchanged
byte prefix of the candidate tests, and the four new cases are unchanged since
RED. No production routing, model acquisition, inference, local imports or test
execution was performed here. The parent owns remote GREEN execution and any
later production promotion. Preserved originals remain immutable.

| Preserved file | Initial SHA-256 |
| --- | --- |
| automatic_analysis.py | `6aa7496eb28265d0518cb5357b06caaf12c10174f68e7b2cd3eba03a146ff5de` |
| test_automatic_analysis.py | `0ef3aa50a7dbe184568d3257dd55a9619be78166e8c24ba266b7835d369d7531` |
| DESIGN.md | `915126c7aef0fc437881465ed5a1dab10504d95bc15610cdf050ee27902b5a4c` |

Candidate tests SHA-256 after adding regressions:
`a8e6ddef05f304acdbf5e14ae9f8384cef546cbb8e45ba881a4b8e500f6d3943`.
The prior 34 executed pure cases belong to the earlier preserved source. The
expected new collection has 38 cases; no collection/execution claim is made here.

Repaired candidate implementation SHA-256:
`7560df112ea6fe9b050a5b024a38cf07526eef20d7fbbec34dca63a6a3f75f4f`.

## Narrow repairs awaiting remote GREEN

- A pure clock check now follows the final callback-free authority reads. Both
  the original whole-job deadline and the analysis/render reserve boundary are
  enforced without another adapter/resource/supervisor callback.
- Each derived artifact with `supervised_worker_artifact` now binds both linked
  originals before acceptance and during all subsequent completed-artifact
  passes. Owned canonical paths, bounded single-buffer JSON/hash identity,
  sibling journal path, exact complete/cleanup booleans, journal-to-result hash,
  source identity and copied worker fields must agree with the derived object.
  Invalid linked authority is a fatal provenance failure, not optional absence.
- Failed-state journal errors are captured as `secondary_errors` on the original
  exception and as an exception note. The primary fatal is re-raised unchanged.
  This does not claim durability while storage rejects writes.

These are implementation claims from static review, not a passing test claim.
The full candidate remote gate and real-wrapper integration remain required.

## Intended RED evidence

1. `test_final_map_identity_reads_cannot_consume_reserved_render_time` advances
   only the private fixture clock, only during the final callback-free saved-map
   hash after the partial manifest has been written. Hash bytes remain genuine
   and unchanged. The reserve boundary is crossed after the existing last budget
   check; the test requires `BudgetExceeded` and a failed manifest. This is not
   an earlier resource/supervisor callback failure.
2. `test_linked_supervised_original_mutation_invalidates_unchanged_derived_artifact`
   has worker/journal variants. A new fixture creates real original result,
   sibling `job-status.json`, and separate derived JSON, with exact byte hashes
   in `supervised_worker_artifact`. A later notes attachment changes one linked
   original after the lyrics artifact was accepted. The derived bytes and source
   remain unchanged. Both variants require fatal provenance rejection before
   map publication. Existing fake model/adapter boundaries are retained; this
   does not claim real worker or model inference.
3. `test_secondary_failed_journal_write_does_not_mask_primary_source_fatal`
   causes the existing observed source-change failure, then denies only the
   failed-state journal write. The exact original `SourceChanged` must remain
   the raised error; no delivered map or continued optional work is allowed.
   Durable storage failure cannot honestly be represented as a successful
   durable failed-record write.

Suggested parent-owned focused invocation:

```text
python -m pytest development/automatic-analysis-candidate/test_automatic_analysis.py -q -k "final_map_identity_reads or linked_supervised_original or secondary_failed_journal"
```

Run the entire candidate file after observed RED and the smallest source fixes.
Bind source, candidate tests, preserved originals and receipts before and after
execution. Preserve failed receipts; do not relabel the earlier 34 passes as
verification of these new cases.

## Proposed internal whole-job execution context

This is a design proposal, not an implemented API.

- Keep the customer inputs files, total duration and optional exact instruction
  text. Model/profile/budget selection is an internal technical policy.
- The enclosing controller supervises the whole CLI process tree from launch
  through analysis, planning, rendering and final publication. Its existing
  deadline, 3072 MiB cap and 256 MiB resource floor remain authoritative.
- Pass an internal context carrying the original absolute monotonic deadline
  and supervision identity into the CLI execution. Do not grant a new 600 seconds
  when the CLI starts, a new deadline per upload, or a new full collection budget
  per optional model. The child uses a local cooperative observation/cancellation
  callback; a Python parent-process callable cannot cross the subprocess boundary.
  The external controller supplies hard process supervision. A standalone public
  invocation needs an equivalent owned supervisor before automatic routing.
- Construct one `SharedJobBudget` inside that supervised CLI context. The default
  90-second render reservation and 10-second baseline reservation per later track
  are engineering estimates and must remain explicitly identified as such.
- At `mix_job.py`'s baseline call, invoke `analyze_automatic` once per prepared
  upload under an owned subtree. Pass the same budget and descending remaining
  track count; preserve all existing source/map/request/plan/render bindings.
  The automatic adapter already performs baseline analysis internally.
- Keep live observation callbacks before final authority checks. After final
  callback-free reads, make a pure monotonic deadline check without introducing
  another callback that could mutate already checked authorities.
- Include linked supervised original/journal hashes in the analysis closure and
  in the enclosing job's final dependency closure when those references underpin
  the delivered understanding map. If failed-state persistence fails, retain the
  primary fatal exception and report the secondary persistence error separately.

## Actual-flow dependencies after candidate GREEN

The pure gate does not prove production routing. Required next gates include
one shared context across multiple uploads; exact production typed fatal errors
through actual LocalAdapters and mix_job; a real installed-only registry outcome;
actual baseline and available pYIN worker/fusion flow; derived-publication helper
compatibility; and actual planner/render output with exact target frames.

Parent reports cloud models are currently base-only. Whisper base alone cannot
run this policy's lyric branch without successful CNN6 sound evidence. Stem and
section branches need their separate verified installed assets. No checkpoint is
required for pYIN, but runtime/headroom/time are still required. Missing branches
stay explicit unknown/deferred/unavailable; no download or fabricated installed
manifest is allowed to substitute for actual availability.

Even successful integration yields partial evidence. The current planner still
rejects second-chorus instructions because verified chorus identity/occurrence
boundaries are unavailable. None of these cases establish universal singing
language accuracy, a verified chorus gate or advanced artistic transition choice.
