# General saved-stem playlist pilot

This adapter reuses the accepted MVSEP DRUMS+OTHER construction and the existing
vocal-preserving outro kernel for new source files. It accepts no network URLs,
API keys, provider submissions or model downloads. Acquisition and private
transport remain separate workflow stages.

## Observable technical acceptance

For each source, retain `GRID.json`, `CUE.json`, `DONOR.json`,
`TAIL-MEASUREMENTS.json`, the exported audio and `export/RESULT.json`.

- Original and all four genuine saved stems must have matching native 44,100 Hz
  stereo geometry, distinct files and declared SHA-256 identities. No zero stem,
  crop, padding, offset repair or resampling is performed.
- Beat/downbeat analysis must bind the original source SHA-256. Existing Beat
  This! inference runs through `djai.jobs.run_worker` if no saved report is given.
  It requires the separately installed, manifest-verified model.
- Observed downbeats must coincide with observed beats; their dominant spacing
  must be three, four or six beats with at least 90% agreement. These counts do
  not assert a time signature. Events are retained on the native source clock;
  no constant-BPM extrapolation manufactures a bar.
- A first-vocal candidate needs four consecutive observed bars, at least three
  with 25% separated-stem activity, 35% overall activity and at least three
  active seconds. The threshold is the greater of -45 dBFS RMS and 24 dB below
  the stem's 99th-percentile 50 ms RMS. This tolerates breaths but rejects a
  lone short tag. Activity remains a heuristic and can include separation bleed.
- The cue is an observed downbeat. A nearby after-beat onset retains its source
  bar; a longer pickup enters in the last generated intro bar before the next
  observed downbeat. Immediate-vocal openings retain their actual short pickup;
  a missing preceding bar is never invented.
- The donor is one stable eight-bar interval when its two four-bar halves have
  similar drum contours and accompaniment spectra/levels. Otherwise one stable
  four-bar interval repeats twice. Both stems use the same measured interval.
  Quiet accompaniment and steady active drums rank candidates. Ranking is not
  proof of musical phrase coherence or absence of vocal leakage.
- Existing accompaniment EQ, level matching and final-bar sweep kernels are
  reused. The eight-bar count uses measured bar boundaries, not a 32-beat
  assumption. The outro uses the same bed without the intro's original-vocal
  pickup; the saved vocal component continues through the complete original EOF.
- The full file receives one constant gain, including upward gain when needed,
  through `master_peak_copy(normalize_peak=True)`. No compressor or limiter is
  added. Saved WAV body samples before the ending edit must match the source
  under that one gain. Exported WAV/MP3 true peaks must not exceed -3 dBTP.
- Both saved handoffs must pass the existing three-LU engineering policy.

A successful render is `rendered_engineering_candidate`. It does **not** assert
professional listening, word alignment, residual-vocal absence, perfect beat
tracking or support for every track. Unsupported geometry, meter, cue, donor or
ending refuses with a retained bounded reason code and no musical acceptance.

## Caller contract

```
python development/playlist24-engine/runner.py --job /private/song-job.json --work-root /private/new-output
```

The job is a local JSON object. `inputs` contains exactly `source`, `drums`,
`bass`, `other`, and `vocals`, each with a local `path` and `sha256`. Optional
`rhythm` supplies a local JSON `path`/`sha256`; its report must have
`status=complete`, matching `source_sha256`, and estimated
`analysis.rhythm.beats_seconds`/`downbeats_seconds`. Optional `sweep` supplies a
licensed local WAV `path`/`sha256`; otherwise the existing source-drum sweep is
used. The destination must not already exist.

This source preparation is not runtime verification. Tests, audio decoding,
models and DSP execute only on Ubicloud. Music recordings, model weights,
private paths and job credentials stay out of Git commits.
