# Jam-ALT comparison through the production transcription API

## State and purpose

`scripts/evaluate_jam_alt_production.py` completed its actual-engine run under its explicit dependency freeze: **8/8 vocal jobs and 16/16 public transcription calls succeeded and scored**, with final protocol-listed runtime/source checks and 168 recorded-evidence hash comparisons passing. The existing vocal gate skipped six of the eight annotated vocal excerpts before either decoder ran. This is the main observed coverage limitation in this small experiment; no gate or default was changed. A subsequent provenance audit found changing global implementation fingerprints because the freeze did not include the complete source-module inventory; see the supplementary audit below.

The source clips come from the separately verified [Jam-ALT pilot](JAM-ALT-PILOT.md). The driver compares the engine's current default `base` backend with optional `turbo-int8` through public `djai.lyrics.transcribe`, using the production gates and acceptance policy.

This is an actual engine-output comparison. Base uses OpenAI Whisper on CPU FLOAT32 and its production language-detection step; Turbo uses the verified prequantized checkpoint through faster-whisper on CPU INT8 and its production automatic language detection. The two decoder implementations are not assumed numerically equivalent. Neither backend receives a reference, a language hint, a changed threshold or a fallback model.

## Frozen inputs and runtime

The eventual `--freeze` operation requires all installed checkpoint verifiers to succeed and refuses to overwrite an existing protocol. It binds:

- `benchmarks/jam-alt-pilot/prepared.json`, its pre-decode readiness, original and replacement selections, original/replacement license observations, preparation protocol/results, and retained primary metadata inventory.
- Every original source and full canonical file used by the final four songs, plus each exact excerpt WAV. Full-song hashes and excerpt hashes remain separate.
- All eight unchanged line references, source-frame mappings, four song groups, song-level language labels, vocable flags, attribution and corroborated license data.
- Driver, public API, lyric worker, shared CT2 output helper, base/Turbo/small loader dependencies, vocal worker, tagger, sound-analysis, audio, job runner, cache and scorer code hashes.
- Complete base, Turbo and PANNs Cnn6 installed manifests; Python version/executable/hash; installed package versions; FFmpeg/ffprobe paths and hashes.

Checks run before every stage and before final publication. Changes abort the run and preserve its completed, failed and not-attempted coverage. Frozen reference text and source selection are never updated from model output.

## Serial execution and gate coverage

For each excerpt, run one default `djai.vocal_worker` job, using Cnn6 and consecutive two-second analysis windows. Validate its source identity, model identity, duration, finite interval scores and full clip coverage. Then pass that same result path to both public transcription calls:

```python
transcribe(
    clip_path,
    backend_output_directory,
    backend="base",  # The second call explicitly uses "turbo-int8".
    language=None,
    vocal_evidence_path=verified_shared_result_path,
    timeout_seconds=600,
    memory_mib=3072,
)
```

The maximum planned workload is **8 vocal jobs plus 16 lyric jobs**, all serial. A vocal failure prevents both dependent calls for that excerpt; an isolated backend failure leaves the other backend available. Each call uses the existing 3 GiB process-tree cap and 256 MiB available-memory floor. Public transcription subtracts its own setup time from the 600-second call budget before starting the lyric worker. A lyric worker may finish without loading or invoking ASR when its gate declines the clip.

The unchanged production silence gate is below −70 dBFS; the vocal-evidence gate is below 0.2. Common segment acceptance still rejects invalid/empty segments, average log probability below −1, or no-speech score above 0.6. Upstream decoder filtering is unchanged. Window states distinguish `silence`, `not_attempted_low_vocal_evidence`, `transcribed_candidate` and `unintelligible_or_uncertain`.

Both calls must report that vocal evidence was reused. Its exact file hash is checked around each call. Successful backend canonicals must match; their outer decision to invoke the decoder must also agree because they share the source, canonical audio and gate evidence. Different post-decoder accepted text remains the outcome being measured.

## Text metrics and denominators

Score the full accepted text from `windows[].segments[].text` in returned order, concatenated without inserted separators. Preserve reference spelling, formatting, accents, repetitions and vocables. The existing scorer supplies raw and normalized Unicode-codepoint CER only; normalization uses NFC, casefolding, punctuation/whitespace handling and space removal for character comparison. No word error rate, pronunciation-equivalence score, word-timing accuracy or language-identification accuracy is computed.

**Completed gate-skipped output is an empty engine result.** It receives deletion errors against its nonempty reference, while its gate state and `decoder_invoked: false` remain explicit. A missing, failed, invalid or scoring-failed result has no metric and appears in missing coverage instead. Empty successful output and worker failure are not interchangeable.

Bounded decoder diagnostics are retained in worker outputs and their truncation flags are reported. They do not reconstruct accepted text. A raw-diagnostic truncation therefore does not silently truncate full accepted segments or remove a valid accepted-output CER. If the scorer's own bounded comparison budget fails, the row retains successful execution evidence and a separate scoring failure.

