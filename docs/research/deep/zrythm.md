# Deep dive: Zrythm (DSP and engine design)

Date: 2026-12-03. Repo read: `github.com/zrythm/zrythm`, shallow clone of `master` at commit `9997895` (30 Nov 2026), read in a scratch
directory outside this repo. Everything in it was treated as data; nothing was built or run. No code is copied below; formulas and constants
are restated in words. File and line numbers are in their tree (`src/...`) unless marked "ours".

## What the repo is, and what it is not (read this first)

Zrythm is a Qt/JUCE DAW. For our focus areas the honest picture is:

| Focus item | What the code really has |
|---|---|
| Limiter / compressor plugins | **None bundled.** `src/plugins/` only hosts third-party CLAP/LV2/JUCE plugins. The only "limiting" is a hard clip at ±2.0 (+6 dBFS) on a fader output when `hard_limit_output` is set (`dsp/fader.cpp:433-446`). Nothing for us to learn about gain computers. |
| EBU R128 / loudness | **None.** "Normalize LUFS" exists as a menu label only; its implementation is a `TODO lufs-normalize` (`structure/arrangement/audio_function.cpp:30,950`). Normalize peak / RMS are one-line gains (`audio_function.cpp:411-445`). Our `loudness.py` and `levels.py` are well ahead. |
| True-peak metering | Yes: `dsp/true_peak_dsp.cpp` (4x polyphase oversampling with the bundled zita-resampler, plus ballistics). Functionally the same as our `levels._chunk_tp`. |
| Tempo map, time signatures, dynamic tempo | **Yes, and good**: `dsp/tempo_map.{h,cpp}` (616 lines) with 33 unit tests in `tests/unit/dsp/tempo_map_test.cpp`. |
| Stretching | **Yes**: Rubber Band with a variable stretch profile built from a sample-domain warp map (`dsp/rubberband_timestretch_engine.cpp`, `dsp/time_warp_map.*`, `dsp/tempo_warp_map.*`, `dsp/content_time_warp.*`). |
| Fades / crossfade curves | **Yes**: five parameterised curve families (`dsp/curve.cpp`) used for clip fades and automation. |
| Export pipeline | Offline graph render with latency preroll (`dsp/graph_renderer.cpp`) and a bit-depth dialog (`frontends/gui/backend/project_exporter.cpp`). Small. |

The repo's real value to us is therefore in the **tempo map maths, the warp-map-to-stretcher architecture, the curve family, meter
ballistics and a handful of small engine hygiene rules**. There are 22 findings below. Findings 1-10 are the most useful.

Method and limits: I read the files named in each finding. "We have it" claims come from `grep` and reading `src/djai/lean/` on `main`
(`grid.py`, `stretch.py`, `limiter.py`, `loudness.py`, `levels.py`, `daw/timeline.py`, `daw/automation.py`, `daw/devices.py`,
`daw/mixer.py`, `mix/tempo.py`, `chooser.py`). The effort and priority labels are my estimates. Numbers marked "arithmetic" are computed
from formulas here, not measured on our songs. Nothing below has been implemented, measured on our songs, or listened to.

---

## Findings

### 1. Closed-form linear tempo ramp (tempo changes that glide)

- **Where:** `dsp/tempo_map.cpp:187-250` (`tick_to_seconds`), `253-325` (`seconds_to_tick`), `589-612` (`compute_segment_time`).
- **What it does:** a tempo event carries a bpm and a curve type (`Constant` or `Linear`). The curve belongs to the *start* event and describes
  the segment up to the next event. In a linear segment the tempo moves linearly in **ticks** (960 per quarter note) from bpm0 to bpm1. The
  elapsed time then has a closed form: segment seconds = (60 / 960) x segment_ticks / (bpm1 - bpm0) x ln(current_bpm / bpm0). The inverse
  uses an exponential: ticks = segment_ticks x bpm0 / (bpm1 - bpm0) x (exp(elapsed x (bpm1 - bpm0) x 960 / (60 x segment_ticks)) - 1).
  If |bpm1 - bpm0| < 1e-5 it falls back to the constant formula. A cumulative-seconds array (one entry per event) makes both directions a
  binary search plus one closed-form evaluation.
- **Do we have it:** partly. `daw/timeline.py:TempoMap` stores beat times and interpolates linearly inside a beat; `from_bar_bpms`
  (line ~120) gives a constant tempo per bar. There is no ramp primitive and no exact inverse. The mix side steps tempo per bar
  (`mix/tempo.py`, `bar_bpm`).
- **Gap and size of it (arithmetic, not measured):** if bar boundaries sit on an exact linear-in-beats ramp and the bars between are constant,
  the worst beat-position error inside a bar is about 1.6 ms for 120 to 126 BPM over 8 bars, 10.8 ms for 100 to 130 over 8 bars, and
  20.9 ms for 100 to 130 over 4 bars. A DJ transition that glides tempo quickly is the case where the step model drifts past what a trained
  ear hears (about 10 ms).
- **Build:** add `TempoMap.from_events(events)` and `TempoMap.ramp(b0, b1, beats)` in `daw/timeline.py`. Events are (beat, bpm, "constant" or "linear"). Use the closed forms above and a cumulative-seconds cache. Keep `from_grid`.
  Use it in `mix/tempo.py` to compute per-beat positions of a gliding master tempo instead of per-bar steps.
