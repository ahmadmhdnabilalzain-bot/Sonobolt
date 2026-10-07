# Backend authority and failed writer RED

The released candidate worker c27160c8d48e64a721cd1e62fd51222203462f0056f16e5632ca13cc79272a39
and its original26 frozen tests remain unchanged. Independent review identified
four actual contract seams; this separate file contributes6 regression cases:

1. The writer writes a partial audio file then raises. The same
   primary exception must propagate, the provider must restore, and only that
   attempt's created files must be retracted. Current adoption occurs too late.
2. A canonical or vocal writer changes its supplied sample list and writes the
   altered data. Comparing against that same list must not rebase gain authority.
3. Separator changes its canonical input list, then returns otherwise valid
   outputs. The original emitted canonical reference must remain immutable.
4. Through provider.selection, the model callback changes model/runtime bytes,
   rewrites the matching receipt, and rebases its selection dictionary to newly
   computed identities while the caller's original job remains unchanged.
   The worker must compare with its original independent selection authority.

Fixtures use actual tiny original/output WAV and manifest files, with only the
external numerical/writer/model boundary simulated. No local execution occurred.
Actual cloud RED inspected by the parent found all6 failing as intended, zero
errors/skips in0.696s, guardb50429a109354663b4c500714d81f0e8. The partial writer
leaked canonical.wav, and allfive mutable-authority cases failed to reject.

## Repair design constraints after RED

Output ownership must be established safely before an arbitrary writer callback
can fail, without adopting or deleting a preexisting/identity-replaced path.
A future backend seam may accept an exclusive owned handle or inode-preserving
reserved destination; retain existing fake writer behavior only with an explicit
compatible contract. Do not infer ownership merely because the path was absent
at a previous check. Preserve primary exceptions when cleanup also fails.

Original sample and installation authorities must be copied/frozen separately
from objects supplied to callbacks. Check mutation after callbacks before any
publication, and retain original original-WAV/frame/gain/source/code identities.
No actual TensorFlow behavior, full process containment or sound quality is
established by these tests.

## Candidate repair after actual RED

The worker now exclusively reserves/adopts a physical output file before invoking
the writer. The writer must preserve its identity; holding the reservation open
and checking its inode prevents adopting a replacement. Cleanup preserves any
replacement rather than guessing ownership, attaching a secondary cleanup note.
Preexisting paths remain rejected and untouched. The supplied sample buffers are
copies of independently retained expected values, with mutation checked after
writer, Separator and resampler callbacks. Model predictions are copied before
later writer callbacks. The provider holds a separate selection copy, and both
its copy and the worker's original selection must match the original canonical
JSON before final verification/publication. Worker, runtime identity helper and
external-contract source bytes are bound in the implementation fingerprint and
checked after backend callbacks and publication.

All original26 and new6 test bodies remain unchanged. This repair has not run
locally; the next parent remote GREEN must verify the combined worker scope.
Actual inference and long-track allocation behavior remain unproved.
