# Experimental OpenMIC20 instrument threshold profile

## Status and use

`profiles/openmic20-experimental.json` is an explicit optional profile. It does not change defaults or add instruments to the classifier. Its 20 classes retain the frozen PANN mapping; oud, qanun, ney, darbuka and riqq are not mapped.

Pure API:

```python
from djai.instrument_profile import apply_instrument_profile
result = apply_instrument_profile(sound_worker_result, profile)
```

The caller supplies a complete source-bound Cnn6 worker result using 10-second context. The pure function validates the source digest format, model manifest/assets identities, vocabulary identity, contiguous finite 527-class scores, and a maximum 1200 seconds / 120 windows. It does not read the source file; filesystem identity validation belongs to the caller. The profile's canonical payload SHA catches changes; callers must load a trusted profile, not regard a self-computed hash as a signature.

## Decisions and duration

Each complete 10-second window aggregates its mapped scores by maximum, then applies the frozen per-class cutoff with `>=`. Classes report `score`, `cutoff`, and `decision` (`above_threshold` or `below_threshold`). A below-threshold score is not verified instrument absence. Scores are not calibrated probabilities.

A partial last window retains raw mapped scores/cutoffs but reports `status=unsupported_duration` and every decision `unknown`. It is not treated as negative. Window results use `classes[name]`; top-level fields include `status=complete`, `capability_status=experimental`, `source_sha256`, `profile_sha256`, `profile_name`, `duration_seconds`, `class_names`, `windows`, and limitations.

Application to consecutive windows of a full song is **unvalidated extrapolation** from independent ten-second excerpt evaluation. No inferred boundaries, continuous activity accuracy, or general song-level instrument recognition is established.

## Evidence and provenance

The profile binds the learned threshold JSON, calibration protocol, PANN mapping protocol and completed held-out results by file hashes. It retains checkpoint/label/ontology asset hashes, explicit mapped indices/IDs/names, 20 cutoffs, calibration support, test metrics and source attribution. Source recording licenses remain in the linked frozen cohort selections.

The held-out comparison used 68 clips after 120 separate calibration clips. Macro balanced accuracy across 18 defined classes changed 0.586574 to 0.775364. Known class-recording cells changed 11 TP / 0 FP / 82 TN / 53 FN to 47 TP / 21 FP / 61 TN / 17 FN: improved recall brought 21 false positives. Banjo, cello and ukulele regressed. Piano and synthesizer had no known test negatives; their specificity/balanced accuracy are undefined. Tiny/enriched support and unknown encoder training overlap limit generalization; no default promotion follows.

Export with `python scripts/export_instrument_profile.py`. The exporter verifies the source evidence and model assets, refuses to replace a different existing profile, and replays 68 saved test outputs. All 1360 class decisions and mapped scores match the previous evaluation exactly. **That replay is implementation parity, not new accuracy validation.** No model inference was run.

Focused validation: 12 tests passed in 0.26 seconds, covering exact cutoff behavior, partial-tail unknowns, full 20-minute bounds, mutation/source/model/vocabulary/context rejection, malformed/nonfinite scores and unchanged inputs. The exporter rerun also passed all stored-output parity checks.

Subsequent name validation added three cases; all 15 profile tests passed. The CLI `python -m djai instrument-profile EVIDENCE --output ROOT` reads bounded saved evidence and profile files, verifies their identities before and after processing, and writes a unique `instrument-profile.json`. An actual saved-evidence invocation completed successfully at `outputs/instrument-profile-9354454179944a3a9d911daccfd3fb70/instrument-profile.json`.
