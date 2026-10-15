# Retained posterior: publisher-configured decoder diagnostic

This is a metadata-only development experiment for cases12 and17. It uses the
already retained full probabilities from the audited Demixed run38815972828.
There is no audio read, stem restoration, model acquisition, neural inference,
provider call, renderer activation or changed default. A completed diagnostic
means that two constrained decoders and the declared mechanical checks ran.
It does not establish a correct first word, downbeat, meter or musical phase.

## Official mapping and separate outputs

The pinned [publisher implementation](https://raw.githubusercontent.com/zhaojw1998/Beat-Transformer/063667fc9e4e11507f9d76dc1154d9db953a85eb/code/eight_fold_test.py)
uses sigmoid probabilities produced by the model, at fps44100/1024. It then
runs two separate processors:

- DBNBeatTrackingProcessor on Pbeat.
- DBNDownBeatTrackingProcessor on the columns max(Pbeat-Pdown,0), Pdown, with
  beats_per_bar=[3,4].

Both use min_bpm55, max_bpm215, transition_lambda100, observation_lambda6,
num_tempi=None and threshold0.2. The new diagnostic preserves those settings,
the actual publisher float64 joint-array promotion from np.zeros, and output
time k/fps. It applies no second sigmoid, BeatThis epsilon calibration,
feature-center offset, downbeat snapping, threshold sweep or event composition.

Both complete returned outputs are retained, including inferred joint bar
positions and any events outside the original native clock. Separate native
subsets use 0<=time<originalEOF. Out-of-range counts remain explicit. Beat-only
results are never silently replaced by the joint decoder's beat rows. Per-event
retained probability and maximum support within two activation frames are
reported descriptively, without a support or accuracy admission threshold.

The dependency is a modern reimplementation, rather than the original madmom
binary. Matching publisher parameters does not prove bitwise decoder equivalence.
All outputs carry inferred/constrained labels and false observed-events,
renderer-admission, musical/professional acceptance and activation flags.
Regular spacing is imposed by the decoder, not independent evidence of timing.
The prior [50-fps BeatThis DBN experiment](DBN-DIAGNOSTIC.md) used a different
posterior conversion and settings; its results do not establish this experiment.

## Inputs, original context and compatibility

The CLI is:

```text
python -B development/playlist24-engine/diagnose_official_decoder.py --archive FIXED-ORIGINAL-COMPACT.zip --work-root FRESH --order 12
```

API: diagnose_retained_decoder(archive_path,work_root,*,order). Only12 and17
are admitted for this diagnostic. Root owns original fixed GitHub artifact
transport and current source admission. The unchanged earlier threshold helper
is included as a new development file, and only retained_archive, active_mask,
mask_cue_function, require/save support and renderer-loading behavior are reused.
Its old threshold probe, source manifest and workflow are never activated.

The archive must match exactly the existing475926-byte SHA-256 authority, all60
unique safe metadata member names and CRCs. Probability bytes must match their
original POSTERIOR pin, remain finite float32 in the declared shape and lie in
[0,1]. Source/native-clock/whole-seven-input and retained native vocal-mask
bindings are checked. The exact original case guard and stdout/stderr hashes,
zero exit, resource limits and unchanged canonical source context are retained.
The current canonical source is still identical to that original source epoch;
new editing code is recorded separately.

The original diagnostic renderer hash remains binding through the existing
SEPARATE-TAIL-COMPATIBILITY contract: literal predecessor plus unchanged
non-render_saved module/function ASTs. Current launch, normalize, Demixed
inference, renderer and batch identities are compared with the original recorded
context using the reviewed renderer_compatibility helper. This diagnostic does
not demand a false whole-file match after the explicit separate-tail change,
and does not silently remove the old renderer provenance check.

All reused source/configuration files and the admitted archive are rechecked
before completion. The same dependency code/commit evidence is checked before
and after decoding. Failure preserves already saved evidence and copies only
a fixed phase and exception type, without exception messages or private paths.

## Hypothetical cue checks, without admission

The retained50-ms vocal activity mask and exact original cue-function
continuation are reused mechanically. Two distinct associations are tested:

1. Independent publisher beat-only results plus the joint decoder's downbeats.
2. The joint decoder's inferred full beat/bar-position rows and its downbeats.

The first may fail the unchanged association/grid rules. The second has common
decoder structure by construction; its regularity is not corroboration. Neither
association is snapped or forced equal to the other. The existing local-grid,
first sustained vocal occupancy and earlier sustained voice predicates may
return a hypothetical cue or preserve a refusal. The nested grid is named
mechanistic_local_observed_function_result to identify the exact reused
function, not to claim that its inferred inputs became observed events.

Every replay is nonadmitting, retains refusal diagnostics and leaves original
case12/case17 outcomes unchanged. No resulting file is a committed rendering
authority or a source-bound rhythm job accepted by an automatic route. Any
future activation requires a separate source proposal, independent phase
validation and fresh rendering evidence; this diagnostic authorizes none.

## Dependency and licensing boundary

Reuse the existing reviewed project CPU environment. The only decoder package
requirement is the already evaluated code-only pin:

```text
python -m pip install --no-deps "madmom-infer @ git+https://github.com/openmirlab/madmom-infer.git@bffead9be61857fd44b2e0d3a2510d9d94c8f2d2"
```

Do not install the structure extra or upgrade canonical dependencies. Existing
NumPy2.2.6, SciPy1.15.3, Numba0.68.0, llvmlite0.50.0, Torch2.8.0 and
BeatThis1.1.0 remain. The prior dependency verifier checks the exact Git commit,
installed code bytes and versions; this experiment additionally pins the
beat-only processor module. No acceleration or runtime performance is assumed.

The [madmom-infer license](https://raw.githubusercontent.com/openmirlab/madmom-infer/bffead9be61857fd44b2e0d3a2510d9d94c8f2d2/LICENSE)
covers its code under BSD-2-Clause and explicitly separates the original
noncommercial pretrained weights. This diagnostic instantiates no RNN or
convenience inference processor and acquires none of those weights. Retain
installed distribution notices. No third-party implementation body is vendored
by this packet; only the unchanged earlier DJAI metadata helper is included.

## Resource and output boundary

Each case uses the original external600-second/3072-MiB guard. Internal shared
monotonic checks include admission, decoder work, hypothetical checks and final
readbacks; they cannot interrupt a hung library call. No waveform or scratch
PCM is created, so no audio cleanup is necessary. Only JSON is emitted:
DECODER-PROVENANCE.json, INFERRED-HYPOTHESES.json,
NONADMITTING-CUE-REPLAYS.json, OFFICIAL-DECODER-RESULT.json, or safe
OFFICIAL-DECODER-FAILED.json on refusal. Success status is
`official_decoder_diagnostic_complete`, with explicit zero audio reads,
inference/provider/model requests and false admission/activation flags.

This packet receives only stdlib source/metadata checks locally. Independent
controls and source review, exact source admission and fresh cloud execution
remain required before interpreting any measured output.
