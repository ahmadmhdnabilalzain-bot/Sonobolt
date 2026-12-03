# Deep dive: waveform-playlist (browser waveform, playback, markers)

Date: 3 Dec 2026. Branch `claude/deep-waveform-playlist-20261203`. Part of the owner's request for deep reads of the repositories he named (licences do not matter; we write our own code, nothing here is copied).

**Repository read:** https://github.com/naomiaro/waveform-playlist, shallow clone of the default branch, source read, nothing run. Paths below are relative to `packages/` in that repo. The repo is a TypeScript monorepo: `webaudio-peaks` (peak extraction), `core` (types, peak and tick maths, annotation maths), `dawcore` (Lit web components: editor, waveform, ruler, playhead), `browser` (React providers: `WebAudioProvider`, `MediaElementProvider`), `media-element-playout` (single-track `<audio>` playback), `transport` (scheduler, clock), `engine`, `annotations`, `spectrogram`, `worklets` (meter).

**Our side checked first:** `src/djai/lean/waveform.py` (server three-band data and JSON export), `site-v3/src/app/world/peaks.js` and `lanes.js` (upload-time peaks and the Lock lanes), `site-v3/src/app/create.js:393` (finished mix is a plain `<audio controls preload="none" src=...>`), `src/djai/lean/web/routes/mixes.py:92-115` (mix served by `FileResponse`, which honours Range), `docs/USER-REQUIREMENTS-LEDGER.md` DJAI-334/335 (stream-only, no DRM, must keep playing minimised or locked), and the analysis plan PR-5 (waveform) to PR-10 (customer API and view) in `docs/analysis/ANALYSIS-SPEC.md` on `claude/analysis-spec-20261203`.

## 0. What the repo is, in one paragraph, and what it is not

It is a DAW-style multitrack editor. Its strong parts for us are the **view maths** (chunked canvases, peak aggregation, zoom anchoring, ruler ticks, annotation lookups), the **time and latency handling** (audible time, single animation loop, hidden-tab fallback), and one **architectural idea**: `MediaElementProvider` plays an `<audio>` element and draws from a **pre-computed peaks file**, so the waveform needs no decoding of the audio. That is exactly the shape stream-only needs.

Its weak or absent parts for us, stated plainly so nobody expects more:

- **No MSE, no HLS, no Media Session.** A search of `packages/`, `website/` and `examples/` for `MediaSource`, `hls.js`, `.m3u8` and `mediaSession` finds nothing. The repo has no stream-protection technique. Section 3 says what we do instead, from our own judgement, not from their code.
- **Peaks are min/max of the whole mix, one colour.** Their peak format has no frequency bands. Our server data (`waveform.py`) is already richer (three bands, RMS and peak). So for the *data*, ours is better; for the *view and playback*, theirs gives us a lot.
- Its Web Audio path (Tone.js) decodes whole files into memory. We must not copy that path: it needs the whole file in the browser, which is what stream-only avoids.

## 1. What we already have (do not rebuild)

| Area | Ours | File |
|---|---|---|
| Three-band waveform data, zero-phase Butterworth (4th order, 150 and 2500 Hz), RMS and peak per band, computed from samples at each zoom level | yes | `waveform.py` `split_bands`, `compute_waveform` |
| Compact export: 6 uint8 per column, one track-wide scale, gamma 0.6, base64, beats, bars, phrases, cues in seconds | yes | `waveform.py` `quantize`, `to_json` |
| Levels: `overview` 1200 columns, `detail` 150 columns per second (6.7 ms), extra named levels | yes | `waveform.py` `compute_waveform` |
| PNG render | yes | `waveform.py` `render_png` |
| Browser peaks of the customer's *own upload* (decoded at 11 kHz, 40 columns per second, three bands by one-pole split, time-sliced 3 ms) | yes | `site-v3/src/app/world/peaks.js` |
| GPU lane drawing of those peaks (1024 columns per lane texture) | yes | `site-v3/src/app/world/lanes.js` |
| Mix download and inline route with Range support | yes | `web/routes/mixes.py:92-115` |

**Not present:** any customer player with a waveform, zoom, scrub, section strip, beat grid overlay, lyric strip, Media Session, hidden-tab handling, binary peaks, a peak pyramid for intermediate zoom, stream hardening. Those are what the findings below fill.

## 2. Findings

Priority is customer impact (P1 first-release player, P2 soon after, P3 later or internal). Effort: S under a day, M a few days, L about a week or more. "Test" is automated only (owner verifies nothing). All proposed new browser code goes under `site-v3/src/app/player/` (new folder, ES modules, node `--test` like `site-v3/test/*.test.mjs`); new server code under `src/djai/lean/` and `src/djai/lean/web/`.

### F1. Audio element plus pre-computed peaks: the waveform never decodes the audio

- **Where:** `browser/src/MediaElementProvider.tsx:169-176, 296-303, 346-376`; `media-element-playout/src/MediaElementTrack.ts:14-46` (`peaks?` is optional "for scrubber-only players"), `:584` (`duration` is `audio.duration || peaks.duration || 0`).
- **What it does:** the provider takes a track `{source: url, waveformData}`. The drawn zoom is `max(requested spp, data's own spp)` (`:300-303`). Peaks are extracted from the data during render, so the waveform paints on first frame before the audio has loaded. Duration comes from the audio element once metadata is there, else from the peaks.
- **Ours:** no customer player yet; the mix page is a bare `<audio controls>` (`create.js:393`). Our data is richer (F2), so theirs is better only as a *pattern*.
- **Gap:** the whole player: audio element for sound, our analysis record for picture, duration from `duration_s`.
- **Build:** `site-v3/src/app/player/player.js`: `createPlayer({src, record})` owns one `<audio>`, reads `record.levels`, `record.duration_s`, beats, sections. The picture never touches the audio bytes. Duration fallback matters more for us than for them: a segmented or still-buffering stream reports `Infinity` or `NaN` until known.
- **Test:** node test with a fake audio element: duration NaN gives `record.duration_s`; waveform model is built with zero audio fetches (assert the fake `src` setter was not read for data).
- **Effort:** M. **Priority:** P1.

