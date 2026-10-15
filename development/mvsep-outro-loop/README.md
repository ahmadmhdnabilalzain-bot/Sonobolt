# Matching saved-stem eight-bar outro

This standalone adapter rebuilds the accepted raw DRUMS+OTHER intro, preserves
the original body before a declared late ending edit, and adds a matching
eight-bar DRUMS+OTHER bed. It uses the existing MVSEP stems; no separation, ASR,
voice model, cue-learning model or new provider task is run. Canonical source,
permanent tests and the prior intro adapter remain unchanged.

## Cloud interface

```
python development/mvsep-outro-loop/runner.py --mode source
python development/mvsep-outro-loop/runner.py --mode analyze --work-root NEW_DIRECTORY
python development/mvsep-outro-loop/runner.py --mode render --work-root NEW_DIRECTORY
```

Render is the default mode. The diagnostic-only optional `--entry-source-frame`
must still be an eligible observed native downbeat; it cannot fabricate a grid
or truncate the original vocal tail. The primary render uses AUTO selection.
Both analyze and render save `analysis/TAIL-MEASUREMENTS.json` before selection,
so an AUTO refusal retains the measured bars and four input identities. Successful
selection also saves `analysis/TAIL-ANALYSIS.json`; analyze makes no arrangement output. It still downloads/decodes the same four approved files.

The secret environment `DJAI_MVSEP_OUTRO_INPUTS` has exactly source/drums/other/
vocals URL roles. Host/path/job relationships are checked using the existing
private URL validator, with the vocals path required to match the same saved
job and stem naming. No provider job identifier, capability URL, query or raw
error string is committed or put in an artifact report. There are no redirects,
retries or separation calls. Each input is capped at20MiB; native FFprobe/FFmpeg
must yield44100Hz stereo7827840 frames with no crop/pad/rate/delay fit. These
are current lossy MP3 source/stems, not a lossless four-stem ground truth.

Source checks verify seven exact reused files before importing the old adapter.
The entire cloud operation requires the existing600s/3072MiB process-tree
supervisor. No target imports, tests, DSP or media acquisition ran locally.

## Tail analysis and automatic arrangement estimate

The source-bound retained grid provides twelve observed late downbeats from
149.4 through176.34 seconds. EOF177.502040816s is not an observed bar boundary.
We do not extend a single BPM through it. Per complete observed bar the adapter
reports source/drums/other/vocals RMS, sample peaks, and the strongest50ms RMS
rise location where a positive rise exists. A rise is not a phonation onset.

An eligible entry must be an observed downbeat with its preceding observed bar,
and all original remaining frames must fit inside the eight-bar bed. AUTO uses
the same3dB threshold against the quadratic RMS reference of the two preceding
complete bars, but now requires the drop to persist through EVERY subsequent
complete interval and the separately measured last-anchor-to-EOF partial.
A temporary drop followed by an energetic rebound is not a terminal fade.

`terminal_partial` has native start/end frames, frame count, duration, per-role
RMS/peak/energy-rise observations and source_rms, with is_complete_observed_bar
false. It does not add a grid anchor or invent a complete bar. When the final
observed anchor equals EOF it is explicitly empty, with null RMS/peak values.
Otherwise a missing, malformed or contradictory partial refuses selection.

Confirmation requires either at least two complete low intervals, or one
complete low interval followed by a measured EOF partial lasting at least0.4s.
The0.4s minimum is an explicit engineering evidence-duration policy based on
the existing meter window; it is not proof of a second bar, phrase or phonation.
With no following partial, one complete low bar alone cannot confirm a fade.
The earliest qualifying terminal onset is the counted outro ENTRY (fade_onset_frame
and entry_frame). The immediately preceding observed bar is the transition, so
the loop replaces the song as its terminal fade begins, instead of waiting until
the next already quiet bar. If that entry cannot fit the complete original tail,
it refuses without searching later. fade_confirmation distinguishes the evidence forms.

Without a terminal fade, the latest-anchor energetic fallback is permitted only
when ALL measured tail intervals, including a nonempty EOF partial, remain above
minus3dB of the strongest two-complete-interval quadratic reference. An earlier
quiet break cannot be bypassed by that fallback. No adequate nonzero evidence
means refusal. A diagnostic override remains explicit, supported and labelled;
it is not used by the primary render. This rule is an arrangement estimate,
not a production standard or a musical-section, last-word or voice-absence label.
The observed preceding-bar width must be within3% of the accepted bed's median
bar width before render; actual widths and that support are reported. Nothing
time-stretches the source or assumes every observed bar has equal duration.

## Preserve the complete vocal-stem contribution

