# Sonobolt homepage, direction B: Sound Made Visible

```
cd site-v2/b
npm install
npm run dev        # builds dist/ and serves http://localhost:4180/
```

Music rendered as light. Two ribbons of hairlines approach, their beats line up, they fuse on one real downbeat, split into three layers, come back together, and resolve into the Slit symbol for one breath before the wordmark. Scrolling plays it.

## The picture is measured, not drawn

`public/sound.json` (27 KB) holds numbers from two CC-licensed test tracks, corpus ids 31 and 40: 3-band waveform peaks, part envelopes, a melodic contour and the beat grid, at 16 columns per beat over 64 beats from a real chorus, plus each whole song's shape. No audio, lyrics or names. `tools/derive-sound.mjs` regenerates it from `$DJ/work/tracks`.

- Ribbon width and brightness are those envelopes. Tempos are the tracks' real 90 and 100 BPM, meeting at 95.
- The three layers are the measured drums, vocal and other parts. The page does not name them.
- The thread under "Put the phone down" and the sections after it is the real shape of the two songs, end to end.
- Each row of the symbol is lit by that shape's energy at that height.
- Random numbers only choose where each hair sits inside the shape. The slow drift of the path is math, not data.

The window is one chorus per track, so the data repeats after 64 beats. Nothing on the page explains this, on purpose.

## How it is built

`src/engine.js` is one instanced `LINE_STRIP` with no geometry buffers: every vertex comes from `gl_VertexID` and `gl_InstanceID`. Lines add up in a one-channel half-float buffer, then get a short trail, a small halation and one film-style exposure. No particles and no sprites.

`src/main.js` (under 5 KB) owns type, scroll and fallbacks. `engine.js` and `sound.json` load after the page, on idle. The timeline is about 40 lines of keyframes, so nothing depends on GSAP. GSAP's "no charge" licence does allow commercial use, but it would have added weight for no gain.

The Slit symbol uses its own geometry from `docs/brand/kit/src/symbol.svg`, tested per pixel in the fragment shader: hard corners, open slit, upright, once.

## Fallbacks

The hero poster and one still per scene in `public/stills` are the engine's own frames, type hidden.

| Situation | What you get |
|---|---|
| `prefers-reduced-motion`, Save-Data, 2 GB memory or less, 2 cores or less, software GL, no WebGL2 or float targets, context lost | Stills, one per scene, on scroll |
| Sustained slow frames | Fewer strands, three steps down, then stills |
| No JavaScript | Poster and all the type, in document order |

Text never depends on the engine. The light falls away behind type (`scrim` in `engine.js`), measured from the type's real box each frame.

## Testing

With the dev server running, and `PW` pointing at a Playwright `index.js`:

```
node tools/shots.mjs check     # contrast, overlaps and overflow across the scroll, at four viewports; exits 1 on failure
node tools/shots.mjs preview   # preview/*.png
node tools/shots.mjs stills    # public/stills as PNG; convert to WebP (see below)
node tools/shots.mjs video <dir> desktop
```

Stills convert with `ffmpeg -i x.png -c:v libwebp -quality 88 -compression_level 6 x.webp`.

Query flags: `?gl` skips device checks, `?tier=0..3` fixes quality, `?stills` forces the fallback, `?s=4.7` holds a pose (scene index + progress).

## Measured

On this machine only: Intel Arc integrated graphics, in headless Chrome. **Not run on a real phone or a weak laptop.** The phone numbers below are a 390 x 844 viewport on the same GPU, so they say nothing about a phone's GPU.

| Real scroll, whole page, 30 s | Frames per second | Median frame | 99th percentile | Frames over 33 ms |
|---|---|---|---|---|
| 1440 x 900, top tier (36,000 strands) | 112 | 8.3 ms | 19.6 ms | 1 |
| 1920 x 1080, top tier | 102 | 8.3 ms | 25.0 ms | 2 |
| 390 x 844 at 3x, phone tier (14,000 strands) | 120 | 8.3 ms | 10.8 ms | 0 |

Those rates are capped by the display at 120 Hz.

The quality steps were tested by slowing frames artificially, not on slow hardware. With 28 ms added, it stepped down to the lowest tier and stayed. With 60 ms added, it stepped down and then switched to stills.

`tools/shots.mjs check` walked 137 scroll positions at each of 1440 x 900, 390 x 844, 1024 x 768 and 844 x 390, plus the stills mode at 1440 x 900 and 390 x 844. It passed: no overlaps, no overflow and no console errors. The lowest contrast was 6.29:1, on a nav link over the stills at 1440 x 900; 7.33:1 with the light running. Type mid-fade is not counted, and the check does not cover the pause icon or the footer. The footer sits on solid black.

Page weight before compression: main.js 4.8 KB, engine.js 17 KB, sound.json 28 KB, poster 28 KB, fonts 30 KB, CSS 8 KB. Gzipped, main.js is 2.4 KB and engine.js 7.3 KB.

## Open items

- Copy is `docs/brand/copy/HOMEPAGE.md`. Left out here: the demo section (no cleared demo), How it works and Questions (the owner wants no rights wording and no method on the homepage), and the company line (placeholders). The held business section stays out.
- That copy deliberately replaces "first in the world" with a claim it can defend. The owner's brief asked for the first. His call.
- `/app/`, `/terms`, `/privacy` and `/copyright` are links only: this folder does not contain them.
- Fonts are the Latin subsets from `site/fonts`, with their OFL texts.
