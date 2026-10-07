# Frozen comparator regression copies against production

These two files copy the preserved 15 original and 13 CT2 comparator tests.
Only module-loading headers and the companion fixture filename change. Both
directly import `djai.lyric_recurrence`; no production source or existing frozen
test is modified. Unique filenames avoid import-name collisions when the staged
and production suites run together.

Static AST comparisons confirmed every copied test class, test name, assertion,
decorator and fixture/helper function is identical to its original. The original
15-case source file remains SHA-256
`beabf562e82f710ceb3f09f368eccea218a0565cc7458863a57f4955f81373f8`;
the original 13-case source remains
`e02bec4c9108528cfefd90397a58c2d0d170e833231944ed68415f3d652cf007`.
Compilation was static only: no imports, test execution, models or downloads.

Run these copies in the parent's guarded cloud runtime together with the frozen
integration and genuine estimator-status/timeline regressions. A staged-only
28-case pass cannot establish correctness of a separately changed production
comparator. The new genuine estimator-status RED has not yet been observed;
no acceptance threshold or timestamp semantics are changed by this copy task.

Read-only timestamp finding: baseline `audio.load_audio` replaces the source
duration with its native-rate decode frame count rounded to six decimals. Lyric
workers use a separate 16 kHz canonical sample clock and publish final decoded
duration; sound workers use a 32 kHz clock with a probed-header clipping bound.
The existing recurrence interval validator enforces exact endpoint containment.
Cross-rate sample quantization and source-duration rounding can therefore leave
a legitimate worker endpoint beyond that baseline value. Architecture owns the
new specific RED fixtures; this note proposes no tolerance, clipping, transcript
redistribution or source-clock repair before actual failure evidence.

Passing these technical regressions does not establish musical accuracy, usable
lyrics, reliable chorus labels/counts or instruction compliance.