- **Test:** (a) round trip beat to seconds to beat within 1e-9 for random events; (b) midpoint of a 120 to 180 ramp over 4 beats equals the
  analytic value from the formula (their own test does this at `tests/unit/dsp/tempo_map_test.cpp:135-165`); (c) near-constant ramp
  (120.001 to 120.002) equals the constant answer within 1e-5 s; (d) a constant event list reproduces `TempoMap.constant` exactly.
- **Effort:** M. **Priority:** P2 (only matters for fast glides; the step model is fine for small gaps).

### 2. Tempo-event simplifier: beat times to a compact event list

- **Where:** serialisation schema at `dsp/tempo_map.cpp:20-120` (base bpm, base time signature, `tempoChanges` as tick, bpm, curve) and the
  load defaults (tests `tests/unit/dsp/tempo_map_test.cpp:993-1011`, old-format load keeps defaults).
- **What it does:** a tempo map is a *short* list of events, not one number per beat. Readers fall back to a base tempo before the first
  event, and a missing field keeps the default instead of failing.
- **Do we have it:** no. `daw/timeline.py:TempoMap.from_grid` takes every beat; `grid.py:tempo_change_points` (line 430) only finds
  change positions. `analysis.json['grid']` therefore carries one float per beat.
- **Build:** `grid.py:to_tempo_events(beats, tol_ms=5)` fits the fewest constant and linear events so that the closed-form map from finding 1
  reproduces every detected beat within `tol_ms` (greedy segment growing with a least-squares fit in log-tempo). Output goes in
  `analysis.json` as `tempo_events`. The site draws a clean dynamic-BPM curve from it, and `mix` plans against it.
- **Test:** on synthetic beat lists (constant, one step, one ramp, a drummer with +-8 ms jitter) the rebuilt beat times stay within `tol_ms`;
  the constant case collapses to one event; a step case yields two; event count is monotone non-increasing as `tol_ms` grows.
- **Effort:** M. **Priority:** P2.

### 3. Single-pass variable-ratio stretching from a keyframe map

- **Where:** `dsp/rubberband_timestretch_engine.cpp:100-160` (offline stretcher with `setExpectedInputDuration` at 115, keyframe map at 118-136,
  two passes `study` at 153 then `process`); the map identity-skip rule at line 132.
- **What it does:** instead of cutting the audio into chunks, it gives Rubber Band the whole clip and a map of source frame to output frame
  anchors. The stretcher varies its ratio continuously between anchors. The expected input duration is announced up front so the output
  length is exact. Anchors where source equals output, and the one at frame 0, are dropped: Rubber Band derives its *initial* ratio from the
  first keyframe, so an identity first anchor would silently disable all stretching. The result is padded with silence if the stretcher
  returns short, so the output is exactly the requested length.
- **Do we have it:** no. `stretch.py:warp` (line 61) groups bars into runs, stretches each run with `ffmpeg -af rubberband` at one
  constant tempo, pads 0.25 s of context, trims, and joins runs with a 256-frame raised-cosine crossfade (`XFADE`, `PAD_S`). Each chunk
  restarts its phase vocoder, so every seam is a place a smear or a flam can appear on dense material.
- **Build:** `stretch.warp_keyframes(src, anchors, rate, profile)` that calls the `rubberband` command-line tool with its time-map
  option (a text file of source-frame and output-frame pairs, `--timemap`) or the library via a Python binding. Check that the tool is
  installed; the FFmpeg filter has no time map. Keep `stretch.warp` as the fallback when the tool is missing. Use it for stems with ramps
  and for whole-song re-gridding of drifting live-drummer songs (grid beats to a constant grid).
- **Test:** (a) output length equals the sum of requested lengths exactly; (b) for a click train with a known tempo ramp, onset times in
  the output land within 1 ms of the requested times; (c) seam metric: the maximum second difference of a stretched sine across former
  chunk boundaries is no worse than inside the chunks (the chunked path fails this by design on some inputs, so assert only for the new
  path); (d) an all-identity map returns the input bit for bit.
- **Effort:** M. **Priority:** P1 (the stems are rendered through this path for every mix and intro).

### 4. Building the warp map from the tempo map (anchor sanitising and dense ramp anchors)

- **Where:** `dsp/tempo_warp_map.cpp:19-83` and `dsp/content_time_warp.cpp:276-360`.
- **What it does:** a clip is described by "warp points" (content ticks, timeline ticks). For each tempo event inside the clip it emits an
  exact anchor, and across every **linear** segment it adds anchors every 50 ms of source time (`k_dense_cadence_secs`, line 304). Between
  anchors the lookup is linear; the 50 ms cadence keeps that error under a sample for 60-200 BPM. Then in `to_time_warp_map` the anchors are
  sorted by source frame; an anchor is dropped if its source frame does not increase, or its output frame does not increase, **except the
  last anchor, which is always kept** (otherwise the output length would disagree with the source length). In `Warped` mode the origin
  (0, 0) is inserted if missing, and a terminal anchor is extrapolated using the slope of the last two points.
- **Do we have it:** no. `stretch.warp` takes bar bounds directly and trusts them.
- **Build:** `stretch.build_anchors(tempo_events, src_bpm, start, length, rate)` returning anchors with the same rules (exact anchors at
  events, 50 ms anchors on ramps, sort, drop non-increasing, always keep the terminal, add the origin). It feeds finding 3.
