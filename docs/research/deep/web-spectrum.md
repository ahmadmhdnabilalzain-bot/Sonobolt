# Deep dive: four spectrum/visualiser repositories (3 Dec 2026)

Research note for the coordinator. Nothing here is built. Status words follow AGENTS.md: "read" means seen in their source,
"re-derived" means I re-implemented a formula in a scratch script (not their code) and ran it, "proposal" means not built.
Nothing was listened to and nothing was measured on customer music.

Repositories read (shallow clones, source read, nothing run):

| Short | Repository | What it really is | Size of the part that matters |
|---|---|---|---|
| **WAA** | `hughsk/web-audio-analyser` | Wrapper around the browser `AnalyserNode` plus a 3-D waveform demo | `index.js` 78 lines, `demo.js` 123, shaders 22. **Small.** |
| **GLA** | `stackgl/gl-audio-analyser` | Uploads the analyser's arrays into float textures; one GLSL helper | `index.js` 58, `index.glsl` 5, demo ~60. **Very small.** |
| **VIS** | `89iuv/visualizer` | Java desktop spectrum bars (TarsosDSP FFT, 1/6-octave bars, decay, colour) | ~14 source files of algorithm and UI, ~900 lines that matter. **The richest.** |
| **RTF** | `tomer8007/real-time-audio-fft` | iOS: FFT computed ahead of playback, looked up by play position; Center Cut vocal extraction | Own code ~1.2 k lines, of which the DSP is ~150; the rest is vendored audio-engine code. |

**What the four repositories do not contain.** The brief lists mel bands, peak picking, onset, pitch, chroma/key, tempo and spectral
features. None of the four has tempo, pitch, chroma, key, mel or onset code. `FindPeaks` is declared in `AudioUtility.h:120` and
never defined anywhere in RTF. Spectral features beyond the magnitude spectrum are absent. What they do contain is: FFT framing and
overlap, Hann (and Blackman via the browser) windows, three smoothers, dB scaling, A/B/C weighting, fractional-octave band mapping,
bar ballistics, frequency-to-colour mapping, GPU upload of audio data, frame pacing, latency compensation and a stereo centre
extractor. Findings are therefore about **visual and QA machinery and spectrum calibration**, not about beat/key accuracy. I did not
invent ideas for the missing topics.

**What we already have (checked in `src/djai/lean/` and `site-v3/`)**, so findings below say "gap" only where there is one:

- `hear/measure.py:164-233`: Hann 2048/hop 1024 power spectrogram normalised by the window's energy; Welch long-term spectrum;
  eight fixed bands; exact third-octave centres `1000·2^(k/3)` power-summed over 31 bands; bandwidth (codec low-pass) detection;
  log-frequency spectral centre; side-to-mid and L/R correlation; 4× oversampled true peak.
- `waveform.py`: Rekordbox-style 3-band (150 / 2500 Hz, 4th-order zero-phase) RMS + peak columns, 150 columns/s, uint8 with
  gamma 0.6, base64, 6 bytes per column.
- `loudness.py`: BS.1770 K-weighting, short-term LUFS. `levels.py`: 4× oversampled true peak, lookahead block limiter.
  `limiter.py`: 5 ms lookahead, 80 ms release.
- `energy.py:193-250`: librosa spectral centroid, flatness, mel-flux onset strength, HPSS. `setplan.estimate_key`: CQT chroma ×
  Krumhansl profiles. `downbeat.py`: band-limited STFT flux.
- `site-v3/src/app/world/peaks.js`: browser-side 3-band peaks at 40/s, one-pole split at 200 Hz and 2.5 kHz, **−48…0 dBFS mapped
  linearly in dB to 0..255**. `lanes.js`/`live.js`: three.js shader lanes, pixel-budgeted DPR, frame-time governor, visibility
  handling.
- **Not present:** any time-resolved band spectrogram in the analysis record; any `AnalyserNode`/playback code (the customer
  player does not exist yet, PR-10 builds the API first); A-weighting; any browser-side spectrum calibration; any visual
  ballistics; any playhead latency model; any L/R-centre extraction.

Measurement numbers quoted below come from `scratchpad/chk/c.py` (my own re-implementation, numpy only, linear interpolation where
they use an Akima spline). They are arithmetic on the formulas, not measurements of their programs.

---

## A. `web-audio-analyser` (WAA): small, 10 findings, several thin

The library creates an `AnalyserNode`, optionally splits stereo, and hands back `getByteTimeDomainData` /
`getByteFrequencyData` arrays. It sets **no** analyser parameter, so every number it shows comes from the Web Audio API defaults.
Those defaults are the real DSP here; they are API behaviour (spec), not in the repo's lines, and are marked so.

**WAA-1. The defaults it silently relies on: Blackman window, 2048 FFT, −100…−30 dB byte window.** (`index.js:18`, reads at `:61`, `:75`)
- *What.* With nothing configured the node uses FFT size 2048 (1024 bins), a Blackman window (α = 0.16, coherent gain 0.42),
  magnitude scaled by 1/N, then dB, then bytes by `255·(dB − min)/(max − min)` with min −100, max −30 (spec defaults). Time-domain
  bytes are `128 + 128·x` clamped, so silence is 128 and the positive peak is 127/128.
- *Re-derived:* a full-scale sine in that chain reads **−13.6 dB**, which is above the −30 dB ceiling, so its byte is clamped at 255.
  Loud tonal peaks of a loud master will therefore sit on the ceiling and look flat. This is arithmetic; confirm in the headless
  test below.
- *Have.* No browser spectrum code. *Gap.* The window and range must be set on purpose (`minDecibels`, `maxDecibels`).
- *Build.* `src/djai/lean/analysis/analyser_ref.py`: a Python mirror of the browser chain (window, 1/N scaling, dB, byte mapping),
  used to pick min/max dB for our −3/−6 dBTP masters and to generate golden frames.
- *Test.* Pure unit tests: bin-centred full-scale sine → −13.6 dB ± 0.1; byte mapping edge values (−100 → 0, −30 → 255, NaN →
  0). Headless Chromium (Playwright is installed in the workspace) feeds the same sine through a real `AnalyserNode` via an
  `OfflineAudioContext`-free `OscillatorNode` and asserts the page's bytes equal the mirror within ±1.
