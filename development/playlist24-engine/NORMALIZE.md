# Saved-stem common-rate admission

This cloud-only adapter admits the seven already acquired MP3s to the existing
44.1 kHz stereo render interface. It does not contact a provider, separate music,
install a model, add gain, compress, limit, change tempo or edit an arrangement.
All original MP3s remain unchanged.

## Reuse and bounded execution

The source inspection found these existing canonical helpers in `djai.audio`:

- `native_decoded_timeline(path, expected_sha256=...)` independently binds source
  bytes, validates finite native PCM and counts every native decoded frame.
- `executable`, `probe` and `_hidden` supply the existing FFmpeg resolver, bounded
  header checks and process-launch conventions.
- `decode_file` and `stems_worker` already create float stereo canonical files,
  but include a `-t1201` safety bound. The new common-rate pass follows their
  codec/channel/rate conventions and omits `-t` entirely. No trim, pad, seek,
  asynchronous timestamp correction, time stretch or gain filter is sent.

The canonical native-frame counter's existing1200s guard cannot truncate an
accepted input: this adapter refuses native duration above600s before common
decoding. Its new complete-file FFmpeg pass has a180s subprocess timeout. Run
the CLI under the existing `scripts/run_guarded_check.py` cloud supervisor for
the3072MiB process-tree budget,256MiB available-memory floor,600s total deadline
and original CPU policy. The adapter grants no extra resources or new worker
allowlist exemption.

## Admission and preservation

```
python development/playlist24-engine/normalize.py \
  --manifest PRIVATE_ACQUISITION_ROOT/PRIVATE-LOCAL-STEMS.json \
  --work-root PRIVATE_NEW_NORMALIZATION_ROOT
```

The manifest must bind all seven genuine source/vocals/bass/drums/guitar/piano/
other MP3s, with their complete byte counts and SHA-256 identities. Files must
be the expected fixed role names in the manifest's owned directory. Symlinks,
duplicate paths, changed files, absent roles and invalid original bindings
refuse. The preserved intake original must still match the returned original.

Every role's native decoded rate, channels and frame count is retained. Each
whole recording is then decoded to a new44100Hz stereo `pcm_f32le` WAV. Float
output preserves values above full scale; no clipping limiter or per-stem
normalization is added. The output's finite PCM is scanned and separately
hashed. Input file identity, output file identity, native/common geometry,
rational expected frame count and measured resampling rounding error are
recorded. More than one common-rate frame of duration error refuses.

All seven saved common-rate outputs must have **exactly equal frame counts**.
A one-frame mismatch between roles still refuses; the adapter never invents
zeros or removes samples to make the files fit. Each role's geometry report is
retained before that comparison, so a refusal preserves the actual discrepancy.
The original and all acquired MP3s are rehashed before successful publication.

Sample-rate conversion changes individual PCM values and can slightly change
peaks. A claim of unchanged music here means no gain, compression, limiting,
timewarp or arrangement edit—not bit identity between48kHz and44.1kHz PCM.
Final peak mastering remains a later whole-file operation.

## Alignment diagnostic

No existing source-to-six-stem offset primitive was found. The new bounded
diagnostic uses `scipy.signal.correlate` on the mono sum of all six real common-
rate stems against the common-rate source, for up to three30s windows at the
beginning, middle and end. It searches only plus/minus250ms and reports the best
lag and zero-lag correlation. Positive lag means the summed stems are later.

No offset is applied. Low/cancelled energy is explicitly unavailable. Stereo
cancellation, repeated rhythms, separation artifacts and imperfect stem
reconstruction can bias this heuristic. It is not a calibrated accuracy score,
proof of alignment, reason to shift files automatically or listening judgment.

## Outputs and claim boundary

- Seven real common-rate WAVs retain every role for diagnostics.
- `PRIVATE-RENDER-JOB.json` has exactly the existing renderer's five `inputs`
  entries: source, drums, bass, other and vocals, each with path and SHA-256.
- `PRIVATE-COMMON-STEMS.json` holds all seven local output paths/identities.
- `NORMALIZATION-RESULT.json` and per-role geometry reports contain no input
  filename, local path, URL or credential. They record source/module/executable
  identities and the precise transform.

Keep WAVs and both PRIVATE manifests out of Git and compact report artifacts.
Equal frame geometry is verified, but `sample_alignment_established` remains
false. The result establishes neither stem purity nor vocal cue, donor choice,
finished intro/outro, musical acceptance or merge clearance. Target tests,
FFmpeg and all DSP must run on Ubicloud; preparation imports no target code.
