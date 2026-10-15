# Four-case acquisition and full-tail recovery

This separate experiment retries only previously **unmeasured** V04, V05, V07
and V08 from original run 38666143948. The original denominator remains eight:
one measured pass, three measured failures, three archive acquisition failures,
and one full-tail fixture refusal. No measured failure is retried or erased.

Each job acquires exactly its immutable recipe sources. Instrumental V04/V05
do not request the vocal archive. V07/V08 retain the full original vocal
recordings in an explicitly declared 40-second fixture; other fixtures stay
30 seconds. Starts, gains, sources, models and quality thresholds are unchanged.
The archive request has a new explicit 240-second deadline; other requests keep
120 seconds and total acquisition keeps 300 seconds. One request, no retry.

Source controls run on Ubicloud (expected 72 cases). Model/source setup retain
their separate original 600-second guards. One complete inference and scoring
uses the unchanged FULLCHAIN900/3072-MiB/CPU2 profile. The four measurements run
with at most three in parallel, fail-fast false, and must pass the same frozen
five-group engineering criteria before that job can be green. Quality failure
remains a failing job with its compact original result and guard evidence.

Existing variety runner, criteria, reusable inference and both model recipes
are unchanged from f815cd2ab9caad39714c1fc13ffd6befdeebee56. The criteria JSON
SHA256 remains b6ad5dc7d3fbc353f867f38b79643b70e969977db2759a755fc4b129cec42734.
All original recordings, stems, environments and model weights stay out of Git.
This source packet is unexecuted and establishes no natural-music quality,
professional listening, cue accuracy, product readiness or merge clearance.