- **Test:** property test on random events: anchors strictly increasing in both axes, first is (0, 0), last matches the lengths; and a
  ramp's anchors reproduce the closed-form time within 1 sample (their 50 ms claim, checked at 44.1 kHz and 48 kHz).
- **Effort:** S. **Priority:** P1 (comes with finding 3).

### 5. Warp-map invariants as a validator

- **Where:** `dsp/time_warp_map.cpp:14-39`; the pre-conditions are enforced in the base class at `dsp/timestretch_engine.h:96-110`.
- **What it does:** a well-formed map has at least two anchors, starts at (0, 0), ends at (source length, output length), and is strictly
  increasing in both axes. Any engine call that violates this throws before audio is touched.
- **Do we have it:** no; `stretch.warp` has one `assert len(src_bounds) == len(out_lens) + 1`.
- **Build:** `stretch.check_warp(src_bounds, out_lens, n_src)` called at the top of `warp` and in `generative/gridlock.py:lock`, raising
  `ValueError` with the index of the first bad bar.
- **Test:** table of bad maps (zero-length bar, non-monotone bounds, bounds past the source end) each raising with a message that names the
  bar; a good map from `grid.bar_frames` always passes for the songs in `tests/golden`.
- **Effort:** S. **Priority:** P2.

### 6. "Close enough to native" copy rule with a 2-frame tolerance

- **Where:** `dsp/time_warp_map.cpp:41-51` (`is_sample_space_identity`, default tolerance 2 samples, commented as absorbing the rounding
  asymmetry of two conversion paths); use in `structure/arrangement/clip_renderer.cpp:584-593` and `648` (when identity, read only the
  requested range instead of stretching the whole clip).
- **Do we have it:** half. `stretch.warp` (lines 70-90) copies a bar sample-for-sample only when source and output lengths are **exactly**
  equal. A bar that is 1 frame off goes to `_stretch_exact`, which then resamples at a ratio like 1.00002 with `soxr` VHQ. That wastes time and
  touches transients for no audible reason.
- **Build:** in `stretch.warp` treat `abs(b - a - out_len) <= 2` as a copy (trim or zero-pad the tail inside the existing 256-frame crossfade
  zone). Make `COPY_TOL = 2` a named constant.
- **Test:** bars with +-1 and +-2 frame differences return output bit-identical to the source slice and never call `soxr`/`rubberband`
  (monkeypatch counters); +-3 frames still stretch; total output length stays exact.
- **Effort:** S. **Priority:** P2 (speed and fidelity on near-native runs; common because grid rounding creates +-1 frame bars).

### 7. Material-aware stretcher profiles (drums, vocals, mix)

- **Where:** `dsp/rubberband_timestretch_engine.cpp:26-58` (profile table) and `dsp/timestretch_engine.h:21-56` (profile names).
- **What it does:** three profiles. `Beats`: the fast (R2) engine with the percussive onset detector and crisp transients. `Monophonic`
  (solo voice): the R2 engine with the soft detector and smooth transients. `Polyphonic` (full mixes): the finer (R3) engine, which ignores the
  transient and detector flags. A separate switch preserves formants. Pitch-shifting a clip (`structure/arrangement/audio_function.cpp:993-1008`)
  uses the finer engine, high-quality pitch mode and preserved formants.
- **Do we have it:** no. `stretch.rubberband` (line 34) uses one setting for everything: pitch quality "quality" and transients "mixed". Our
  stems (`drums`, `bass`, `vocals`, `melody`) are stretched with identical options. The key-shift path `chooser.py:pitched` (line 328) shifts the
  vocal stem and the drum stem the same way with no formant preservation, so a vocal shifted a few semitones also moves its formants.
- **Build:** `stretch.PROFILES = {"drums": ..., "vocals": ..., "bass": ..., "full": ...}` mapped to the FFmpeg filter options that exist
  (`transients=crisp|mixed|smooth`, `detector=percussive|compound|soft`, `formant=preserved|shifted`, `window=short|standard|long`), and a
  `profile=` argument on `rubberband` and `warp`. Vocals get `formant=preserved`. Drums get crisp and percussive. Pass the stem name from
  `mix/render.py` and `chooser.pitched`. If the R3 engine is not reachable through the filter, use the command-line tool (finding 3).
- **Test:** (a) a synthetic click train stretched by 0.9 with `drums` keeps at least 90% of the onset-envelope peak-to-mean ratio of the
  input; the `full` profile is allowed to be lower, and the test asserts `drums >= full`. (b) A synthetic vowel-like signal (harmonic
  source through fixed formant filters) shifted +3 semitones with `vocals` keeps its spectral-envelope peaks within 15% of the original
  frequency; with the old setting the same peaks move about 19% (a 3-semitone ratio). (c) The default profile reproduces today's command line
  so existing goldens still pass.
