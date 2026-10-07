# Production lyric-gate replay

All twelve known development cases completed through the public `transcribe` entry point with `turbo-int8`. Production silence/vocal gates and segment acceptance were unchanged. No retries or threshold changes were used. All frozen identities and retained evidence passed final verification.

| Stratum | Cases | Nonempty accepted text | Outcome |
|---|---:|---:|---|
| Japanese singing | 6 | 6 | All accepted text exactly matched forced decoding; normalized errors remained 33/187 (17.65%). |
| Instrumental guitar | 4 | 0 | All skipped for low vocal evidence; the classifier scores were approximately 0.037–0.052, below the existing 0.2 gate. |
| Constructed silence | 2 | 0 | Both skipped by the existing silence gate. |

The prior forced-decoding run produced text on all four guitar sources. This replay shows that the existing production gates suppressed that text on these exact recordings without suppressing these six songs. It does not establish a population false-positive rate or broad vocal recall. Earlier VocalSet failures remain unresolved; a skipped region stays unknown rather than becoming a verified instrumental label.

Each current canonical WAV matched the corresponding forced-decoder canonical SHA-256. The shared CT2 projection refactor therefore retained exact accepted-text behavior on all six song cases under the observed conditions. Estimated word timing is not independently validated by this check.

Maximum lyric-worker RSS was **1639.773 MiB**. Summed classifier-plus-lyric worker elapsed time was **299.343 seconds**, excluding orchestration and frozen-identity verification overhead. Parent limits remained 3 GiB sampled RSS, a 256 MiB available-memory floor and a 600-second public-call timeout. Short-case success is not a whole-track runtime guarantee.

## Evidence

- [Original results](evaluation-51a631144bbe4e0e8b89eb66616d808a/results.json), including every job-status path/hash and record.
- [Summary](evaluation-51a631144bbe4e0e8b89eb66616d808a/summary.json).
- [Frozen code manifest](evaluation-51a631144bbe4e0e8b89eb66616d808a/frozen-code/manifest.json), binding exact source snapshots to the protocol and result.
- [Fresh analyzer integration](evaluation-51a631144bbe4e0e8b89eb66616d808a/analyzer-integration.json): the first song's saved production output attached to a fresh baseline music map, validated and saved with its original-script report. No repeated ASR or browser access was needed.

The default remains base. This is a known-case production-path replay following the model comparison, not new held-out evidence. Singing references remain publisher source sentences from one PJS singer, with unknown model-training overlap. The four guitar controls and two silence signals retain their original reference limitations.