`assemble_outro(source,vocals,bed,effect,rate,*,entry_frame,previous_bar_frame,
observed_downbeats_frames,bed_bar_offsets_frames,end_fade_frames=0)` is an
ordinary pure PCM kernel. Inputs are finite native FLOAT32 stereo arrays.
The eight-bar bed requires nine strictly increasing complete offsets.

The original prefix before the preceding bar is sample-identical. Inside that
one preceding bar, only the residual `(source - saved_vocals)` fades out with a
cosine-squared envelope, while a sine-squared incoming bed fades in. The incoming
preroll is the end-aligned periodic bed cycle. Its end leads to bed frame0 at the
observed entry. No rhythmic resampling or original-source clock fit is applied.
The saved vocal component is added at unity throughout the transition and every
remaining original frame through EOF. From entry the output is bed + remaining
saved vocals; after original EOF it is bed alone. The entire original vocal tail
must fit. The8bars may therefore contain retained vocal-stem sound at their start;
they are not advertised as eight certified voiceless bars.

The algebra preserves this particular separated vocal estimate, not a verified
isolated original singer. Saved vocal stems may include instrumental leakage,
and the residual may include voice not allocated to that stem. No exact last
phrase or absence claim is made. The original vocal contribution is never
selectively faded, shifted, deleted or classified as an effect.

The short CC0 rope whoosh occupies only the preceding transition bar and resolves
at the outro entry. It is not a full white-noise riser or a BPM-declared roll.
The supplied effect array has exactly that bar's geometry; it cannot extend
into the counted bed. The kernel's optional ending fade may begin only after
all original vocal frames end. This render uses the existing short100ms ending
fade convention and refuses if that would touch an original vocal frame.

## Reuse the accepted intro, master once

The same original donor1405026:1836324 and four supplied offsets repeat twice
for862596frames/19.56s. `pair_intro`, `fit_whoosh`, `match_intro_levels` and
`join_pair` are called from the pinned existing adapter to rebuild the raw intro,
including its accepted separate original pickup. The outro bed copies the
level-matched DRUMS+OTHER base, without that pickup or the intro effect.
No previously mastered WAV or lossy final MP3 is used as a new input.

The raw accepted intro/body prefix is copied unchanged until the late edit.
The source-to-output frame delta is862596-864360=-1764. One final
`master_peak_copy(normalize_peak=True,ceiling_dbfs=-3,export_mp3=True)` acts on
the complete assembled intro/body/outro. There is no prior master call, second
section normalization, limiter or compressor. It raises quiet or attenuates
hot output with one constant whole-file gain, including any necessary bounded
encoded-peak reduction. Every saved prefix and original body frame before the
authorized ending edit is independently compared with that single-gain transform.

Both saved intro and outro handoffs must pass the unchanged3LU momentary and
short-term project policy. Every released derivative is freshly peak-metered;
full WAV/MP3 hashes must match the original master result. These checks are not
proof of groove, vocal purity or professional listening quality.

## Outputs and failure

`export/full.wav`, `full.mp3`, `outro.wav`, `tail-preview.wav`, and `RESULT.json`.
The outro WAV begins at its counted entry and includes any retained vocal tail;
the tail preview begins up to10seconds before the ending edit. Both are exact
prefix/suffix slices of the one mastered full WAV, not remastered derivatives.
Success is `rendered_engineering_candidate`; published musical quality and voice
absence remain false. `FAILED.json` keeps only exception type and numeric HTTP
status. Failed audio is evidence, not an accepted publication. Private original
inputs/decodes stay outside the public audio export allowlist.

The separately authored prospective tests cover actual PCM outputs, including
metamorphic unity-vocal preservation through EOF, exact pre-edit prefix, observed
bar and fit refusals, native/nonfinite/effect bounds and one final common gain.
Their independent proposal records the final case count; no local target test
execution is implied by source AST checks.

## Corrected entry semantics after the first AUTO measurement

The original run38754018097 retained measured tail energies and refused before
rendering. Its selector treated the detected fade start as the counted entry,
although the kernel actually transitions over the bar BEFORE that entry. This
successor corrects that semantic mismatch only. The observed156.76s fade start
is the transition start; the next observed159.20s downbeat is the counted entry.
This is arithmetic from retained metadata, not a new render or listening claim.
The threshold, earliest-onset search, native anchors, bed length, complete vocal
tail, assembly, single master, resource limits and quality refusals are unchanged.
For energetic fallback or an explicit diagnostic entry, fade_onset_frame is null;
those modes do not claim to have found a fade onset. The prior refusal remains
historical evidence, with no diagnostic override used to bypass it.

## Retained post-master diagnostic phases