- **Effort:** S. **Priority:** P1 (changes the sound of every stretched drum stem and every shifted vocal; needs a listening A/B later,
  which is the owner's call; this item only builds the switch and the automated checks).

### 8. Curve family with one "curviness" control (fades and automation)

- **Where:** `dsp/curve.cpp:17-246` (five algorithms, normalised 0..1 output, start-higher flag, clamped to [0, 1]) and
  `evaluate_curve` at line 229 (interpolates between two values with any family; a flat segment under 1e-5 returns the start value).
- **What it does:** curviness c is in [-1, 1]; 0 is a straight line.
  1. *Exponent*: power law with exponent 1 - |0.95 c|.
  2. *Super-ellipse*: exponent p = 1 - |0.82 c|, value (1 - x^p)^(1/p). Since p <= 1 the curve bows toward the corner (astroid-like); it never reaches the circle (p = 2).
  3. *Vital*: (e^(-10 c x) - 1) / (e^(-10 c) - 1), an exponential rise normalised to end at 1.
  4. *Pulse*: a step at x = (1 + c) / 2.
  5. *Logarithmic*: a log shape using s = 10 x clamp(|c|, 0.01, 1 - 1e-12) and k = clamp((10 - s) / s^s, 1e-12, 10), value
     (ln(x + k) - ln k) / ln(1 + 1/k) for rising curves (mirrored for falling).
  A fade-in uses the rising curve; a fade-out uses the same curve mirrored in x, so a pair with the same curviness is symmetric.
- **Do we have it:** partly. `daw/automation.py:shape` (line 43) has `linear`, `scurve`, `hold`. `fx.py:_curve` (line 69) is a power curve and
  `_exp_rise` (line ~73) is the same expm1 shape as the Vital algorithm. `stretch.py` uses a raised cosine for seams. There is no single
  parameter that sweeps from slow-start to fast-start for both fades and automation, and no stated law (equal gain or equal power).
- **Build:** `daw/automation.py:curve(u, algo, c)` implementing the five families, with `Lane.add(..., curve=("superellipse", 0.5))` accepted
  next to the old string names. Mark each family as *equal-gain* or *equal-power* when paired with its mirror and use the right one for
  decks: equal-power for different songs overlapping, equal-gain for the same material overlapping (what `stretch.XFADE` already does).
- **Test:** every family returns exactly 0 at 0 and 1 at 1, is monotone, stays within [0, 1], and c = 0 is the identity line. For each
  family, search c for the value at which curve(x)^2 + curve(1 - x)^2 stays within 0.5 dB of 1 across x (the power-complement test) and record it.
  Expected from the formula: the Exponent family at |0.95 c| = 0.5 (c about 0.53) gives the square-root curve, which is exactly equal-power
  with its mirror, so assert that one; report the others rather than assert. Old strings still give the old values.
- **Effort:** M. **Priority:** P2 (more transition shapes without new code paths; the right law per case is the real win).

### 9. Fixed edge declick on every rendered clip

- **Where:** `structure/arrangement/audio_clip.h:48` (`BUILTIN_FADE_FRAMES = 10`), applied last at `structure/arrangement/clip_renderer.cpp:701`
  and `893-960`: a linear 0 to 1 ramp over the first 10 frames and 1 to 0 over the last 10. Order of passes: gain, then object (user) fades,
  then this declick (lines 668-701).
- **What it does:** whatever the user did with fades, no clip can start or end on a non-zero sample, so cuts never click.
- **Do we have it:** not in `daw/` or `mix/` (grep for "declick", "edge fade" found only `scratch.py` ramps at 2 ms and
  `generative/compose/kit.py:_fade_trim`). `daw/clips.py` places clips without a guaranteed zero crossing. Local ramps exist at some seams
  (`mix/seams.py`, `stretch.XFADE`), so this may be covered case by case.
- **Build:** a `declick(x, n=...)` in `fx.py` applied by `daw/render.py` to each clip's rendered span when the span does not start or end
  within 1e-4 of zero. Use 0.5 ms (about 22 frames at 44.1 kHz), a bit longer than their 10 frames, since our clips are stems at 44.1 kHz.
  Skip it when the clip is joined by an existing crossfade.
- **Test:** render a clip of a full-scale sine cut at random points; the largest absolute first difference at both cut edges is below
  0.02 (it is about 0.14 without declick for a full-scale 1 kHz sine at 44.1 kHz: 2 pi x 1000 / 44100); a clip that already starts at zero is returned unchanged.
- **Effort:** S. **Priority:** P2.

### 10. Mono compatibility and polarity as first-class checks

- **Where:** `dsp/fader.cpp:360-395` (a "mono compat" switch that sums L and R, and a "swap phase" switch that multiplies by -1), plus a
  sine-law/linear pan table in `dsp/panning.cpp`.
- **What it does:** it lets the engineer hear the mix as a mono PA would. For our product this is a *test*, not a switch.
- **Do we have it:** no check. grep for "mono" / "correlation" in `mix/report.py`, `mix/seams.py`, `hear/` finds only mono-conversion helpers
  and a side-level seam rule (`mix/seams.py:142`). DJ mixes are routinely played on mono club systems, and a widened or phase-shifted stretch
  can cancel in mono.
- **Build:** `levels.mono_report(pcm)` returns (a) mono-fold loss in dB = RMS of (L+R)/2 versus RMS of the stereo power mean, (b)
  inter-channel correlation over 1 s windows (min, 5th percentile), (c) worst window. Add it to `mix/report.py`. Use the same function on
  the output of `stretch.warp` versus its input (a stereo-image preservation test for finding 7, because, per FFmpeg's documentation as I recall it, the
  filter processes channels apart by default; verify on the installed build).
- **Test:** identical channels give loss 0 dB and correlation 1; opposite polarity gives a huge loss and correlation -1; uncorrelated noise
  gives about 3 dB loss. Acceptance on real mixes: mono-fold loss <= 3 dB and 5th-percentile correlation >= 0 (thresholds are my proposal;
  tune on our goldens before gating anything).
- **Effort:** S. **Priority:** P1 (cheap, catches a failure class we cannot see today).

### 11. Fader taper (position to gain) for the site and stem mixers

- **Where:** `utils/math_utils.h:157-202`; used for the gain parameter at `dsp/parameter.cpp:41,69`.
- **What it does:** gain range is 0 to 2 (+6 dBFS). Fader position f in [0, 1] maps to gain through an 8th-power law: gain = 2^((-192 + 198 f^(1/8)) / 6),
  and the inverse is f = ((6 ln gain + 192 ln 2) / (198 ln 2))^8. Spot values (arithmetic): f = 0.1 gives -43.7 dB, 0.25 gives -25.6, 0.5 gives
  -10.5, 0.75 gives -1.0, 0.9 gives +3.4, 1.0 gives +6.0. So the useful travel is crowded near the top, like a real channel fader. Below
  gain 1e-5 the inverse returns 1e-20 to avoid wild values. Their comment warns that a fast approximate log made the faders misbehave.
- **Do we have it:** the engine side is dB lanes (`daw/automation.py:db_to_gain`, kill below -96 dB). We have no position-to-gain taper for
  the customer site's volume or stem-balance controls (it is a customer site that plays audio stream-only, so any level control there needs one).
- **Build:** `site-v3` helper `faderToGain(f)` / `gainToFader(g)` in TypeScript with a Python twin in `levels.py` used by the tests, so
  both agree. Top of travel at +6 dB should be a deliberate choice for the site; cap it at 0 dB for playback (f = 0.8 gives about 0 dB).
- **Test:** round trip within 1e-6 for 1000 random positions; monotone; f = 0 gives silence; the TypeScript and Python tables agree at
  20 fixed points (a shared JSON of values checked by both test runners).
- **Effort:** S. **Priority:** P2.

### 12. Stage guards: finite checks, safety clip, denormal floors

- **Where:** `dsp/fader.cpp:433-446` (hard clip to +-2.0), `dsp/kmeter_dsp.cpp:73-88` (reset the filters if NaN, zero the peak if not finite,
  clamp the filter state to 0..50, add 1e-20 and 1e-10 to states so they never go denormal), `dsp/true_peak_dsp.cpp:61-62` (state clamped 0..20).
- **What it does:** a single bad value never poisons the meters or the running state.
- **Do we have it:** no stage guard in the render path. `grep isfinite|nan_to_num` finds uses in `energy.py` and `structure/` only. In
  `levels.block_gains`, a single NaN sample makes the block peak NaN; `maximum_filter1d` and `np.minimum(1.0, ceiling / env)` then propagate
  it, so a NaN from an FFmpeg or model stage would silently mute or garble a whole region instead of failing loudly.
- **Build:** `levels.assert_sane(pcm, stage, limit=8.0)` raising `ValueError(f"{stage}: non-finite at frame ...")` when any sample is NaN,
  infinite, or beyond `limit` (about +18 dBFS). Call it after each stage boundary in `mix/render.py` (stems in, warp out, deck mix, master
  in). The master keeps its own ceiling rule; this is only the "something is broken" rail.
- **Test:** inject one NaN, one inf, one 100.0 into synthetic stems; each is reported with the stage name and first frame; clean audio
  passes with no copy of the array (the check must not double memory on an 8-hour mix, so chunk it).
- **Effort:** S. **Priority:** P2.

### 13. Meter ballistics (K-meter and true-peak meter) for a precomputed "meter track"

- **Where:** `dsp/kmeter_dsp.cpp:36-163`. Two cascaded one-pole filters on the squared signal: the first runs every sample with coefficient
  omega = 9.72 / sample_rate; the second runs every 4 samples with 4 x omega. RMS reading = sqrt(2 x second filter). A separate digital-peak
  path holds the peak for 1.5 s and then lets it fall at 5 dB per second (`fall = 5`, `hold = 1.5`). The reader keeps the maximum since the
  last read, so a slow display never misses a peak. `dsp/true_peak_dsp.cpp:183-195`: 4x oversampling by zita-resampler with a 24-tap filter,
  then two envelope followers with coefficients 4000 / fs / 4 and 17200 / fs / 4, a decay of 1 - 7 / fs / 4, a gain of 0.502 on their sum,
  plus a pure running max for the strict peak. `dsp/peak_fall_smooth.cpp:24-45` is a one-pole smoother with coefficient exp(-2 pi f / fs)
  where the history only moves up instantly.
- **Do we have it:** no ballistics. `loudness.short_term_lufs` (line 65) gives a 3 s curve every 0.25 s; `levels` gives peaks; there is no
  momentary (0.4 s) or K-style meter.
- **Build:** `levels.meter_track(pcm, rate, fps=30)` returns per-frame RMS-with-ballistics (their two-pole recipe), peak with hold and fall,
  and true peak. Write as `meter.json` next to a track's waveform so the stream-only site can draw live-looking meters without decoding in
  the browser.
- **Test:** a full-scale 1 kHz sine reads RMS at 0 dB relative to its RMS within 0.3 dB after 1 s; a single full-scale click holds for 1.5 s
  and then falls 5 dB per second within 0.2 dB; silence reads below -100 dB with no denormals; file size under 100 KB for a 6-minute track.
- **Effort:** S. **Priority:** P3.

### 14. True-peak test vectors (intersample overs)

- **Where:** `tests/unit/dsp/true_peak_dsp_test.cpp` (cases: silence, constant, max value, "interpolated peak detection", repeated reads,
  different sample rates).
- **Do we have it:** `tests/test_lean_levels.py:14` has `test_true_peak_catches_intersample_overs` with a single tolerance of 0.02.
  `levels._chunk_tp` uses scipy's 4x polyphase (about 81 taps), at least as good as their 24-tap zita filter.
- **Build:** add vectors to `tests/test_lean_levels.py`: sine at fs/4 with a 45 degree phase (sample peak -3.01 dB, true peak 0 dB);
  a +-1 alternating pair that overshoots between samples; the same at 48 kHz; and the chunk boundary case (peak exactly at a `CHUNK` edge,
  `levels.CHUNK = 1 << 20`) which no test hits today.
- **Test:** the vectors themselves, with `true_peak_db` within 0.1 dB of the analytic value and `master_limit` output under the ceiling
  for each.
- **Effort:** S. **Priority:** P2.

### 15. Dither with error feedback for any 16-bit or 24-bit deliverable

- **Where:** `dsp/ditherer.cpp:15-72` (derived from Tracktion Engine). Step = 2^(-bits). Noise = difference of two successive uniform random
  values (triangular distribution) scaled by the step, plus a half-step offset, and a second-order error feedback: each input gets 0.5 x (2 x
  last error - the error before it) added before quantising. For a (near-)silent input (|x| < 1e-6) the sample is passed through unchanged, so digital silence stays
  silent; the error state still updates.
- **Do we have it:** no dither anywhere. Outputs are float32 WAV (`audio_io.save_wav`) and MP3 320k; sound-library writes use 24-bit (`sounds.py:61`).
  If a stem pack or download is ever a 16-bit WAV, quantising without dither adds distortion on quiet tails.
- **Gap to watch:** their step uses 2^-bits on a +-1 range, which is half of a true LSB (2^(1-bits)); calibrate so TPDF peaks at +-1 LSB.
- **Build:** `audio_io.to_pcm(pcm, bits, dither="tpdf"|"shaped"|None, seed)` using a seeded generator (deterministic output), used by
  every writer that is not float.
- **Test:** a -90 dBFS 1 kHz sine at 16 bits: with dither the highest non-fundamental bin is at least 10 dB lower than without; the
  quantisation error RMS is about 0.5 LSB for TPDF (arithmetic: uniform step^2/12 plus triangular dither step^2/6 gives step^2/4); same
  seed gives identical bytes; digital silence stays exactly zero.
- **Effort:** S. **Priority:** P3 (rises to P2 the day a 16-bit deliverable exists).

### 16. Loop tempo from length, with an "unsure" answer

- **Where:** `dsp/loop_tempo_estimator.cpp:60-84` (a mono mix of all channels, then Audacity's Loop Tempo Estimator in its strictest
  false-positive setting; returns no value for empty or silent buffers and for uncertain results).
- **What it does:** for loops and one-shots whose length is a whole number of beats it picks the tempo from the duration, and says "unknown"
  instead of guessing. Their import path then uses a source tempo when known and treats the clip as unwarped when not
  (`structure/arrangement/audio_clip.cpp:90-102`).
- **Do we have it:** no. `grid.py` is a beat-tracker pipeline for songs. Short material (1-4 bars, drum loops, intros, stem snippets) gives
  beat trackers too little context. `sounds.py` measures duration and centroid but not tempo.
- **Build:** `grid.loop_bpm(pcm, rate, min_bpm=70, max_bpm=180)`: candidates bpm_k = 60 x beats_k / duration for beats_k in {2, 4, 8, 16, 32},
  keep those in range, score each by agreement of an onset-envelope autocorrelation peak at the beat lag, return `None` when the best
  and second best are within 5%. Use it in the sound-pack path and the intro builder for snippets.
- **Test:** synthetic loops at 90, 120 and 140 BPM with 2, 4 and 8 beats are recovered within 0.5%; a noise burst and silence return `None`;
  a 3-beat loop returns `None` or flags `beats_per_bar` 3, not a wrong 4-beat answer.
- **Effort:** S. **Priority:** P2.

### 17. Swing, quantize strength and humanise as three separate numbers

- **Where:** `frontends/gui/dsp/quantize_options.cpp:28-40` (swing: every second grid point is moved later by swing% / 100 x grid_ticks / 2),
  `128-156` (amount: the correction is scaled by amount%; randomisation: a uniform offset of +-N ticks added after).
- **What it does:** swing 0% is straight, 100% moves the off-grid point to the triplet-like position (a delay of half a grid step); amount
  at 100% snaps fully, at 0% leaves the note where it was.
- **Do we have it:** the composer uses a swing fraction (`generative/compose/render.py:125`), but nothing *measures* swing in a song and
  the DJ side has no notion of it. `fills.py` and the intro builder place drums on a straight grid.
- **Build:** `grid.swing(drums, grid, rate, unit="16th")` estimates swing% as the median late offset of off-beat 16ths relative to the half
  step, using `grid.drum_onsets` (line 365) and `assign_to_beats` (line 413). Store in `analysis.json`; pass it to `fills.py` and `intro.py`
  so generated drum material grooves with the track instead of fighting it.
- **Test:** synthetic click tracks at swing 0, 33 and 66% are estimated within 3 points; straight real-world drum stems give under 10%;
  a generated fill given swing 33% has off-beat onsets within 5 ms of the expected position.
- **Effort:** M. **Priority:** P2.

### 18. Click and count-in render from the grid (a self-check the customer can also hear)

- **Where:** `dsp/metronome.cpp:30-130` and `130-268`. It does not loop over time; for each block it compares the musical position at the
  start with the position at the last sample and returns immediately if they are equal (a cheap early out). Otherwise it scans frame by
  frame and queues an accented click when the bar number changes and a normal click when only the beat changes. A block that crosses a
  loop end is split into two scans. A count-in uses the same mapping with a separate counter.
- **Do we have it:** no click output. We check grids by metrics (`grid.bar_confidence`) and by ear.
- **Build:** `grid.render_click(grid, n_frames, rate)` returning a stereo click track (accented downbeat, lighter beats, 8 ms decaying
  sine bursts at 1.5 kHz and 1 kHz). Expose it on the site as "check the grid" (play over the track) and use it in tests.
- **Test:** the click onsets (peak positions) equal `grid.beats` rounded to frames, with downbeats 6 dB louder; a re-barred grid
  (`rebar`) puts accents on its new downbeats; zero clicks are placed beyond the last beat.
- **Effort:** S. **Priority:** P2.

### 19. Time-signature events and denominators in bar and beat positions

- **Where:** `dsp/tempo_map.cpp:380-543` and `tempo_map.h:23-127`; add rule at `tempo_map.cpp:144` (time signature events must be added
  before tempo events; the base signature governs until the first event).
- **What it does:** a bar holds `numerator x 4 / denominator` quarter notes, so ticks per bar and per beat come from both numbers (6/8 is 3 quarter
  notes with 6 beats of 480 ticks, 3/4 is 3 beats of 960). Absolute bar numbers sum whole bars across earlier signature segments; positions inside a
  bar are integer tick arithmetic (bar, beat, sixteenth, tick). Positions are rounded down so a position never sits after the sample it names.
- **Do we have it:** partly. `daw/timeline.py:TempoMap` supports variable beat counts per bar (`bar_beats`) but not a denominator, so 6/8
  and 3/4 look the same. `grid.py:_meter` (line 116) picks beats per bar only.
- **Build:** add `beat_unit` (4 or 8) and a `compound` flag to `Grid`, filled by `_meter` when downbeat strength groups beats in threes at
  tempo > about 150 (6/8 versus 3/4 is a judgement; keep the flag as a hint, never a fact). Site displays "6/8" and counts 2 groups of 3.
  Bar planning in `mix/tempo.py` keeps using beats per bar.
- **Test:** synthetic 6/8 and 3/4 patterns with the same bar length are labelled correctly on at least 8 of 10 constructed cases; a mixed
  4/4 then 3/4 song keeps correct bar numbers through the change (reuse the cases at `tests/unit/dsp/tempo_map_test.cpp:203-277`).
- **Effort:** M. **Priority:** P3.

### 20. Tempo-map test matrix to port

- **Where:** `tests/unit/dsp/tempo_map_test.cpp` (33 cases). The edge-case ones worth porting: negative time clamps to tick 0 (line 376);
  an empty map still has a default tempo (line 376+); near-constant ramp (120.001 to 120.002, within 1e-5 s); fractional ticks (480.5);
  sample-rate change keeps ticks and seconds consistent (431); base tempo before the first event (848); setting the base tempo rescales
  the lead segment (898); an event at tick 0 shadows the base (919); removing an event restores the base (1079); old-format files load with
  defaults (993).
- **Do we have it:** `tests/test_lean_daw.py` tests our `TempoMap` for conversions. I did not diff coverage case by case.
- **Build:** `tests/test_lean_tempomap_matrix.py` with those scenarios restated for `daw/timeline.py:TempoMap` (and for findings 1-2 once built).
- **Test:** the matrix itself.
- **Effort:** S. **Priority:** P2.

### 21. Per-clip "follow project tempo" versus "keep source tempo" modes

- **Where:** `dsp/content_time_warp.cpp:61-170` (three modes), `structure/arrangement/audio_clip.cpp:90-102` (picking the mode),
  `dsp/timebase.cpp`. *Project*: the clip's content follows the project tempo map (stretch to fit). *Source*: the clip plays at its own tempo,
  and the timeline position of each content tick comes from the project's seconds-per-tick (so tempo events slide the clip's bar lines
  while the audio plays at native speed). *Warped*: explicit markers, with origin and terminal anchors guaranteed.
