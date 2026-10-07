# Full-recording Veracity resource probe

## Purpose and preparation status

The complete **216.55525-second recording finished in 27.015 worker seconds**, with **234.160 MiB** peak process-tree RSS and all 15,159 score frames verified. The frozen inputs and output evidence also passed final verification. The preceding [22-case diagnostic](VERACITY-VOCAL-COMPARISON.md) revealed both missed mixed-song clips and false guitar passes. This probe establishes local complete-timeline execution for one longer source; it does not evaluate or promote detection accuracy.

Driver: [probe_veracity_streaming.py](../scripts/probe_veracity_streaming.py). Worker: `djai.veracity_activity_worker`; result filename: `voice-activity.json`. The separate experimental activity evidence remains independent of production lyric gates, as specified in [voice activity integration](VOICE-ACTIVITY-INTEGRATION.md).

## One fixed source

Use the **first English full canonical recording** in the existing [Jam-ALT prepared manifest](../benchmarks/jam-alt-pilot/prepared.json): Rxbyn, *Bad Side*, ID `Rxbyn_-_Bad_Side`. This selection is fixed before this full-recording run and is not based on its predicted score curve.

- Duration: **216.55525 seconds**; 3,464,884 original canonical frames.
- Source format: 16,000 Hz, mono, FLOAT WAV. The worker resamples the complete source to 22,050 Hz; this does not restore the original recording's higher-frequency content.
- Source SHA-256: `00d6db93c57a9553b72698858dea55ee69cc3e4d23142095ad7ec8fe2aa8f2d3`.
- Prepared manifest SHA-256: `20c226ed421bf420de40725b6f82868f10bf7def4aca0e08ea11ca10ea1b521d`.
- Original MP3 SHA-256: `24090af9ca4886bb0551f7c1896c249af3311cce1c585092054ed5c428834d44`.
- The recorded CC BY 3.0 song attribution, source URL and original MP3 provenance are retained in the protocol. The original MP3 and prepared source remain unchanged.

Two short excerpts from this same song appeared in the development diagnostic. This full recording is consequently not an unseen accuracy case. The line references do not establish complete voice activity truth or voice absence elsewhere in the recording.

## Exact worker and validation contract

The call is one serial `run_worker(source, destination, module='djai.veracity_activity_worker', result_name='voice-activity.json', parameters={}, timeout_seconds=600, memory_mib=3072)`, with the existing 256 MiB available-memory floor. The first probe uses the complete 216.56-second source; no truncated or substitute input is accepted after a resource failure. The installed worker supports bounded inputs up to 1,200 seconds, but this one recording does not establish performance at that limit.

The model and frontend remain fixed: CPU, mono 22,050 Hz, 315-sample hop, 115 spectral frames of context, 57 spectrum border frames and 16 output frames per internal chunk. Internal chunks retain real recording context; only genuine recording edges receive padding. The worker returns every raw logit, sigmoid score, author-smoothed score and frame center. It uses the fixed 56-frame upper median, replicated 28 left/27 right, rank 29; diagnostic threshold **strictly greater than 0.51**. It has no outer silence shortcut.

The driver independently verifies:

1. Source hash, model manifest, exact configuration, implementation fingerprint and complete source duration.
2. Canonical mono 22,050 Hz identity, exact frame duration and agreement with the complete source to the worker's existing 20 ms tolerance. The expected input has no excerpt crop.
3. **Exactly `1 + floor(N/315)` entries** in every output array, where `N` is the actual returned canonical frame count; finite logits and finite scores within [0,1]. Every center must equal `index/70` seconds.
4. Each score against the sigmoid of its retained logit, and every smoothed value against an independent sorted-window implementation of the global upper median. This checks recorded arithmetic, not model accuracy or parity against the unavailable historical training environment.
5. Declared raw/smoothed maxima and strict-threshold frame count against the complete arrays. Any terminal center at/after the original source endpoint is reported explicitly.