The original AUTO run38756327891 created full WAV/MP3 but refused before final
publication; its generic ValueError did not identify the failing engineering
check. This successor adds evidence retention only. The original failure is
not promoted, and no render, meter, level, threshold, source clock, selector,
vocal preservation or mastering behavior is changed.

Four exclusive immutable JSON snapshots are retained under analysis/:
ENGINEERING-MEASUREMENTS-master_saved.json,
ENGINEERING-MEASUREMENTS-saved_prefix_checked.json,
ENGINEERING-MEASUREMENTS-saved_body_checked.json, and
ENGINEERING-MEASUREMENTS-handoffs_measured.json. Each records its phase, a
path-free subset of the existing mastering result, and cumulative existing
prefix/body equality booleans and handoff reports (null until measured).
The prefix/body result is saved before its corresponding refusal. Both measured
handoff reports are saved before the unchanged3LU status gate. No second meter
is run for these receipts, and no raw exception strings or private URLs enter
them. A refusal still fails the run and does not approve its retained audio.

## Terminal-persistence correction after measured handoff refusal

The preceding diagnostic proved prefix/body equality, while the selected outro
handoff failed its unchanged momentary3LU policy. Retained complete-bar energies
also show the earlier two-bar drop later rebounding. This successor changes
timing evidence only, measuring the previously omitted native EOF partial and
requiring terminal persistence. It does not assume a particular later entry or
that a new render will pass. Donor, bed gain, vocal unity through EOF, audio
assembly, one master, original3LU gate and all diagnostic snapshots stay unchanged.

## Retire the transition-after-fade mapping

The earlier onset-to-transition-start mapping described in the historical notes
above is superseded. The measured terminal run selected the true ending but
started its blend inside the already quiet bar; saved handoffs failed by10.9LU
momentary and6.7LU short-term. This revision uses the energetic preceding bar
for the crossfade and the same qualified terminal onset as the counted entry.
All terminal-persistence, EOF, complete-tail and observed-grid requirements
remain. The bed, effects, kernel, vocal unity, single master and3LU limit remain
unchanged. A new actual saved render is required; no successful handoff is assumed.

## Effect-only energy-fill candidate

The preceding measured render preserved the source prefix/body and complete
vocal tail, but failed momentary handoff with a near-silent pre-cue window.
The qualified terminal cue, donor, bed gain, original music and complete vocal
component are unchanged. Only the transition effect in the preceding bar changes.

`rising_whoosh_fill(whoosh,source_rate,rate,frames,*,peak)` is a reusable input-only
effect kernel. It uses the existing licensed CC0 rope-whoosh bytes, converts only
that effect to native rate, chooses the earliest strongest400ms source grain
(or all of a shorter source), and tiles it with50% Hann overlap and normalized
overlap weights. A quadratic rise sustains active texture toward the boundary;
only the final5ms taper to exact zero. No random noise, foreign kick, inferred
roll BPM, compressor, limiter or change to musical stems is used. Grain clock,
PCM identity and original asset identity remain explicit. The looped texture is
an effect arrangement, not proof that it sounds good or resembles a particular
instrument. No user audio was analyzed locally to create this recipe.

Exactly four ascending effect-only peak candidates are declared before runtime:
0.05,0.10,0.20,0.40. The first with finite raw complete-track M/S handoff deltas
both within2.5LU is selected. There is no adaptive gain fitting or candidate
sweep. Each actual candidate's source grain, raw file identity/peak, component
report and original audit are exclusively saved in analysis/CALIBRATION-XX.json
before selection. FILL-SELECTION.json records the bounded outcome, including
all measured failures. Invalid/nonfinite decision deltas remain refused and are
serialized as null with allowlisted invalid_delta_fields; no raw invalid string
is retained. A meter exception stops instead of retrying.
If none qualifies, the run refuses. No candidate is mastered to find a pass.
The selected raw full arrangement receives exactly one existing final master,
followed by the unchanged saved3LU handoff and fresh-3dB peak gates. A raw-margin
pass does not approve the final audio or establish professional listening quality.

`transition_component_levels(source,vocals,bed,effect,rate,*,entry_frame,
previous_bar_frame,end_fade_frames=0)` reports20ms RMS/peak values for weighted outgoing residual,
incoming bed, unity vocals, effect, exact without-effect mix and resulting mix
through3.12s after entry.
The observation stops before the separate ending fade, including for short
software-fixture beds. Its mix PCM must replay the actual unchanged assembler
before calibration.
Separate last400ms-before and first400ms-after energy observations help distinguish
filling the measured hole from changing the music. RMS is not K-weighted LUFS;
the unchanged real EBU handoff meter remains the gate. Original vocal unity,
pre-edit PCM, eight-bar clock and endfade protection remain independently checked.
All processing and tests remain prospective guarded cloud work.