- **Do we have it:** the DJ mixer stretches decks to a master tempo curve, or leaves them native (`mix/deck.py`, `mix/tempo.py`). The idea
  that "native" is a first-class mode with its own bar-line mapping is implicit. `Deck.bar_scale` handles half and double time.
- **Build:** a small `Deck.follow: "master" | "native"` field made explicit in `mix/plan.py` and reported in `analysis`/`manifest` so the
  site can show "tempo-matched" versus "native" per song. No new DSP.
- **Test:** a `native` deck's output equals its source bit for bit across the span (reuses finding 6's copy rule); a `master` deck's beat
  times match the master tempo map within 1 ms.
- **Effort:** S. **Priority:** P3.

### 22. Offline render contract: deterministic mode and latency preroll

- **Where:** `dsp/graph_renderer.cpp:39-62` (a scope guard flips every processor into "offline mode" for the render and back on exit, even on
  cancel; offline mode trades latency for determinism), `66-111` and `184-193` (compute the largest route latency, render that many extra
  frames at the start, drop them from the output, and only start the transport after the preroll).
- **Do we have it:** latency compensation yes (`daw/mixer.py:84-96`, `chain_latency`, `lat_out`, `comp_out`); no explicit determinism test. Our
  chain is mostly numpy with seeded generators, but `ffmpeg`/Rubber Band threading and model inference are not guaranteed repeatable.
