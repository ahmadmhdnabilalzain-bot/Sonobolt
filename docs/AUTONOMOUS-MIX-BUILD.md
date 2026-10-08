# Automatic files and duration build

8 October 2026. Full expert DJ product acceptance remains open. This document describes the connected technical path and its explicitly dated evidence. [The active checkpoint](ACTIVE-CHECKPOINT.md) and [progress](PROGRESS.md) contain later execution results. The full language, style, effect and artistic gates remain in [PRODUCT-ACCEPTANCE.md](PRODUCT-ACCEPTANCE.md).

## Connected path

`create-mix` accepts local files, a total duration and optional instruction text. The request preserves all source identities and exact text. A durable job saves request, source-bound maps, planning and final result. Unsupported instructions or timing conditions yield an explicit incomplete result instead of a claimed compliant mix.

The supervised CLI and native worker supply one `ExecutionContext` to `create_mix`.
That path already calls `analyze_automatic` for every source with a shared analysis
budget and rendering reserve, retains each evidence closure, and calls
`select_techniques` before rendering. Missing models, deferred work and provisional
analysis remain explicit. Context-free library calls retain baseline analysis.
Later recorded public 2-/3-/20-source synthetic successes exercised this partial
optional routing; the original verification history below predates that source.

The first automatic planner supports regular estimated 30–400 BPM pulse clocks with a common output tempo within each deck's 0.8–1.25 tempo multiplier. It selects a stable source-tempo order unless upload order is requested, four-pulse overlaps and source-pulse exits jointly with output duration. Search is bounded to 32 retained states and at most 51 exits per state. Source-tail capacity participates in candidate selection. Exhausting this search is not proof that no possible DJ performance can fit the request.

The renderer executes one global timeline with at most two active decks, continuous causal low-band filter states, complementary high-band level trajectories and a bass exchange in the middle half of each overlap. It applies one final attenuation to the entire set, constrained by sample peak and raw measured oversampled peak. It scans the published output again before success. Exact output frames include all overlaps and tempo transforms. Master edge fades act only at the beginning and end.

## Current verification

- Request preparation: 10 focused checks, including real WAV preflight, source mutation and Unicode instructions.
- Bounded instruction syntax: 31 focused checks. English second-chorus syntax is recognized, but verified chorus evidence is still unavailable for compliance. Unknown clauses and negations remain unresolved.
- Automatic planner: 17 focused checks, including differing source tempos, all twenty source identities, exact duration, local timing irregularity, capacity asymmetry and tiny/dense invalid pulse clocks. Independent review reproduced three schedule defects before their fixes.
- Global renderer: 20 focused real-FFmpeg checks, including differing tempos, variable overlaps, continuous block states, one gain, master edges, source mutation and cleanup.
- Durable job: 24 focused checks with real audio preflight and substituted expensive analysis/planner/render boundaries. This does not substitute for a complete public-path run.
- CLI routing includes a real job lifecycle check in addition to substituted boundaries. A cross-module keyword-only argument defect was reproduced and fixed before integration.
- Fresh combined project verification: **1,062 passed in 213.38 seconds**, exit 0, `.runtime/verification/build16-autonomous-integrated-tests.txt`.
- The frozen two-/three-/twenty-source public-path experiment retained its first failed run at `benchmarks/autonomous-mix/evaluation-ad640869fcfe47578394b3c639a6881d/results.json`. It stopped after 0.5 seconds at the 256 MiB available-memory floor, with only 36.527 MiB sampled worker-tree RSS. Analysis and complete-set evidence were not established. Guards remain unchanged; memory recovery and a new retained attempt are required.
- A second attempt retained `benchmarks/autonomous-mix/evaluation-c62b3a95d2f44d2c9c18c4bcd0bdaac4/results.json`: 9.891 seconds, worker-tree peak 231.211 MiB, minimum available 223.430 MiB, same floor failure. No complete public set was established.
- Subsequent true-peak publication tests passed 21 mocked-boundary checks and one real three-second FFmpeg regression. The real waveform has safe sample peak but intersample overshoot; it is uniformly attenuated once and the published measured peak passes. Receipt: `.runtime/verification/guarded-d920d173a5b9424a83f7264da8bf43cc/result.json`, return 0, unchanged source inventory, 125.555 MiB worker-tree peak, minimum available 394.133 MiB. An attempted larger affected gate stopped at the memory floor; it cannot supersede the 1,062-test snapshot.

## Limits that remain material

The supervised customer path admits installed optional evidence, but completed
software routing does not establish accurate music analysis. Its production stems
branch still selects HDemucs; the newly earned isolated Spleeter-v3 runtime and
standalone forward are not yet connected to that branch. Existing sections reuse
successful production stems. Current retained closures do not yet cover the full
isolated request/runtime/canonical/four-stem authority needed for the v3 handoff.
The next connected gate targets that specific seam without replacing the
orchestrator or weakening its grants.

Estimated beats are not verified downbeats or phrases. Ordering, overlap and
automatic cut/echo/blend choice have no independent artistic preference
calibration. The final unprotected tail can end between pulses or interrupt lyrics;
exact duration alone does not certify a musical ending. Real effect and true-peak
checks establish only their exercised technical behavior. General natural-language
instructions, reliable second-chorus switching, all-language singing, individual
world instruments, expert judging and automatic artistic revision remain open.
In particular, `set_planner` still returns unsupported for section-exit constraints;
the new chorus occurrence evaluator measures errors and does not make those
instructions supported.

## Next integrated work

Freeze source inventory, run the project gate and exercise two-, three- and twenty-source requests through real analysis and rendering. Preserve failures and original files. Reuse the saved complete-recording voice evidence in a freshly matching map and verify report fusion. Then continue the local customer interface, set-level true peak, evidence-informed passage/technique choices and independent music/artistic evaluation.
