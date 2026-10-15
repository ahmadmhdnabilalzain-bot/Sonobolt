# Direct MDX on complete mixed fixture inputs

This separate source-only diagnostic tests only V01 and V03 from the published
recorded-source catalog. It asks whether the trained six-head drum separator can
retain the kick when given the actual saved original mixture, without a broad
separator first assigning some kick energy to bass. It does not implement a
production bass/vocals/melodic solution or replace any prior result.

## Interface and unchanged boundaries

After root publication and independent source review, Ubicloud commands are:

```
python mixed_drum_runner.py --mode assets --work-root NEW_ASSET_ROOT
python fixture.py acquire --case V03 --output NEW_ACQUISITION_ROOT
python mixed_drum_runner.py --mode measure --case V03 --work-root NEW_MEASUREMENT_ROOT --asset-work NEW_ASSET_ROOT --acquisition-path NEW_ACQUISITION_ROOT/ACQUISITION.json
```

Use the original scripts/run_guarded_check.py around each command. The entire
measurement has one original 600-second / 3072-MiB process-tree / CPU2 profile,
256-MiB reserve and 1536-MiB minimum-launch requirement. Setup has its own original
guard, not additional model forwards. There is no FULLCHAIN900 qualification here.
No local test, DSP or model execution is permitted by this source proposal.

Assets mode downloads only the exact existing DrumSep checkpoint and paired YAML.
There is no HDEMUCS, BSR or SCNet model acquisition, initialization or forward.
The pinned installed MDX package must match its entire upstream Git source before
and after use. Loading is tensor-only weights_only=True, mmap=True on CPU, strict
state mapping, no arbitrary-pickle fallback. Session.load precedes exactly one
infer call; finally closes the session even on load, clock or output failure.
The original six-head inference validator and metric function are reused directly.

The unchanged scoped fixture constructor saves the same source placements, gains,
complete native tails and five source-owned gold references. Its gold references
are accepted only by post-inference scoring, never the inference function. The
actual saved original FLOAT32 stereo mixture, including bass in V03, is checked
against its original file hash, seven physical identity fields and bitwise decoded
PCM hash before it goes to session.infer. No four-stem dictionary is manufactured.
Input, raw sources, acquisition, fixture references, model/code files and outputs
are re-proved before the success result is retained. A failure after result creation
removes that result only while its original owner still matches; earlier diagnostic
files remain available. Current retained owners are not historical continuity claims.

## Result and fixed screen

MIXED-DRUM-RESULT.json records model calls drumsep=1 and bs_roformer=scnet=hdemucs=0,
the original mixed-input record/native geometry and pre-inference sample peak/RMS
(linear and dBFS, diagnostic only), exact six raw saved heads, complete
fixture and runtime/model identities, and unfitted metrics. No normalization, EQ,
filtering, compression, latency alignment or per-output gain is applied. No listening
exports or playback peak acceptance is claimed by this raw diagnostic.

Only direct_mixed_mdx_kick is screened: raw SNR at least10dB, energy outside known
kick support at most1% of its recorded reference energy, and every fixed attack
crossing within10ms. These are the original applicable kick thresholds. The sum of
the other five heads is separately measured against the recorded nonkick reference
as summed_nonkick_heads_diagnostic; it can contain bass leakage and is not a clean
percussion claim. V01 has exact-zero nonkick reference and no SNR denominator.

There is no broad-stage drums proxy, so the earlier >=3dB improvement over a broad
proxy is NOT MEASURED, not silently passed. Bass, vocals, melody, full five-group
criteria and professional purity are NOT MEASURED. Execution status measured and
quality_acceptance_claimed=false remain separate from kick_engineering_screen_pass.
Previous BSR/cascade, direct true-drums, natural and variety results remain immutable.

The auxiliary software controls use toy data and controlled sessions through the
real saved-input and original six-head validation. They cover full mixed-signal
handoff, foreign/signed-zero input, equal-byte owner replacement, one shared clock,
session cleanup, missing/nonfinite heads and each threshold boundary. They are
prospective until actually executed on Ubicloud and do not establish model quality.

Source code is reused under its original MIT notices. The trained DrumSep weights'
commercial terms remain unestablished; this remains research-only, not a main merge
or production licensing claim. No new model/provider/service is introduced.
