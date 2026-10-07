# Staged source-bound transition/effect automation

2026-10-07. Staging only. Production modules/tests have not been edited by this assignment. No actual decoder/model inference was launched by the staged checks. This is a bounded executor and proposal path, not artistic acceptance or R4 completion.

## Contracts

- Existing `scheduled-performance-plan-v1` retains strict bass-exchange behavior. Effect controls require **`scheduled-performance-plan-v2`**. An old executor rejects the new schema, preventing a claimed successful render that silently ignores new controls.
- V2 keeps exact track/order/output-frame geometry and supports `bass_exchange` or `cut_exchange`. A cut declares `cut_start_frame` and `cut_frames`: a complementary all-band ramp of 2–441 frames inside the existing overlap. Default bass exchange is unchanged.
- Optional `effect_automation` has at most one return per transition. Every return identifies its outgoing participating track and SHA-256, its bounded prepared-source window, output start, wet gain and exact full end frame. No third recording is introduced.
- **Echo:** reuse `feedforward_echo`, remove its dry component to form a wet-only return, preserve every declared delayed copy/tail. Exciter placement must align to that track's prepared dry timeline; one to four nonincreasing decays, delay at most half a second, source window at most two seconds. A tail that cannot fit before the next transition/target rejects; it is never silently truncated.
- **Scratch:** reuse the staged finite trajectory primitive with up to 64 piecewise-linear position/gain knots, half-width32/64, source/output windows at most two seconds for this pilot. Original source coordinates are derived from the actual prepared cue and tempo transform. Scratch also requires an explicit dry duck envelope; dry gain plus wet gain times scratch-fader gain cannot exceed unity. The participating dry contribution is ducked before the scratch return is summed. Scratch must fit its own overlap.
- Return intervals cannot overlap. The renderer therefore runs at most two dry decks and one return stream belonging to the participating outgoing identity. Stream count and musical recording count are distinct: the scratch return reuses a current participant; an echo finishes before the next recording enters.
- Sidecars prepare one at a time, retain complete bounded tails, and are hashed before/after mixing. Summation precedes global master fades and the existing one-gain sample/true-peak publication checks. Failure state/owned-output cleanup, exact frame count and original source checks remain active. Implementation fingerprints include renderer, control and finite-effects module identities.

The two-second limit bounds this pilot's temporary buffer, rather than imposing a musical duration limit on the intended full engine. General streamed long gestures/effect chains remain separate work.

## Evidence-driven proposals

`candidate_proposals.propose_technique_candidates(plan, reports_by_track_id)` produces at most four small control alternatives per transition, without duplicating complete set plans. The baseline bass exchange remains the default. Alternatives carry `technical_candidate`; **artistic ranking remains unavailable**.

- Actual source identities, passage bounds and baseline geometry must match. Estimated pulse alignment is checked on both original source timelines after the deck transform.
- Existing `prepare_cut_evidence` / `observe_cut_boundaries` provides source-bound note/word intersection observations. Missing word timing or note branches stay unknown and block alternative trials; nonzero observed crossings also block them.
- Selected outgoing stem activity comes from `summarize_activity`. Missing activity stays unknown. Low estimated vocal-energy fraction (≤.1) gates echo/scratch trials; estimated drum-energy fraction (≥.4) additionally gates the scratch trial. These are explicitly **uncalibrated trial thresholds**, never evidence of voice absence or musical suitability.
- Full tail/source/control constraints are revalidated for each generated trial. No candidate is automatically promoted because it passed a technical gate. Phrase preservation, perceived voice conflict and independent musical judgment remain unresolved.

## Verification status

- `red.txt`: **5 failed, 11 passed**, exit1, against the unchanged cloned renderer. Controlled failures exposed missing cut/echo/scratch execution and silent v1 effect-control acceptance.
- `green.txt`: initial **16 passed in6.02s**, exit0. Tiny local WAVs with mocked preparation/header/fingerprint/peak scans; actual NumPy/SciPy/soundfile signal execution checked delayed impulse amplitudes, retained tail, cut ramps, scratch dry-duck/source-position controls, processing-block parity and rejection/cleanup. This direct run was **not resource-guarded**; minimum available memory and worker RSS were not recorded.
- Subsequent source review added effects fingerprint identity, schema/method reporting, ULP-safe knot-speed checks, source-transform checks, sidecar mutation/headroom regressions and evidence-driven proposal code/tests. **Those changes/tests have not been executed.** Further verification is paused until the parent grants a guarded resource slot; no later passing count is claimed.
- `test_technique_automation.py` now defines 20 cases; `test_candidate_proposals.py` defines 11 cases. Candidate tests were written before candidate implementation, but the mandated resource hold prevented a RED execution; their chronological RED/GREEN cycle remains incomplete. This limitation is retained rather than inventing verification evidence.

### Independent review updates and final freeze

The independent reviewer found three blocking gaps, now addressed in staged source but **not execution-verified**: proposals observed only an unrelated midpoint rather than actual effect/ramp regions; failed/inconsistent source-activity artifacts could enable trials; and publication identities could go stale during raw reads or provenance work. Actual transformed control boundaries, continuous estimator coverage and effect-local stem summaries now drive trial eligibility. Failed/timeline/provenance-invalid activity rejects and its streamed canonical input digest/implementation/separation identities are retained. Raw scanned identity is rechecked after publication read, and final/source/renderer/control/effect identities are checked around completion recording. The reviewer reread these fixes and found no remaining blocker in those reviewed contracts. A later source review also aligned Unicode proposal hashes with the renderer's canonical UTF-8 encoding.

The frozen stage now defines **27 automation cases** (including three opt-in actual FFmpeg/EBU cases) and **22 pure proposal cases**. All changes after the original16-case run remain unexecuted. `DJAI_STAGE_TECHNIQUES_REAL=1` enables the three real cut/echo/scratch cases only inside a parent-granted guarded slot. Those fixtures check exact complementary stereo ramp, retained delayed impulses/source identity, and dry-ducked finite source motion; they provide no artistic judgments. Job/controller integration requirements are recorded in `INTEGRATION-CONTRACT.md`.

Suggested guarded focused gate after a slot is available:

```powershell
.\.venv\Scripts\python.exe -m pytest .runtime/staged-techniques/test_technique_automation.py .runtime/staged-techniques/test_candidate_proposals.py -q
```

Stage tests load `djai.technique_effects_staged`, `djai.technique_controls_staged`, `djai.technique_proposals_staged` and `djai.technique_renderer_staged` through explicit importlib specs. Production integration must adapt these module imports after review; do not copy this staged import topology into the installed package unchanged.

## Remaining acceptance

Guarded current-stage tests, production regression/integration, actual decoder/scanner rendering, independent effect/audio references, source-content protection, bounded candidate rendering/actual-output assessment/revision and artistic judgment remain open. Finite resampling has a transition band/edge effects; abrupt supplied motion/gains may click. Echo/cut/scratch controls do not establish expert turntablism or genre-wide appropriateness.