- *Effort/priority.* S / **P2** (only matters if we use a live analyser; WAA-6 and RTF-1 argue we need not).

**WAA-2. `smoothingTimeConstant` default 0.8 is part of the look, and may depend on how often the page calls it.** (`index.js:75`, API default)
- *What.* The browser smooths magnitudes as `S = τ·S_prev + (1 − τ)·|X|` with τ = 0.8, in the magnitude domain, before dB.
  In Chromium the smoothing step advances when data is requested (at most once per render quantum), so the effective time constant
  scales with the page's call rate: at 60 Hz about 4.5 calls ≈ 75 ms, at 144 Hz about 31 ms. **I believe this but did not verify
  it**; the spec text is ambiguous.
- *Gap.* None on site yet. If we ever use `AnalyserNode`, set τ = 0 and smooth ourselves with a dt-based filter (VIS-7, VIS-9) so
  the look is the same on every display.
- *Test.* Headless: drive the same signal at forced 30 and 120 Hz call rates and compare decay time; if they differ the claim is
  confirmed and the "τ = 0, own ballistics" rule becomes a test (`site-v3/test/spectrum-look.test.mjs`).
- *Effort/priority.* S / P2.

**WAA-3. Analyser as a tap, not in the audible chain.** (`index.js:27-31`, `:47-48`, option `audible`, `output`)
- *What.* With `audible:false` the analyser is a side tap and the caller wires `output` onward itself.
- *Gap/why it matters.* If the customer's volume slider sits before the analyser the bars shrink as the listener turns down; the tap
  should come **before** the volume node so visuals are independent of listening level.
- *Build.* Graph rule in the future player: source → analyser tap → volume → destination. *Test.* Headless: set volume 0.1, assert
  analyser bytes unchanged within ±1 (`site-v3/test/player-graph.test.mjs`). S / P3.

**WAA-4. Per-channel analysers with splitter/merger.** (`index.js:36-49`)
- *What.* `ChannelSplitter(2)` → one analyser per channel → `ChannelMerger(2)`; `waveform(out, channel)` reads either.
- *Have.* Offline stereo figures exist (`hear/measure.py:226-233`: side-to-mid dB, L/R correlation), but only one number per clip.
- *Gap.* No time-resolved stereo picture. *Build.* A per-band, per-frame L/R correlation and side/mid ratio channel in the
  spectrogram track (RTF-1), used for the Mix QA "low end is mono" check (compose already high-passes side at 120 Hz in
  `generative/compose/render.py:12`; the rendered Mix has no such check). *Test.* Synthetic: identical L/R → correlation 1.0 in
  all bands; inverted R → −1.0; pan hard left → correlation undefined handled as 0 with a flag. M / P3.

**WAA-5. Zero-allocation read loop.** (`index.js:52-55`, `:66-69`)
- *What.* One `Uint8Array(frequencyBinCount)` is allocated once and reused on every call.
- *Gap.* A rule for our player, not new DSP. *Test.* A headless run of 600 frames asserts no growth in JS heap beyond a stated
  slack (`performance.memory` in Chromium) and no typed-array allocation after warm-up. S / P3.

**WAA-6. Cross-origin streams read as silence unless CORS is set.** (README lines 10 and demo `audio.crossOrigin` at `demo.js:38`; `index.js:12-16` builds a `MediaElementSource`)
- *What.* A `MediaElementSource` of a cross-origin file without CORS headers produces zeros, so the analyser shows nothing while
  sound plays.
- *Why it matters.* Our audio is stream-only, probably from a different origin or with signed URLs and range requests. A live
  analyser would silently go dead.
- *Have.* Nothing on site (`site-v3/src/_headers` has no CORS rule). *Build.* (1) a header test in the API tests for the audio
  route (`Access-Control-Allow-Origin`, `Accept-Ranges`, `Vary: Origin` on the stream response) and (2) a runtime guard: if the
  analyser reads all-zero bytes for 1 s while `currentTime` advances, fall back to the precomputed track (RTF-1) and log it.
- *Test.* API test on the header; headless test serving the audio from a second port without CORS asserts the guard fires.
  S / **P1** (cheap, and it is the failure mode that would make a live-analyser design look broken to customers).

**WAA-7. No handling of the autoplay policy.** (`index.js:10` creates the context; `demo.js:41-43` plays on `canplay`)
- *What.* A context created before a user gesture starts `suspended`; this 2013-era code never calls `resume()`.
- *Build.* Create or resume the context inside the first click/touch handler; show the waveform without it (it is data, not live).
- *Test.* Headless with Chromium's default autoplay policy: before click `ctx.state === "suspended"` and the page still renders the
  precomputed waveform; after click it is `running` and bytes are non-zero. S / P2.

**WAA-8. GL line strip for the waveform.** (`demo.js:62-70`, `:93-94`, `shaders/basic.vert:14`)
- *What.* 1024 points as `LINE_STRIP`, y = byte − 128 scaled by 0.0015, then `gl.lineWidth(4)`.
- *Note.* Browsers' WebGL gives an aliased line-width range that is normally just 1, so the 4 is almost certainly ignored; a thick
  line needs extruded triangles. We already draw anti-aliased distance-field lines with `smoothstep` in `lanes.js:20-31`,
  **which is better**. Nothing to build. P3 (recorded so nobody copies the line-width call).

**WAA-9. Colour from the neighbouring sample.** (`demo.js:64-70`, `shaders/basic.vert:13`, `shaders/basic.frag:6`)
- *What.* A second attribute carries the previous sample's value; the vertex shader takes `|prev − current|·0.01` and the fragment
  shader tints the line by it (`1 − 0.5t`, `1`, `1 − 0.4t`).
- *Reading.* The previous value is divided by 0.175 on the CPU but the current one is not, so the difference is dominated by the
  amplitude, not the slope; the picture is "louder = more tinted" rather than "brighter = more tinted". By my reading, not
  tested.
- *Gap.* Ours is better (three real bands, `waveform.py`). The usable idea is a per-column brightness number; see VIS-13, which does
  it properly with the spectral centroid. P3.

**WAA-10. It ignores output latency.** (`index.js:61`, `:75`; no latency code anywhere)
- *What.* The analyser returns the signal at "now" in the audio graph; the listener hears it `outputLatency` later (hundreds of ms
  on Bluetooth). The repo draws it immediately.