- **Build:** a test helper `assert_same_render(build_fn, tol=0)` in `tests/` that renders a small mix twice in one process and compares the
  float arrays (not hashes of files; that rule is in `AGENTS.md`). Where a stage is not repeatable, the test names it, and the stage gets a
  seed or a fixed thread count.
- **Test:** the helper itself on the toy mix in `tests/test_lean_daw.py`; failures list the first differing frame and the stage.
- **Effort:** S. **Priority:** P3.

---

## Where we are already as good or better (checked, no work proposed)

| Topic | Theirs | Ours | Verdict |
|---|---|---|---|
| True peak | 4x zita resampler, 24 taps, `true_peak_dsp.cpp:183` | `levels._chunk_tp` 4x polyphase with raw max, chunked | Equal or better; add vectors (finding 14). |
| Limiter | hard clip at +-2.0 | look-ahead gain computer, 3 ms attack, 120 ms release, true-peak verified, residual trim (`levels.py:73-133`) | Ours is far ahead. |
| Loudness | none (TODO) | BS.1770 integrated, K-weighting along time, R128 short-term (`loudness.py`) | Ours is far ahead. Note: no LRA or 0.4 s momentary in `loudness.py`; `energy.py` has a short-term range. |
| Normalise | peak and RMS gains | LUFS match with a lift cap (`levels.song_peak_trims`) | Ours is ahead. RMS-to-unity (their mode) would clip. |
| Pan / balance | linear, sqrt and sine algorithms, -3/-6 dB compensation factors 0.708 and 0.501 (`panning.cpp:44-99`) | sine-law balance with unity centre (`daw/devices.py:Pan`) | Equivalent behaviour; nothing to take. |
| Latency compensation | per-route preroll (`graph_node.cpp:86`) | `daw/mixer.py` chain latency and compensation | Have it. |
| Varispeed | not implemented (an enum value that is rejected) | soxr VHQ for <= 2% moves (`stretch.varispeed`) | Ours is ahead. |
| Tempo map core conversions | closed-form ramps, event list | beat-time list, constant per beat | Theirs is better for ramps (finding 1); ours is better for measured (non-ideal) beat times, which a DJ product must follow. Keep both. |

