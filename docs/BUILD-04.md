# Build 04 — working implementation record

Local project: `C:\Users\Opera\Projects\DJAI`. Work remains in progress. Build 04 is a development checkpoint, not a completed autonomous DJ product. Engine version is 0.4.0 and the musical-map schema remains 0.2.0.

## Current implemented scope

- **B07 partial:** optional monophonic YIN frequency/cents candidates from build 03, plus two-second normalized chroma comparisons against 24 major/minor triad templates. Three alternatives and raw similarities remain visible. Unsupported harmony, polyphonic masking, tuning and maqam are unresolved; a candidate is not a validated chord label.
- **B08 partial:** eight-second acoustic repetition pairs, bounded to 1,200 one-second bins and 20 pairs. Constant/silent passages are excluded. Similarity is transposition-sensitive and assumes fixed speed; repetition does not identify a chorus, its occurrence number or its end.
- **B13 partial:** explicit passage comparison exposes pulse interval/drift evidence, low-frequency share, measured level, available vocal evidence and harmonic candidates. It has no validated combined suitability or artistic score.
- **B14 partial:** local deck preparation trims decoded source passages, converts to stereo 44.1 kHz float WAV and optionally changes constant tempo while retaining pitch. Tempo is restricted to 0.8–1.25. Small decode/stretch tail corrections are recorded; larger duration discrepancies fail. Source hashes and distinct outputs protect originals.
- **B14 overlap renderer:** simultaneous decks with a causal 180 Hz low-pass/residual split. High-band gains exchange across the overlap; bass uses a smooth exchange through its central half. Output frame count is exact for the supplied prepared decks and overlap. Constant output attenuation enforces sample headroom; this is not a true-peak limiter. Crossover coloration remains possible.
- **B14 effect primitives:** feed-forward echo retains explicit delayed-copy tails; cue trajectories support fractional sample positions, reverse/hold motion and gain cuts. They are bounded Python functions, not an automatic scratch-performance system. Cue interpolation is not anti-aliased variable-speed resampling; abrupt/fast trajectories can click or alias. The transition CLI does not yet select these effects.
- **B15 limited prototype:** `pulse-transition` searches up to 12 anchors per track (144 combinations), applies a constant second-deck tempo multiplier, and renders one overlap. It selects the minimum detected-pulse residual, breaking ties by minimum absolute log tempo change; three alternative plans can remain in the record. It abstains on insufficient pulses, a tempo multiplier outside limits or pulse residual above 80 ms. This engineering guard has not been perceptually calibrated. It does not choose phrases, avoid vocal clashes, rank musical techniques or revise the processed render.
- **B16 initial utility:** integer frame allocation for 2–100 already selected passages preserves supplied minimum lengths, available lengths, target duration and overlap accounting. Interior passages accommodate both overlaps without triple playback. It rejects infeasible requests. The utility does not discover protected sections or make whole-set musical decisions. `render-set-plan` now renders 2–20 supplied ordered passages to a target up to 1,200 seconds, publishing `mix.wav` and progress/final `status.json`. Pairwise attenuation can compound across a set; no loudness optimization, beatmatching, effect selection or inferred phrase protection is provided.

## Commands and outputs

See [README](../README.md) for usable `transition`, `pulse-transition` and `compare-passages` examples. Explicit transitions publish prepared decks, `transition.wav` and `performance.json` in a unique output folder. The performance record contains controls, source identities, timing corrections, implementation fingerprint, output hash, render parameters and measured loudness. Failures remain recorded. Automatic pulse candidates are labeled `rendered_unvalidated_candidate`.

Analysis remains separate from performance decisions. The full analysis map and separate performance records are described in [SCHEMA](SCHEMA.md).

## Real-audio development smoke inputs

Two complete recordings were acquired as development inputs. The [inventory](../benchmarks/librosa-examples/inventory.json) records creator, title, CC-BY-3.0 license, source, byte count and SHA-256. They have descriptive metadata only, no detailed beat/chorus/chord/instrument reference annotations; training overlap is unknown.

