# Shared native decoded clock contract — RED packet

## Scope and interface

Only audio_candidate.py and worker_candidate.py may change after the parent observes the causal RED. The original production audio and f9 voice worker are preserved byte-exact. No load_audio refactor, other worker changes, new model, budget, canonical tolerance or inference-policy change belongs to this packet.

`native_decoded_timeline(path, *, expected_sha256)` returns:

- `source_sha256`: original expected SHA-256, proved before probe/decode and after the native decoder context closes;
- `source_duration_seconds`: `round(native_frames / native_rate, 6)`, the baseline's source-time convention;
- `source_timeline`: method `native_decoded_frame_count`, native integer frames/rate/channels, exact unrounded `duration_seconds`, and separate descriptive `container_duration_seconds`.

The nested timeline has exactly the six keys already published by the f9 voice worker. The voice refactor must consume this result once, retain its existing canonical 20 ms check against exact native time, and retain all source/canonical/model checks and unknown-tail semantics. No canonical or retained 16 kHz duration substitutes for original native frames.

The helper hashes original bytes before probe/stream and after stream close. It requests at most 100 ms of native interleaved f32 samples per read, rejects partial frames, nonfinite samples, absolute values above1,000,000, empty/sub25ms streams and counts beyond1200 seconds. Ordinary overshoots above1 remain valid. The existing decoded_stream watchdog and process cleanup remain in force. Source SHA after stream close catches same-size/restored-mtime writes and context-exit writes; filesystem hashes do not attest arbitrary loaded Python instructions or prevent changes after return.

## Concrete worker audit

- `audio.load_audio`: already derives source duration from native decoded frame count, rounding to6 decimals. Remains unchanged.
- `veracity_activity_worker`: f9 duplicates this native counting; replace only that local duplication with shared helper and preserve evidence shape.
- `lyrics_worker`: original lines123/128 use probe container duration for the20ms canonical comparison; authentic second attempt failed here before ASR inference.
- `vocal_worker`: original line15 publishes probe container duration. It must share native source time with lyrics or lyric vocal-evidence duration checks will still fail. Architecture owns its separate staged adoption.
- `veracity_probe_worker`: compares canonical against probe and publishes probe source duration; source-clock adoption belongs to architecture's audited batch.
- `turbo_probe_worker`: retains a source-header field separately from decoded duration; do not silently relabel either.
- `beat_frontend_worker`: checks SoundFile source duration against probe; its input/type-specific semantics need separate audit before changing a check.
- `basic_pitch_worker`: probe only gates initial maximum duration/channels; it subsequently counts decoded native/canonical frames. Stems, HTDemucs, pitch and CLAP use their actual canonical geometry. They do not justify substituting header time into baseline source clock. Supplied-stem structure follows the separation geometry.

## Actual causal evidence supplied by parent

Authentic repaired pair guard8af2c61b39944e3a946fbb07396880b0 returned2 after41.626335334 seconds,607.390625MiB, with zero predictions/scores and `Invalid lyric canonical timeline`. Voice passed on the first original:9,550,086 native frames at44,100Hz stereo,216.55523809523808 seconds versus descriptive container216.607347; canonical4,775,043 at22,050Hz. Voice inference15.780761236s/decode0.879234111s/load1.267674024s and15,159 score frames. These are parent-observed scalars; this packet performs no local recording read or authentic replay.

## Verification boundary

17 static cases:16 intended missing-helper/shared-consumer failures and1 genuine unchanged baseline control. Tiny owned WAV/MP3 sources are created only when parent runs tests. Real FFmpeg and baseline decoding are used in positive clock cases; explicit malformed-stream fixtures exercise only decode-output boundaries. Only model/state/logits are replaced in the connected voice case. No actual local target import/test/model/audio execution was performed while preparing this packet.
