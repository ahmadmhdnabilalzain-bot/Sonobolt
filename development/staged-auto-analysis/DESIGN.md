# Staged autonomous evidence bridge

7 October 2026. Source and pure tests are staged only. No production routing,
model checking/inference, decoder, subprocess, network or test run occurred in
this work. Pure tests substitute expensive boundaries; their execution and the
real adapter/worker/attachment gates remain pending the root's guarded slot.

## Concrete integration objective

Replace the automatic job's baseline-only music map with a best-available local
evidence map without asking the customer to select detectors, models or cues.
Keep the existing baseline rhythm authority until independent promotion gates
support a different timing policy. Richer evidence must subsequently inform
passage/content/technique decisions; merely attaching fields does not finish R5
or make the current pulse planner musically aware of those fields.

## Actual APIs selected

| Branch | Offline availability | Execution | Attachment | Limits retained |
|---|---|---|---|---|
| Dedicated voice | `installed_veracity_model` | existing `veracity_activity_worker` | `dedicated_voice_activity` | Experimental scores; no instrumental classification or lyric-gate promotion. |
| Voices/instrument candidates | `installed_tag_model` | existing `vocal_worker`, Cnn6/2-second context | `sound_evidence` | Existing uncalibrated vocabulary/content candidates; no fine identity guarantee. |
| Original-script lyrics/language | installed base, then small INT8, then turbo INT8 if preceding model absent | `lyrics.transcribe`, reuses successful PANN artifact | `lyrics` | Existing PANN/decoder acceptance unchanged; empty text and gated omissions remain unknown. |
| Broad stems | `installed_stem_model` | `separation.separate`, HDemucs default | `separation` | Broad estimates/leakage, not isolated individual instruments or proven presence. |
| Functional structure | `installed_structure_model` | `structure_worker`, fold0/180-second default context, reused stems | `semantic_structure` | Existing poor/mixed function accuracy; no verified second-chorus compliance. |
| Detailed pitch/expression candidates | no model checkpoint | `pitch_worker`, default general pYIN | `pitch_tracking` | Single pitched source assumption and uncalibrated periodicity; no instrument/role identity. |
| Notes/bend candidates | `installed_basic_pitch` | `basic_pitch_worker` | `polyphonic_notes` | Source/polyphony limits and incomplete independent evaluation. |

These are explicit installed-only registry APIs. No installer, convenience model
shortname, API or download fallback is called. Whisper base loads its verified
local file; INT8 backends require `local_files_only=True`. Missing or corrupt
checkpoints become unavailable/failed rows. A larger model name does not imply
better singing or Arabic quality. Current defaults remain the initial policy;
automatic selection is experimental evidence collection, not model promotion.

## Whole-job budget and source identity

Construct one `SharedJobBudget` for the complete collection inside the existing
supervised customer worker. Pass the enclosing live guard and deadline, then
reuse this SAME budget for each source. `remaining_tracks` counts other sources
whose baseline has not completed. Calling with a new 600-second budget for each
track would violate the design and needs an integration regression.

The policy reserves 90 seconds for rendering and 10 seconds for every later
baseline before allocating optional time fairly across remaining sources and
branches. These are explicit engineering reservations, not measured runtime
guarantees. Optional timeout includes the remaining fair allowance, never a
fresh independent whole-job deadline. Optional memory admission floors range
from 512 to 2048 MiB according to policy; they are conservative estimates that
must be measured, not guarantees of successful execution. Shared hard limits
remain 3072 MiB process tree and the 256 MiB available-memory floor.

Model integrity hashing and baseline/attachment are in-process. The module
checks resources and clocks before/after boundaries; it cannot preempt Python
work itself. The enclosing job supervisor must remain alive and enforce the
whole-tree deadline/RAM/cancellation throughout. This API intentionally requires
a supervisor guard; a callable alone is not proof of actual hard supervision.
The integration test must establish the real controller/worker ownership chain.

