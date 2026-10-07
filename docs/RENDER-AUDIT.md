# Technical audit of a rendered transition

## Scope and interface

`djai.render_audit.audit_rendered_candidate(performance, rendered_wav, *, boundary_window_frames=256, block_frames=16384)` inspects an existing rendered WAV and a complete two-deck transition performance record. It returns source-bound measurements and explicit errors in the checked contract. It does not render, modify files, run inference, assess DJ skill, or establish artistic quality. Explicit whole-set records are outside this version's scope.

Implementation: [render_audit.py](../src/djai/render_audit.py). Focused tests: [test_render_audit.py](../tests/test_render_audit.py).

The performance record must contain complete outer/render statuses, two prepared decks with frame counts and sample rates, output SHA256, and the renderer's frame/channel/rate/duration/overlap declarations. Optional level declarations and requested overlap seconds are retained when present. `render_audit_input_digest(performance)` hashes those consumed fields. It deliberately excludes an attached audit and unrelated analysis metadata, avoiding recursive identities or copying large unused branches.

## Checked contract versus observations

The audit independently derives total output frames as **deck A frames + deck B frames − overlap frames**, and incoming start as **deck A frames − overlap frames**. It checks that overlap fits both decks, declared deck rates agree, the two-deck channel declaration is stereo, declared duration agrees with frame/rate arithmetic, and an available requested overlap rounds to the declared overlap frame count. The duration-accounting comparison uses a 1e-9-second arithmetic tolerance; this is not an audible-artifact threshold.

It then checks the actual output's exact frame count, sample rate, channel count and SHA256. Streaming reads count finite, NaN and infinite samples independently. Nonfinite samples or an incomplete sample read are checked-contract errors. The source is hashed before and after inspection, and size/modification time are compared; observed file or consumed-record changes invalidate the audit.

Return semantics:

- `status: complete` means the inspection finished, including inspections that found contract errors.
- `contract_status: consistent` means the listed checked dimensions, identities and accounting are consistent. It is not a complete verification of every field or musical claim in the performance record.
- `contract_errors` retains each error code with expected and measured values. A bounded hash/dimension mismatch does not suppress useful measurements of the actual inspected file.
- `measurement_validity: invalidated_input_changed` means those measurements must not be used to assess an output after an observed file/record change.
- Malformed records and unsupported resource limits raise `ValueError`; ordinary unreadable-file/library failures can also propagate to the caller's execution-failure handling.

Technical observations remain separate: sample peaks, full-scale sample counts, measured-minus-declared level differences and overlap-boundary behavior do not automatically produce a quality failure or calibrated score.

## Sample measurements

The streaming pass retains each channel's finite-only peak, finite/nonfinite sample counts, and counts with absolute amplitude **at least 1.0** and **strictly above 1.0**. These are nominal digital full-scale sample counts. They do not prove historical clipping, reconstructed-waveform clipping or audible distortion. A full-scale sample can be intentional.

The complete output sample peak and its dBFS value are available only when the entire read is finite and complete. Exact silence has peak zero and an undefined logarithmic level, represented as `null`. Nonfinite audio retains useful finite-only channel observations while its whole-output peak remains unavailable.

If the renderer declared a sample-peak upper estimate or sample headroom, the audit reports **measured minus declared**. There is no quality pass threshold. Publication to FLOAT WAV may slightly alter the renderer's prior float64 peak estimate. Reported gain and unscaled peak are retained as declarations, not reconstructed from the final file.

These are **sample peaks, not true peaks**. No oversampling, intersample reconstruction, LUFS, distortion classification or loudness optimization is performed by this module.

## Overlap-boundary measurements

The two inspected boundaries are the declared incoming deck start and outgoing deck end. At boundary frame `b`, the seam is **sample[b] − sample[b−1]**; the outgoing end is an end-exclusive position. Boundary times are reported on the actual file's sample rate. Inconsistent timeline declarations remain explicit errors rather than silently moving the measurement location.

For each available boundary, the audit measures:

- Signed and absolute seam differences per channel, plus RMS across channels. Opposite-phase stereo differences therefore do not cancel.
- RMS of within-left and within-right adjacent-sample derivatives, **excluding the seam itself**.
- Seam-to-neighbor-derivative ratios per channel. Zero denominators, insufficient context or numeric overflow give unavailable ratios rather than infinity or an invented score.
- Left/right RMS and their level difference when both are nonzero; exact constant/zero-context observations.

Context is bounded to the requested number of frames on each side. File-edge boundaries without a sample on both sides are unavailable, as are contexts containing nonfinite samples. Boundary arithmetic is limited to absolute sample amplitudes at most **1,000,000**, following the project's numeric-analysis range; larger finite values still contribute to global sample-peak/count measurements, but boundary metrics are unavailable. RMS scaling preserves very small finite DOUBLE samples without squaring them into zero.

A high boundary difference can be an intentional musical attack. A small difference cannot establish perceptually smooth or musically suitable mixing. No calibrated click detector, beat-drift check, phrase judgment, EQ-envelope verification or effect-tail analysis is implied.

## Resource and provenance limits

The module supports WAV/WAVEX, 8–192 kHz, one to eight actual channels, files up to 2 GiB, and output durations up to **2,700 seconds**. This duration accommodates the current transition workflow's 1,200-second outgoing deck plus a 1,200-second incoming passage stretched to 1,500 seconds at tempo 0.8, before overlap subtraction. Declared two-deck output remains stereo. Shorter candidate-generation limits can be imposed by the caller.

Stream blocks and boundary windows each range from 2 to 65,536 frames. A 180-second elapsed deadline is checked during streaming and before return. Memory does not scale with full output duration; there are only two bounded boundary reads after the streaming pass. No temporary audio or output artifact is written.

Results retain the consumed-input digest, actual output hashes before/after, declared and measured dimensions, configuration, module SHA256 and NumPy/SoundFile/libsndfile versions. The implementation fingerprint binds those audit identities. It does not assert a byte-level inventory of every installed dependency.

## Verification

The focused suite passed **31 tests in 1.59 seconds**, exit 0. It covers exact output dimensions, hashes, frame/duration/overlap accounting, silence, level declarations, full-scale counts, nonfinite samples, opposite-phase steps, an independent linear ramp, end-exclusive indexing, shifted boundaries, file edges, source changes, consumed-input digests, block-size invariance, malformed records and resource limits. Large and tiny DOUBLE samples exercise numeric limits. A small actual two-deck render supplies an integration case.

No model inference or substantial render job was run for this module. Synthetic tests establish the exercised arithmetic and contracts; broad rendered-audio quality remains unfinished. The parent integration owns the subsequent full-suite run and real candidate evaluation.
