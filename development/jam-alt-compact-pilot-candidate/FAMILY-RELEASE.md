# Compact pilot family: two separate software gates

This 28-file family preserves the fixed publisher pair, original helper
implementations, native-clock corrections, weighted optional scheduling, and
unchanged 600-second / 3072-MiB / 256-MiB-floor supervision. Its current code
inventory explicitly binds the integrated compact original-map and canonical-map
writers. It changes no source selection, reference interval, model setting,
budget, process layer, or global request/result/summary formatting.

## Actual results

* **Default loader10:** guard `eaf5be670244416fafef4a27a0d99c57`, ten passes,
  zero failures/errors/skips, JUnit **0.728 s**. Outer sampled elapsed
  **1.6112987140004407 s**, peak process-tree RSS **123.82421875 MiB**.
* **Alias/grant7:** guard `71d96653473343359e65f221de7c34af`, seven passes,
  zero failures/errors/skips, JUnit **0.484 s**. Outer sampled elapsed
  **1.611609834999399 s**, peak process-tree RSS **61.76953125 MiB**.

Both guards completed with return code zero and
`source_inventory_unchanged=true`. Exact JSON records bind the respective four
raw receipts. Their stdout/stderr hashes were checked against each guard, and
the commands and JUnit test names were inspected. These are **two distinct
runs**, not a combined 17-case execution.

## Source and release lineage

`VERIFIED-RELEASE.json` remains the immutable launcher-only admission record
earned by default10. The child changed only its two admission tuples after
that result; alias7 then tested the configured parent/child source combination.
No source, test, protocol, earlier receipt or gate file changed while finalizing
this family. `ACTUAL7.json`, this note, and `FAMILY-VERIFIED-RELEASE.json` are the
only three final additions.

The original GATE10 epoch is reconstructible by using
`frozen-gate10-inactive-child_candidate.py.txt` for its child row. All other
GATE10 files remain exact. Earlier preparation notes retain their historical
pending language; ACTUAL10, ACTUAL7 and the final family manifest give the
current evidence. The old 28-file budget family remains intact.

CODE30 adds the explicitly authorized `mix_job.py` authority to the previous
29-key inventory, refreshes automatic analysis, and relocates the unchanged
three helpers. SOURCE21 preserves membership with only automatic analysis
refreshed. The comparison CODE map has the same current keys and non-helper
values; its historical driver identity is a fixture comparison, never runtime
admission. The full current 113-module production tree and corrected 121-row
source/test manifest remain separately bound.

**Authentic fixed-pair execution remains a separate operation.** These software
gates establish no full-song completion, timing guarantee, detector accuracy,
transition quality or expert-DJ acceptance. File hashes and sampled resource
supervision do not attest loaded instructions or kernel process containment.