### F2. Peak file as a small binary container, int8 or int16 min/max, plus JSON

- **Where:** `dawcore/src/workers/peaksWorker.ts:49-75` (24-byte header: version 2, flag for 8-bit, sample rate, scale, length, channels; then interleaved min,max per column), `:67` (int8 range ±127 or int16 ±32767), `webaudio-peaks/src/index.ts:26-30` (asymmetric scale: negatives times 2^(b-1), positives times 2^(b-1)−1, so full scale never overflows), `dawcore/src/interactions/peaks-loader.ts:11-32` (`.dat` binary or `.json`, chosen by path suffix).
- **What it does:** the file is a few bytes per column and is decoded without parsing text. The header carries the scale (samples per pixel) so the client knows the finest zoom it can draw.
- **Ours:** `to_json` writes base64 inside JSON: 4/3 size overhead plus parse cost; six bytes per column; amplitude is *unsigned envelope* (RMS and peak per band), not signed min/max. About 220 kB for 4 min at 150 columns per second (module doc). Gamma 0.6 and the track-wide scale are baked into the bytes (`quantize`), and the record stores both so the client can invert.
- **Gap:** a binary delivery format (about 165 kB instead of about 220 kB for the same columns, and `Uint8Array` straight from `fetch().arrayBuffer()` with no base64 decode). Their signed min/max is not needed for the three-band envelope; keep ours. Take the **header-first, scale-in-header** idea and the **asymmetric quantiser** only if we ever add a signed sample-level level.
- **Build:** `waveform.py`: add `to_binary(wf)` writing a small header (magic, version, rate, band order, per level cols and cols-per-second, scale, gamma) then raw uint8 columns; route `GET /api/jobs/{id}/tracks/{n}/waveform` serves it (PR-10 already names "binary/compact JSON"). Keep `to_json` for tests and the PNG path.
- **Test:** round trip `to_binary` then decode equals `quantize` byte for byte; size equals header + 6 × columns; decode in a node test equals the Python output on a golden vector committed as a few hundred bytes.
- **Effort:** S to M. **Priority:** P2 (fold into PR-5).

### F3. One base level, coarser zoom by merging (a pyramid), never regenerate

- **Where:** `dawcore/src/workers/peakPipeline.ts:25` (base scale 128 samples per pixel), `:120-134` (`_clampScale`: a request finer than the base is clamped), `:12` ("resample only works to coarser scales"); `waveformDataUtils.ts:12-50` (slice then resample by index ratio: `targetStart = floor(offset / spp)`, `ratio = spp / sourceScale`, source range `floor(targetStart × ratio)` to `ceil(targetEnd × ratio)`).
- **What it does:** peaks are made once at the finest scale, then any coarser zoom is made by merging neighbouring columns (min of mins, max of maxes). Zoom changes cost almost nothing (their comment: "near-instant").
- **Ours:** server computes each level from samples (right and exact), but we ship only two (`overview` 1200 columns, `detail` 150 per second). Nothing between them, so a zoomed-out 6-minute track at 1000 px wide would get a 1200-column overview (fine) while a mid-zoom has to downsample 54 000 detail columns per redraw.
- **Gap:** client-side pyramid from `detail`. For our bands: peak merges by `max`; RMS merges by root-mean-square of the merged columns (exact when columns have equal length, which `_starts_for` makes true to within one sample). So the pyramid is exact up to quantisation, and we do not need to ship extra levels.
- **Build:** `site-v3/src/app/player/pyramid.js`: `mergeLevel(cols, factor)` and `levelFor(pxPerSecond)` (pick the coarsest level whose column is still ≤ 1 px, then merge only the remainder); cache by factor.
- **Test:** property test in node: merging detail by k equals a reference computed from the raw per-column floats within one quantisation step (1/255 of the scale, after gamma inverse); `levelFor` never picks a level finer than the data.
- **Effort:** M. **Priority:** P1.

### F4. Zoom floor: never ask for finer than the data

- **Where:** `dawcore/src/elements/daw-editor.ts:292-345` (setter clamps; `_raiseZoomFloor` re-clamps the live zoom; "half and quarter width, misaligned against ruler and playhead" is the bug they hit), `:1515-1520` (floor feeds `_renderSpp`), `browser/src/MediaElementProvider.tsx:297-303`, `browser/src/hooks/useZoomControls.ts:5` (steps 256, 512, 1024, 2048, 4096, 8192).
- **Ours:** none (no zoom view).
- **Gap:** with `detail` at 150 columns per second the finest honest zoom is one column per pixel, about 150 px per second; going finer means drawing interpolated or repeated columns. State it and clamp.
- **Build:** in `player/zoom.js`: `minSecondsPerPixel = 1 / cols_per_s_of_finest_level`; discrete zoom steps (their approach: ×2 steps) derived from it; when PR-5 raises `detail` (150 to 300 per second) the floor follows the record, not a constant.
- **Test:** zoom setter clamps; a record with 300 columns per second allows twice the zoom of one with 150; ruler and waveform widths agree at every step (both computed from the same `pxPerSecond`).
- **Effort:** S. **Priority:** P2.

### F5. Canvas chunking at 1000 px with viewport virtualisation

