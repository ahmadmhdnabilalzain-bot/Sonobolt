# Saved-stem DRUMS + OTHER intro adapter

This standalone, model-free adapter makes one connected render from the user's
accepted MVSEP MP3 stems. It does not construct a four-stem report, invent a
silent bass stem, run ASR, select a vocal cue, or claim autonomous grid discovery.
The canonical application and its permanent tests remain unchanged.

## Cloud interface and inputs

Run `python development/mvsep-intro-loop/runner.py --mode source` to verify
the exact reused source bodies. The cloud render command is:

```
python development/mvsep-intro-loop/runner.py --work-root NEW_DIRECTORY --effect whoosh
```

`--effect source_drums` is the explicit same-song bandpass drum-lift variant;
there is no automatic effect choice or fallback. The default is `whoosh`.

The environment variable `DJAI_MVSEP_INTRO_INPUTS` contains a JSON object with
exactly `source`, `drums`, and `other` HTTPS URLs. Only the pinned MVSEP host and
its temp/processed paths are accepted. Relationships between the three secret
basenames and the same job are checked without committing or reporting their
capability-bearing identifiers. Redirects are refused. No URL or exception
string is written to the report. The source MP3 must match the fixed SHA256.
Each MP3 is bounded at20MiB; the workflow must supervise the whole render under
the original600s/3072MiB process-tree guard. There are no network retries.

All decoding, tests, meters, effects and encoding happen on Ubicloud. FFprobe
must report44100Hz stereo for each MP3, then FFmpeg decodes native FLOAT PCM
without an explicit channel/rate conversion, clipping, cropping or padding.
All three complete decodes must have exactly7827840 frames. The saved provider
inputs are current320kbps MP3, not lossless masters or exact separated-source
truth. Keep original inputs in a private, allowlisted artifact only.

## Fixed accepted case, and ordinary reusable pair kernel

The case reuses the prior human-accepted estimate: source cue864360, donor
1405026:1836324, offsets[0,107604,215208,323694,431298]. Its known four bars
repeat twice for862596 intro frames; the final bar starts754992 and is107604
frames long. This case does not assert a newly validated eight-bar donor.

`pair_intro(drums, other, rate, offsets)` is a separate input-only kernel.
Five offsets make a four-bar phrase repeat twice. Nine offsets use one eight-bar
phrase if all widths are within3% of their median; otherwise its first four
bars may repeat only if they satisfy the same geometric bound. These are supplied
bar labels and a geometric consistency check, not proof of meter, phrase meaning
or musical stability. Source drum hit positions remain unchanged.

The broad OTHER midband reuses `restrain_accompaniment`, whose linked stereo
adaptive attenuation is capped at6dB. There is no historical broad OTHER0.08
gain, global30–500Hz policy, compressor, limiter or per-stem normalization.
`match_intro_levels` matches the first intro phrase to four source body bars
using the original measured0.3LU tolerance and defers headroom to final output.

## Accepted pickup is a separate fullmix handoff layer

The base is DRUMS+OTHER. The separate source pickup756756:864360 enters only in
the final bar; it may contain voice. `fade_melody_preroll` admits its broad OTHER
with the existing raised cosine while retaining the original residual and
protecting the final26901 frames from OTHER attenuation. `assemble_prefix`
fades the outgoing base across the complete107604-frame final bar, ending it
exactly at the cue. The output immediately appends original decoded source from
864360 onward. It has no inserted gap, body fade, delay fit or reordered body.
Do not describe the entire intro as certified vocal-free or only two stems:
the original pickup is explicitly a third, temporally limited handoff layer.

The default effect is the small CC0 recorded rope Whoosh#4 from BigSoundBank,
not a full synthetic white-noise riser. It is fit to the measured final-bar frame
count by nonrhythmic Fourier resampling and a sine-squared envelope. Pitch and
duration change; no source BPM is inferred. Its first/last samples are zero and
all earlier bars are untouched by it. Before level matching its sample peak is
attenuated only if needed to stay at0.025. The source-drum variant reuses the
existing source_drum_sweep. The CC0 snare roll remains metadata reference only:
its BPM is unknown and no beatlocked roll is activated.

## Complete output and limits

`master_peak_copy(..., ceiling_dbfs=-3, export_mp3=True, normalize_peak=True)`
produces WAV and320k MP3 with one common constant gain. Quiet sources are raised
and hot sources attenuated toward the measured peak ceiling; dynamics remain intact. Its bounded encoding attempts
may reduce that same whole-file gain to address measured codec overshoot; they
are not new arrangement/model attempts. The existing complete-frame PCM audit,
native sample peaks and freshly encoded true peaks are retained. The adapter
independently checks every saved body frame against original FLOAT32 source
times that gain and verifies the saved WAV/MP3 export hashes.

The saved handoff must pass the existing3LU momentary/short-term boundary policy.
This is an engineering bound, not a production loudness standard or listening
approval. `intro.wav` and up-to45s `preview.wav` are exact WAV prefixes of the
final saved body-gained full WAV; their peaks are also freshly metered.

Outputs in `export/`: `full.wav`, `full.mp3`, `intro.wav`, `preview.wav`,
`RESULT.json`. Success is `status=rendered_engineering_candidate`, not professional
quality acceptance. `FAILED.json` at the work root preserves a safe exception
type and HTTP status, never raw error text. Failed audio is evidence, not an
accepted publication. Exactly17 plain prospective cloud tests
cover repeat/copy/fallback, geometry/nonfinite refusal, midband cap, final-bar
effect, pickup/body identity, URL role relationships, real EBU matching/handoff,
and real WAV/encoded MP3 peak-copy behavior. None ran locally.

## Rights and listening

BigSoundBank labels Whoosh#4 and Drum roll2S CC0 and expressly permits commercial
use, modification and redistribution in apps with no required credit. Preserve
the workflow's license notice. The supplied song/stems remain private user audio;
their submission and distribution need the user's content rights. No separation
purity, first-vocal truth, smooth musical taste or generalized song capability is
claimed by peak compliance, a supplied clock, or software tests.

## Explicit peak normalization opt-in

Only this standalone adapter requests `normalize_peak=True`. Existing canonical
callers retain the default attenuation-only behavior. The gain planner and
master copy take that explicit boolean; low-level gain application and the
independent PCM audit require `allow_boost=True` for a gain above unity. Invalid
nonboolean flags, nonfinite/zero/negative gains, and default positive-gain calls
refuse. Silence still requires a real finite peak and is not assigned an
invented normalization gain. No arbitrary gain cap, limiter, compressor,
per-section adjustment or LUFS target was added. Fresh encoded peaks can reduce
the one gain within the original three-attempt bound. A controlled quiet WAV
and MP3 cloud test must show positive gain, peaks near the minus3 ceiling,
source bytes preserved and every body sample equal to the same constant-gain
transform. No target tests or audio ran locally.