- *Build.* In the player, offset the playhead used for drawing by `ctx.outputLatency + ctx.baseLatency` where available and by
  `getOutputTimestamp()` otherwise; see RTF-3 for the constant they hand-tuned.
- *Test.* Logic-only: a fake clock and a fake `AudioContext` with `outputLatency = 0.18`; the drawn column for `currentTime = 10.0`
  must be the one at 9.82 s ± 1 column. Hardware latency itself cannot be tested in CI. S / P2.

---

## B. `gl-audio-analyser` (GLA): very small, 7 findings

**GLA-1. Audio as a data texture, one row of floats.** (`index.js:19-25`)
- *What.* Waveform and spectrum each live in a `Float32Array(size)` wrapped as a `size × 1` float texture (`{float:true}`), size =
  `frequencyBinCount` (1024). The fragment shader reads it by normalised x.
- *Have.* The site draws waveform lanes from a JSON array through three.js geometry/uniforms (`lanes.js`). No data texture.
- *Gap / proposal.* One whole-track data texture, **2-D** because a 4-minute track at 150 columns/s is 36 000 columns, which is
  more than `MAX_TEXTURE_SIZE` (4096 on weak phones, 8192–16384 elsewhere) in one row. Layout: `RGBA8`, width 4096, row = ⌊i/4096⌋,
  two texels per column (`low_rms, low_peak, mid_rms, mid_peak` and `high_rms, high_peak, 0, 0`). That is exactly `waveform.py`'s
  uint8 interleave plus padding, so no re-encoding. Zoom and pan become uniforms: **no per-frame upload at all**. `texelFetch`
  (WebGL2) needs no float extension.
- *Build.* `site-v3/src/app/wave/wavegl.js` (raw WebGL2, no three.js) + `analysis/waveform.py` exposing the padded byte layout
  as an option of the PR-5 record.
- *Test.* Headless Chromium (software GL is fine for a fixture): render a synthetic 10 s fixture (known low/mid/high columns) to a
  canvas; compare with a Python-rendered reference using the same colours, per-pixel difference ≤ 2/255 on 99 % of pixels and an
  exact match of the bar heights. Decode test for the padded layout. M / **P1**.

**GLA-2. A per-frame CPU loop to turn bytes into floats.** (`index.js:34-45`, `:47-58`; `:39` divides by 128, `:52` by 256)
- *What.* Each frame, every byte is converted to a float (`(b − 128)/128` for the waveform, `b/256` for the spectrum) and the
  whole texture is re-uploaded (`setPixels`).
- *Notes.* (a) `/256` makes a full byte 0.996, not 1.0, a small but systematic under-scale; the right divisor for 0..255 is 255
  (shader sampling of an 8-bit texture already normalises by 255 for free). (b) The float texture and the loop are unnecessary:
  upload bytes as `R8` with `texSubImage2D` and let sampling normalise. That also avoids `OES_texture_float` on older mobile GPUs.
- *Build.* In the live-preview path (if used) a tiny `uploadBytes(tex, bytes)` plus a shader constant for the time-domain
  midpoint 128/255. *Test.* JS unit test: byte 0 → 0.0, 255 → 1.0 exactly after sampling math, 128 → time-domain 0.0 within 1/255.
  S / P2.

**GLA-3. Sampling convention and the NEAREST fallback.** (`index.glsl:2`; demo frag `demo/index.frag:9`)
- *What.* The helper reads `texture2D(tex, vec2(index, 0.5)).r` with `index` in 0..1. Texel centres sit at `(k + 0.5)/N`, so `k/N`
  is half a texel off; and float textures default to nearest filtering unless `OES_texture_float_linear` is present, so the
  picture is blocky on devices without it.
- *Build.* A GLSL helper that fetches the two neighbouring columns with `texelFetch` and mixes them by hand (identical result on
  every GPU), with the half-texel placed explicitly. *Test.* Golden render comparison of a ramp fixture on the software
  renderer: the value at the column centre equals the stored byte/255 within 1/255, at a quarter-column offset equals the lerp.
  S / P2.

**GLA-4. Bipolar colour of the signed waveform.** (`demo/index.frag:9-14`)
- *What.* `amplitude = sample × 3`; positive part is added in a green-yellow `(0.5, 1.0, 0.2)`, the negative part in a magenta
  `(0.9, 0.1, 0.4)`. There is no vertical coordinate: the whole screen column takes the colour, so it is a heat strip of
  amplitude along time.
- *Idea for us.* A one-row **strip view** (height 12 px) of the loudness/low-band for the track list and the Mix timeline so many
  tracks fit on a phone. *Test.* Same golden-render harness as GLA-1. S / P3.

