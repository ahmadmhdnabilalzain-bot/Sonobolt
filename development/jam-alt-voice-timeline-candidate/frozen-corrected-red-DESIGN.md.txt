# Voice worker native decoded timeline — RED only

## Observed failure

Authentic fixed-pair attempt `be4e8f0839b94f62b6c150849a5c6e09` failed before a prediction or score. The retained worker traceback points to `veracity_activity_worker.work` line 30, before model loading. Its actual source header says 216.607347 seconds at 44,100 Hz stereo; the separately reported real canonical header is FLOAT mono 22,050 Hz, 4,775,043 frames, 216.555238 seconds. The 52.109 ms discrepancy exceeds the existing 20 ms container-to-canonical check. The known 12 microsecond retained16k/native discrepancy cannot explain this failure.

`audio.load_audio` establishes the baseline clock from native decoded frame count and reports it rounded to six decimals. The voice worker instead publishes fresh ffprobe container duration. Raising the 20 ms tolerance alone would still leave the worker source duration incompatible with `dedicated_voice_activity.validate_activity`, whose source-clock association is exact to 1e-9.

No actual recording or model was opened, decoded or imported locally for this packet. Actual scalar evidence was read from retained JSON/log metadata or reported by the parent from the cloud. This packet is not a model-accuracy or musical test.

## Small proposed repair, only after actual RED

Keep the exact current worker in `worker_candidate.py` and its original text archive for this gate. After observed RED, count complete frames from the original source using the existing bounded `audio.decoded_stream` at its native rate/channels; reject empty, incomplete, nonfinite, absurd-amplitude or over-limit streams and retain original source SHA checks. No waveform-sized buffer, new model or job routing is needed.

Publish `source_duration_seconds = round(native_frames / native_rate, 6)`, agreeing with the independently decoded baseline. Keep canonical frame/rate/duration unchanged and compare canonical to the native decoded clock using the original 20 ms policy. Preserve container duration descriptively, not as playback authority. Add a source-bound `source_timeline` record with exactly `method=native_decoded_frame_count`, `frames`, `sample_rate_hz`, `channels`, unrounded native `duration_seconds` and `container_duration_seconds`. Do not borrow retained 16 kHz annotation clocks or use recording-specific constants. Canonical shortfall remains unknown in the existing passage query.

The worker currently receives only source/destination/hash. There is no existing saved native-frame witness in that interface. Passing a cached baseline clock would require a separately bound new route, so a bounded native count inside this one worker is the smaller change. Existing decoder timeout, outer branch grant, source/model hashes, model configuration and query policy remain in force.

## Ten tests, not locally executed

The fixture creates 44,117 invented mono PCM frames at 44,100 Hz. One case uses existing FFmpeg/libmp3lame to encode that tiny source with gapless metadata; genuine `audio.load_audio`, native FFmpeg and canonical FFmpeg decoding then establish the two clocks. Only learned model state/network output are substituted. The valid model identity is structural fixture data, not a checkpoint load or detector accuracy claim.

- Gapless MP3 must complete and attach to the independently measured baseline (expected current failure at canonical timeline admission).
- Odd native-frame WAV must retain both exact native frame evidence and separately resampled clock (expected missing `source_timeline` failure).
- One-frame canonical shortfall remains unknown; source duration is not shortened.
- Material canonical mismatch and non-FLOAT output refuse before inference.
- Wrong source identity, source mutation during decode, and source/canonical/model changes during inference refuse without a published result.

Static expectation: two feature failures, eight unchanged controls. No test result is claimed before the parent-run RED. Original production source and tests are unchanged. The additional native pass's actual whole-job cost remains to be measured, not inferred from these fixtures.

## Parent-owned gate

Use the existing primary environment under its normal sampled 600-second/3072-MiB/256-MiB guard:

```sh
PYTHONPATH=src .venv/bin/python -B scripts/run_guarded_check.py -- .venv/bin/python -B -m pytest --import-mode=importlib -q .runtime/staged-jam-voice-timeline/test_voice_timeline.py --junitxml=.runtime/cloud-reports/jam-voice-timeline-red-tests.xml
```

No actual user/publisher source, lyrics, acquisition, upload, trained inference, policy widening or production mutation belongs to this RED gate.

## First actual RED and fixture correction

Parent-run guard `526ec24c037343138639c541f4e4268a` returned exit 1 with four failures/six passes (pytest stdout 19.12 s). Two feature failures reached the intended current-worker behavior. Two controls failed inside the synthetic mutation fixture: libsndfile does not support opening these FFmpeg-produced FLOAT WAVs with existing string metadata in `r+` mode. Those failures did not reach canonical timeline validation and are not credited as worker defects.

The exact first executed test, RED freeze, worker and design are preserved in `frozen-first-red-*`. Only the two fixture callbacks change: read the approximately one-second synthetic FLOAT array and rewrite the same file as FLOAT with one or 1,000 frames removed. All assertions, parametrization and all other test statements are unchanged. Worker bytes remain original. A fresh corrected RED must confirm two feature failures/eight genuine controls before implementation. No local tests, target imports, audio decoding or sample processing were performed.