Summaries retain expected, scored and unscored case IDs; gate counts; decoder-invoked counts; raw/normalized edit counts and reference denominators. They report all cases, lexical references, reference vocables, each song and each song-level language. Every partition also includes the **common successfully scored case intersection** and both backend scores on that identical intersection. Backend-specific totals remain visible when failure coverage differs.

This is a positive-only pilot: **negative controls and false-output rates are not included**. The result explicitly leaves those metrics unavailable; it does not infer good negative behavior from zero negative cases.

## Vocables, dependence and attribution

There are four songs and eight dependent line excerpts. The two French excerpts and first German excerpt are reference vocables. They remain in transcription/repetition assessment but are explicitly excluded from language-identification denominators. **French lexical transcription is not tested by these excerpts.** Other excerpts have song-level language labels only, not independent clip-language annotations. Spanish's repeated reference lines remain unchanged.

References have corrected line timings, not word-alignment truth. Crops are selected using those annotations, so this comparison does not evaluate automatic vocal/line discovery in whole songs. Model-training overlap is unknown. Retain the pilot's [attribution and song terms](../benchmarks/jam-alt-pilot/ATTRIBUTION.md) with these artifacts. No default promotion or broader multilingual claim follows from this small experiment alone.

## Evidence and verification performed

All expected cases/stages are recorded before inference. Every stage retains its directory, attempt/status, result identity, call time and available resources. Job input/status/error/progress files, logs, results and canonical WAVs are hashed. Worker completion, validation failure and scoring failure are separate fields. Failed-worker resources remain recoverable from retained job-status records. Shared vocal cost belongs to the one vocal stage and must not be counted again for both backends.

Evidence collection catches each directory-enumeration, hash or JSON-read error separately. A malformed job-status file cannot replace the original worker error or stop later independent cases. Before final publication the driver rehashes recorded results, canonicals and job evidence, then rechecks the frozen input/runtime state. Incomplete evidence yields `evidence_integrity.status: unavailable`, `final_freeze_verified: false` and `complete_with_integrity_gaps`; changed hashes abort with recorded mismatch details. Interrupted runs remain `aborted`, with unfinished stages explicit, rather than looking like completed shorter cohorts.

Preparation checks passed without models: syntax compilation; direct accepted-text handling despite truncated diagnostics; empty gated CER; rejection of mismatched source/model/reuse metadata; common-case denominator accounting; vocable coverage and unavailable negative/language metrics. A mocked three-case execution confirmed exactly three vocal attempts and four ASR attempts when one vocal case failed, one isolated base failure, evidence reuse, failed-job resource retention, dependent skips and final artifact rehashing. A further regression confirmed that malformed status JSON preserves an original worker exception and permits the next stage, while permission/hash failures produce unavailable integrity and changed hashes produce mismatch. No real comparison artifacts were frozen or inferred by these checks.

The coordinator released the preceding run, the evidence-collection correction passed review/regression, and this driver was frozen, inspected and executed serially. `--check` verifies the preserved protocol without inference. Repeating `--run` would create a new evaluation directory; it is not part of the completed experiment. There is no automatic schedule, download, package change or default-backend change.

## Completed experiment

Artifacts live under `benchmarks/jam-alt-production/`:

- `protocol.json`: SHA256 `2a7c95e3154088efb21c9e4dfef07e629f0d6c64726d71796381e7f65ce47be9`.
- `frozen-code/`: 14 exact driver/helper source snapshots with a hash manifest. Frozen driver SHA256 is `95864b9a176ff8dd060b85379ba8f032eb4a9f24b63b69b0e642fa61efa469f5`.
- `evaluation-6a88b2a23fa247728f811cc5c69dfd83/results.json`: SHA256 `df6cd77747a74ff65260b1e897f2324966c57b785eb91041fe7186854f4686dd`.
- `evaluation-6a88b2a23fa247728f811cc5c69dfd83/report.json`: per-case raw/normalized errors, states, vocal maxima, decoder-returned/accepted segment counts, rejection reasons and separately counted resources.
- `.runtime/verification/jam-alt-production-run.txt`: execution log relative to the project root.

The final status is `complete`, `final_freeze_verified: true`, and `evidence_integrity.status: verified`, with no integrity issues. All eight cases enter both backends' common successfully scored intersection. There are no failed, unattempted-worker or truncated-accepted-output cases. A successfully completed lyric worker can still have declined to invoke ASR, as the table distinguishes.

### Per-excerpt accepted output

CER is normalized character errors / reference characters. Gate scores are uncalibrated Cnn6 observations, not probabilities of human-audible vocals. The production threshold remained 0.2 throughout.

