# Optional observed ending pulse policy

`ending_pulse.py` is an opt-in source prototype. It preserves the original
V1/V2 implementations and the renderer, native source/vocal EOF, eight donor
bars, final taper semantics and all reference/mastering gates. It changes no
default. No local target execution or DSP has qualified this new helper.

## API and authority

```python
select_with_ending_pulse(tail_report, bed_frames, *, endpoint_report, grid,
    bed_bar_offsets_frames, expected_source_frames, expected_rate,
    expected_vocal_pcm_sha256, expected_source_pcm_sha256,
    expected_drums_pcm_sha256, expected_observed_downbeats_frames,
    maximum_end_fade_frames=4410)
```

The additional source/drum PCM hashes must be computed from current actual
decoded arrays, using the existing canonical FLOAT32 PCM digest. The existing
vocal hash and native clock must likewise come from the actual current source.
`grid` is the complete current admitted source-bound grid, including exact
beat/downbeat frames and downbeat indices. Its raw input file SHA must match the
fresh endpoint report. No baseline measurement file is a runtime authority.

The runtime caller can reuse the unchanged `tail_endpoint_probe.measure` on
current validated source/drums/other/vocal files. The report uses the existing
`playlist24-native-tail-endpoint-measurements-v1` schema, complete native clock,
full input identities, each role's full FLOAT32 PCM SHA and final60seconds of
contiguous100ms bins. All four roles and their complete window geometry are
validated; the source/drum/vocal full PCM hashes are checked against the three
caller bindings. No cropped excerpt is substituted for a whole-track identity.

## Unchanged V2 is always attempted first

On V2 success the selected frames and all its facts remain unchanged. The
wrapper reports `policy='ending_pulse_observed_endpoint_v1'`, version1,
`delegated_V2=True`, the full original `delegated_V2_selection`, and
`endpoint_measurements_interpreted=False`. It does not require or interpret
endpoint evidence on that path.

Only a built-in ValueError with the single exact argument
`tail_transition_no_supported_terminal_decline_or_energetic_tail` enables the
new ending-boundary candidate. Invalid evidence, an earliest event whose two
roles do not fit, wrong geometry and every other V2 refusal are re-raised. No
arbitrary error recovery, diagnostic override or fit-driven later search exists.

## One independently defined ending-boundary hypothesis

The candidate is the endpoint of the **last complete observed four-beat
interval**, chosen before any fit test. Its preceding four intervals must all
be observed four-beat intervals and each width must remain within the existing
3% tolerance of the eight-bar donor's median width. Later malformed observed
anchors remain in `later_observed_anchors_retained_as_uncertainty`; they are not
deleted, repaired or replaced with extrapolated anchors.

The last complete interval's original source and drum RMS references must both
be positive. At least400ms of contiguous100ms measurements through exact native
EOF must have **both** source and drum RMS <= their respective preceding-bar
RMS times10^(-3/20). That terminal low run must start inside the first candidate
bar, strictly before entry plus the preceding interval's observed width. Thus
quiet silence many bars later cannot qualify an arbitrary early endpoint.
This is the existing -3dB relative threshold, not a new absolute audibility floor.

The full source/vocal tail must fit the existing eight-bar bed. The final taper
remains `min(maximum_end_fade_frames, entry+bed_frames-source_frames)`, beginning
at or after original EOF. No original frame is cropped, shifted or omitted.
No gain, compression, transition kernel, donor or rhythm estimate is changed.

## Return fields and refusals

The fallback retains the normal selection frame/EOF/taper fields and reports
`delegated_V2=False`, `endpoint_measurements_interpreted=True`,
`ending_pulse_event_frame=entry`, `terminal_decline_event_frame=None`, and
`physical_fade_onset_established=False`. `ending_decay_evidence` records both
original prebar RMS references and the exact terminal low-run start/length.
The source binding records raw source SHA, all three actual PCM hashes, native
clock and the original tail's observed anchors. Musical and professional
acceptance remain false.

New fixed ValueError reasons are:

- `ending_pulse_endpoint_source_or_clock_binding_invalid`
- `ending_pulse_no_complete_observed_ending_interval`
- `ending_pulse_four_regular_observed_bars_required`
- `ending_pulse_complete_original_tail_does_not_fit_bed`
- `ending_pulse_preceding_bar_evidence_missing`
- `ending_pulse_positive_prebar_reference_required`
- `ending_pulse_forward_terminal_decay_not_supported`

## Evidence and limits

Retained diagnostic run38794182267 provides the prospective scalar evidence.
Cases06/14/15/20/21/30 meet these necessary conditions with terminal low runs of
9.0/5.0/10.4/2.1/2.6/3.7seconds, respectively. Cases04/22 cannot fit complete EOF;
28 also has incompatible local/donor widths. These are not runtime test passes.

The hypothesis describes a completed observed pulse interval followed by
measured ending decay. It does not establish physical fade onset, the final
musical phrase, correct phase, word absence or perceptual smoothness. Native
100ms windows can exclude up to100ms immediately after a candidate boundary;
the retained timing is explicit. Any future render still needs unchanged
source-bound reference construction, vocal/body preservation, actual uniform
gain and final truepeak verification. No editing/cropping contract is introduced.
