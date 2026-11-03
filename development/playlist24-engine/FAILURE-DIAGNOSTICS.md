# Safe failure diagnostics for saved-stem renders

This proposal changes only the generic renderer's failure reporting. It does not
change audio construction, policy admission, gains, thresholds or the success
path. It copies the frozen reference-policy renderer into a separate preparation
folder; the earlier proposal and canonical repository files remain unchanged.

`failure_details(error)` returns two bounded public fields:

- `reason_code`: one of the exact 32 literal `ValueError` reasons raised by this
  renderer, or null. An exact built-in `ValueError`, a single string argument
  equal to the closed allowlist, and a final traceback frame in this renderer's
  own source are all required. An exception created externally with identical
  wording cannot claim an owned reason. No exception string conversion is used.
- `location`: at most one fixed repository-relative source label, function name,
  positive line number and `is_origin` boolean. It is the last recognized source
  frame from this renderer and its eleven pinned reused files. It can therefore
  identify a trusted call site when the actual origin is an external library;
  `is_origin` is false in that case. No unrecognized path is returned.

The helper traverses at most 128 frames. Function names must be identifiers or
`<module>` and at most 80 characters. It does not read frame locals, stringify
arguments, expose absolute paths, print traceback text, or open media files.
An allowlisted reason without a traceback is not attributed to this renderer.
If the traversal bound is reached, an owned reason is not asserted.

`main` includes these fields in the existing structured `FAILED.json` and stdout
receipt. Existing status, exception type and false musical-acceptance reporting
remain. Unknown exception messages, including alphanumeric values that could be
credentials, remain excluded. `SOURCE.json` does not need a dependency change:
this adds no imported package, network service or executable dependency.

This source change makes failures classifiable without treating classification
as correction or acceptance. A failed source grid, donor or cue remains failed;
no fallback weakens a gate. The independent controls must execute on Ubicloud.
Local preparation is limited to AST comparison, allowlist/literal equivalence,
scoped whitespace, JSON and file hashing. No local target import, test, model,
DSP or API call is part of preparation.