- **Where:** `dawcore/src/elements/daw-waveform.ts:27` (`MAX_CANVAS_WIDTH = 1000`), `:394-414` (one canvas per chunk, absolutely positioned at `i × 1000`), `utils/viewport.ts:10-27` (`getVisibleChunkIndices`), `controllers/viewport-controller.ts:6-7, 102-117` (overscan 1.5 × viewport width each side; recompute only when the scroll moved ≥ 100 px).
- **What it does:** a long track at fine zoom is tens of thousands of pixels wide; browsers cap canvas size and memory. They mount only chunks within `[scrollLeft − 1.5·W, scrollLeft + W + 1.5·W]`, and update the visible set only after a 100 px scroll so scrolling does not re-render every frame. Chunk widths are `min(1000, remaining)`.
- **Ours:** `lanes.js` is WebGL with a fixed 1024-column texture per lane (not zoomable). Nothing for a scrollable zoomed waveform.
- **Gap:** a zoomable, scrollable view that stays light for a 10-minute mix at 150 px per second (90 000 px).
- **Build:** `player/view.js` with a pure `visibleChunks(total, chunkW, visStart, visEnd, origin)` (same arithmetic, our code) and a 100 px scroll threshold. Draw per chunk with the F6 aggregator.
- **Test:** pure-function tests (empty, one chunk, boundaries at exactly the chunk edge, overscan, `total` not a multiple of 1000); a count test that a 90 000 px track at any scroll mounts at most `ceil(4 × W / 1000) + 1` chunks.
- **Effort:** M. **Priority:** P1.

### F6. Per-pixel aggregation of columns, then draw (min of mins, max of maxes), bar width and gap

- **Where:** `dawcore/src/utils/peak-rendering.ts:42-65` (`aggregatePeaks`), `:105-125` (`calculateBarRects`: rectangle from `halfHeight − max` height `max + min`), `:139-145` (rounded caps through `roundRect`, with a fallback to `rect` on Safari before 16.4 and Firefox before 112), `:159-165` (first bar that can touch a chunk: `floor((canvasStart − barWidth + step) / step) × step`), `daw-waveform.ts:235-299` (`_drawChunk`: bars batched into one path, one `fill`).
- **What it does:** when more than one data column falls in a pixel, take the extreme; a bar is `barWidth` wide every `barWidth + barGap` pixels; chunk borders are handled by computing the first bar that reaches into the chunk, so a bar straddling a border is drawn on both canvases.
- **Ours:** `lanes.js` samples a texture in a shader. `render_png` is matplotlib (`waveform.py:111`). No canvas aggregator for scrolled or zoomed views.
- **Build:** `player/aggregate.js`: for each pixel column, `peak = max(peak over columns)`, `rms = sqrt(mean(rms² over columns))`, per band; then draw three stacked bands back to front (high, mid, low) with the RMS body and peak tips (the module doc of `waveform.py` already says this is the intended look). Handle the chunk-border bar exactly as they do. Our three-band drawing replaces their single fill.
- **Test:** aggregated pixel equals a brute-force reference; a bar at a chunk border is drawn once on each side with no one-pixel gap (compare two adjacent chunk buffers via a node canvas stub); `roundRect` absent falls back without throwing.
- **Effort:** M. **Priority:** P1.

### F7. Device pixel ratio: round, then scale by the real ratio of the bitmap

