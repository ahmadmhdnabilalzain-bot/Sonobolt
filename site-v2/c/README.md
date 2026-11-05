# Sonobolt homepage, direction C: Liquid metal, the handover

Two bodies of dark chrome, one per song. They fold and pulse to real measurements of two songs, meet, become one body, and scroll reshapes that body until it sets hard as the Slit symbol.

## Run

```
npm install
npm run dev        # builds, then serves http://127.0.0.1:8433/
```

`dist/main.js` is committed, so any static server on this folder also works. `?stills` forces the still version, `?scale=0.6` pins the render scale.

## How it is put together

| Part | What it does |
|---|---|
| `src/shaders.js` | Raw WebGL2 ray-marcher. One float of radiance per pixel, since the film is only black, white and silver. Resolve, bloom and a Catmull-Rom upscale follow it |
| `src/main.js` | Scroll timeline, song playback, adaptive resolution, stills fallback. Hand-written: GSAP's licence is its own "standard no charge" terms, not MIT, so it is not used. No runtime dependencies |
| `data/songs.json` | Numbers only, 10 KB. Made by `tools/extract-audio.mjs` from the engine's analysis of CC-licensed test tracks 37 and 36. No audio, titles or lyrics |
| `stills/` | One frame per moment, phone and desktop, rendered by the same shader. First paint on every visit, and the whole page under `prefers-reduced-motion`, without WebGL2, on save-data, or if the GPU can't keep up |

What the real data drives: low band sets swell and the strength of each beat ring, which leaves the surface on the real beat grid; mid band sets how far the body folds and how fast the fold travels; high band sets the fine surface shiver. The whole-song energy curves of the two songs, handing over, are the lathe-turned profile in "Before you hear a second". The two songs run at 97 and 100 BPM and lock together before the bodies touch.

No random noise moves the surface. The sines only say where the motion can go; the song says how much.

## Copy

From `docs/brand/copy/HOMEPAGE.md`, verbatim. Left out on purpose: the FAQ, because this brief allows no rights wording on the homepage except footer links, so "Questions" links out to `/questions`. The footer's company and licence placeholders still need real values. `/questions`, `/about`, `/contact` and the legal routes don't exist in this folder.

The brief's "first platform in the world" line is not used: the copy deck replaced it, and `CLAIMS-CHECK.md` rules it out.

## Verified (Intel Arc integrated GPU, Chrome 156, headless)

- Scrolling top to bottom at 1440x900 and at 390x844 DPR 3 (capped at 2), render scale stayed 1.0. Median frame 8.3 ms on a 120 Hz vsync, median GPU time under 3 ms. In the last run, with other GPU jobs on the machine, 95th percentile frames were 25 ms on desktop and 8.6 ms on phone, and 99th percentile 33 ms and 25 ms, so a clean run was not reproduced every time.
- Oversized to 2560x1440 at DPR 2, adaptive resolution dropped to 0.79 and held a 16.8 ms median, with spikes to 67 ms at the 95th percentile.
- First compile of the shader: about 8 s on Windows with an empty cache, during which the poster shows and the page stays responsive. Later visits: instant.
- Text contrast, measured from the pixels behind each text element at two scroll positions per moment: no element below 4.5:1 (3:1 for large type) on either viewport. Call `__film.contrast()` under `?bake` to re-run it.
- Final frame against the logo outline: IoU 0.98, aspect 0.746 against 0.75. Upright, one symbol, no bloom on it.
- Reduced motion and no-WebGL2 both land in stills mode with no console errors.

## Not verified

No real phone. Safari and iOS have not run this at all. The adaptive path has only been exercised by oversizing the canvas on this GPU, not on a genuinely weak device. No sound plays, so the beat is seen and never heard.

## Previews

`preview/*.png` are frames from phone and desktop. `preview/scroll.mp4` is a captured scroll, kept on disk only because the repo ignores `*.mp4`.
