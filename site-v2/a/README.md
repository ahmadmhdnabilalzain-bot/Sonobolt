# Sonobolt homepage, direction A: The Instrument

One black object, rendered live in three.js. Scroll drives a camera through eleven scenes.

## Run

```
cd site-v2/a
npm install
npm run dev        # builds dist/, serves http://localhost:4311/
```

`dist/` is committed, so any static server on this folder also works.

## Files

| Path | What it is |
|---|---|
| `index.html`, `style.css` | The page. Copy is `docs/brand/copy/HOMEPAGE.md` as set |
| `src/main.js` | First-paint script (4 KB): scroll position, copy timing, live or stills |
| `src/engine.js` | Lazy chunk: renderer, procedural HDR studio, depth of field, bloom, adaptive quality |
| `src/deck.js` | The object: swept geometry, patched physical materials, signal shaders |
| `src/film.js` | The film: one keyframe table for wide screens, one for tall |
| `src/film-data.json` | Real analysis numbers, 15 KB |
| `tools/derive-data.mjs` | Builds that JSON from `work/tracks/31..40` |
| `assets/stills/` | Frames of the film: poster, and the fallback for weak devices and reduced motion |

## Real data

Everything that lights up is read from the analysis of tracks 31 to 40, the CC-licensed test tracks. Only derived numbers ship: no audio, titles or lyrics.

| On screen | Source |
|---|---|
| Rings cut in the platter | Three-band loudness of all ten tracks end to end. The smooth lands between rings are the real track boundaries |
| Two rings of hairlines in the grooves | Eight real bars of two tracks, three-band peaks. They slip at the real gap between 99.995 and 96.997 BPM, until they lock |
| Beat ticks and downbeat spokes | The same real beat grid |
| Four plates in the exploded view | Sixteen real bars of one track: RMS of each separated part |
| Hairline of light around the platter | That track's real drum part, played back in time at its own tempo |

The page never says any of this. It keeps the method private, as `docs/brand/copy/VOICE.md` asks.

## Decisions

- **No GSAP.** Its licence is the Standard no-charge licence, not open source. The scroll timeline is about 40 lines: monotone cubic interpolation in `film.js`. No scroll hijacking.
- **Questions are not on this page.** The FAQ has rights wording, and the brief keeps the homepage to footer links on that. `/questions` must carry it.
- **Footer placeholders** (`[COMPANY]` and so on) are as in `HOMEPAGE.md`. Fill before launch.
- **Black point** is the brand's `#0B0B0C`, including in the render, so the film and page share one ground.

## Fallbacks

Stills, not WebGL, for `prefers-reduced-motion`, Save-Data, 2 GB memory or less, 2 cores or less, and software renderers. On slow frames the engine steps down through four tiers of resolution and sampling, then hands back to stills. Links to anchors, focus and the copy all work without the film. With no JavaScript the copy reads as a plain page.

## Test flags

`?gl` skips device checks. `?still` forces stills. `?gl&freeze&p=4.7` holds one frame, where `p` is scene plus progress. `window.__sb.seek(p)` jumps there.

## Measured

Scrolling the whole page in 30 s on this machine (Intel Arc integrated GPU, 120 Hz panel), top quality tier held, no console errors or warnings:

| Layout | Render size | Median frame | 95th percentile | Worst |
|---|---|---|---|---|
| Desktop, 1440 x 900 | 1425 x 900 | 8.3 ms | 8.5 ms | 50 ms |
| Phone layout, 390 x 844 at 2x | 780 x 1688 | 8.3 ms | 16.5 ms | 58 ms |

An earlier run at 3x with touch emulation, with other work on the machine, spiked once to about 530 ms. I did not find the cause. At 2560 x 1440 at 2x the engine stepped down to tier 3 and held it, with hitches of up to about 700 ms at the steps, because each step rebuilds the post pipeline.

**Not measured: a real phone or a real mid-range laptop.** The phone numbers are this desktop GPU with a phone viewport.

Contrast: 282 checks of every line of copy, at the start, middle and end of its hold, against the 99th-percentile brightest pixel behind it, at 390 x 844 and 1440 x 900. All pass AA. Nav links pass at 10:1 or better across the film on desktop.

## Preview

`preview/*.png` are frames. `preview/scroll.mp4` and `preview/scroll-phone.mp4` are on disk only: the repo ignores `*.mp4`.