- **Where:** `dawcore/src/utils/canvas-pixels.ts:10-26` (`canvasPixels = round(css × dpr)`; `scaleToCanvas` scales by `canvas.width / cssWidth`, not by `dpr`), `controllers/device-pixel-ratio-controller.ts` (redraw when the ratio changes), `daw-waveform.ts:253-262` (clear and clip to whole device pixels at fractional ratios).
- **What it does:** at ratios like 1.25 a 1-px chunk is 1.25 device pixels, and the browser truncates `canvas.width`; scaling by `dpr` left the last column half-drawn (their issue #998). They scale by the *actual* bitmap ratio and clear whole device pixels.
- **Ours:** none for canvases.
- **Build:** copy the idea into `player/canvas.js`: `bitmapSize(css, dpr)` and `scaleToBitmap`; a `matchMedia('(resolution: Ndppx)')` listener to redraw on a monitor change (laptop dragged to an external screen, browser zoom).
- **Test:** for dpr in {1, 1.25, 1.5, 2, 2.625}, drawn width in device pixels equals `canvas.width` with no unfilled last column (node canvas stub records the transform).
- **Effort:** S. **Priority:** P2.

### F8. Display-only gain with clamp on both sides

- **Where:** `peak-rendering.ts:80-92` (`scalePeakByGain`: multiply by `|gain|`, clamp **both** min and max to ±1; returns the same object at unity so the hot loop allocates nothing).
- **Why it matters:** zoomed in on low-frequency content a bar's min can be positive; clamping only the max lets min leave the channel.
- **Ours:** gamma 0.6 and the scale are baked at export (`waveform.py quantize`). Records keep `gamma` and `scale`, so the client can invert, but there is no "view gain".
- **Build:** a view-only `gain` (and a "normalise view" toggle) in `aggregate.js`; applied to decoded linear values, clamped to [0, 1] per band. For our unsigned envelope only the max side exists, but keep the clamp for the signed level if one is added.
- **Test:** gain 1 returns the input object; gain 2 clamps at 1; negative gain scales by magnitude; NaN gain ignored.
- **Effort:** S. **Priority:** P3.

### F9. Playhead shows what the listener hears: engine time minus output latency and lookahead

- **Where:** `engine/src/EditorEngine.ts:491-504` (`getAudibleTime`: while playing, `currentTime − outputLatency − lookAhead`; held at the play start until `raw ≥ start + latency`, so the cursor never jumps backward; while stopped, the raw position), `core/src/utils/latency.ts:12-21` (`audibleLatencySamples = floor((outputLatency + lookAhead) × rate)`, 0 for non-finite or non-positive input), `dawcore/src/elements/daw-editor.ts:5262-5320` (resting playhead shows the commanded position, not the compensated one).
- **Ours:** none. For an `<audio>` element, `currentTime` already follows playback closely; the extra delay is the output path (Bluetooth can add 100-250 ms; Chrome exposes `AudioContext.outputLatency`, and only for a context).
- **Gap:** small for wired output, visible on Bluetooth. Only worth doing if the element is routed through an `AudioContext` (F1, F21), because only then is `outputLatency` known.
- **Build:** `player/clock.js`: `audibleTime({t, playing, startPos, outputLatency})` with the same hold-at-start rule; never feed it back into seek or resume (their comment, `:487-489`).
- **Test:** table of cases (stopped, playing before the latency elapsed, after, latency NaN); seek never receives a compensated value.
- **Effort:** S. **Priority:** P2.

### F10. One animation loop; playhead by `translate3d`; one time event; hidden-tab fallback

- **Where:** `dawcore/src/controllers/playback-animation-controller.ts:47-94` (one loop reads the time once per frame, moves the playhead, dispatches `daw-timeupdate`; "never add a second rAF loop"; a settle event on stop, deduplicated by last dispatched time), `elements/daw-playhead.ts:35-42` (`transform: translate3d(px,0,0)`, `will-change: transform`, no layout), `browser/src/MediaElementProvider.tsx:488-497` (media `timeupdate`, about 4 per second, keeps running when the tab is hidden and animation frames are not; it also ends a bounded play up to 0.25 s late), `transport/src/core/timer.ts:5-7, 22, 27` (scheduling uses a **Worker timer** because main-thread timers are throttled in hidden tabs, 25 ms interval).
- **Why it matters for us:** DJAI-334 says playback must continue minimised or locked, "the same way Spotify works". Audio itself keeps playing in an `<audio>` element; what breaks is everything driven by `requestAnimationFrame` (progress, "next track" logic, section highlight, ending a bounded preview).
- **Ours:** none.
- **Build:** `player/loop.js`: `rAF` loop while visible, `timeupdate` (4 Hz) as the only driver while `document.hidden`; end-of-track and queue advance run from `ended` and `timeupdate`, never from `rAF` alone. Playhead as a transformed element, not a re-drawn canvas.
- **Test:** fake clock and fake document: with `hidden = true` no `rAF` is requested yet the position state still advances through `timeupdate` and `ended` fires the next-track callback; stop dispatches exactly one settle event even if called twice.
- **Effort:** M. **Priority:** P1.

### F11. Start generation counter: a pause that arrives while a start is waiting must win

- **Where:** `media-element-playout/src/MediaElementTrack.ts:100-104, 270-308` (every `play/pause/stop/load/dispose` bumps `_startGeneration`; a start that is waiting for `AudioContext.resume()` checks the number and does nothing if another call arrived), `:281` (an `AbortError` from `play()` caused by a newer `pause()` is not an error), `:239-247` (media that is at its end plays from the start again).
- **Ours:** none.
- **Why it matters:** the first tap on iOS and Chrome often has to resume a suspended context; a quick tap on Pause must not be followed by sound. Same for `AbortError`: reporting it as a failure ends the play that replaced it.
- **Build:** the same counter pattern in `player.js`, plus an `autoplay refused` event (their `playrejected`, `:77`) so the UI shows "tap to play" instead of an error.
- **Test:** fake audio whose `play()` resolves late: play then pause before it resolves means no `playing` state; `AbortError` is swallowed, `NotAllowedError` surfaces as `playrejected`.
- **Effort:** S. **Priority:** P2.

### F12. Zoom keeps the point under the pointer fixed

- **Where:** `browser/src/providerInternals/zoomAnchor.ts:9-22` (new scroll = `round((scrollLeft + anchorX) × oldSpp / newSpp − anchorX)`, never below 0), `:57-101` (anchor order: hovering pointer, else a range selection's centre (or the centre of its visible part), else the cursor if on screen, else the view centre; "the maintainer's choice, after Audacity's"), `:123-131` (use the recorded scroll when the browser already clamped it after a zoom-out).
- **Ours:** none.
- **Build:** `player/zoom.js` `anchoredScrollLeft(...)` and `zoomAnchorX(...)` as pure functions. Our anchor order: pointer, then the playhead if on screen, then the current section's centre, then view centre (we have no range selections in the first release).
- **Test:** zoom in then out at the same anchor returns to the same scroll within 1 px; anchor at the right edge never scrolls past the content.
- **Effort:** S. **Priority:** P2.

### F13. Time ruler: spp bands choose the tick spacing; ticks counted in integer milliseconds

- **Where:** `dawcore/src/utils/smart-scale.ts:3-20` (band table: below 700 spp marker 1000 ms, big 500, small 100; below 1500: 2000/1000/200; below 2500: 2000/1000/500; below 5000: 5000/1000/500; below 10000: 10000/5000/1000; below 12000: 15000/5000/1000; else 30000/10000/5000), `:53-79` (each tick's pixel is `floor(counter × rate / (1000 × spp))` from an **integer** millisecond counter in one division, because `(counter/1000) × pxPerSec` rounded twice and put some ticks one pixel early; loop ends one step past the duration), `:45-48` (non-finite width means an empty ruler, avoiding an endless loop).
- **Ours:** none.
- **Build:** `player/ruler.js`: same idea with our own table keyed by seconds-per-pixel and tick label formatting `m:ss`; `bars` from the record when the grid is on.
- **Test:** tick pixels equal a high-precision reference at 44.1 and 48 kHz and at 1.7 s per pixel; no tick set twice on the same pixel; duration 0, NaN, Infinity give an empty ruler and return.
- **Effort:** S. **Priority:** P2.

### F14. Beat and bar grid with density rules (3 tiers, 8 px minimum, 60 px label minimum)

- **Where:** `core/src/utils/musicalTicks.ts:104-108` (`MIN_PIXELS_PER_UNIT = 8`, `MIN_PIXELS_PER_LABEL = 60`), `:111-157` (choose the coarsest unit that is still ≥ 8 px: sixteenth, eighth, quarter, half bar, bar, then multiples of bars), `:282` (beat labels only if a beat is ≥ 60 px wide), `:76-80` (tier `major` = bar, `minor` = beat, `minorMinor` = subdivision; global bar index for alternate bar shading), `:234, 367, 409` (subdivisions never cross a bar line or a meter change).
- **Ours:** `to_json` ships `beats`, `bars`, `phrases`, `cues` in seconds (`waveform.py:67-92`), and PR-2 adds `tempo_map` and grid `mode`. No drawing rule.
- **Gap:** without a density rule a 128 BPM track zoomed out draws 2000 beat lines into 1000 px, which is grey noise.
- **Build:** `player/grid.js`: `gridLines(beats, bars, downbeats, pxPerSecond)` returns tiers by the 8 px and 60 px rules; phrase boundaries (our `phrases`) as a fourth, heavier tier; bar numbers only when a bar is ≥ 60 px. Works for static and dynamic grids because it consumes beat *times*, not a BPM.
- **Test:** at every zoom step the closest two drawn lines are ≥ 8 px apart; downbeat lines are always a subset of drawn bars; a tempo change inside the track keeps lines on the recorded beat times.
- **Effort:** S to M. **Priority:** P1 (part of the PR-5 to PR-10 view).

### F15. Beat-linear view for tempo-varying tracks: per-segment peaks-per-pixel

- **Where:** `dawcore/src/elements/daw-waveform.ts:15-25` (`WaveformSegment`: peak range and pixel range), `:316-375` (`_drawSegments`: each segment has its own `peaksPerPixel = (peakEnd − peakStart) / (pixelEnd − pixelStart)`, so audio recorded at a different tempo is stretched to fit a beat grid), `daw-editor.ts` `_timeToPixels` (beats mode uses `secondsToTicks / ticksPerPixel`; callbacks `secondsToTicks` and `ticksToSeconds` give variable tempo), `core/src/annotations` tick-based positions (`startTick`, `endTick` authoritative; seconds derived).
- **What it does:** in "beats" scale the x axis is musical time: each bar is the same width, and the waveform between two beats is stretched or squeezed to that width.
- **Ours:** PR-2 gives `tempo_map` (piecewise) and beats; the mixer already warps tempo (`mix/`, `stretch.py`). No view that shows a *dynamic-BPM* track on an even grid.
- **Gap:** on a dynamic track (live drummer), a seconds axis makes bars different widths; a beat-linear axis shows the song as the DJ thinks of it and makes the grid straight.
- **Build:** `player/segments.js`: build segments from consecutive beats (`peakStart = beat_i`, `peakEnd = beat_{i+1}` in column units, `pixelStart = i × w`), draw with the F6 aggregator per segment; toggle "time / beats" shown only when `beat_grid.mode == "dynamic"`. Seeking converts pixel to seconds through the same segment table (binary search).
- **Test:** pixel-to-seconds then back is the identity at every beat; the segment table covers the whole duration with no gap and no overlap; at a constant tempo both axes are the same picture.
- **Effort:** M. **Priority:** P2 (P1 if dynamic tracks are common in orders).

### F16. Section lookup per frame: last-hit cache, then binary search

- **Where:** `browser/src/utils/annotationLookup.ts:33-40` (`isOrdered`: every range ends at or before the next starts, NaN falls back to the linear scan), `:56-81` (`atTime`: try the last hit, then binary search on `[start, end)`, NaN time returns nothing), `:83-89` (`byId` caches one hit; a miss is not cached).
- **Ours:** PR-6 yields one ordered `sections` list. Nothing consumes it per frame.
- **Gap:** highlighting "current section" on every frame must not scan the list; also the ordering contract is worth putting in the schema.
- **Build:** `player/sections.js` `createSectionLookup()` same contract; JSON Schema (PR-1) gains "sections ordered, non-overlapping, start ≤ end" and a test validates every record.
- **Test:** equals `find` on random ordered lists and on lists with a gap; unordered list falls back; forward playback hits the cache (assert no binary search on 1000 sequential calls).
- **Effort:** S. **Priority:** P1.

### F17. Section select scrolls the view; bounded play of one section

- **Where:** `dawcore/src/elements/daw-editor.ts:2500-2510` (on select: `scrollLeft = max(0, px(start) − clientWidth/2)`, centring the section's start), `:5267-5300` (`_activePlayEndTime`: a bounded play stops itself when the engine time reaches the end, with a fallback check in the animation loop for adapters that cannot report it), `core/src/annotations/shortcuts.ts:34-53` (keys: arrows select previous/next, Home/End first/last, Escape clears, Enter plays the active one).
- **Ours:** none.
- **Build:** click on a section chip seeks to its start and centres it; "play this section" plays until `end` (used by Intros and Mix so a customer can check a chorus without scrubbing); keyboard map as above. End of bound checked from both `timeupdate` and the loop (F10).
- **Test:** select scrolls to `px(start) − W/2` clamped at 0; bounded play pauses within one `timeupdate` period of `end`; keys map to the right actions.
- **Effort:** S. **Priority:** P2.

### F18. Annotation edge maths: hard stops, link threshold, minimum length

- **Where:** `core/src/annotations/boundaries.ts:4-10` (`LINK_THRESHOLD = 0.01` s, `MIN_ANNOTATION_DURATION = 0.1` s, tick link threshold 0.5 tick, minimum a 128th note = `round(ppqn/32)`), `:63-116` (`moveStart` and `moveEnd`: a neighbour is a hard stop; if the neighbour's edge is within 10 ms and linking is on, both edges move to one shared position, limited by the neighbour's minimum length; time stays inside `[0, duration]`), `core/src/annotations/bounds.ts` (apply bounds changes, return the same array when nothing changed so subscribers are not woken).
- **Ours:** sections are produced by analysis and are read-only for the customer in the first release.
- **Gap:** only for an internal QA or correction tool, or if sections become editable later. The invariants are still useful now as schema checks: sections never overlap and are at least some minimum long.
- **Build:** P3, `tools/` internal only: a pure `move_edge(sections, i, t, which, link=True)` in Python (`analysis/sections.py` helper, PR-6 owns the file) with their rules; reuse as the validator.
- **Test:** property test: after any sequence of edge moves the list is ordered, non-overlapping, every section ≥ minimum, and total span unchanged when linked edges move.
- **Effort:** S. **Priority:** P3.

### F19. Lyric lines as time-ranged annotations (aeneas-style) with a per-version track

- **Where:** `annotations/src/parsers/aeneas.ts:3-29` (fragment: `id`, `begin` and `end` as decimal-seconds strings, `lines: string[]`, `language`; serialise with `toFixed(3)`), `core/src/types/annotations.ts:8-18` (`AnnotationData`).
- **Ours:** PR-8 records words with ids, times, `p`, `lang`; PR-9 produces a clean version whose cut words are silenced. `structure/asr_lines.py` builds pseudo-lines.
- **Gap:** a customer view of lyrics synced to the played version. The **clean** and **explicit** versions have different audible words; the view must load the lyric lines of the version the customer ordered, with cut words shown as masked (e.g. `f***`), never the explicit word in a clean version. Reference lyrics are never shown (analysis spec rule).
- **Build:** emit `lyrics.lines[]` as `{id, start, end, text, masked}` per version in the record; `player/lyrics.js` uses F16's lookup for the current line.
- **Test:** the clean version payload contains none of the listed words (reuse PR-8 list); every line's `[start, end)` lies inside the track; lookup returns the line whose span contains `t`.
- **Effort:** M. **Priority:** P2.

### F20. Range-support probe, and a trap in our download counter

- **Where:** `core/src/probeRangeSupport.ts:30-53` (GET with `Range: bytes=0-1`, `cache: no-store` because a cache may answer a range from a cached 200 and fake "unsupported", abort the body at once; `206` means supported, `200` means the host ignored Range, any error or opaque response means unknown; only a *positive* `200` is treated as failure).
- **Ours:** `FileResponse` serves Range correctly. But `web/routes/mixes.py:110` records a download on any request whose Range starts `bytes=0-`, which includes `bytes=0-1`. Under stream-only (DJAI-334) a probe or a normal first fetch would count as a download.
- **Build:** (a) server test that `GET /api/jobs/{id}/mix` with `Range: bytes=0-1` returns 206, `Content-Range`, `Accept-Ranges: bytes`; (b) change the counter to count **streams** (first Range request per play session, by a play-session id), not downloads, when stream-only lands; (c) client: use the probe only to decide whether to enable scrubbing; if unsupported (CDN misconfig), disable the scrubber and say so.
- **Test:** the route test above in `tests/`; a node test of the probe with a stub fetch for 206, 200, throw.
- **Effort:** S. **Priority:** P1 (stream-only correctness).

### F21. Routing the element through Web Audio for fades and meters

- **Where:** `MediaElementTrack.ts:155-183` (`createMediaElementSource(el)` once per element; chain `source → fadeGain → volumeGain → destination`; element volume forced to 1 when routed; clear error if the element is already routed), `:230-263` (fade envelope from one shared function; cancel on end), `:93-100` (pitch preserved on rate change with the vendor-prefixed `preservesPitch`), `worklets/src/worklet/meter-processor.worklet.ts:52` (`blocksPerUpdate = floor(sampleRate / (128 × rate))`, so 60 Hz at 48 kHz is every 6 blocks), `:60-131` (peak and RMS accumulate across blocks, no allocation in `process`, one reused `Float32Array` message), `core/src/utils/meterLevels.ts:4-5` (peak decays 0.98 per reading, about 800 ms to 1/e at 60 Hz), `dBUtils.ts:1-24` (dB floor −100 mapped linearly to 0..1).
- **Ours:** none.
- **Gap and caution:** a live meter on the player is useful to show that the master stays under −6 dBTP, but a worklet meter measures **sample peak**, not true peak; label it so. Routing a cross-origin media element through Web Audio outputs silence unless the response is CORS-enabled (a browser rule, not shown in their code); our player is same-origin, so it is fine, but any CDN host change needs `Access-Control-Allow-Origin` and `crossorigin="anonymous"`.
- **Build:** P3 `player/meter.js` plus a tiny worklet file; fades at track start and end for preview only (the master has its own).
- **Test:** meter worklet logic extracted as a pure function over blocks: peak of a 0 dBFS sine reads 1.0, RMS 0.707, decay after silence reaches < 0.01 within 5 s at 60 Hz; no allocation per call (check by buffer identity).
- **Effort:** M. **Priority:** P3.

### F22. Scheduling clock for multi-stem preview: Worker timer, 200 ms lookahead, frame lattice

- **Where:** `transport/src/core/scheduler.ts:95` (`lookahead` default 0.2 s: schedule everything that starts inside the next 200 ms), `core/timer.ts:5-7, 27, 56` (Worker timer so a hidden tab does not starve the scheduler; 25 ms tick; watchdog fires after 4 missed intervals, i.e. 100 ms), `core/clock.ts:5-15, 160-175` (position counted in whole frames; context time snapped to the 128-frame render quantum lattice, tolerance 1e-3 frame; `toAudioTime` anchored so scheduled events do not shift with sub-quantum noise).
- **Ours:** none; the engine mixes offline in Python.
- **Gap:** relevant only for a **stem-pack preview** (drums, bass, vocals, melody) where the customer mutes or solos stems in the browser. Four `<audio>` elements drift; decoded buffers would expose the audio. This is a product decision (stream-only vs preview), so it is P3. If chosen, this clock design avoids drift and hidden-tab stalls.
- **Build:** do not build now. If needed: a single AAC stereo "stem matrix" is not possible in plain `<audio>`; options and their cost go in `docs/products/STREAM-ONLY.md` for the owner.
- **Test:** (if built) clock position after 10 000 start/stop cycles equals the integer frame count exactly.
- **Effort:** L. **Priority:** P3.

### F23. Keyed source loader with abort, retry and suspend

- **Where:** `core/src/sourceLoader.ts:43-155` (`setWanted(keys)` loads each key once, keeps loaded values while wanted, aborts a load when its key leaves the set; per-key state `pending | loaded | failed`; `retry(key)`; `suspend()` aborts in-flight loads but keeps the wanted set; a stale result is ignored by a per-load token; a load that rejects with its own `AbortError` counts as failed, one aborted by the loader is ignored).
- **Ours:** `peaks.js` decodes files one at a time; the Lock view tracks per-file state ad hoc.
- **Build:** the library page of finished mixes (many tracks, each needs a record and a waveform): `player/loader.js` with the same contract so scrolling a long list loads only visible items and cancels the rest; `suspend()` when the tab is hidden.
- **Test:** key removed during load: result discarded; retry after failure restarts; `suspend` then `setWanted` resumes only wanted keys; no unhandled rejection.
- **Effort:** S. **Priority:** P2.

### F24. Peak work in a Worker, cache per buffer, dedupe in-flight, replace a crashed worker

- **Where:** `dawcore/src/workers/peakPipeline.ts:20-24, 180-200` (`WeakMap` cache keyed by the decoded buffer, `WeakMap` of in-flight promises, worker recreated if it crashed, channel data copied with `.slice()` so the original buffer is not detached), `peaksWorker.ts:1-9` (inline Worker from a Blob URL, "portable across bundlers").
- **Ours:** `site-v3/src/app/world/peaks.js:7-37`: runs on the main thread in 3 ms time slices; decodes straight to 11 025 Hz (a quarter of the memory), 25 ms hop (40 columns per second), one-pole 6 dB per octave band split at 200 and 2500 Hz; files over 80 MB are skipped. Theirs: off the main thread, full rate, full resolution, no band split.
- **Which is better:** for the upload picture ours is better on memory and phone safety (decode at 11 kHz, skip big files); theirs is better on isolation (no frame drops, cache, dedupe). Not a replacement.
- **Build:** P3: move the band loop of `peaks.js` into a Worker with transferable `Uint8Array`s and an in-flight map keyed by `file.name + size + lastModified`; keep the 11 kHz decode.
- **Test:** same input gives identical `lo/mid/hi` arrays on main thread and in Worker; two identical calls share one promise; a crashed worker is replaced on the next call.
- **Effort:** S to M. **Priority:** P3.

### F25. Spectrogram tiers: viewport, buffer, rest in idle batches, FFT range per batch

- **Where:** `spectrogram/src/spectrogram-helpers.ts:116-168` (`classifyChunkTiers`: chunks in the viewport first, then a buffer of 1.5 × viewport width each side, then the rest), `:169-190` (`computeChunkSampleRange`: FFT range padded by the window and clamped to the clip, computed per batch because one giant array for a whole clip "OOMs on 1 hour files"), `SpectrogramProvider.tsx:389-565` (off-screen batches are scheduled with `requestIdleCallback`).
- **Ours:** none. We have the three-band picture only.
- **Gap and proposal:** an optional spectrogram per stem (a vocal-stem spectrogram helps a customer see where words sit for the clean version). Compute on the server as tiled data or images, not in the browser (we must not send audio to the browser for this). Take only the tiering and per-tile ranges idea: viewport tiles first, then neighbours, then the rest.
- **Test:** tile order puts every viewport tile before any buffer tile; a tile's sample range is padded by the window and clamped; total memory for a 60-minute file stays bounded (assert tile size × concurrent tiles).
- **Effort:** L. **Priority:** P3.

### F26. Incremental redraw with dirty ranges and one rAF batch (for progressive data)

- **Where:** `dawcore/src/elements/daw-waveform.ts:44-81` (`groupDirtyByChunk`: dirty peak indices grouped by chunk, with the pixel range aligned to bars; a bar straddling a chunk border marks the next chunk dirty too, or a permanent 1-2 px gap results), `:165-191` (`updatePeaks(start, end)` marks a range and schedules one `requestAnimationFrame`), `:416-432` (`_markNewChunksDirty`: when scrolling, only newly visible chunks are redrawn), `core/src/utils/peaksGenerator.ts:49-99` (`appendPeaks`: complete the last partial column, then append).
- **Ours:** none. The need is real in one place: when peaks arrive in pieces (Range requests of the binary file for a long mix) or when a job's waveform grows while analysis runs, we should draw the new tail only.
- **Build:** P3, `player/view.js` dirty-range API; used by the "buffered range" overlay (draw the part of the stream already buffered, from `audio.buffered`).
- **Test:** drawing in three increments gives the same pixels as one full draw (compare buffers); a bar at a chunk border is complete.
- **Effort:** M. **Priority:** P3.

## 3. Stream-only playback: what this repo gives, what it does not, what we should do

**From the repo (facts):** the audio element plus separate peaks (F1), a range probe (F20), the start-generation guard (F11), the hidden-tab driver (F10). Nothing about segmented delivery, MSE, signed URLs or download prevention.

**From our own judgement (not from their code; verify before relying on it):**

1. **Tier 1, build now, fits DJAI-334 ("simple player, no DRM").**
   - The browser must be able to fetch bytes to play them, so any scheme only makes saving harder, not impossible. State that in the Terms-facing spec; do not claim protection.
   - Serve audio at a **short-lived, per-play-session URL** (signed token, a few hours), `Cache-Control: no-store` (our `no_store.py` already forces this), `Content-Disposition: inline`, `Accept-Ranges: bytes`. Tie the token to the account session; refuse without it. No `download` attribute and `controlsList="nodownload"` on a custom or native control (cosmetic).
   - Keep playing when minimised: `<audio>` keeps playing in a hidden tab on desktop; on mobile it needs a user gesture to start and the **Media Session API** (`navigator.mediaSession.metadata`, `setActionHandler('play'|'pause'|'seekto'|'previoustrack'|'nexttrack')`, `setPositionState`) so lock-screen controls work. This repo does not do it, so it is ours to write. Test with a fake `mediaSession`.
2. **Tier 2, only if the owner wants more.** Segmented audio (fMP4 AAC, 4-6 s segments, HLS playlist; native HLS on Safari, a small MSE player elsewhere) removes the single downloadable file URL and lets us expire segments individually. It still can be saved by someone determined. Cost: an encode and segment step in the mix pipeline, a playlist route, an MSE player, seek and gapless handling. Effort L. iOS Safari support for MSE differs by version; check before committing. Recommendation: **do not build Tier 2 now**; Tier 1 plus the Terms is what the owner asked for.
3. **Duration and seek on a stream:** use `record.duration_s` until the element knows (F1); disable the scrubber if the range probe says unsupported (F20).

## 4. Proposal for the customer player and waveform view (PR-5 data to PR-10 view)

```
GET /api/jobs/{id}/tracks/{n}/analysis   -> analysis_record (PR-1)  : bpm, grid mode, key, sections, lyrics lines, flags
GET /api/jobs/{id}/tracks/{n}/waveform   -> binary .djw (F2)       : levels (overview, detail), gamma, scale, beats, bars, phrases
GET /api/jobs/{id}/tracks/{n}/audio      -> stream (Tier 1)         : signed, Range, no-store
```

Client modules (all new, `site-v3/src/app/player/`):

| Module | Does | From |
|---|---|---|
| `player.js` | one `<audio>`, play and pause guard, duration fallback, Media Session | F1, F11, section 3 |
| `loop.js` | rAF when visible, `timeupdate` when hidden, one time event | F10 |
| `pyramid.js` | merge `detail` to any zoom | F3, F4 |
| `aggregate.js`, `view.js`, `canvas.js` | per-pixel aggregation, 1000 px chunks, dpr | F5-F8 |
| `grid.js`, `ruler.js`, `segments.js` | beat, bar, phrase lines with density rules; time ruler; beat-linear axis for dynamic grids | F13-F15 |
| `sections.js`, `lyrics.js` | current section and line per frame; select, scroll, bounded play | F16, F17, F19 |
| `zoom.js` | steps, floor, pointer anchor | F4, F12 |

What to show on the strip: three-band waveform, bar lines with numbers, phrase boundaries, section chips with `label_source` shown in the tooltip (heuristic labels, never a probability), cue markers, the playhead, a buffered-range tint (F26 later). The explicit flag and clean version are choices made before generation (analysis decision 2), so the view shows only the chosen version.

**Limits to state in the release note:** the waveform shows where energy is, not what instrument plays (module doc of `waveform.py`); gamma-lifted display is a picture, not a loudness measure; meter, if built, is sample peak not true peak; section and grid labels are heuristics with the stated accuracy of PR-2 and PR-6. "Implemented", "measured" and "listening accepted" stay separate: everything above is *proposed*; nothing here is built or measured.

## 5. Top 5 to build first

| # | Build | Where | Findings | Why first |
|---|---|---|---|---|
| 1 | **Stream-safe player core**: `<audio>` plus record-driven duration, start guard, signed no-store Range endpoint, Media Session, hidden-tab driver, Range test and the download-counter fix | `site-v3/src/app/player/player.js`, `loop.js`; `web/routes/mixes.py`, `tests/` | F1, F10, F11, F20, section 3 | Delivers DJAI-334 (keeps playing minimised or locked). Without it nothing else is reachable. P1. |
| 2 | **Waveform view**: chunked canvases, per-pixel three-band aggregation, dpr-safe drawing | `player/view.js`, `aggregate.js`, `canvas.js` | F5, F6, F7, (F8) | The customer-visible product of PR-5. P1. |
| 3 | **Pyramid and zoom**: merge `detail` client-side, zoom floor from the record, pointer-anchored zoom | `player/pyramid.js`, `zoom.js` | F3, F4, F12 | Cheap exact zoom without shipping more levels; pairs with a binary `.djw` (F2) when PR-5 lands. P1. |
| 4 | **Grid and ruler with density rules**, and the section lookup | `player/grid.js`, `ruler.js`, `sections.js`; schema ordering check in PR-1 | F13, F14, F16 | Makes the analysis (beats, bars, phrases, sections) visible and readable at every zoom. P1. |
| 5 | **Binary waveform container and route** (PR-5 and PR-10) | `waveform.py` `to_binary`; `GET .../waveform` | F2 | Smaller, faster to parse, scale in the header; replaces base64 JSON on the wire. P2 but cheap and on the PR-5 path. |

Next after those: beat-linear axis for dynamic tracks (F15), lyric strip per version (F19), loader for the library list (F23).
