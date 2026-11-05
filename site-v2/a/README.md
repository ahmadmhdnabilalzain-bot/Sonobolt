# Sonobolt homepage, direction A: The Instrument

One dark surface lit only by real music, rendered live in three.js. Scroll drives a camera through eleven scenes. It starts as a horizon of light and ends as the app icon. Second round: `docs/brand/SITE-V2-CRITIC.md` is the fix list it answers.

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
| `src/main.js` | First-paint script (5 KB): scroll position, copy timing, measured type boxes, phone menu, live or stills |
| `src/engine.js` | Lazy chunk: renderer, procedural HDR studio, depth of field, bloom, adaptive quality |
| `src/deck.js` | The object: swept geometry, patched physical materials, signal shaders. No knob, no LED, no spindle at rest |
| `src/film.js` | The film: one keyframe table for wide screens, one for tall |
| `src/film-data.json` | Real analysis numbers, 15 KB |
| `tools/derive-data.mjs` | Builds that JSON from `work/tracks/31..40` |
| `tools/shots.mjs` | Localhost checks and renders: `frames`, `sheet`, `stills`, `rest`, `scroll`, `misc` |
| `assets/stills/` | Frames of the film: poster, and the fallback for weak devices and reduced motion |

## Real data

Everything that lights up is read from the analysis of tracks 31 to 40, the CC-licensed test tracks. Only derived numbers ship: no audio, titles or lyrics.

| On screen | Source |
|---|---|
| Polar grid of points over the whole surface, hero onward | Three-band loudness of all ten tracks end to end, one radius per moment. The dark gaps are the real track boundaries. A sweep goes round at the real tempo |
| Two rings of hairlines in the grooves | Eight real bars of two tracks, three-band peaks. They slip at the real gap between 99.995 and 96.997 BPM, until they lock |
| Beat ticks and downbeat spokes | The same real beat grid |
| Four plates in the exploded view | Sixteen real bars of one track: RMS of each separated part |
| Hairline of light around the platter, and the swell of the rings | That track's real drum part, played back in time at its own tempo. The swell is an envelope follower, so it breathes and does not strobe |

The page never says any of this. It keeps the method private, as `docs/brand/copy/VOICE.md` asks.

## Decisions

- **No GSAP.** Its licence is the Standard no-charge licence, not open source. The scroll timeline is about 40 lines: monotone cubic interpolation in `film.js`. No scroll hijacking.
- **Questions are not on this page.** The FAQ has rights wording, and the brief keeps the homepage to footer links on that. `/questions` must carry it.
- **Light clears for type.** The film measures each block of copy and takes its light away from that box before the words arrive, as B does. Copy and film also share one smoothed value, so they can no longer disagree during a scroll. This is what ended type over a bright platter.
- **No turntable.** The dial, LED and pin are gone, the metal is dark and only faintly spun, and lit surfaces are points, not grooves. Most frames keep the hub off screen. Fair warning: a dark disc with rings can still say "record" to some people. Nobody outside this project has been asked.
- **"Coming later." moved to the footer, unchanged.** The critic's suggestion. It is approved copy, so this is the owner's call to reverse.
- **Two identical buttons never share a screen.** The header's price and button step aside whenever the page's own button is showing.

## Before launch

- **Legal details are not on the page.** Terms 1.1 and Stripe's website checks need this in the footer: company name, address, licence details, email and phone. They render nowhere today, the footer shows `© 2026 Sonobolt`, and `build.mjs` refuses to build if a bracketed placeholder reaches the HTML. Fill in the real values from the owner. Until then this page cannot launch.
- **Sound.** Section 4 of `HOMEPAGE.md`, "Try to find the joins." with Play, goes in the marked comment in `index.html`, straight after "Then comes the hard part". It needs a demo in which every song is cleared for this use, which the owner has heard and approved. Then: sound off until tapped, and drive the hairline and `uBeat` from an `AnalyserNode` instead of `drumLevel()` while it plays (`engine.js`). No audio ships today and the page reads fully without it.
- **Black point** is the brand's `#0B0B0C`, including in the render, so the film and page share one ground.

## Fallbacks

Stills, not WebGL, for `prefers-reduced-motion`, Save-Data, 2 GB memory or less, 2 cores or less, and software renderers. The engine judges speed on the clock, once a second: over 120 ms a frame in the first second goes straight to stills; otherwise it steps down through four tiers, then hands back to stills. A lost WebGL context does the same. A locked 30 Hz, as on a phone in low-power mode, stops the stepping. Links to anchors, focus and the copy all work without the film. With no JavaScript the copy reads as a plain page.

## Test flags

`?gl` skips device checks. `?still` forces stills. `?gl&freeze&p=4.7` holds one frame, where `p` is scene plus progress. `window.__sb.seek(p)` jumps there.

## Measured

Localhost, this machine only (Intel Arc integrated GPU, 120 Hz panel, Chrome headless, not gzipped by the dev server). Scrolling the whole page in 30 s, top quality tier held, 0 console errors or warnings:

| | Desktop 1440 x 900 | Phone layout 390 x 844 at 3x |
|---|---|---|
| Median / 99th percentile / worst frame | 8.3 / 16.6 / 33 ms | 8.3 / 8.5 / 17 ms |
| Pixels changed at rest in 1.2 s (critic: 0.03 / 0.06%) | 23% | 22% |
| First contentful paint, empty cache | 0.19 s | 0.55 s |
| Live film starts, empty cache | 1.3 s | 1.3 s |
| Longest task while starting | 84 ms | 584 ms |
| Downloaded before scroll, gzipped | about 280 KB | about 265 KB |
| Share of scroll with no heading (critic: 44 / 45%) | 23.8% | 23.5% |
| Page length | 20 screens | 20 screens |
| Lowest text contrast, every 0.05 of the film, text at 92% opacity or more | 11.2:1 | 10.9:1 |
| Reduced motion | Stills, film not loaded, 265 KB raw, lowest 11.2:1 | Stills, film not loaded, 257 KB raw, lowest 11:1 |

Weak-GPU proxy (software graphics forced, phone at 2x): leaves the film for stills 10.9 s after load, most of it shader compile, then an 8 ms median. The first round never left.

Copy and film share one value now, so the contrast sweep drives the film directly rather than racing a scroll. Frames caught mid-scroll are in `preview/seq-*`.

**Not tested by anyone: a real phone, a real weak laptop, Safari or iOS.** This machine's Playwright has no WebKit, and the phone numbers are a desktop GPU with a phone viewport. Five people have not been asked whether the hero says "music" or "turntable", which is the critic's second test.

## Preview

`preview/*.jpg` are frames: `desktop-*` and `phone-*` held at one point of the film, `seq-*` caught mid-scroll, `shape-*` at other screen sizes, `reduced-*` with reduced motion. There is no scroll recording: Playwright here lacks its recorder and nothing was downloaded.
