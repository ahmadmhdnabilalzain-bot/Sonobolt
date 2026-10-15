# Public natural five-group listening candidate

This inactive source-only candidate prepares the native first30seconds of **Rxbyn — Bad Side**, then calls the exact published f815 reusable BS-RoFormer → MDX inference helper. It does not run HDEMUCS, rebuild the historical render, choose another source, or declare isolation quality accepted.

## Input and execution

SOURCE.json pins the same original public MP3 used by the earlier natural pilot: 5,672,448 bytes, SHA256 `24090af9ca4886bb0551f7c1896c249af3311cce1c585092054ed5c428834d44`, pinned JamendoLyrics dataset revision, publisher attribution and CC-BY-3.0 reference. It also pins consumed helper/quality source bytes from parent `f815cd2ab9caad39714c1fc13ffd6befdeebee56`.

Run only after root publication and authorization, on Ubicloud:

```text
python natural_preview.py --work-root NEW_EXCLUSIVE_DIRECTORY --asset-work-root EXISTING_CASCADE_ASSET_DIRECTORY
```

The unchanged published cascade asset setup runs separately under its existing600-second guard. One external FULLCHAIN900 guard wraps this entire command: 900seconds,3072MiB,CPU2,floor256,minlaunch1536. A single monotonic start precedes public-source acquisition, full native decode, inference, meters, output saves and final proof checks. No new model, provider, API, prompt, production source or permanent test change is introduced. The script requires a fresh work directory and never overwrites a prior case.

The original published `runner.acquire` verifies exact URL/bytes/SHA once. FFmpeg decodes the full original to FLOAT WAV with native channels/rate and no seek/resample/normalization. The decoded file must be44.1k stereo with at least30seconds. Its first1,323,000 frames are saved and reread unchanged. Source MP3, full native WAV and clip hashes/owners are retained. Source mapping is decoded frame0–1,323,000, not a fabricated encoded packet-delay clock. Full original/source and raw model files stay outside the listening export.

## Audible artifacts and levels

The first six export WAVs are reference, vocals, melodic, bass, kick and nonkick_percussion. Four additional diagnostics are snare, hi_hat, drum_residual and broad_residual: exactly ten WAVs. Labels describe model allocations; melodic is broad other, not a pure melody line; clap has no dedicated head. Residuals stay explicitly named and are not relabeled as clean instruments.

All raw candidates are checked against retained file/PCM/physical proofs and receive their own complete-file `djai.quality.loudness` scan. Digital silence is verified sample-by-sample and reported as exact zero with no invented loudness. One nonboosting scalar, based on the maximum measured true peak over all ten candidates, aims at−3.2dBFS true peak. Each file uses exactly FLOAT32(FLOAT64(raw) × same scalar). There is no compressor, limiter, EQ or independent stem gain. Every saved file is reread, must match every expected sample, and receives its own saved-file true-peak scan; sample and true peaks must both be≤−3dBFS. A violation refuses the run without a success RESULT; it never triggers a stem-specific repair or retry.

Successful transport creates `$WORK/export/RESULT.json`, `$WORK/export/ATTRIBUTION.txt` and ten WAVs. Raw source/decode/model provenance, original retained owner tuples and file/PCM hashes accompany metadata. Any already written files on a failure remain available as failed diagnostics. A final failed ownership/deadline check removes only the newly owned success RESULT, without deleting source or raw audio.

## Honest qualification boundary

The earlier controlled baseline run38664832046 at2bf5 passed6of7 engineering criteria but failed kick improvement: +0.6583479198745dB versus the required+3dB. SOURCE.json retains its exact result and independent receipt identities. This natural preview has no independent separated ground truth and cannot fix or qualify that failure. File, level, ownership or execution success is not a clean-instrument or professional-listening pass. Research checkpoint commercial eligibility remains unresolved. No whole-song, cross-genre or generalization claim follows.

Five prospective software controls cover a common nonboosting scalar, all ten exact saved gains/meters, changed saved PCM, a late true-peak refusal without per-stem correction, and invalid/incomplete meter/proof inputs. They use toy PCM and explicit meter fixtures; they are not actual separation, true-peak accuracy, compute or musical-quality tests. No target imports, DSP, tests, media/model acquisition or inference were executed locally during source preparation.