| Excerpt | Duration | Maximum vocal score | Actual processing outcome | Base normalized CER | Turbo normalized CER |
|---|---:|---:|---|---:|---:|
| en-line-000 | 1.51 s | 0.2940 | Both invoked ASR; base segment rejected, Turbo accepted | 11/11 (100%) | 0/11 (0%) |
| en-line-001 | 3.81 s | 0.1643 | Both skipped by low-vocal gate | 30/30 (100%) | 30/30 (100%) |
| fr-line-000, vocables | 2.92 s | 0.1267 | Both skipped by low-vocal gate | 21/21 (100%) | 21/21 (100%) |
| fr-line-001, vocables | 2.90 s | 0.0880 | Both skipped by low-vocal gate | 21/21 (100%) | 21/21 (100%) |
| de-line-000, vocables | 5.73 s | 0.0348 | Both skipped by low-vocal gate | 14/14 (100%) | 14/14 (100%) |
| de-line-001 | 1.78 s | 0.1953 | Both skipped by low-vocal gate | 26/26 (100%) | 26/26 (100%) |
| es-line-000 | 4.47 s | 0.1850 | Both skipped by low-vocal gate | 38/38 (100%) | 38/38 (100%) |
| es-line-001 | 4.43 s | 0.2847 | Both invoked ASR and accepted candidate text | 5/38 (13.16%) | 4/38 (10.53%) |

No excerpt was silence-gated. On the first English excerpt, base returned one segment that the unchanged outer segment policy rejected for `high_no_speech_prob`; Turbo returned and accepted one segment. On the final Spanish excerpt, base accepted two segments and Turbo one. For those two Turbo decoder invocations, the bounded internal-skip logger captured zero no-speech skip events. Base does not provide this capture, so its internal-skip count is unavailable rather than assumed zero. The six gate-skipped cases never invoked either decoder.

### Common-case totals

| Reference subset | Cases | Base raw CER | Turbo raw CER | Base normalized CER | Turbo normalized CER |
|---|---:|---:|---:|---:|---:|
| All selected lines | 8 | 233/270 (86.30%) | 217/270 (80.37%) | 166/199 (83.42%) | 154/199 (77.39%) |
| Lexical reference lines | 5 | 144/181 (79.56%) | 128/181 (70.72%) | 110/143 (76.92%) | 98/143 (68.53%) |
| Reference vocables | 3 | 89/89 (100%) | 89/89 (100%) | 56/56 (100%) | 56/56 (100%) |

These figures include gate-skipped empty outputs as deletion errors. They describe the actual public pipeline on the same selected clips; they are not an isolated decoder-quality score. Turbo reduced errors on the two admitted lexical excerpts, while the shared gate suppressed the other six. No threshold was fitted to this pilot, and no forced-decoding alternative was run here. The previously observed value of gates on separate negative controls does not remove the missed-vocal coverage shown here; this positive-only run cannot estimate that tradeoff independently.

### Observed job resources

| Stage | Jobs | Sum of worker elapsed time | Largest measured process-tree peak |
|---|---:|---:|---:|
| Shared vocal analysis | 8 | 38.234 s | 269.28 MiB |
| Base public lyric stage | 8 | 47.439 s | 1,201.72 MiB |
| Turbo public lyric stage | 8 | 103.314 s | 1,595.62 MiB |

Shared vocal cost is counted once. Worker elapsed time includes imports, loading, decoding and integrity work; six lyric jobs per backend skipped ASR. These totals should not be presented as pure model-speed measurements. All jobs stayed within the declared resources. The heavy-compute slot was released immediately after completion and verification; subsequent work here only summarized saved metadata.

The recordings are full mixed-song sources, but the tested inputs are **1.51–5.73-second reference-assisted crops**. The result does not establish full-song or general accompanied-music performance. French lexical text and language identification remain untested, word-timing accuracy remains unavailable, model-training overlap remains unknown, and no negative false-output metric is supplied.

## Supplementary provenance audit

The original protocol, `results.json`, `report.json`, frozen source snapshots and worker evidence remain unchanged. The separate `evaluation-6a88b2a23fa247728f811cc5c69dfd83/provenance-audit.json` records a later audit of all 24 saved worker results, each rehashed against its original recorded identity. Its SHA256 is `6cc53f5f38d42eacdcdb76352b0d6f78dbc3d9a22a2c82e0139cecf17160ed94`.

`cache.fingerprint()` incorporates every top-level `src/djai/*.py` filename and contents, as well as configuration, package versions and decoder hashes. The experiment froze its listed 13 runtime modules plus the driver; it did not freeze that entire module inventory. The coordinator added and refined the independent `cue_observations.py` helper during this run. Saved vocal fingerprints have **three distinct values**, base has **three**, and Turbo has **four**. Within each stage, recorded model identities and policy inputs remain identical. The original dependency, source, model, package and evidence checks passed, but a complete per-job global source snapshot was not captured.

Consequently, the original `final_freeze_verified: true` has the narrower meaning **all identities listed in this protocol were verified**. It does not establish an unchanged global source tree or exact replay of the global fingerprint. The observed fingerprint variation is real; its complete historical reconstruction is unavailable. There is no demonstrated inference-output effect from the independent cue helper, but the missing inventory prevents attributing every global hash transition solely from retained source snapshots. This limitation qualifies provenance, while the preserved gate states, accepted text and scored metrics remain the observed outputs. A future experiment must freeze and snapshot all filenames and contents consumed by the fingerprint function, including modules not numerically involved in inference.
