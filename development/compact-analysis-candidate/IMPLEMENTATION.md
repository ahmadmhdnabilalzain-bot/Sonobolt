# Earned compact-map repair — GREEN pending

The actual RED guard `cbbad51758f04291ac1bdbb806eb01b5` reached both intended
failures: original-map capture rejected its oversized indented JSON, and real
parent admission rejected the oversized canonical copy. All nine controls
passed. JUnit reported 11 cases, two failures, zero errors/skips, 13.246 s.
Outer sampled elapsed time was 14.464272936998896 s with 303.39453125 MiB peak
process-tree RSS. The failed guard did not assert a successful final source
inventory. Parent separately checked all 119 frozen identities after it.
`ACTUAL-RED.json` binds the exact four retained raw metadata files.

Before repair, all five original packet files were copied byte-for-byte into
`initial-red/`. The top-level `RED-FREEZE.json` and `DESIGN.md` remain historical
records. Their original source identities resolve in that initial archive;
they do not describe the repaired subjects. The unchanged test file retains
all 11 original cases and assertions.

## Exact source delta

* `automatic_analysis.write_json`: only replace `indent=2` with
  `separators=(',', ':')`. The same two-argument function, `ensure_ascii=False`,
  `allow_nan=False`, UTF-8 encoding, temporary path, `os.replace`, and finally
  cleanup are retained.
* `mix_job`: import that writer as `write_analysis_json`; create the canonical
  map's parent directory as the former `atomic_json` call did; use the compact
  writer only for the canonical report. Every other call remains unchanged.

The global `cache.atomic_json`, JSON limits, source/model/budget policies,
request/planning/result formatting, driver and launcher are unmodified. This
also means original automatic journals using this existing local writer
become compact; their semantic and byte identities are recorded normally.
No field or detail is removed. There is no source-specific exception.

Only the two staged source files changed. Production remains the original
216b68c automatic source and d7843b2 mix-job source. The new GREEN freeze binds
both repaired files, exact initial archive, unchanged tests/design, actual RED
record, full current production tree, reused fixtures and raw RED receipts.

Local checks were byte/diff checks, AST parsing and compile-without-execution.
No target imports, tests, numerical operations, model work or large data
allocation ran locally. Actual 11-case GREEN is pending root's guarded run and
independent source review. Technical metadata acceptance does not establish
process/runtime admission, performance fit or musical quality.
