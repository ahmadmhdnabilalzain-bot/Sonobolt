# Earned observer filtering

Actual four-case RED: one unrelated Path-construction failure, three controls,
zero errors/skips,20.26s reported pytest; guardd3684737946b4f1bac5a808d372a6a23,
failed1,21.290713692s,54.695MiB. Exact original698-byte84d413 stub is preserved
as frozen-original-trace_candidate.py. The four c270 test bytes remain unchanged.

The only implementation addition is Trace.profile. It rejects non-call/return
events, unrelated function names, and wrong filename strings before invoking
pathlib or the original collector. Return events are delegated only when their
actual frame is one of the original active assertion owners; otherwise the old
list rewrite would leave the identical list. Every meaningful event delegates
to super().profile, keeping the ORIGINAL schema/constructor/repetition collector.
The original enter/exit and real os.read wrapper are inherited unchanged.
No event/object/ancestor/descriptor-byte authority is replaced or sampled.

The same actual32-frame pipeline dual-observer test compares identical underlying
objects, ancestors and exact full byte counters, and successful/failed actual
pipeline paths check restoration. Parent owns actual4GREEN. Compile-only/static
checks do not establish runtime equivalence by themselves.

Current product harness still uses the old observer; it and all23 product tests
remain unchanged. No reference adoption occurs before actual4GREEN and independent
review. Existing original23 timeout remains failed/noJUnit. There is no cap,
source-duration, model, production, checkpoint, process or resource-policy change.