**GLA-5. Full-screen triangle instead of a quad.** (`demo/index.js:3`, `:40`)
- *What.* One oversized triangle covers the viewport: no diagonal seam, three vertices.
- *Use.* The analysis page would load three.js only for a fragment shader. A raw WebGL2 renderer with a full-screen triangle is a few
  KB. *Test.* A size budget in `site-v3/test` (page JS for the analysis view ≤ a stated number of KB gzip; three.js excluded from
  that route's import graph, asserted by walking the built bundle). S / P2.

**GLA-6. Viewport from the drawing-buffer size, resize via canvas-fit.** (`demo/index.js:31-32`, `:43-45`)
- *Have, and better:* `live.js:135` caps device pixel ratio by a pixel budget (`min(dpr, 2, sqrt(budget/(w·h)))`) and
  `live.js:183-188` has a frame-time governor. Nothing to take. P3.

**GLA-7. One `AudioContext` per page.** (`index.js:13`; README note)
- *What.* A context is created if none is given; the README warns there can be only one per page.
- *Rule for us.* Mix preview and Intros preview must share one context (browsers cap them; Safari strictly). *Test.* Headless: load
  the analysis page, open both previews, assert `window.__ctxCount === 1` (counter via an init script wrapping the constructor). S / P3.

---

## C. `89iuv/visualizer` (VIS): 13 findings, the richest source

The whole spectrum pipeline is in `core/audio/FFTAudioProcessor.java` (134 lines) and a handful of small classes. Defaults are in
`system/config/AppConfig.java`. Pipeline per frame: capture 33 ms blocks at 48 kHz → concatenate the last 3 blocks → Hann window
→ FFT → magnitude → Akima-spline interpolation → power-sum into 1/6-octave bands → ×window correction → 20·log10 → optional
A/B/C offset → 2-frame weighted smoothing → dB-to-pixel → decay ballistics → HSB colour by band index.

**VIS-1. Sliding multi-frame window as the time/frequency trade-off.** (`FFTAudioProcessor.java:56-69`; `AppConfig.java:11-12`, `TarsosAudioEngine.java:33-38`)
- *What.* The engine reads 33 ms blocks (1584 samples at 48 kHz) and keeps the last `audioWindowNumber = 3` of them; the FFT runs
  on their concatenation (1584, then 3168, then 4752 samples while the list fills), so the frame rate is one per 33 ms with an
  effective window of ~99 ms (66 % overlap) and a bin spacing of 48000/4752 ≈ 10.1 Hz. The sizes are **not powers of two**; the
  user turns "window number" to trade time for frequency resolution.
- *Problem it exposes.* 1/6-octave bars at 30–60 Hz are narrower than one 10 Hz bin; they cover this by interpolating (VIS-2),
  which invents detail.
- *Have.* Single resolution everywhere (`hear/measure.py:164`, 2048 at the analysis rate). *Gap.* Bass resolution.
- *Build.* `analysis/spectrum.py: band_spectrogram(...)` with a **per-band window length**: ≥ 8192 samples (≈ 186 ms at 44.1 kHz,
  5.4 Hz bins) below 250 Hz, 2048 for 250 Hz–2 kHz, 512–1024 above, all on one common hop (RTF-2), each band's frames centred on the
  hop grid. Zero-pad to the next power of two. *Test.* Two sines 4 Hz apart at 62 and 66 Hz are separated by ≥ 6 dB dip in the
  low bands (impossible at 2048); a click's band onset error ≤ 1 hop in the top bands; total power conserved within 0.5 dB on pink
  noise. M / P2.

**VIS-2. Band energy by integer-Hz sampling of an interpolated spectrum.** (`FFTAudioProcessor.java:30`, `:89`, `:99-112`)
- *What.* The one-sided magnitude is interpolated with an Akima spline; for each band the spline is evaluated at **every integer
  Hz** from the lower edge to the upper edge (step 1), each value normalised by the bin count and the window correction, squared
  and summed; the band value is the square root of the sum, then 20·log10.
- *Consequences.* (a) A band reads the **energy in the band**, so white noise tilts +3 dB per octave and pink noise reads flat:
  that is the correct RTA convention and the right choice for a tonal-balance view. (b) The sum is over 1 Hz samples but is not
  divided by the bin spacing, so a tone is over-counted by roughly the spacing in Hz. **Re-derived** with their sizes (Hann, 4752
  samples, 48 kHz, band of ±1/12 octave around 1 kHz, linear interpolation instead of Akima): a **full-scale 1 kHz sine reads
  +11.3 dB** in its band, not 0 dB. With an Akima spline the number moves a little, not by 11 dB. (c) The per-frame cost is one
  spline evaluation per Hz across 30–19 000 Hz, ~19 000 evaluations per 33 ms frame.
- *Have.* `hear/measure.py:205-210` does the better thing for the long-term spectrum (sums PSD bins in `[c/2^(1/6), c·2^(1/6))`).
  It has no time-resolved version and no partial-bin weighting.
- *Build.* A sparse **bins→bands weight matrix** with partial-bin overlap weights (a bin straddling an edge contributes its
  fraction), built once per (rate, n_fft, bands); band power = `W @ |X|²`; narrow bands below one bin fall back to the nearest bin's
  PSD scaled by bandwidth (no spline). Parseval-calibrated so a sine at the band centre reads its true level.
- *Test.* Full-scale bin-centred sine → 0 dBFS in its band ± 0.5 dB; sine off-centre by half a bin ≤ 1.5 dB low (Hann scalloping);
  white noise slope +3 ± 0.5 dB/oct, pink noise flat ± 1 dB over 100 Hz–10 kHz; total band power equals time-domain mean square
  ± 0.5 dB. M / **P1** (it is the foundation of RTF-1).

**VIS-3. Band centres generated by repeated rounding.** (`OctaveGenerator.java:54-74`, edges `:46-52`; `AppConfig.java:18-21`)
- *What.* Centres start at 1000 Hz and are repeatedly divided or multiplied by `2^(1/6)` with **a rounding to whole Hz at every
  step**; edges are `c / 2^(1/(2b))` and `c · 2^(1/(2b))`. Defaults (30 Hz to 19 kHz, 6 per octave) give 56 bars.
- *Re-derived:* going down from 1000 Hz the rounded series ends 43, 38, 34, 30 where the exact `1000·2^(-k/6)` is 44.2, 39.4, 35.1,
  31.2: the error accumulates to ~1.2 Hz (≈ 4 % at 30 Hz, a fifth of a band).
- *Have.* Exact third-octave centres, no rounding (`hear/measure.py:205`). *Gap.* A shared band-table function with 1/3, 1/6, 1/12
  options, exact centres and ISO 266 nominal labels (20, 25, 31.5, 40, 50, 63, 80, 100 … 16 k, 20 k) for display.
- *Build.* `analysis/bands.py: fractional_octave_bands(per_octave, f_lo, f_hi) -> (centres, edges, labels)`. *Test.* Centres equal
  `1000·2^(k/b)` to 1e-9 relative; 1/3-octave nominal labels equal the ISO list; adjacent edges coincide exactly (no gap/overlap).
  S / P2.

**VIS-4. Window-gain correction and the amplitude convention.** (`FFTAudioProcessor.java:31-32`, `:105-107`)
- *What.* Hann window, magnitude divided by `N/2` (the one-sided length) and multiplied by 2.0 = 1/coherent gain, so a bin-centred
  sine reads its **peak amplitude**. The Blackman window the browser uses has coherent gain 0.42 (not 0.5), so the same sine
  reads 0.21, −13.6 dB, in the browser without correction (WAA-1). Noise would need the equivalent-noise-bandwidth correction
  (1.5 bins Hann, ≈ 1.73 bins Blackman) instead.
- *Have.* `hear/measure.py:178` divides by `Σw²`, i.e. a noise-power (PSD) convention; no tone-amplitude convention exists, so tone
  and noise readings can't be compared.
- *Build.* `spectrum.py` carries both scalings as named functions (`tone_scale`, `noise_scale`) and every record field says which
  one it uses. *Test.* Sine → 0 dBFS (tone scale); white noise of known variance → its dBFS (noise scale); both for Hann and
  Blackman. S / P2.

**VIS-5. A, B, C frequency weighting.** (`AmplitudeWeightCalculator.java:22-68`; applied at `FFTAudioProcessor.java:114-116`)
- *What.* The standard analogue-filter formulas: poles at 20.6, 107.7, 737.9, 12194 Hz (A), 20.6 / 158.5 / 12194 (B), 20.6 / 12194
  (C), with normalising offsets +2.00 (A), +0.17 (B), +0.06 (C) dB. Added to each band's dB.
- *Re-derived:* A(100 Hz) = −19.1 dB, A(1 kHz) = 0.0, A(10 kHz) = −2.5, A(20 Hz) = −50.4, matching the published table.
- *Have.* K-weighting for loudness only (`loudness.py`). No weighted spectrum.
- *Use.* A "perceived tonal balance" curve in the analysis view, and a QA metric: weighted spectral difference between source and
  Mix/master to flag a bass build-up that weighted loudness would hide. P2 because a K- or A-weighted balance is a customer-visible
  number we do not have.
- *Build.* `analysis/weighting.py: a_weight_db(f)`, `c_weight_db(f)` (vectorised). *Test.* Reference values above within 0.1 dB at
  20, 50, 100, 1000, 10 000, 20 000 Hz; A(1000) = 0 ± 0.05; monotone rise 20 Hz→2.5 kHz. S / P2.

**VIS-6. dB-to-height mapping with a floor.** (`BarsHeightCalculator.java:28-48`; `AppConfig.java:15-16`, `:22`)
- *What.* `height = (dB + |floor|)/|floor| × maxHeight × gain`, floor −35 dB, minimum bar 2 px: **linear in dB over a 35 dB
  window**, then a gain.
- *We differ in two places:* `waveform.py:quantize` uses `(amp/scale)^0.6` (amplitude gamma) and `peaks.js:10` uses dB over
  **48 dB**. For a −40 dB passage the engine waveform maps to 6 % of full height, the browser one to 17 %. The customer sees
  the order-form lane (browser, dB) and later the analysis waveform (engine, gamma) with different shapes of the same song.
- *Build.* A `scale: "db"` option in `waveform.quantize` (floor −48 dBFS, same as `peaks.js`), make it the default of the PR-5
  record, keep `gamma` for the PNG renderer; the record states which scale it uses. *Test.* Encode the same fixture with both
  implementations (Python and the JS `enc`); values equal ±1/255 at −48, −36, −24, −12, 0 dBFS. S / **P2**.

**VIS-7. Bar ballistics: instant attack, accelerating linear decay.** (`BarsHeightCalculator.java:50-85`; `AppConfig.java:38-39`)
- *What.* A rising bar jumps to its new height; a falling bar drops by `maxHeight/380 ms × Δt` pixels per frame, but the step is
  *ramped*: each frame the permitted step grows by `1/6` of the full step until it reaches it (the "acceleration factor" 6), and
  the ramp resets on any rise. So bars start falling slowly then reach a constant speed (full scale in 380 ms).
- *Flaw, re-derived.* The ramp is counted **per frame**, not per millisecond. Simulating their rule from full height to the 2 px
  floor gives **467 ms at 30 fps, 433 ms at 60 fps, 396 ms at 144 fps**: the look depends on the display.
- *Have.* Release exponentials only in audio limiters (`limiter.py:29-34`, `levels.py`). No visual ballistics.
- *Build.* `site-v3/src/app/wave/ballistics.js`: `step(prev, target, dtMs, state)` with the same shape (instant attack, ramp then
  constant fall) but the ramp as a function of elapsed milliseconds. Python twin for golden frames. *Test.* Node test: simulate
  30/60/120/144 fps for the same step input; time-to-floor identical within one frame period ± 2 ms; attack is instant; `dtMs = 0`
  and a 500 ms stall (background tab) behave (no NaN, no jump below the floor). S / P2.

**VIS-8. "Motion blur" ghost under the falling bar.** (`SpectralView.java:84-99`; `AppConfig.java:42`)
- *What.* Where the new height is lower than the last frame's, a ghost rectangle fills the difference with a gradient from
  transparent to the bar colour at opacity 0.40: a free trail showing where the bar was last frame, needing only the previous
  height, no history buffer.
- *Use.* Cheap polish in the preview shader (one extra mix with the previous column's value). *Test.* Golden-frame comparison for a
  falling bar fixture. S / P3.

**VIS-9. Three temporal smoothers, in the dB domain, with a misnamed "EMA".** (`TimeFilter.java:44-91`; `AppConfig.java:40-41`)
- *What.* Over the last N frames (N = 2 by default): SMA (mean), WMA (linear weights k / (N(N+1)/2), newest heaviest) and "EMA",
  whose weights are `k^k` (1, 4, 27, 256 …), which is not an exponential moving average; the newest frame carries 84 % of the weight
  at N = 3. All act on the **dB** values, i.e. a geometric mean of power, which reads lower than a power average on peaky signals.
- *Also in RTF:* `LowPassFilter` is a per-sample one-pole `y = βx + (1 − β)y_prev` (`AudioUtility.m:125-134`), frame-rate dependent
  unless β is derived from Δt.
- *Build.* One `smooth.py` / `smooth.js` pair: one-pole in the **power** domain with coefficient `1 − exp(−Δt/τ)` and separate
  attack/release τ; the WMA is not needed. *Test.* Step response reaches 63.2 % at t = τ for hop 10 ms and 33 ms alike (± 2 %);
  constant input stays constant; power-domain mean of a 0/−20 dB square wave is −3 dB, not −10 dB. S / P3.

**VIS-10. Producer/consumer decoupling with frame merging and reuse counters.** (`FrequencyBarsFFTService.java:46-68`, `:71-106`)
- *What.* The audio thread publishes frames; if the UI has not consumed the last one, the new frame is **averaged 50/50 with the
  pending one** (so nothing is lost); the UI takes the latest frame once per vsync, or reuses the old one when none is new. It counts
  merged frames per second and "same frame taken" ratio.
- *Use.* Not the averaging (our spectrogram is offline, RTF-1). The **counters** are a good automated QA: in a headless run,
  assert the fraction of repeated and skipped spectrogram frames over 10 s of playback stays under a stated bound.
- *Test.* `site-v3/test` headless: with a fake clock at 60 Hz and a hop of 23.2 ms, the drawn frame index never goes backwards,
  repeats at most 1 frame in a row, skips at most 1. S / P3.

**VIS-11. Frame pacing by subtracting the work time.** (`SpectralAnimator.java:20-34`; `GameLoopTest.java:59-78`)
- *What.* UI updates are driven by vsync (`AnimationTimer`) with an fps counter over 1000 ms; the test loop sleeps
  `1000/fps − work` (clamped at 0), switching 60 → 30 fps at run time.
- *Have, and better for GL:* `live.js:183-188` governor steps the canvas size down on a measured p50/p90 frame time, and
  `visibilitychange` resets the timer. *Gap:* a plain 30 fps cap for the 2-D analysis view on phones (battery). *Build.* a
  timestamp-delta gate in the rAF loop. *Test.* fake rAF at 120 Hz with cap 30: draws every 4th frame ±0; background-tab gap
  does not cause a burst of catch-up draws. S / P3.

**VIS-12. Axis labels and bar geometry rules.** (`FrequencyView.java:27-36`; `SpectralView.java:78`, `:108`)
- *What.* Hz label ≥ 10 000 → "12K" (no decimal), ≥ 1000 → "1.5K" (one decimal), else integer; bar width = `W/N − 2·gap`;
  label font size = barWidth/2.5.
- *Use.* The frequency axis of the analysis view. Prefer ISO nominal labels on 1/3-octave ticks (VIS-3); keep the "K" shortening.
  *Test.* Formatting table test (31.5 → "31", 1000 → "1K" not "1.0K", 1250 → "1.3K", 16000 → "16K"). S / P3.

**VIS-13. Colour by frequency position, and an unused energy-colour idea.** (`FrequencyBarsCreator.java:18-44`, commented line 42; `AppConfig.java:29-33`)
- *What.* HSB hue = `start + i·(range/N)` with start 360, range 360, saturation 100, brightness 95, optionally reversed: the
  bars go once round the colour wheel along the **log-frequency axis**, so each octave gets ≈ 39° (360/9.3 octaves). A commented-out
  line interpolates the bar colour from a base colour by height/max, an unfinished "colour by energy".
- *Have.* Three fixed band colours (`waveform.py:41`), good, but only three states; the browser lane the same.
- *Build (our version, not theirs).* A per-column **spectral-centroid hue**: compute, for each waveform column, the log2-centroid
  of the power in that span (we already compute a global one, `hear/measure.py:214-222`), map `log2(f)` linearly onto hue in a
  perceptually even space (OKLCH, constant lightness) rather than HSB, one extra byte per column (hue index 0..255) in the PR-5
  record; brightness from the existing RMS. It carries more detail than 3 bands (a snare vs a hi-hat vs a synth lead) in the same
  bytes-per-column order of magnitude (+1 byte on 6).
- *Test.* Synthetic columns: sine at 100 Hz, 400 Hz, 1.6 kHz, 6.4 kHz → hue indices equally spaced ± 2 (equal-octave steps);
  same sine at two levels → same hue; silence → flagged, not hued; decode round-trip. Contrast check: all hues keep ≥ 3:1 against
  the page background (site colour tokens). M / **P2**.

---

## D. `tomer8007/real-time-audio-fft` (RTF): 8 findings

Own DSP is `AudioUtility.m` (344 lines), `AudioFile.m` (796), `AudioMixer.m` (306), `Microphone.m` (227) and the Center Cut port
(`Libraries/Center Cut/dsp_centercut.cpp`, 776). `Libraries/TheAmazingAudioEngine` and `TPCircularBuffer` are vendored audio-engine
code; nothing there was mined.

**RTF-1. "An FFT of the future": spectra computed ahead and looked up by position.** (`AudioFile.m:293-306`, `:582-612`; `AudioUtility.m:21-77`; `AudioFile.m:87`)
- *What.* A pull thread reads 4096 samples at a time, FFTs them ahead of playback into a ring (16 chunks of 2048 samples, ≈ 0.74 s),
  and the draw code asks for "the spectrum at play position + delay" by index arithmetic into the ring. The visual never touches the
  live output; sync is positional.
- *What this means for us.* We have the whole file on the server and the Mix is rendered before it is played. So the right shape is
  **a precomputed spectrogram track in the analysis record**, indexed by `audio.currentTime`. Consequences: no `AnalyserNode`, no
  CORS/`MediaElementSource` problem (WAA-6), identical picture on every browser and device, works with any playback method
  (native `<audio>`, HLS, MSE), exact sync, and the visual can be **ahead** of the sound (a look-ahead energy bar is free).
- *Size, arithmetic not measured:* 4 min, hop 1024 at 44.1 kHz (43 fps, 10 336 frames) × 56 bands (1/6-octave, 30 Hz–19 kHz) × 1
  byte = **~580 KB**; 28 bands (1/3-octave) ~290 KB; hop 2048 with lerp at draw ~145 KB (1/3-octave) before gzip. The waveform record
  is ~220 KB for comparison (`waveform.py` docstring).
- *Have.* `hear/measure.spectro` computes such an array in memory; nothing exports it.
- *Build.* `analysis/spectrum.py: build_track(pcm, rate, hop, bands, scale)` → uint8 matrix + header (hop, rate, band edges, dB window, scale name), added to the record as `spectrum` (schema `analysis_record/1`, additive); served by the PR-10 route next to `/waveform`; the page's `ballistics.js` (VIS-7) smooths between columns.
- *Test.* Round-trip: decode(encode(x)) within one quantisation step (dB window / 255) for random spectra; stated size cap for a
  4-min fixture; header fields validate against the JSON Schema; band powers integrate to the clip's mean square ± 0.5 dB (VIS-2).
  M / **P1**.

**RTF-2. Frame grid: chunk 2048, hop 512, index maths.** (`AudioUtility.h:21`; `AudioFile.m:84`; `AudioUtility.m:53-77`; `AudioFile.m:593`)
- *What.* 2048-point frames every 512 samples (75 % overlap, 11.6 ms at 44.1 kHz; an 86 fps spectrogram). For each 2048 new
  samples, four FFTs are made from the joined `[previous chunk | new chunk]` at offsets 512, 1024, 1536, 2048. The lookup index is
  `(frame − offset)/512 × 2048` floats.
- *Observation.* 86 fps is more than any display needs; a **time-based interpolation between two adjacent frames at draw
  time** gives a smooth picture at any refresh rate from a much coarser hop.
- *Build.* Hop as `round(rate/60)` was considered; I prefer a fixed power of two (1024 at 44.1/48 kHz) because it makes the
  window/hop/overlap relation exact for every length in VIS-1, plus linear-in-dB interpolation in the player. *Test.* For a ramp
  fixture, the interpolated value at t is within 1 quantisation step of the analytic value at random t; frame index for
  `currentTime = k·hop/rate + ε` is k. S / **P1** (inside RTF-1).

**RTF-3. A hand-tuned visual delay of 0.1345 s.** (`AudioFile.m:83`, `:573-575`; `AudioFile.m:69-72`)
- *What.* `timeDelay = 0.1345` s (5 931 samples at 44.1 kHz) is added to the "currently playing frame" before the lookup, and the
  audio controller runs with the hardware buffer at 512/44100 s (11.6 ms), measurement mode and automatic latency management. The
  constant was tuned by eye for one device; its sign convention is in the lookup (position + delay).
- *Lesson.* No constant is right across devices, and Bluetooth adds 100–300 ms. In a browser the data is available:
  `AudioContext.outputLatency`, `baseLatency` and `getOutputTimestamp()`. Our player draws the column for
  `currentTime − outputLatency` (the sound the listener hears now), adds a user-independent safe fallback of 0, and exposes the
  value in the debug overlay (`world/debug.js` is the existing place).
- *Test.* Logic tests with a fake context (as WAA-10), including a context that reports `outputLatency = 0` or `undefined`; the
  Python golden-frame generator takes a latency argument so the same frames can be checked. S / **P1** (a waveform cursor that is
  ~150 ms off looks broken).

**RTF-4. The FFT routine as a catalogue of pitfalls, turned into our spectrum test oracle.** (`AudioUtility.m:198-244`, `:115-118`)
- *What.* Hann window from the platform library, samples packed pairwise into a split-complex buffer, in-place forward real FFT,
  magnitude loop. Four things to avoid: (1) the packed real-FFT layout stores DC in `realp[0]` and Nyquist in `imagp[0]`, so
  "magnitude of bin 0" mixes the two; (2) the magnitude loop runs over `numSamples` entries of arrays that hold `numSamples/2`
  (a read past the end; only the first half of the result is meaningful); (3) the platform FFT's output is scaled by 2 relative to
  the textbook DFT and the code does not normalise (the README tells users to halve heights); (4) `MagnitudeToDb` is `20·log10(m)`
  with no floor, so a silent bin is −∞.
- *Use.* Cheap, high-value tests for our `spectrum.py`: compare against `numpy.fft.rfft` on random input for bins 0 and N/2;
  silence returns a stated floor (we use −120 dBFS, `loudness.db` uses 1e-12); Parseval within 1e-6; scalloping loss of a
  half-bin sine ≤ 1.42 dB for Hann, ≤ 1.10 dB for Blackman. S / P2.

**RTF-5. Center Cut: a spectral centre extractor.** (`Libraries/Center Cut/dsp_centercut.cpp:28-31`, `:333-340`, `:378-470`; wrapper `AudioUtility.m:246-269`)
- *What.* STFT, window 8192, 4× overlap (hop 2048), pre-window = raised cosine (power 1) and post-window = raised cosine (power
  2), chosen so the overlapped sum is constant. Per bin: `L`, `R` as complex numbers, `sum = L + R`, `diff = L − R`,
  `alpha = 0.5 − 0.5·|diff|/|sum|`, centre = `sum × alpha`. Equal L and R give alpha 0.5 (centre = the common signal); opposite
  phase gives alpha 0; the code does **not** clamp alpha, so `|diff| > |sum|` makes it negative. An option sends everything below
  200 Hz (`round(200/(sr/8192))` bins) to the sides. The sides are `input − centre`. On a phone this cost ~36 ms per 2048 samples
  (comment, `AudioFile.m:362`).
- *Why it matters to us.* Our stems come from a neural separator; its quality is judged today by a score (7.4–8.9 of 10 in
  HANDOVER). A cheap, **independent** centre estimate gives a label-free consistency check of the kind the analysis spec wants
  (decision 7): the vocal stem's energy over time should correlate with the centre channel's energy in vocal-active bars; a clean
  Mix should leave less centre energy in the vocal band than the explicit one at the cut spans (PR-9's residual check, a second
  witness next to re-transcription). It is also a mono-compatibility witness.
- *Have.* `hear/measure.stereo` (side/mid, correlation) as single numbers; no centre extraction.
- *Build.* `analysis/centre.py: centre_extract(stereo, rate, win=8192, overlap=4, bass_to_sides_hz=200, clamp=True)` (my own
  implementation, alpha clamped to [0, 0.5], the same window family, perfect-reconstruction test) and a QA helper
  `centre_vs_vocal_corr(centre, vocal_stem, bars)`.
- *Test.* Synthetic: a mono sine plus an anti-phase sine → centre keeps the mono one (error ≤ −30 dB); centre + side reconstruct the
  input within 1e-5; hard-left source → centre ≈ 0; energy conservation. Consistency check on the 10 PR-8 songs reports a
  correlation (free CPU), stated as agreement of two methods, not as separation quality. M / P2.

**RTF-6. Mixing spectra, and a fade shape.** (`AudioMixer.m:27`, `:115-125`, `:262-285`)
- *What.* To show two sources at once the mixer **adds their magnitude spectra** scaled by each channel's volume. Volumes fade
  over 0.3 s on a parabola `v(t) = 2/T·10/11·t − 9/(11 T²)·t²` (fade-in), whose values at 0, 0.05, …, 0.3 s are 0, 0.28, 0.52, 0.71,
  0.85, 0.95, 1.0 (re-derived): a quick start and a gentle end; fade-out is its mirror.
- *Verdict.* Adding magnitudes is right only for fully correlated signals; for different songs powers add
  (`sqrt(gA²|A|² + gB²|B|²)`). We do not need it: the Mix is rendered, so analyse the **rendered** mix, never sum decks. The
  fade shape is not better than our `cos` fades (`mix/plan.py:61-68`). **Not adopted.**
- *What we can use as a QA check:* across each transition, the rendered Mix's band-power sum should follow the planned
  crossfade gains: equal-power curves keep total power constant ± 1.0 dB, detectable from the spectrogram track (RTF-1).
  *Test.* Synthetic two-tone crossfade through our `mix.plan` fades; measured power deviation ≤ stated limit; the same check
  catches a deliberately wrong (linear on uncorrelated signals) fade by a dip > 2.5 dB. S / P3.

**RTF-7. Reverb tail when playback pauses.** (`AudioFile.m:81`, `:104-111`, `:126-127`, `:453-483`; decay `:108`)
- *What.* A stop or pause turns on a system reverb (decay 3.5 s) so the sound dies away instead of cutting off; the wet amount is
  `(1 − RMS of the last 4096 samples) × 8`, or 20 when that RMS is below 0.1 (units: percent), scaled by a wet factor.
- *Use.* A preview-player nicety: on pause or stop in the Mix/Intros preview, a short reverb/fade tail avoids a click and feels
  finished. Needs `ConvolverNode` (a generated impulse). *Test.* Headless: after pause the output (via an analyser tap) decays
  below −60 dB within 3.5 s and no sample step exceeds a limit at the pause instant. S / P3.

**RTF-8. Back-pressure and progressive analysis.** (`AudioFile.m:87`, `:301`, `:350-360`; `AudioUtility.m:285-299`)
- *What.* The reader refuses to produce more future data than the ring holds ("too much future data, wait for the playing
  point"), and `canAddToStream` checks both the sample ring and the FFT ring before writing.
- *Use.* Our master is rendered in chunks (`mix/buffer.py: stream_master_limit`). The spectrogram builder can run on the same
  chunk stream and append columns, so the analysis view can show the **first part of a Mix before the render finishes** (and the
  QA checks can fail early). *Test.* Chunked and whole-file spectrograms equal within quantisation for a 30 s fixture with chunk
  boundaries at awkward sample counts (the frame crossing a boundary uses the carried tail). M / P3.

(The microphone path, the audio-engine library and the buffer reads in `Microphone.m` were read and not mined: we have no live
input. Mono input duplicated to both channels at `Microphone.m:110-113` is the same convention `hear` already uses.)

---

## E. Top 5 to build first

Chosen by customer impact first (waveform and analysis view the customer sees), then by how much they unlock.

1. **Calibrated band-spectrogram builder** (VIS-2, VIS-3, VIS-4; with VIS-1 as a later upgrade). `analysis/spectrum.py` +
   `analysis/bands.py`: exact fractional-octave centres, a bins→bands weight matrix with partial-bin overlap, Parseval-calibrated tone
   and noise scalings, tests on sine/white/pink. Everything else on the list reads from this, and it fixes the +11 dB tone
   over-count I found in their method before we repeat it. **Goes in:** the `analysis/` package of the analysis spec (PR-1
   creates it; owner file `spectrum.py`), tests in `tests/test_lean_spectrum_bands.py`. **M, P1.**
2. **Spectrogram track in the analysis record, indexed by playhead** (RTF-1, RTF-2). Ship `spectrum` as an additive field of
   `analysis_record/1`, one byte per band per hop-1024 frame, served beside `/waveform` by the PR-10 route; the page interpolates
   in time. Removes the live-analyser, CORS and device-variation risks. **Goes in:** record assembler + schema (PR-1/PR-10),
   `site-v3` player. **M, P1.**
3. **Data-texture waveform and spectrum renderer without three.js** (GLA-1, GLA-2, GLA-3, GLA-5). One 2-D `RGBA8` texture holding
   the PR-5 bytes, `texelFetch` + manual lerp, full-screen triangle, zoom/pan as uniforms, size budget test, golden-render test
   against a Python reference. **Goes in:** `site-v3/src/app/wave/wavegl.js` (new), tests in `site-v3/test/`. **M, P1.**
4. **Playhead alignment and stream guards** (RTF-3, WAA-10, WAA-6, WAA-7). Draw the column for `currentTime − outputLatency`,
   resume the context on the first gesture, CORS/Range header test on the audio route, silent-analyser fallback. **Goes in:**
   the future player module in `site-v3/src/app/` and the audio route test in the PR-10 API tests. **S, P1.**
5. **One waveform look: dB scale and spectral-centroid colour** (VIS-6, VIS-13). Same dB window in `waveform.quantize` and
   `peaks.js` (tests on both), plus one hue byte per column from the log-frequency centroid in an even colour space. **Goes in:**
   `waveform.py` (PR-5 owns it), `site-v3/src/app/world/peaks.js`, tests `tests/test_lean_waveform.py` and a site test. **M, P2.**

Runner-ups, in order: RTF-5 (centre-extraction consistency check for stems and clean-edit residual), VIS-7 (frame-rate-independent
ballistics), VIS-5 (A-weighted tonal balance), WAA-1 (browser analyser mirror, only if a live analyser is kept).

## F. Limits of this note

- All four repositories are read, not run. Numbers marked "re-derived" come from my own numpy re-implementation of the formulas
  (`scratchpad`, not committed); one of them (the +11.3 dB tone over-count) used linear instead of Akima interpolation.
- Web Audio defaults (Blackman 0.16, −100/−30 dB, τ 0.8, byte mapping) are from the specification as I know it, not from the
  repositories, and the smoothing-per-call behaviour is a belief to be confirmed by the headless tests proposed above.
- I did not check licences (the owner's instruction); no code was copied, every proposal is our own implementation.
- Priorities are by my reading of customer impact. Nothing here is "implemented", "measured on these songs" or "listening
  accepted"; every test named is a proposal.
- Found on the way, outside this note's scope: the brief says masters go to −6 dBTP, while `levels.py:20-21`
  (`SONG_PEAK_DBTP`, `MASTER_CEILING_DBTP`) and `cli.py:262-264,674-701` use **−3 dBTP**. Worth one line from the coordinator
  on which is current.
