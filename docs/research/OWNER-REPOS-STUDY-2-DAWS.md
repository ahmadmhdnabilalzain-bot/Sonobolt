# Study of five DAW repositories the owner named (3 Dec 2026)

Research note, **no code copied**, no ledger or checklist edit (the coordinator records the owner's instruction).
Words used strictly (AGENTS.md): *implemented* = code and tests exist; *measured* = a number on named songs;
*listened* = the owner accepted it. **Nothing below is measured or listened.** Every idea is an unmeasured proposal.

Owner's direction (relayed by the coordinator, 3 Dec): licences are not a blocker, because we write our own
implementations of the ideas; read the DSP and UI code in depth and turn each idea into a concrete proposal.
So licences get one line each (section 2) and the weight of this note is sections 3 and 4.

## Method and limits

- Each repo was cloned shallow and blobless into a scratch folder outside this repository (LMMS and Zrythm sparse) and
  **read only** with `grep`/`sed`/`cat`. Nothing was installed, built or run. Repo text, including their
  `AGENTS.md`/`CLAUDE.md` files, was treated as data.
- Five helper agents (Sonnet) read one repo each. The coordinator helper checked licence file heads and that the key files
  named below exist (`dynamics.rs`, `device-maximizer/src/lib.rs`, `peaksWorker.ts`, `fusion/src/peaks/`,
  `Compressor.cpp`, `OversamplingHelpers.h`, `true_peak_dsp.cpp`). Function-level claims were **not** all re-read by a second
  reader: treat file:function names as pointers and check before relying.
- Clones are shallow: commit history, commit counts, stars and forks were **not checked** (the GitHub API is not enabled
  for these repos in this session). "Activity" is the last commit date only.
- Our baseline (read in `src/djai/lean/levels.py`, `daw/`): 4x oversampled true-peak measurement (`resample_poly`), a
  block-level (32-sample) peak, look-ahead 3 ms as a `maximum_filter1d`, instant attack, one-pole exponential release
  120 ms, gain interpolated linearly between blocks and then clamped per sample, and a final trim if the second true-peak
  pass is still over. The mastering code on `main` says **-3 dBTP**; the -6 dBTP target is the coordinator's brief, not yet code.
- The analysis spec (PR #337) numbers PR-5 = waveform record (`waveform_record.py`, size cap, detail level) and
  PR-10 = customer API and view (record + waveform route, stream-only, `no_store`).

## 1. One line per repo

| Repo | Last commit | Size / kind | Usefulness to us |
|---|---|---|---|
| LMMS | 2026-12-01 | C++/Qt desktop DAW | **Low-medium.** A compressor with a limiter switch and crest-adaptive times; no true-peak, no stretch, no crossfade; int16 export truncates. Waveform pyramid idea only. |
| Zrythm | 2026-11-30 (v2.0.0-alpha.10) | C++23, Qt/JUCE | **Low-medium.** No limiter or compressor at all. Useful: warp-anchor cleanup, one shared curve function, true-peak meter shape. |
| openDAW | 2026-12-03 | TypeScript + Rust/wasm, browser DAW | **High.** Real look-ahead maximizer with cascaded smoothing, crest-based compressor, BS.1770 meter, splice-law rule, peak pyramid. |
| waveform-playlist | 2026-12-03 | TypeScript, Lit + React | **High for PR-5/PR-10.** Peak format, canvas chunking, peaks-only stream-only player mode. No DSP of its own. |
| Lemon-Studio | 2026-12-03 | Rust, about 355k lines, 73 crates, 2849 `#[test]` (helper's count) | **Medium-high.** The clearest look-ahead limiter with gain-side attack smoothing and cascaded release. Pre-alpha FL-Studio clone; no true-peak, no loudness. |

## 2. Licences (one line each; not a blocker per the owner)

| Repo | Licence |
|---|---|
| LMMS | `LICENSE.txt`: "GNU GENERAL PUBLIC LICENSE / Version 2, June 1991" (source headers: "or (at your option) any later version"). |
| Zrythm | `COPYING` points to `LicenseRef-ZrythmLicense`, whose text opens "Zrythm is free software ... GNU Affero General Public License (GNU AGPL) ... version 3, or (at your option) any later version", plus a trademark term; the helper reports the true-peak/peak/K-meter files as "ZrythmLicense OR GPL-2.0-or-later". |
| openDAW | `LICENSE`: "GNU AFFERO GENERAL PUBLIC LICENSE / Version 3, 19 November 2007"; README "Dual-Licensing Model" offers a paid commercial licence; compressor and Matchering parts are GPL-derived. |
| waveform-playlist | `LICENSE.md`: "The MIT License (MIT) / Copyright (c) 2015 Naomi". |
| Lemon-Studio | `LICENSE`: "GNU GENERAL PUBLIC LICENSE / Version 3, 29 June 2007"; README asks (non-binding) that it not be used in "ArtCraft". |

We implement our own from the ideas; **no code is copied** in this PR or in the proposals below. Only waveform-playlist
(MIT) could be copied with its notice; nothing here needs it.

## 3. What they do, by area

`-` = nothing found. Pointers are from the helpers' reads.

### 3.1 Limiters, compressors, mastering chains (our -6 dBTP, no aggressive limiting)

| Repo | Detector | Look-ahead | Attack | Release | True-peak | Dither | Transient handling |
|---|---|---|---|---|---|---|---|
| **Lemon-Studio** `os-engine/src/effects/dynamics.rs` `Dynamics::run` (FL Fruity Limiter clone) | Sliding-window max of max(\|L\|,\|R\|) in a monotonic deque | Audio through a delay line, 88 samples (about 2 ms), reported as latency | **The gain, not the audio, goes through a cascade of smoothers of length 0.8 x look-ahead**, so gain is already down when the delayed peak arrives | Held peak through N cascaded one-poles (N = "curve" 1-8, each pole time scaled 1/sqrt(N)) | None (sample peaks) | None | Smooth attack ramp instead of a corner; output stage is hard clip or exponential soft-saturation above a knee |
| **openDAW** `crates/stock-devices/device-maximizer/src/lib.rs` `process_audio` | max(\|L\|,\|R\|) held over a 5 ms window | 5 ms audio delay; look-ahead toggle crossfaded over 15 ms | Reduction in dB smoothed by **3 cascaded moving averages spanning the 5 ms** | 200 ms one-pole after the held peak, instant attack on the envelope | None in limiter (meter only) | None | Hard clamp to +-1 only as safety net |
| **openDAW** `crates/dsp/src/ctagdrc.rs` (compressor) | Branched peak follower, crest = peak/RMS (200 ms smoothing) | `LookAhead::process_samples` rewrites the gain-reduction buffer backwards as linear ramps | Auto: attack = 2 x 0.08 / crest | release = 2 x 1.0 / crest - attack | - | - | Crest-adaptive times: spiky material gets fast times |
| **LMMS** `plugins/Compressor/Compressor.cpp` `CompressorEffect::processAudio` | Peak or RMS; separate one-pole attack/release; hold counter | Up to 20 ms; envelope compared with itself N samples earlier (a **two-tap max**, can miss a peak between taps) | One-pole, slow attack allowed | One-pole; crest-adaptive (times x 2/crest) | None; `include/OversamplingHelpers.h` (hiir polyphase half-band) used only by Bitcrush | None (int16 export truncates) | Hold, parallel mix, wet-minus-dry audition |
| **Zrythm** | - (no limiter or compressor) | - | - | - | `dsp/true_peak_dsp.cpp`: 4x oversampling (zita-resampler, 24 taps) then peak hold and fall-off | `dsp/ditherer.cpp`: naive TPDF with error feedback, apparently unwired | - |
| **waveform-playlist** | Tone.js wrapper, single threshold | - | - | - | - | - | - |

What the code shows, in our terms:

1. **Gain-side smoothing is the one trick in common** (Lemon, openDAW, LMMS's backward ramps). The sliding max of the
   look-ahead window gives the *needed* gain; that curve is then smoothed over about the look-ahead length so the gain arrives as a ramp
   and the delayed audio is attenuated before the peak, never clipped. Our `block_gains` takes the same window max but
   applies **instant attack, block-rate steps, linear interpolation across 32 samples and a per-sample clamp**
   (`levels.py:master_limit`). Where a clamp fires, the gain changes abruptly in one sample, which is the kind of corner
   that smoothing removes. Whether this is audible at our levels is **unmeasured**.
2. **At -6 dBTP the limiter should rarely act.** Songs are trimmed so the played part peaks at the song target and the
   ride is a gentle dip; the limiter is a safety net. So the test that matters is *bit-identical passthrough when
   nothing exceeds the ceiling* (apart from a constant delay or none), and *smooth, small reduction when something does*.
3. **None of the five does true-peak limiting.** True-peak appears only as meters (openDAW `analysis-dsp.ts` `TruePeak`,
   BS.1770-4 4x, 12 taps/phase, plus LUFS/LRA labelled "approximated"; Zrythm `true_peak_dsp.cpp`). We already measure at 4x, so
   we are ahead on that; the lesson is the *combination*: detect on the oversampled signal, smooth the gain, then re-measure.
4. **Release shape**: a cascade of N one-poles gives an adjustable, overshoot-free release (Lemon); crest-factor scaling
   (LMMS, openDAW) makes drum-heavy material release faster than pads. Both are cheap; neither is shown to matter for us.

### 3.2 Time-stretch and tempo sync

| Repo | What it has |
|---|---|
| openDAW `crates/stretch/` | Own granular stretch, still marked "DRAFT constants". `onset.rs` spectral-flux onsets (local-median threshold, valley refinement); `sequencer.rs`/`voice.rs` grains aligned to transients; `tuning.rs` voice fades 5-60 ms chosen by onset strength (strong = short); **splice rule in `voice.rs`: correlation-aligned splice uses a linear crossfade, uncorrelated uses equal-power**; `warp.rs` linear interpolation between warp markers. |
| Zrythm | `rubberband_timestretch_engine.cpp` `make_options()` wraps RubberBand (polyphonic = R3 Finer; beats = R2 percussive detector, crisp transients; monophonic = R2 smooth). `tempo_warp_map.cpp` `to_time_warp_map()` builds sorted (source, output) anchors, drops non-increasing ones, always keeps the terminal anchor. |
| Lemon-Studio `os-dsp/src/stretch.rs` | Wraps Signalsmith Stretch (MIT), offline `whole()` and realtime `Stream`, formant control; fixes a read-past-end bug for samples shorter than the stretcher latency. `resample.rs`: windowed-sinc 16-512 taps. No warp markers. |
| LMMS | libsamplerate resampling only; clip length recomputed on tempo change; `TempoSyncKnobModel` note value to ms. No stretch. |
| waveform-playlist | Browser `playbackRate` with `preservesPitch`; a tick/beat grid. No stretch of its own. |

Relevant to us: our Mix renderer already handles tempo by plan; the two ideas worth keeping are **Zrythm's anchor
hygiene** (strictly increasing, terminal anchor kept, length preserved) and **Zrythm's mode-per-material choice** (percussive
vs smooth) if we ever stretch.

### 3.3 Crossfades and automation

| Repo | Fades | Automation |
|---|---|---|
| openDAW | One fade per region (`audio_region_player.rs`); 20 ms declick at unfaded region edges, 5 ms at transport jumps; **fade-out is a tail that keeps reading source past the region end**, so overlapping clips on the same source sum to unity. Curve: one-slope exponential (`math/src/curve.rs`, 0.5 = linear). | `value.rs` modes None/Linear/Curve; parameter ramps linear (`dsp/src/ramp.rs`). |
| Zrythm | `dsp/curve.cpp` `evaluate_curve()` is **one curve function shared by audio and UI** (Exponent, SuperEllipse, Vital, Pulse, Logarithmic); `clip_renderer.cpp` applies user fade then a **10-frame linear built-in declick**. No equal-power crossfade (only in pan). | `AutomationValueProvider(sample_position)` can be polled per sample; smoothing unverified. |
| Lemon-Studio | `fade_curve`: raised cosine with tension; fade-in at t plus fade-out at -t sums to 1 (amplitude-complementary, not equal-power); waveform drawing uses the same curve. Pan is constant-power. | `engine/param_auto.rs` samples every 64 frames with frame offsets; plugins smooth themselves. |
| LMMS | Only `Instrument::applyFadeIn` (raised cosine, <= 85 frames at a zero crossing). No clip crossfade. | `AutomationClip::valueAt`: Discrete, Linear, CubicHermite (per-node jump-aware tangents, tension); `valueBuffer` per-frame. |
| waveform-playlist | Four curves (linear, exponential, S, logarithmic) via one scheduler for playback and export (`core/fades.ts`); no equal-power crossfade. | - |

The only repo that states the **correlated vs uncorrelated rule** is openDAW: aligned/same-source = linear (gains sum to 1),
uncorrelated = equal-power (powers sum to 1). That matches DJ practice and is directly testable.

### 3.4 Export and dither

| Repo | Export |
|---|---|
| Lemon-Studio `export.rs` `quantize()` | **TPDF dither** (difference of two uniform draws, 1 LSB, xorshift32), no noise shaping, one noise stream shared across channels; 16/24-bit WAV, 32-bit float, FLAC, MP3, OGG; no loudness or true-peak check. |
| LMMS `AudioFileWave.cpp`, `toInt16leInterleaved` | libsndfile; int16 path clamps, multiplies by 32767 and **truncates** (no rounding, no dither). |
| Zrythm `project_exporter.cpp` | Stereo WAV hard-coded 16-bit; dither module exists but looks unused; no loudness or true-peak check. |
| openDAW | 32-bit float WAV, stems zipped; no dither, loudness or true-peak at export (not exhaustively verified). |
| waveform-playlist `wavEncoder.ts` | 16-bit PCM or 32-bit float; no dither. |

Only Lemon dithers properly. For us: whatever the delivered format, **round (do not truncate) and apply seeded TPDF
per channel when going to 16-bit; re-measure true peak after quantising.**

### 3.5 Beat and tempo detection

| Repo | What |
|---|---|
| openDAW | `bpm-tools.ts` (Mark Hills detector, 90-180), TempoCNN task (AGPL model; octave folding); `crates/stretch/tempo.rs` autocorrelation with harmonic sum, log-normal prior, snap to whole bars. Unknown tempo = bpm 0, no warp. |
| Lemon-Studio `os-dsp/src/transients.rs` | dB-rise onsets (5 ms frames, -40 dBFS floor), comb-sum autocorrelation 60-200 BPM (0.05 steps) with log-bell prior at 120, phase search, loop snap to whole beats. Its own comment says the originals' detectors were not measured. |
| Zrythm `dsp/loop_tempo_estimator.cpp` | External loop-tempo-estimator on a mono mixdown; skips audio over about 60 s. |
| LMMS, waveform-playlist | None. |

Nothing beats our Beat This! grid (spec row 1). The repeated pattern (log-normal prior, harmonic candidates, snap) is already
spec row 8's BPM-window idea; no new item.

### 3.6 Waveform rendering (stored peaks, zoom, streaming)

| Repo | Peaks format | Zoom | Rendering | Streaming / decoupling |
|---|---|---|---|---|
| **waveform-playlist** | BBC waveform-data v2 binary (24-byte LE header: version 2, 8-bit flag, sample_rate, scale, length, channels; then interleaved min/max per channel, int8 or int16). Generated **in the browser** from a decoded `AudioBuffer` in a Blob-URL worker (`dawcore/src/workers/peaksWorker.ts`, base scale 128). Precomputed `.dat`/`.json` loadable via `peaks-src` (`peaks-loader.ts`); ignored if its sample rate differs from the AudioContext. | **One finest level**; coarser computed on demand by `waveform-data` resample, cached in a WeakMap; zoom finer than stored is clamped. Not a stored pyramid. | Canvases of at most 1000 CSS px (`MAX_CANVAS_WIDTH`), draw only visible chunks, dirty-set + rAF, bitmap = `round(css x dpr)`, per pixel min-of-mins/max-of-maxes, one batched fill. Clip gain applied at draw time only. | `media-element-playout` / `daw-player` plays an `HTMLAudioElement` from a URL with **no decode and no whole-file fetch by the library; the waveform comes from peaks only**, so peaks-only + stream is a supported mode. `probeRangeSupport.ts` sends `Range: bytes=0-1`, aborts, treats an opaque CORS result as "unknown". Tone/native engines need a full decoded buffer (not stream-only). No HLS/MSE. |
| **openDAW** `packages/lib/fusion/src/peaks/` | Multi-stage min/max pyramid (one stage per power-of-two block size, `SamplePeakWorker.ts`); each peak = two Float16 packed into one Int32 (about 4 bytes per peak per channel), "PEAKS" header; `Peaks.nearest(unitsPerPixel)` picks the stage; `PeaksWriter.ts` live recording at 128 samples/peak. | Stored pyramid, nearest stage at or above needed resolution. | `PeaksPainter.ts`. | - |
| LMMS `SampleThumbnailCache.cpp` | In memory: level 0 = one min/max pair per frame (8 bytes/frame), each next level aggregates 4; mono average (hides phase cancellation). Not persisted. | Binary search for nearest level not smaller than the width. | Vertical lines per pixel. | - |
| Zrythm `waveform_canvas_renderer.cpp` | Per-pixel min/max recomputed from the raw buffer on every paint, mapped through the warp. No cache, no stored format. | - | - | - |
| Lemon-Studio `views/playlist.rs` | One level of (min,max) per N frames; strides to at most 32 peaks per column; draws fade and gain into the height. | - | - | - |

**Stream-only fit (waveform-playlist).** The `daw-player` + `peaks-src` mode fits our site: the page plays a URL through an
audio element and draws only fetched peaks, so the browser never needs the decoded file for the picture. This is
**not** content protection: any audio a browser plays can be recorded, and the library has no DRM. Real control
stays on our side (signed short-lived URLs, no-store headers, Range handling), which the spec already assumes. The library's
fades through `createMediaElementSource` on cross-origin audio without CORS would go silent (no `crossOrigin` set); relevant
only if we ever add Web Audio effects in the customer view.

Caution: waveform-playlist's mono merge averages each channel's min and max, so an out-of-phase stereo file draws
nearly flat. LMMS has the same weakness (mono average). Keep per-channel peaks.

## 4. Proposals for our engine

Effort: S <= 1 day, M about 2-4 days, L > 4 days (the spec's scale). All proposals are "write our own from the idea".
"Test" = automatic, no listening; each states what it proves and what it does not.

### 4.1 Mastering (-6 dBTP, no aggressive limiting) and `levels.py`

**M1. Smooth-gain look-ahead limiter (M).** *Source: Lemon `dynamics.rs`, openDAW `device-maximizer`, LMMS backward ramps.*
- Build: a new `limiter` (a function in `levels.py` or a device in `daw/devices.py`): oversampled peak (existing 4x),
  `maximum_filter1d` over the look-ahead window (2-5 ms), gain = min(1, ceiling / peak), then **smooth the gain with
  cascaded box filters (uniform_filter1d) whose total length equals the window**, delay the audio by the window (or keep
  our centred window and smooth the gain symmetrically, so no delay is needed offline), apply a release (M3). Replace the
  per-sample clamp in `master_limit` with a final smoothed-gain correction pass, keeping the post-measure trim as the last guard.
- Where: `src/djai/lean/levels.py` (`block_gains`, `master_limit`), called by `daw/mixer.py` `MasterLimiter` and `daw/render.py`.
- Tests: (a) input under the ceiling returns **bit-identical** output (the "no aggressive limiting" check); (b) a click
  train and a drum fixture end at true peak <= ceiling + 0.05 dB measured at 8x (independent of the 4x detector);
  (c) the gain curve has no step above a bound (max |dg| per sample); (d) crest-factor drop < 1 dB on a drum-like
  fixture; (e) mono/stereo identical gain. *Measurement later:* the same metrics on the rendered mixes of songs 01-40
  (free CPU), reporting max gain reduction and fraction of samples limited, **agreement with the ceiling, not audio quality**.
- Why it fits: the owner's goal is clean transients at a gentle ceiling. This is the repeated design in three repos.
  Whether it sounds better than today's limiter at -6 dBTP is **not known**; the first step is to count how often the
  current limiter acts at -6 (probably almost never), which decides whether M1 is worth doing at all.

**M2. Mastering gate: true-peak after quantising (S).** *Source: Zrythm/openDAW meters; spec brief.*
- Build: after the final bounce and after any 16-bit rounding, run the 4x true-peak meter and fail the render if above the
  target + tolerance, writing the number in the job record.
- Where: `levels.py` (`true_peak_db`), `daw/render.py` after write.
- Tests: sine at fs/4 with 45 degree phase: sample peak 3.01 dB under true peak, meter must read the true peak within 0.1 dB;
  a quantised file stays under the ceiling. Effort S.

**M3. Cascaded one-pole release with a curve parameter (S).** *Source: Lemon.* N one-poles in series, each time/sqrt(N), for an
overshoot-free release; optional crest-adaptive scaling (LMMS/openDAW, release = base x 2/crest). Where: inside M1.
Tests: step response monotone, no overshoot, 99 % settling time scales with the time setting; click train releases
faster than a sine under crest scaling. Effort S. Optional, only if M1 is adopted.

**M4. Loudness and headroom report in the record (S).** *Source: openDAW `LoudnessMeter` (BS.1770 momentary/short-term/integrated, LRA from 100 ms blocks).*
- Build: integrated LUFS and true-peak next to each rendered mix and song in the job record, so a -6 dBTP target is
  visible as a number. Whether we already have a K-weighted loudness meter was not checked; if not, write the standard filters.
- Tests: reference tones (a 997 Hz sine at -23 dBFS reads -23 LUFS within 0.1 LU for the stereo case per BS.1770),
  silence, gating. Effort S-M. Note openDAW labels its own as "approximated": we check against the standard's tones.

**M5. 16-bit export with rounding and seeded TPDF per channel (S).** *Source: Lemon `export.rs` (TPDF), LMMS (negative example: truncation).*
- Where: the export call site (`daw/render.py`); keep 24-bit and float undithered.
- Tests: fixed seed gives byte-identical output; error mean about 0 and variance about LSB^2/4 x 1.5 for TPDF (state the
  exact theoretical value in the test); channels decorrelated; a -100 dBFS sine survives; true peak re-checked afterwards (M2). Effort S.

### 4.2 Mix renderer (`daw/clips.py`, `daw/automation.py`, `daw/mixer.py`)

**R1. Crossfade law by correlation (S).** *Source: openDAW `voice.rs` splice rule; Zrythm/Lemon/LMMS lack equal-power.*
- Build: crossfade shape chosen by measured correlation of the overlap: aligned/same source = equal-gain (sum 1);
  otherwise equal-power (cos/sin). Our DJ overlaps are mostly uncorrelated, so equal-power is likely the default; today's
  law should be checked first (not read in this study).
- Tests: two uncorrelated noises crossfaded keep RMS within 0.5 dB of the sources; two identical clips crossfaded give a
  flat sum (gain 1.0 to 1e-9). Effort S.

**R2. Clip-edge declick and fade tail (S).** *Source: openDAW (20 ms edge, 5 ms transport jump, tail), Zrythm (10-frame edge).*
- Build: every clip gets a short minimum fade at an edge that has no user fade; the fade-out reads past the clip end where source
  exists so overlapping same-source clips stay transparent.
- Tests: a clip starting at a non-zero sample has |x[0]| below a threshold; no sample-to-sample step above the song's own 99.9th
  percentile step at any edge; overlapping same-source clips sum to unity. Effort S.

**R3. One curve function for audio and display (S).** *Source: Zrythm `curve.cpp`, Lemon (`fade_curve` also drawn in the waveform).* One
evaluator (slope-parameter exponential where 0.5 = linear, as openDAW) used by `automation.py` and, later, exported as
sample points to the customer view so the drawn and heard fades match. Tests: golden values at x = 0, 0.5, 1; monotonic; slope 0.5 equals linear exactly. Effort S.

**R4. Automation smoothing (S).** *Source: Lemon (64-frame events plus plugin smoothing), openDAW (linear ramps), LMMS (Hermite).* Our lanes are
built per bar by `engineer.py`; add a 5-20 ms ramp for stepped changes and check no click. Tests: stepped lane gives no
jump above a threshold; breakpoints land within 1 sample. Effort S. Already partly there? Not checked in `automation.py`; confirm first.

**R5. Warp-anchor hygiene (S).** *Source: Zrythm `tempo_warp_map.cpp`.* Wherever clips are time-mapped: anchors strictly increasing, terminal
anchor always kept, length conserved. Tests: property test with random and tied anchors. Effort S. Low priority; only if we warp.

### 4.3 PR-5: waveform record

**W1. Record layout (S).** *Source: waveform-playlist v2 header, openDAW header and Float16 pairs.*
- Build in `analysis/waveform_record.py`: header (version, bits, sample_rate, samples_per_pixel, length, channels, plus
  our source sha256 and a true-peak field), interleaved per-channel min/max, int8 for coarse levels and int16 for fine.
  Per-channel plus a "mix" channel computed as the true min/max of the summed signal, so out-of-phase stereo does not draw flat.
- Tests: golden signals (sine, impulse, DC, silence, clipped); bin count = ceil(n/spp); min <= max; bounds; endianness; round trip within one
  quantisation step; out-of-phase stereo mix channel is not flat.
- Note: our current `waveform.py` is **3 bands, RMS and peak per column** (spec row 3), which is richer than all five repos'
  peaks. Keep the band split; the borrowed part is the header, levels and size discipline.

**W2. Stored pyramid with a size cap (S-M).** *Source: openDAW (stored stages, estimate formula), LMMS (/4 reduction), waveform-playlist (stores one level only, computes the rest on demand: the weakness).*
- Build: base level at a fixed spp (e.g. 256) then x4 levels (1024, 4096, 16384) built from the finer level by min-of-mins/max-of-maxes;
  estimate bytes before writing and drop or coarsen levels to stay under the cap; the record lists levels so the client picks
  the nearest level at or above its pixel need. Choose the base spp **from the cap, not the other way round**: the spec quotes about 110 kB for the detail of a 2-min track, and the
  record's current 150 columns/s (about 294 samples per column at 44.1 kHz) already fits this layout. Sizes are an arithmetic estimate, not measured.
- Tests: each level equals direct computation from raw audio at integer-multiple scales; total bytes under the cap; a full-scale click at a known sample lands in the
  right bin at every level; float16/int8 round trip within the stated error. Effort S-M.

**W3. True peak and RMS per bucket (S).** *Source: LMMS notes (proposal A).* Optional extra lane so the customer view can show honest headroom. Tests: per-bucket
true peak >= sample peak always; silence = floor. Effort S. Depends on the cap.

### 4.4 PR-10: customer view (site-v3, stream-only)

**C1. Peaks-only waveform beside a streamed `<audio>` (M).** *Source: waveform-playlist `daw-player` + `peaks-src` mode.*
- Build: the page fetches the PR-5 record (auth, `no_store`), picks the level, and draws; the audio element plays a signed
  URL with `preload=metadata`; the playhead follows `timeupdate`. No decode of the audio in the page.
- Tests (headless Playwright, free): the waveform renders with the audio request **blocked**; only Range partial requests hit
  the audio route; the playhead position tracks a scripted seek; peak bytes fetched stay inside the budget. These prove the
  page works without a downloadable file. They do **not** prove content protection (a playing browser can always be recorded).
- Where: `site-v3/src` customer track view (the spec says site-v3 is not touched by PR-1..11; this would be a decision for PR-10's route and view owner).

**C2. Canvas rules (M).** *Source: waveform-playlist `daw-waveform.ts`, `canvas-pixels.ts`.* Canvases of at most 1000 CSS px, only visible chunks drawn,
bitmap = `round(css x dpr)`, per pixel min-of-mins/max-of-maxes, one batched fill. Tests: pixel snapshots for a known record at dpr 1, 1.25 and 2;
chunk count; scroll draws only new chunks. Effort M. Needed only if the view shows a long scrollable waveform; a 2-min track as one
overview may need just C1.

**C3. Range probe and sample-rate check (S).** *Source: `probeRangeSupport.ts`, `_resolvePeaks`.* Probe `Range: bytes=0-1`, abort, treat opaque as unknown; the view
refuses peaks whose `sample_rate` or hash differs from the stream. Tests: local server with and without Range; mismatch refused. Effort S.

## 5. Ranked shortlist

| # | Idea | Goes to | Effort | Why first |
|---|---|---|---|---|
| 1 | M1 smooth-gain look-ahead limiter, **after counting how often today's limiter acts at -6 dBTP** | mastering, `levels.py` | M | The repeated design across Lemon, openDAW and LMMS; directly the clean-transient goal. |
| 2 | M2 + M5 true-peak gate after quantising, seeded TPDF 16-bit | mastering/export | S + S | Cheap, testable, closes the one place all five repos fail. |
| 3 | W1 + W2 record layout and stored pyramid under a cap | PR-5 | S + S-M | Both stored-pyramid designs (openDAW, LMMS) fit; waveform-playlist shows the missing piece (it stores one level). |
| 4 | C1 peaks-only view next to streamed audio | PR-10 | M | Only repo with a supported stream-only mode; testable headless. |
| 5 | R1 correlation-based crossfade law + R2 edge declick/fade tail | Mix renderer | S + S | openDAW states the rule; two cheap tests. |
| 6 | M4 loudness report (LUFS, true peak) in the record | mastering/PR-1 | S-M | Makes -6 dBTP a visible number. |
| 7 | R3/R4/R5, M3, W3, C2, C3 | various | S each | Hygiene; do when the owning file is touched. |

## 6. What they do worse than we do (do not regress)

- **True-peak**: none of the five limits true peak; we already measure at 4x. Do not drop to sample-peak limiting.
- **Waveform**: ours is 3 bands with RMS and peak; theirs are single-band min/max (waveform-playlist and LMMS also average channels to mono). Keep ours.
- **Export**: dither is absent or naive in four of five; LMMS truncates int16. Ours should be rounded + seeded TPDF (M5).
- **Beat grid**: their detectors are autocorrelation heuristics (Lemon's comment says unmeasured); ours is Beat This! with a tempo curve.
- **Stretch**: most delegate to RubberBand or Signalsmith or the browser; openDAW's own is marked DRAFT. Nothing to adopt wholesale.

## 7. Honest verdicts

- **LMMS**: textbook compressor with crest-adaptive times; no limiter proper. Thin for mastering.
- **Zrythm**: good DAW plumbing (warp map, curve library, RubberBand modes); no dynamics, naive unused dither.
- **openDAW**: the most useful single repo: maximizer, crest compressor, BS.1770 meter, splice rule, peak pyramid. "Draft" stretch.
- **waveform-playlist**: practical, tested peaks and canvas code and a peaks-only stream mode; no DSP. Best fit for PR-5/PR-10.
- **Lemon-Studio**: young (pre-alpha, v0.0.1) but large and tested; its limiter and TPDF export are the clearest reference. Many files cite
  `spec:` documents that are not in the repo, so its "clean-room" claim cannot be checked.

## 8. Open points for the coordinator

- Decide whether M1 is worth building: first measure, on the rendered mixes of songs 01-40, how often today's limiter reduces gain at a -6 dBTP ceiling.
  If almost never, M1 is insurance only and R1/R2/M5 come first.
- Mastering code on `main` still targets -3 dBTP; the -6 dBTP change is not in this note's scope.
- Stars, forks, commit counts and dependency licences (waveform-playlist) were not checked.
- Not read by any helper: Tone.js playout internals, LMMS Eq/Delay/Flanger, openDAW Signalsmith vocoder and Matchering, Zrythm engine internals, Lemon EQ/reverb and null tests.

## 9. Lemon-Studio in depth (added after the coordinator's scope change)

The coordinator moved LMMS, Zrythm, openDAW and waveform-playlist to dedicated sessions and asked for Lemon-Studio in full depth. Sections 3-8
stay as a first pass. This section is a second, line-referenced read by the same helper. Line numbers: the ones for
`dynamics.rs` (DYN) at 345, 391, 455, 511, 523, 536, 593 and `export.rs:461` were re-checked by the coordinator helper with `sed`;
the rest were checked by the reading helper with `grep -n`, and spans marked "~" may be off by a few lines. Paths are under
`crates/`. Nothing was run. MAX = `os-engine/src/effects/maximus/mod.rs`.

### 9.1 Techniques with references

| Area | Technique (what, numbers) | Why it keeps transients clean | Ref |
|---|---|---|---|
| Limiter time law | `time_ms` = 2 x (501^(v/10000) - 1) ms; defaults look-ahead 2.0 ms, peak window 10 ms, RMS window 1 ms, release base about 43 ms | - | DYN:80, :59 |
| Detector | Monotonic-deque sliding maximum of max(\|L\|,\|R\|): stereo-linked, O(1) per sample; window at least the look-ahead | Peak seen before it reaches the output | DYN:455-467, :379 |
| Look-ahead | Ring delay of `look` frames (88 samples at 44.1 kHz), reported to the host as latency | Gain moves before the audio arrives | DYN:511-520, :282; `plugins/lemon-limiter/src/lib.rs`:177,190 |
| Smoother `Chain` | N one-pole stages in series, N = 1-8, each stage time divided by sqrt(N); coefficient exp(ln 0.01 / t) so a step reaches 99 % in t samples; tiny states flushed at block ends | Adjustable, overshoot-free shape | DYN:95, :101-145, :383-392 |
| Release | The **held peak**, not the gain, goes through the chain (instant rise, slow fall); gain = limit / peak | No pumping from a gain-domain release | DYN:523-527 |
| Attack | The **gain** goes through a symmetric chain of 0.8 x look / sqrt(N), so it is already falling when the delayed peak arrives | The clean-transient mechanism | DYN:536, :391 |
| Overshoot guard | One-poles leave about 0.3 % residual at time t, so the working limit is ceiling x 0.975 (about -0.22 dB), switchable by `FLAG_EXACT_CEILING`; last resort is a hard clip or exponential soft-saturation above a knee | Covers the smoothing residue | DYN:345, :62, :538-556 |
| Compressor | RMS ring with an f64 running sum (own input or sidechain), same smoothing chain; ratio 1/(1+0.38(51^x-1)) up to about 20:1, negative = expand; log/exp knee shapes | - | DYN:471-510 |
| Gate | Gain glides to a floor when the peak is under a threshold; processing sleeps after silence for look-ahead + 1.5 s | - | DYN:~530, :424-440 |
| Not present | No oversampling, no true-peak, no loudness, no dither in the limiter | - | (grep) |
| Multiband (Press/Maximus) | Chain per band: separation matrix, detector (peak deque or RMS ring), N release stages, **level-to-gain table** (8192 entries per unit up to level 4, interpolated), N attack stages (0.8 x look / sqrt(N)), look-ahead delay with gain on the delayed audio, saturator, wet/dry | Same attack idea per band | MAX:400-512, :161-199, :282-309, :824; `maximus/map.rs`:1-20 |
| Saturator | Exponential knee as in DYN, or a 65536-entry table of atan(x^h)^(1/h), hardness h = 20 - 19q | Soft rather than hard clip | MAX:210-273 |
| Crossover (IIR) | One biquad at Q 0.5, or two cascaded at Q 0.7071 (Linkwitz-Riley 4th order), all-pass on LOW and polarity flip so the sum is coherent | - | MAX:730-778 (`k24` :739) |
| Crossover (FIR) | Length 4 ms (odd), windowed sinc with 4-term Blackman-Harris; **MID = delta - LOW - HIGH**, so bands sum exactly to the input; latency (len-1)/2 reported | Perfect reconstruction | MAX:541-562, :761-776, :849 |
| Oversampling (Press only) | 0-4 half-band stages (2x-16x), each two paths of three first-order all-passes; band times scale with the factor | Reduces aliasing from the saturator; **not used for true-peak** | MAX:683, :811; `eq/hq.rs`:14-65; `state.rs`:334 |
| EQ | RBJ-style bilinear sections plus steep variants; "HQ+" biquad fitted to an analogue magnitude to Nyquist; linear-phase mode = gain table, kernel, FFT overlap convolution with the new kernel crossfaded in over four selectable times; 176-tap half-band decimator | - | `eq/design.rs`:213, `matched.rs`:1-12, `lin.rs`:1-17, `hq.rs`:68 |
| Stretch / resample | Signalsmith Stretch wrapper: `whole` (offline, formant option), `Stream` (realtime, 30 ms interval), `exact` pads short one-shots; windowed-sinc resampler, half width 16 up to ratio 16.5 then round(ratio)+3 to a multiple of 4, cap 512, table mode (error under 4e-7) and exact mode; export resampler Blackman sinc with cutoff at the new Nyquist | - | `os-dsp/src/stretch.rs`:19,25,56,94; `resample.rs`:25-108; `export.rs`:400 |
| Fades | `fade_curve`: raised cosine bent by tension; fade-in at t + fade-out at -t = 1 exactly (amplitude-complementary); clip fade = in x out x gain plus 5 ms declick when playback starts inside a clip | - | `os-model/src/lib.rs`:1971; `engine.rs`:187-222 |
| Auto-crossfade | Default tension +-2.289, mid-fade gains 0.644 and 0.356: correlated sums to unity, uncorrelated dips about 2.7 dB mid-fade; equal-power only for pan | Known dip; our DJ overlaps are uncorrelated, so we want equal-power | `crossfade.rs`; `laws.rs`; `os-dsp/level.rs`:37 |
| Automation | Curve sampled every 64 frames (`PARAM_STEP`), event with frame offset only when the value moved more than 1e-7; automation waits for chain delay so it lines up with late audio | - | `param_auto.rs`:17,196,243; `pdc.rs`:224 |
| Delay compensation | `Pad` ring delays and a lateness graph over sends | - | `pdc.rs`:17-60, :114 |
| Export dither | `quantize`: TPDF 1 LSB, xorshift32 with a fixed seed, no shaping; WAV 16/24/32f, FLAC, MP3, OGG; no normalisation, LUFS or true-peak | - | `os-session/src/export.rs`:461 |
| Onsets / beats | 5 ms frames, dB-rise threshold 12/8/5 dB, -40 dBFS floor, 50 ms minimum gap, zero-cross snap within 2 ms; comb score 60-200 BPM at 0.05 steps, log-bell prior at 120, phase search; never validated against a reference | - | `os-dsp/src/transients.rs`:12,36,57,148 |
| Peaks / drawing | (min,max) of (L+R)/2 per 64 frames, cached, single level; draw loop is one column per pixel, at most 32 peaks sampled per column, 0.7 px hairline for flat columns, fade shape applied to the drawn height | - | `os-session/src/edit/playlist.rs`:825-846,889; `views/playlist.rs`:1185-1260 |
| Colour from audio | Per 512-frame block: three band powers plus first moment; sums are additive, so any zoom merges blocks with no new FFT; spectral centroid drives colour | - | `os-dsp/src/tone.rs`:5-30 |
| Limiter meter UI | Input peak, output peak, analysed level and minimum gain per column; 595 columns of 352 samples; log scale h = ln(2a+1)/ln 9 with +12 dB at the top; metering only while the editor is open | - | DYN:209; `lemon-limiter/src/view.rs`:155-170; `lib.rs`:196 |
| Meters | Ballistics only, no loudness; spectrum analyser separate | - | `meters.rs`:100; `monitor.rs` |

### 9.2 How they test DSP automatically (a habit worth copying)

- Limiter (DYN:593): reported latency equals 88; the first 88 output samples are exactly 0; settled peak at most 1.0 and above 0.9.
  DYN:611: look-ahead 0 gives x times 8 within 1e-5. :627: sleeps and wakes at 88 + 66150 samples. :652: compressor takes a 0.9 sine below 0.6, silent sidechain leaves 0.9 +- 0.01.
  :673: saturation between knee and 1, symmetric. :688: gate tail under 1e-3. :576: knob laws match displayed dB.
- Half-band (`hq.rs`): :137 decimator delay 44, odd-offset taps under 1e-15, passband error under 2e-3; :164 bit-exact (`to_bits`) sum order; :195 up-then-down keeps a sine within 1e-3.
- Maximus (MAX:1222): look-ahead accounting test found by null test against FL.
- Delay compensation (`pdc.rs`:504,550,577): exact impulse positions (176 and 221) and lateness vectors [428,340,0,40]. `param_auto.rs`:308 event offsets.
- Fades (`os-model/src/lib.rs`:2953-2983): 0 and 1 at the ends within 1e-15, strictly increasing at 13 tensions, mid-value closed form within 1e-12; `engine.rs`:8050, 8128 "crossfades play at unity".
- Stretch (`stretch.rs`:172-280): pitch within 2 Hz, level within 1.5 dB, `exact` equals the library to under 1 % relative RMS. Resample (:263-338): tone level within 2e-3. Export (:786): dither within +-1 LSB, full scale maps to 32767 / -32768. Transients (:240-293): onsets within 5 ms, BPM within 0.3.
- Null tests against FL (`fx_null.rs`:158, `pc_null.rs`:189,194): peak difference must stay under `limit_db` (default -120 dBFS), but they are skipped unless an environment variable is set and the reference exports are not in the repo, so CI cannot run them. We have no equivalent reference; our nulls would be self-nulls (same render twice).

Limits: only one commit is visible; the `spec:` documents it cites are not in the repo; the helper did not open the bulk of `engine.rs`, reverb, delay, Love Philter, Tesla, or the limiter editor.

### 9.3 Proposals for our engine from Lemon-Studio

These refine section 4. Efforts are the helper's estimates. All re-implement the idea.

| # | Proposal | Where | Test (automatic) | Effort |
|---|---|---|---|---|
| L1 | **Held-peak release + attack-smoothed gain limiter.** Linked detector over the 4x true-peak envelope; sliding max over the look-ahead (`maximum_filter1d`); release on the held peak (not the gain); attack = symmetric smoothing of the gain of about 0.8 x look-ahead; apply to the delayed audio (offline we can use a centred window and avoid the delay). **Improvement over theirs:** an exact hold plus symmetric smoothing can guarantee the ceiling, so no 0.975 margin and no hard clip, with a final measured trim as the guard we already have. | `levels.py` (`block_gains`, `master_limit`), `daw/mixer.py` `MasterLimiter` | Click train and sine bursts at or under the ceiling at 8x measurement; input already under the ceiling bit-identical; latency equals look-ahead and first samples exactly zero (if delayed); no gain step above a bound | M |
| L2 | **Cascaded one-pole chain, N=1-8 with time/sqrt(N).** For the release and attack shapes. | inside L1 | Step response monotone; 99 % time within 2 % of nominal for N = 1-8 | S |
| L3 | **True-peak as detector and final QC on every render.** Lemon has none; we already have 4x (`levels.py`). Use the same envelope for detection and the post-render check, fail above -6 dBTP + tolerance. | `levels.py`, `daw/render.py` | Two-sample straddle reads about 3 dB above sample peak; rendered mix at or under target | S |
| L4 | **Complementary FIR split (MID = delta - LOW - HIGH)**, only if we ever go multiband or want a low-band-protected limiter (limit the bass band separately so kick energy does not pump the highs). | new `daw/` device | Bands sum to the input within -120 dB; delay (L-1)/2 | M |
| L5 | **Fade tension curve and a 5 ms start-in-clip declick**; for DJ crossfades use equal-power (their own default dips about 2.7 dB for uncorrelated tracks, which is the reason). | `daw/clips.py` | f(0)=0, f(1)=1, monotone; fi+fo=1 (equal-gain) or sum of squares = 1 (equal-power); no step above a bound at the declick | S |
| L6 | **Automation every 64 frames with latency alignment.** Emit only when the value changes; shift by the chain latency so a lane lines up with late audio. | `daw/automation.py` | Step lane: no sample jump above a bound; impulse through a chain with latency L lands at frame L | S-M |
| L7 | **Seeded TPDF with one stream per channel** (Lemon shares one noise stream across channels, which correlates the noise). | export in `daw/render.py` | Variance matches theory; inter-channel correlation near 0; same seed byte-identical; silence quantises to {-1,0,1} | S |
| L8 | **PR-5 level 0 per channel, not only (L+R)/2; x4 levels under a size cap; optional additive 3-band tone blocks** (per 512-frame block, additive so any zoom merges blocks with no FFT) as an extra lane for colouring in the customer view. Our existing 3-band record already carries band energy, so check what it adds before building. | `analysis/waveform_record.py`, `waveform.py` | Each coarse level equals the reduction of the one below; envelope within one quantisation step; size under cap; zoom query returns at most about 2 values per pixel | M |
| L9 | **Test habits**: deterministic first-N-samples-zero and latency tests; "setting 0 = identity" test; closed-form mid-value tests; self-null regression (same render twice under -120 dB); store peak/TP/RMS as JSON with tolerances instead of golden audio. | `tests/` | (they are the tests) | S |

Where this changes the ranking in section 5: L1 replaces M1's wording (same idea, now with the held-peak release and a stated improvement);
L7 adds the per-channel stream to M5; L9 is new and cheap. Nothing here is shown to improve our renders: the first step is still to count how
often today's limiter acts at a -6 dBTP ceiling.
