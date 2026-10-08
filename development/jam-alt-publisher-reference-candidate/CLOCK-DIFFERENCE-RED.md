# Exact preparation subtraction encoding: supplemental RED

The parent inspected the authentic preparation record and found that its
`decoded_minus_container_seconds` values are direct binary floating-point
subtractions: `1.1999999998124622e-05` and `3.000000000952241e-05`. The earlier
eight-case fixture used the same clocks and frame counts but stored six-decimal
rounded differences. That fixture still represents the explicitly invented
metadata it declared; it did not establish this authentic encoding.

The current parser `4f9c5854` requires the rounded representation only. The
current 33-file GREEN-candidate epoch and all 18 existing cases remain frozen
for their literal gate. No source or fixture is changed by this packet.

Two new cases use the existing independent published-clock/frame witnesses and
the original same-source metadata shape. They change only the difference field
and reissue its expected raw file identity before admission:

1. Both exact direct-subtraction values must be accepted while original source
   SHA, native rounded clock/rate, inferred integer frames, exact retained frames
   and explicit unknown tails remain bound. Current source is expected to reject
   at its difference comparison.
2. A separately reissued difference changed by `1e-10` must be rejected. It is
   neither the exact direct subtraction nor its existing six-decimal encoding.
   This is a control against a general epsilon repair, not an audio alignment
   tolerance.

Expected supplemental RED: **2 cases, 1 failure, 1 pass**. Combined with the
current 18 cases: **20 cases, 1 failure, 19 passes**, only if the original18 gate
actually passes. These are predictions, not executed results. Source repair is
not authorized by this freeze; it requires the parent's actual supplemental RED.

The intended minimal repair would accept the two exact represented arithmetic
formats already evidenced by the immutable metadata/fixtures. It would keep all
source, integer quantization and original byte proofs unchanged. It would not
accept an arbitrary close duration or difference, move annotations or relabel a
header-derived frame inference as observed decoder output.

The tests contain invented metadata and numeric scalars only. No protected raw
gold, recording, decoder, model or corpus acquisition was read or executed here.
Local validation is stdlib AST/compile-without-target-execution and exact small
file identities. Existing resource/deadline and authentic-launch gates remain.

```text
PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/jam-alt-publisher-reference-candidate/test_publisher_reference.py development/jam-alt-publisher-reference-candidate/test_clock_quantization.py development/jam-alt-publisher-reference-candidate/test_clock_difference_encoding.py --junitxml=.runtime/cloud-reports/jam-alt-clock-difference-red.xml
```