| Creator / recording | Source duration | Full analysis output |
|---|---|---|
| Karissa Hobbs — Let’s Go Fishin’ | 132.989025 s | [analysis](../outputs/20260915-235825-992021-27b3667c39-1dc6642b3cb3/analysis.json) |
| Kevin MacLeod — Vibe Ace | 61.458866 s | [analysis](../outputs/20260915-235936-997730-6c23aed3dd-6a4010d386fe/analysis.json) |

Source audio: [Let’s Go Fishin’](https://librosa.org/data/audio/Karissa_Hobbs_-_Lets_Go_Fishin.ogg), [Vibe Ace](https://librosa.org/data/audio/Kevin_MacLeod_-_Vibe_Ace.ogg). These analysis runs establish execution on the specific files; they do not establish correct musical labels or professional transition quality. Any derived audio retains source attribution through this inventory and performance provenance.

## Real-audio render observations

- The [explicit set manifest](../benchmarks/librosa-examples/explicit-set-plan.json) rendered successfully at 45 seconds, exactly 1,984,500 stereo frames at 44.1 kHz. It allocated two 25-second contiguous passages and a 5-second overlap. [Recorded result](../.runtime/verification/explicit-set-result.json), [output status](../outputs/set-17dd6704e9e04433b33738e4cb0c7e97/status.json). This is exact timing evidence for supplied passages, not automatic musical selection.
- An earlier pulse-overlap check could falsely accept a plan by comparing the wrong first-track window. The corrected guard compares the actual outgoing overlap with the incoming passage; the original first-window plan was rejected at the 80 ms guard. The bounded search then accepted 80 of 144 anchor pairs, rejecting 63 for pulse residual and one for tempo limits. It selected an eight-pulse overlap with a 26.37 ms detected-pulse residual and second-deck tempo multiplier 1.222857. The rendered output is about 12.218 seconds. [Search/result record](../.runtime/verification/pulse-candidate-search.json), [performance](../outputs/transition-73dac5f2f4e74a50833ef9e9e3aad6f7/performance.json).

These residuals use detector output, not independent beat annotations, and have not been recomputed as a perceptual judgment of processed audio. No artistic ranking or professional-quality conclusion follows from them. Both examples modify the CC-BY sources by cueing, duration allocation and EQ overlap; the pulse example additionally changes the second track's tempo.

## Implementation reference

Constant tempo transformation uses the local FFmpeg [Rubber Band filter](https://ffmpeg.org/ffmpeg-filters.html#rubberband) with pitch multiplier 1. The actual executable must include that filter. The renderer's signal-processing controls are explicit code, separate from a musical decision model.

## Verification and unresolved gates

**Fresh integrated verification:** `Test-DJAI.ps1` passed **118 tests in 35.43 seconds**, exit 0, after all current logic, CLI and set-render changes. Only version metadata changed afterward: `pyproject.toml` and `src/djai/__init__.py` now identify 0.4.0. An editable install with `uv pip install --no-deps -e .` succeeded, updating installed metadata from 0.2.0 to 0.4.0. Those metadata-only edits do not change processing logic. Earlier build 03 evidence remains in [BUILD-03](BUILD-03.md). These checks establish the tested technical behavior, not broad musical accuracy or professional DJ quality.

Interactive verification of new local report controls remains unavailable following the previously recorded browser security-policy block. Static syntax and data checks are separate evidence; the restriction must not be bypassed.

Remaining work includes independent real-music references and coverage evaluation, reliable phrases/chorus occurrences, richer rhythm and harmony, individual-instrument activity, detailed notes and expression, role/semantic interpretation, processed-overlap evaluation, multiple candidate generation/revision, advanced effect integration and autonomous whole-set planning. A complete render and passing technical checks do not establish world-class artistry. No customer listening or annotation task is required for routine development.
