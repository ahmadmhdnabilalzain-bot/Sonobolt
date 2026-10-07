# Complete-recording voice report verification

Status on 7 October 2026: the verification driver is prepared and compiled. **This verification has not run.** The current machine memory constraint prevents launching its fresh base analysis safely. No base-analysis result, fused HTML replay result, or successful experiment is claimed by this document.

The existing whole-recording voice artifact is reused exactly, without new voice model inference. The prospective integration checks independently validate its frame clock, logits/scores, global smoothing, source identity and fusion contract. The driver then generates a fresh baseline map, saves it, and runs the existing report replay against that map.

## Fixed inputs

- Source: `benchmarks/jam-alt-pilot/excerpts-155b07f3779f43b88a548e2df4acfc79/en-full-canonical.wav`.
- Source SHA-256: `00d6db93c57a9553b72698858dea55ee69cc3e4d23142095ad7ec8fe2aa8f2d3`.
- Saved voice artifact: `benchmarks/veracity-streaming-probe/evaluation-8cb87ed5aec44c56a6c21e1e5d9c0a3b/job-2e403156ff164e35aa61cb532f2d0f5d/voice-activity.json`.
- Saved voice SHA-256: `74d950fe7ab5f52c92300c110189b00395fd102c06a8f5eb2b763c61394584d3`.

Every run captures and archives the current complete `src/djai/*.py` inventory and both verification/replay drivers. It binds the source, saved voice artifact, Python/package identities, FFmpeg/FFprobe and Node binaries before execution and rechecks them after execution. Source changes made before a new run are captured in that run's protocol; source changes during execution invalidate verification.

## Recovery command and acceptance

Use the local environment from `C:\Users\Opera\Projects\DJAI`, once the shared heavy-job slot is free and at least 1.5 GiB of system memory is available:

```powershell
.venv\Scripts\python.exe scripts\verify_voice_fusion.py --run
```

The driver enforces that launch headroom itself. Its running worker retains the existing 600-second deadline, 3 GiB process-tree RSS limit and 256 MiB system available-memory floor. Guard failures record their precise kind, observed value, required value and minimum sampled available memory. Only this experiment's process tree can be terminated.

A successful result must establish all of the following:

1. Fresh baseline analysis uses `use_cache=False`, with optional model branches disabled, and matches the fixed source identity.
2. The saved base analysis passes the report contract and remains unchanged during replay.
3. Fusion preserves every original saved voice field; the attached whole-source query is additional evidence.
4. The HTML payload round-trips to the fused report, score extrema survive the bounded display, and generated JavaScript passes Node syntax checking.
5. All bound inputs, the complete module inventory, runtime identities and archived snapshots pass final checks.

Results go to a unique `benchmarks/voice-report-integration/evaluation-...` folder. Protocol, source/code snapshots, logs and partial artifacts remain on failure. The base report's process-only RSS is recorded separately from the supervisor's process-tree RSS, which includes decoder and replay descendants.

## Current resource evidence and limits

Two separate autonomous-mix experiments encountered the machine's available-memory constraint. They are resource evidence for those jobs, not failed voice report experiments. The first retained result records 0.5 seconds and 36.527 MiB worker-tree peak RSS (`benchmarks/autonomous-mix/evaluation-ad640869fcfe47578394b3c639a6881d/results.json`). The second result explicitly records the available-memory floor, 9.891 seconds, 231.211 MiB worker-tree peak RSS and 223.430 MiB minimum available system memory (`benchmarks/autonomous-mix/evaluation-c62b3a95d2f44d2c9c18c4bcd0bdaac4/results.json`). These values were read directly from the retained result files when preparing this checkpoint.

This integration concerns one known accompanied English recording. It establishes neither general voice detection accuracy nor coverage of other genres/languages. Syntax and payload checks establish no browser visual rendering result. No GUI/browser workaround, audio upload, API request, production lyric-gate change or professional DJ quality claim belongs to this verification.