The frame clock may contain a terminal center with no following positive-duration interval. Passing-frame fraction counts all emitted scores and is not exact vocal duration. The report leaves frame and duration accuracy unavailable. It does not interpret low scores as instrumental music, absent voice or unintelligible lyrics.

## Freeze and failure evidence

The protocol was written after driver review and release of the heavy slot. It records all installed `src/djai/*.py` files, this driver and its reused evidence-helper script, the verified model manifest/assets, Python executable/version, installed package versions and FFmpeg/ffprobe hashes. Code bytes were archived before inference. The exact prepared manifest and complete 22-case parent protocol/results are archived; their source, reference and job artifacts are hash-checked. The inherited historical VocalSet acquisition-script gap remains documented by the parent and is not retroactively repaired.

The driver rechecks the freeze before execution and afterward. The worker hashes its original source, decoded canonical and model assets before/after processing. The parent result records worker paths/resources, call elapsed time, errors, all captured job files and independent final rehashes of the named result and canonical output. Malformed/unreadable metadata is retained explicitly without masking the original worker failure. An unavailable hash or changed artifact cannot yield verified integrity. The completed resource call and verified output integrity are separate statuses.

After authorization, the executed sequence was `--freeze`, inspection of the protocol, `--check` and `--run`. No package installation, model download, new recording acquisition, threshold change or default gate integration was part of this probe.

## Completed resource and timeline result

- [Frozen protocol](../benchmarks/veracity-streaming-probe/protocol.json): SHA-256 `43d4ee7bed815a3f1f96518a8a6bec0564cdf7097f79bad03d2761a50e23d3d7`; 97 code files and 692 source/reference/parent artifacts were bound.
- [Completed results](../benchmarks/veracity-streaming-probe/evaluation-8cb87ed5aec44c56a6c21e1e5d9c0a3b/results.json): SHA-256 `fdb4c02edefd29b496d9c41f9fa9e2fee3660b42e4b7caac46f353b48bd04c17`; full resource measurements, verification results and all job artifact identities are retained.
- [Complete score arrays](../benchmarks/veracity-streaming-probe/evaluation-8cb87ed5aec44c56a6c21e1e5d9c0a3b/job-2e403156ff164e35aa61cb532f2d0f5d/voice-activity.json): SHA-256 `74d950fe7ab5f52c92300c110189b00395fd102c06a8f5eb2b763c61394584d3`.

The worker emitted **4,775,044 canonical frames**, giving **15,159 score frames**, with centers from 0 to **216.54285714285714 seconds**. No score center fell at or beyond this source endpoint. Every logit/sigmoid/median/center check passed. The 22.05 kHz canonical artifact is 19,100,480 bytes; its SHA-256 is `e015336d61fecd732a49a5cd4c376f8c5917d324469d8bdac9a5a5929db7a6e3`. The complete source was processed without truncation.

The result is `complete`, with `final_freeze_verified: true`; all seven final named-output/evidence hash comparisons passed with no issues. Worker process-tree elapsed time was **27.015 seconds**, peak RSS **234.160 MiB**; the enclosing call including driver validation took **27.859 seconds**. These observations apply to this recording and machine, not every 1,200-second input.

For traceability, the raw maximum was 0.990454 and the smoothed maximum 0.987957. The fixed diagnostic threshold was passed by 10,762/15,159 emitted scores (70.994%). **That fraction is not a measured percentage of the song containing vocals.** No complete activity reference was scored, and the preceding guitar false passes remain unresolved. Frame accuracy and voice-duration accuracy remain explicitly unavailable.

Preparation checks covered a complete synthetic 15,159-frame timeline, six malformed-array/configuration/source variants, successful mock evidence, malformed metadata preserving the original worker failure and a final freeze failure producing explicit `verification_failed` status. These were pure/mocked checks; the recorded resource figures above come only from the actual guarded worker.