Every map retains original source SHA256 and original timeline. Each attached
artifact must be complete, saved inside the newly owned map folder, identical
to its persisted JSON, source/timeline-matched, and model-matched to the selected
verified local manifest. The registry is reverified after inference. Existing
`fusion.attach_derived` applies actual capability-specific validation. A changed
source/global-budget failure aborts the map with a failed record; no stale
successful map is returned. Separate fatal exception types preserve an observed
source mutation or supervisor/resource stop even if the condition later clears.
They bypass optional-branch failure handling. Storage must remain writable to
persist that failure; the module cannot promise a durable receipt after a disk
write failure. Ordinary model/worker failure preserves other valid evidence.

Admission headroom is rechecked immediately before execution after checkpoint
lookup/hashing. Final publication rechecks every completed saved artifact,
semantic digest, selected model registry and orchestrator source digest. It also
rechecks the original source and shared budget, writes the map and final partial
manifest, then repeats verification. Physical checkpoint/support files and
their saved registry manifests are captured from the fixed local registry roots
and compared again after all registry/supervisor/resource callbacks. The final
pass uses only file reads and in-memory comparisons: original source, completed
artifacts, selected model files, orchestrator, map and manifest must still agree.
There are no adapter/supervisor callbacks after that last pass. These safeguards
are implemented in staging; their pure regression and real contract validation
have not run yet. They do not freeze all imported worker sources; the production
inventory/worker launch binding is a separate integration gate.

## Completion and uncertainty

`result.json` starts before analysis and retains branch state/provenance. The
validated `analysis.json` is published only after original identity checks.
Missing, failed, dependency-unavailable, deferred-budget and deferred-memory
states are distinct. Worker `complete` means execution/artifact success;
coverage is explicitly unvalidated and capability status is retained. Full
music understanding stays false and overall map status stays partial even if
all seven branches execute. Existing candidate labels are never promoted into
verified absence, probability, chorus compliance or artistic judgments.

The richer map preserves baseline rhythm and source-bound analysis fields, so
the current planner can consume its existing timing subset. A later reviewed
planner bridge must actually use words/voices/sections/harmony/instruments to
protect content and select appropriate controls; independent thresholds and
unknown policies must precede that promotion.

## Required next gates before production use

1. Static source review and fresh guarded pure policy/orchestration tests.
2. Real local adapter registry/worker/fusion contract checks with tiny bounded
   source cases; verify exact model manifests, schema/timing and failure logs.
3. Review legacy `jobs.run_worker` cleanup: descendant birth-time validation is
   absent there. The new bridge contains no kill logic, but this existing worker
   lifecycle must satisfy ownership requirements before promotion. Also bind
   fixed worker launch/source inventory and execute the prepared late artifact,
   model, source, orchestrator and one-shot supervisor/resource regressions.
   Replace the legacy worker's ordinary `ValueError` for observed source changes
   and supervisory resource stops with typed signals before integration. The
   bridge cannot reliably infer those observations from model-failure text or
   assume a subsequently restored source/headroom cancels an observed stop.
   `LocalAdapters.execute` now requires the shared `djai.jobs.WorkerFatalError`
   class before any inference launch and adapts that exact class to a fatal map
   stop. The production worker does not expose it yet, so the real adapter stays
   deliberately unready for inference. Arbitrary child nonzero exits must stay
   fatal until a validated worker failure-kind schema permits local recovery.
4. Measure admission floors, fair allowances, baseline/render reservations and
   optional usefulness under frozen local PC conditions. Include full-track,
   insufficient-memory, timeout, missing model, voice-like-instrument and vocal
   gate omission cases. Do not weaken guards to obtain a passing result.
5. Add disk-space/generated-artifact budgets and real stage interruption/resume.
   They are not implemented in this bridge and remain explicit dependencies.
6. Route the reviewed analyzer through the public job while preserving one shared
   budget, real outer supervision, durable failure and exact source identity.
   Freeze source inventory and rerun integrated/public 2/3/20 sets afterward.
7. Connect evaluated evidence to planning and close the full music/artistic gates
   in `docs/FINAL-TARGET-GAP-AUDIT.md`. This bridge is a connection step, not a
   declaration that the engine understands all music or performs like an expert.