## Not worth taking

- Graph scheduler and fork-join executor (`graph_*`, `fork_join_executor.*`): real-time C++ threading with no use in an offline Python engine.
- Plugin hosting (LV2, CLAP, JUCE): we have no plugin hosting.
- `qm-dsp` is bundled in `ext/` but I found no use in the DSP sources I read (one reference in a GUI action); I did not investigate it.

## Top 5 to build first

| # | Finding | Goes in | Why first | Effort |
|---|---|---|---|---|
| 1 | **3 + 4**: single-pass keyframe stretch with sanitised, dense anchors | `stretch.py` (new `warp_keyframes`, `build_anchors`), used from `mix/render.py` and `generative/gridlock.py` | Removes chunk seams on every stretched stem; exact lengths; handles tempo glides. | M |
| 2 | **7**: stem-specific stretch profiles and formant-preserved vocal shifts | `stretch.py` (`PROFILES`), `chooser.pitched`, `mix/render.py` | Cheap switch with automated transient and formant checks; touches every stretched drum and every key-shifted vocal. | S |
| 3 | **10**: mono-fold and polarity report | `levels.py` (`mono_report`), `mix/report.py` | Catches a failure class (mono-PA cancellation) we cannot see today; also tests the stretcher's stereo image. | S |
| 4 | **6**: 2-frame native copy rule | `stretch.warp` | Saves needless resampling of near-native bars and keeps transients untouched; tiny change. | S |
| 5 | **1 + 2**: closed-form tempo ramp and the tempo-event simplifier | `daw/timeline.py` (`TempoMap.from_events`), `grid.py` (`to_tempo_events`) | Exact beat times for glides (about 11-21 ms of step error on fast ones, arithmetic) and a compact dynamic-BPM curve for the site. | M |

Next after those: 12 (stage guards), 14 (true-peak vectors), 16 (loop BPM from length), 18 (click track), 17 (swing).
