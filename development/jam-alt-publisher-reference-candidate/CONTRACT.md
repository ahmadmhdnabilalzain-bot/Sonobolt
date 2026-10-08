# Deferred publisher reference: bounded RED contract

This new folder preserves the actual-29-GREEN runner (`c984cf94...`), scorer,
fixture and fixed protocol/source pins byte-for-byte. It adds one unimplemented
standard-library parser API and ten causal tests. There is no authentic CLI,
acquisition, audio read, model run or local test execution. The original
`jam-alt-transition-diagnostic-candidate` release remains unchanged.

## Missing connected behavior

The earned runner accepts an already derived JSON scorer reference. Its
optional reader observes that derived object after the runner has read it.
It therefore cannot yet read the original publisher JSONL after prediction
freezing and derive the full-song intervals at that point. Merely constructing
the derived reference before analysis would violate the proposed separation
between prediction and reference scoring. The copied runner deliberately
retains this gap until actual RED earns a small conditional seam.

## Descriptor and parser API

The existing runner protocol remains `jam-alt-transition-protocol-v1`. For
the new route, `protocol.reference` is a descriptor with:

- `schema_version`: `jam-alt-publisher-reference-v1`;
- `publisher_revision`: `28302224954ef050fe752d1628dd9bac4fc8c02b`;
- `metadata_reference`: original JSONL absolute path, byte count and SHA-256;
- `metadata_row_count`: exact original row count, 79 for the authentic fixed
  edition and three explicitly invented rows in this fixture;
- `mapping_policy`: `jam-alt-full-ordered-line-envelopes-v1`;
- exactly two ordered `sources`, each with ID, publisher repository path,
  artist, title, language, original recording SHA, full-source duration and
  retained licence family/version/URL;
- the same explicit reference scope: line envelopes, unknown unannotated
  time, development reuse true, training overlap unknown, population
  acceptance false and Arabic false.

These values come from already fixed source/provenance metadata, not a search
over reference lines. Synthetic descriptors bind invented rows and synthetic
source identities explicitly. This API cannot by itself attest publisher
origin or rights; a future authentic launcher must bind the existing exact
publisher/source/rights pins. The unchanged fixed authentic protocol is
copied as source data, not asserted to have been executed.

```python
admit_reference(descriptor, *, source_rows, source_geometry)
```

`source_rows` contains the original ordered path/bytes/SHA recording
identities. `source_geometry` contains the corresponding whole-source SHA and
duration from the genuine analysis reports. The helper must reject a missing,
duplicate, substituted or contradictory source mapping or full-source clock.
It must not open source audio or choose a different pair.

The helper reads at most 512 KiB of the declared original metadata from one
physical regular no-link path, checks the actual parsed-buffer SHA/length,
and preserves that authority through rechecks. It parses finite JSONL with
the exact declared row count (at most 79), unique publisher names and matching
source metadata. The selected rows' line schema is exactly start/end/text;
times must be finite, positive-duration, ordered by start and within the
original full-source duration. Text is schema data and may be empty; it is
not used to choose, omit or rank lines. At most 2,000 ordered lines per source
are admitted, matching the existing publisher-schema limit. Nonselected rows
must not replace a selected row. No source metadata or expected SHA may be
rebased from a changed file.

The returned object has two fields:

1. `reference`: the existing `jam-alt-line-envelope-reference-v1` scorer
   object. All original ordered line intervals are included. IDs are
   `<publisher-id>:line-<six-digit-zero-based-index>`. No raw lyric text is
   returned. Empty coverage, if present, remains unknown rather than voice
   absence.
2. `provenance`: metadata reference, original descriptor semantic SHA,
   derived reference semantic SHA, mapping policy, parser implementation
   path/bytes/SHA, and ordered source mapping rows including `source_id`,
   `source_sha256`, `duration_seconds` and `line_count`. Additional fixed
   attribution/source fields may be retained; raw lyric text may not.

## Conditional runner seam to earn

The new descriptor is admitted only after the existing real analysis,
shared context, planner, selector, both genuine renderer publications and
both saved normalized predictions. The physical JSONL must not be read or
parsed before those predictions are frozen. Original expected metadata
identity and descriptor may be retained before work without opening content.
Parser code must be captured before observer callbacks.

After deferred admission, the runner scores the two already frozen
predictions through the unchanged scorer and exposes `reference_provenance`
in its existing result. Original raw metadata, parser code, immutable source
mapping and derived reference identity remain retained through the terminal
writer and final clock/resource/dependency observations. Later changes must
produce failed/incomplete with zero evaluated transitions and empty accepted
scores. The earned caller-clock-before-proof ordering and full elapsed final
proof accounting remain unchanged. The legacy derived JSON route must remain
compatible and must not start reading a publisher file.

## Ten tests and expected causal RED

Six parser cases cover full ordered mapping (including an empty-text line),
nonfinite time, duplicate publisher row, wrong original source SHA, changed
full-source duration and changed original raw bytes. They call the explicit
stub and are expected to reach `NotImplementedError` before repair.

Three connected feature cases retain the genuine lifecycle and the original
explicit numerical boundaries: a successful deferred read, terminal raw
metadata mutation and terminal parser-code mutation. An actual `Path.open`
observer on the one JSONL file requires two real rendered predictions and
checks their original plan/output identities before every reference read.
The terminal mutation cases require that scoring and the observer hook were
reached. Code copies are private to each fixture, so no shared frozen source
is damaged. The copied unadapted runner is expected to finish both renders
and fail at the unsupported descriptor shape; it must not accidentally pass
these negative tests through that early failure.

One unchanged legacy-reference connected control must complete. Expected
initial result: nine failures and one pass, no collection/setup errors. This
is a prediction until the parent executes the gate. No implementation is
authorized before actual RED. Original source/test packets remain immutable.

These tests use invented text and synthetic complete 40-second source
headers. They do not contain acquired lyrics, original media, publisher
origin acceptance, musical quality, vocal audibility, genre generalization
or expert-DJ acceptance. The authentic source/rights admission and original
600-second/3072-MiB sampled outer guard remain separate prerequisites.

```sh
PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/jam-alt-publisher-reference-candidate/test_publisher_reference.py --junitxml=.runtime/cloud-reports/jam-alt-publisher-reference-red.xml
```
