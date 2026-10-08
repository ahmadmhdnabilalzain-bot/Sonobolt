# Historical optional-budget allocation archive

This is an exact archive of the 12-file candidate packet from
`.runtime/staged-optional-budget-allocation`. The 12 original file identities
are retained without editing their prose, tests or historical manifests.
ARCHIVE-MANIFEST.json binds that exact subset and this explanatory note.

## Separate actual candidate evidence

The initial candidate RED, guard e5d2776abe3f479d9ec77192a62cc86c, had 13
intended failures and 8 passing controls (21 total, zero errors/skips), JUnit
1.061 s. Its failed guard does not contain a final unchanged-source assertion;
separate parent identity checks closed that source epoch.

The repaired candidate GREEN, guard 00169ffc3c074eae85ff9eb8081d3b07, completed
with return code 0 and source_inventory_unchanged=true. JUnit records 21 passes,
zero failures/errors/skips, 0.817 s. Outer elapsed was 1.611818092998874 s,
sampled peak 61.6640625 MiB and minimum sampled available 14543.98828125 MiB.
The four exact raw GREEN receipt identities are recorded in this archive's
manifest as external evidence. Source review and this candidate result do not
establish authentic model runtime fit or fixed-pair/transition quality.

The copied DESIGN and IMPLEMENTATION say GREEN was pending: that is preserved
historical authoring context, superseded only for the exact candidate gate by
the result above. They are not rewritten to imply a different executed epoch.

## How to interpret preserved pins

- `initial-red/` contains the original two production source copies, unchanged
  test, design and RED-FREEZE. Its original owned rows resolve from that directory.
- Root RED-FREEZE is a byte-identical historical copy of that initial manifest.
  Its old source rows do not describe the repaired root source copies.
- Root GREEN-FREEZE binds the repaired candidate and the initial archive. Its
  external production source rows intentionally retain the PRE-integration
  originals: automatic_analysis.py 68a9fcaa... and jobs.py 039c471d.... Those
  rows described the source-only candidate gate, not the later production tree.
- The repaired candidate sources are automatic_analysis.py 216b68c3... and
  jobs.py f67615ab.... Root subsequently integrated those exact bytes. This
  archive never rebases the old external pins to bless a changed checkout.

## Separate production regression selection

`development/OPTIONAL-BUDGET-AFFECTED-PINS.json` is an exact 2,508-byte copy of
the parent's source/test selection, SHA-256
b3c6ca9a75e024ff20649a89b90658ebd48265bf461323b1ebebe642ba23e456.
It binds the two integrated sources and 11 production test modules, including
the permanent 21-case module. That permanent module is 16,078 bytes,
SHA-256 9995e9e327de554bd1ad63823c626a2f1733a3fea931142827ae7368ea5cd1a5;
its only adaptation is the ROOT/HERE module selectors. All function/class ASTs
match the 16,074-byte candidate test 040a9e7f....

The 11-module production run is a distinct gate and was still in progress when
this archive was made. Its outcome is not inferred from the candidate's 21
passes. The affected-file pins are a recorded selection, not a fresh checkout
admission or a claim that all historical pins match a future source tree.

## Archive verification scope

All 12 copied files and the affected-pin copy were byte-verified. All archived
Python files were parsed and compiled without execution; no target imports,
tests, cloud/model/audio jobs, Git operations or existing-file mutations were
performed by this archive task. No media, model assets or acquired annotations
are included. Sampled supervision and filesystem/loaded-instruction limits
remain unchanged.
