# Sonobolt homepage, direction A: The Instrument

One dark surface lit only by real music, and then the music leaves it. Scroll drives eleven scenes, rendered live in three.js. The data pulls off the object, unrolls into one straight line, moves into its running order, closes up into the finished mix, and ends as the mark. Fourth round: `docs/brand/SITE-V2-CRITIC-3.md` is the fix list it answers.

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
| `index.html`, `style.css` | The page. Copy is `docs/brand/copy/HOMEPAGE.md` as set, with the owner's new hero line |
| `src/main.js` | First-paint script (5 KB): scroll position, copy timing, readouts, the line's measured boxes, phone menu, live or stills |
| `src/engine.js` | Lazy chunk: renderer, procedural HDR studio, depth of field, bloom, adaptive quality |
| `src/deck.js` | The object: swept geometry, patched physical materials. Used in three scenes only |
| `src/thread.js` | The data: lattice of lit points, scan hoop, dot-matrix mark, two hairline ribbons |
| `src/film.js` | The film: one keyframe table for wide screens, one for tall |
| `src/film-data.json` | Real analysis and run numbers, 19 KB |
| `tools/derive-data.mjs` | Builds that JSON from `work/tracks/31..40` and one run in `work/out/` |
| `tools/shots.mjs` | Localhost checks and renders: `frames`, `sheet`, `stills`, `rest`, `scroll`, `misc`, `swell`, `end`, `close`, `nav`, `contrast`, `record` |
| `assets/stills/` | Frames of the film: poster, and the fallback for weak devices and reduced motion |

## The film

| Scene | Picture |
|---|---|
| Hero: "Bring the songs. We'll play the set." | The surface, lit by the whole set |
| Statement, with DJ Zaino and his credits | The light leaves the surface ring by ring and pulls out into one line. The object goes dark and is gone |
| The phone, the party | The same line from the side, running away from you, cut wherever somebody reached for the phone |
| Nothing happens | Flat and dark. A hoop crosses it and leaves the music lit behind, true gaps between tracks |
| Then it chooses | The opening lights, the segments cross on arcs into the real running order |
| The hard part | The macro: rings slip and lock. A mono readout converges with them |
| Never going to meet | The exploded stack |
| Heard all of it | The finished mix as one unbroken line, the hoop crossing it, a timecode counting to 40:43 |
| Put the phone down | The words land hard as the whole mix lies flat, over the tempo arc of that same mix |
| A downbeat | Two hairline ribbons of real bars slip, lock at the tempo they really met at, and fuse on a real downbeat. Borrowed from B, drawn as a tube of hairlines |
| The stage | One line. The one ribbon, fading |
| Steps | The delivered link, as the app shows it |
| Price | The mix stands on its end, quiet |
| The close: "Bring the songs." | Every point goes home: the mark as a dot matrix, the finished mix's own shape lit inside it, a crisp vector edge laid on once settled |

The line runs horizontal on wide screens. On phones it stands upright, and swings level at "Put the phone down". The object appears in three scenes out of eleven.

## Real data

Everything that lights up is read from real analysis and two real runs. Only derived numbers ship: no audio, titles or lyrics.

- `work/out/set28_v1`: 28 tracks, 40:43. The finished mix on the page.
- `work/out/lift_new10_final`: tracks 31 to 40, the CC-licensed test tracks. The ten segments that cross into their running order, and the tempo readout.

| On screen | Source |
|---|---|
| The points on the surface, and the line through "Then it chooses" | Three-band loudness of all ten tracks. Gaps are real track boundaries, widths real lengths |
| Running order | `lift_new10_final` deck order |
| The closed line, and the shape inside the mark | `set28_v1` `mix.mp3`, three-band loudness, measured by `derive-data.mjs` with ffmpeg |
| Tempo arc at "Put the phone down" | `set28_v1`: each track's BPM from its `profile.json`, at its real start from `deck_spans.json`. 96 up to 125, down to 83, up to 138 |
| "99.995 / 96.997 BPM", converging on 98.496 | Tempos of the real pair, and the real `meet_bpm` of that transition in `lift_new10_final` `mix_report.json` |
| Ribbons | Eight real bars of each of that pair. They lock at that same tempo |
| Hairline around the platter | That track's real drum part, through a follower with a 90 ms attack |
| Four plates | Sixteen real bars of one track: RMS of each separated part |

**One part is chosen, not measured:** where each track is cut in "the phone" scene (`CUT` in `thread.js`). It is a picture of skipping. The loudness underneath is still real.

**About the shown run: the owner must choose.** I chose `set28_v1` because its tempo reads as a shape a DJ can defend, and the critic's complaint was the 128, 70, 148 jumps. Its keys do not read well: only 1 of 27 neighbouring pairs is a simple Camelot match, so keys and energy are off the page. **Its own check says 8.9/10 REVISE, with 5 blocking findings, and nobody has confirmed it sounds good.** That sits badly beside "If it isn't good enough, you don't get it." The critic said the owner should pick the run. To change it: `node tools/derive-data.mjs <tracks> <run> <ffmpeg> <mix-run>`, then rebuild the arc in `index.html`.

**The delivered frame is a picture of the app, not a live screen.** Copy is from `APP-MICROCOPY.md` and the `mix.mp3` file name from the app. The length is the shown run's. "21:40 tomorrow" is an example. Whether a real delivery email and link exist is in `CLAIMS-CHECK.md`: the email was not built when that was written.

## Decisions

- **Unrolled, not ring.** A critic proposed "one complete lit ring" at "Put the phone down". I used the unbroken line instead: a ring is another disc, and the line is the idea of the page.
- **An arc, not a table.** The tracklist read as a menu to a DJ. Keys and "Energy 5" are gone, and so is "Titles removed".
- **No screen-space masking.** The clearing light that made the black rectangles is gone. In the three "line" scenes the layout measures the space it left (`.line-box`) and the film puts the line there, so type and line cannot meet. Elsewhere the keyframes place the picture away from the words.
- **Lattice, not random.** Points sit on rings at fixed stations. Random stipple read as sand. Lower quality tiers draw an even subset of the same lattice.
- **The mark sits on the pixel grid.** Otherwise the dots shimmer into moire. Its outline is walked along the symbol's own path, so the geometry is exact, upright and single. Bloom is nearly off in that frame. It does mean the closing frame's mark is built of dots, which the critic asked for; the crisp vector logo stays in the header.
- **The closing button is `position: sticky` at the end of `<main>`.** It holds the bottom of the screen through the close, then rides up with the footer. Scrolling can only bring it closer. The logo stays on throughout. As the footer rises, stacked words fade first; then the mark takes the room left between the logo and the button, moving up and scaling down. On a screen with no room left (360 x 640) it fades out at the very end. `tools/shots.mjs close` tests this by rectangle.
- **Sound demo slot removed.** The owner dropped the demo for now. `HOMEPAGE.md` section 4 still has the copy.
- **No GSAP.** Its licence is the Standard no-charge licence, not open source. The scroll timeline is about 40 lines: monotone cubic interpolation in `film.js`. No scroll hijacking.
- **Questions are not on this page.** The FAQ has rights wording, and the brief keeps the homepage to footer links on that. `/questions` must carry it.
- **"Coming later." is in the footer, unchanged.**
- **Two identical buttons never share a screen.** The header's price and button step aside whenever the page's own button is showing.

## Owner's call

- **Approved copy changed on the critic's list, all reversible:**
  - Hero lede: "and it listens to the whole thing before you do."
  - "The move from one to the other sounds intended." is now "All you hear is one song becoming the next."
  - "What falls short is reworked or held back." is now "If it isn't good enough, you don't get it." The critic's condition was "only if that is true". **`CLAIMS-CHECK.md` says a rejected DJ mix is held for a person, who may listen to it. Confirm this holds before it ships.**
  - "The method stays with us." is cut.
  - The close is now "Bring the songs."
  - "The stage is still yours" is down to one line here. The rest must go on `/about`, which is outside this folder: "Hand it your tracks", and the BPM, key and energy line.
- **Left as is:** "It plays as if a DJ were playing, and it does not stop to think." It was not on the third critic's list, but it is on the second's.
- **The arc** is a result, not a method, so I read it as inside "process stays hidden".
- **`HOMEPAGE.md` still has the old hero line.** That file is outside this folder.

## Before launch

- **Legal details are not on the page.** Terms 1.1 and Stripe's website checks need this in the footer: company name, address, licence details, email and phone. They render nowhere today, the footer shows `© 2026 Sonobolt`, and `build.mjs` refuses to build if a bracketed placeholder reaches the HTML. Fill in the real values from the owner. Until then this page cannot launch.
- **Black point** is the brand's `#0B0B0C`, including in the render, so the film and page share one ground.

## Fallbacks

Stills, not WebGL, for `prefers-reduced-motion`, Save-Data, 2 GB memory or less, 2 cores or less, and software renderers. Starting the film gets one budget of 4 s from the moment its code has arrived; past it, stills stay for that visit and the compile that was running is thrown away. Once running, the engine judges speed on the clock: over 50 ms a frame in the first second goes straight to stills; later it steps down through four tiers, then hands back to stills. A lost WebGL context does the same. A locked 30 Hz, as on a phone in low-power mode, stops the stepping. Links to anchors, focus and the copy all work without the film. With no JavaScript the copy, the arc and the readouts read as a plain page.

The budget is a guess. It could send a good phone with a cold shader cache to stills, and only a real phone can say. It is `START_BUDGET` in `main.js`.

## Test flags

`?gl` skips device checks. `?still` forces stills. `?gl&freeze&p=4.7` holds one frame, where `p` is scene plus progress. `window.__sb.seek(p)` jumps there.

## Measured

Localhost, this machine only (Intel Arc integrated GPU, 120 Hz panel, Chrome headless, not gzipped by the dev server). Scrolling the whole page in 30 s, top quality tier held, 0 console errors or warnings on a normal load. The phone numbers are a desktop GPU with a phone viewport.

| | Desktop 1440 x 900 | Phone layout 390 x 844 at 3x |
|---|---|---|
| Median / 99th percentile / worst frame | 8.3 / 8.5 / 42 ms | 8.3 / 8.5 / 25 ms |
| Page length (critic: 20, aim about 15) | 15.2 screens | 15.2 screens |
| Heading half-faded (critic: 15%, aim under 8%) | 7.1% | 7.3% |
| Share of scroll with no heading | 15.7% | 19% |
| Hero at rest: brightness of the picture band over 9 s (critic: swing of 2.4 times on phone, target about 10%) | 2.2% | 11.8% |
| Closing button fully white and hittable (round 2: 175 / 140 px) | 560 px of scroll, to the end | 640 px of scroll, to the end |
| Logo, words, mark, button overlap, by rectangle, last 2.2 screens, also at 360 x 640 and 844 x 390 | None | None |
| Button covered, logo hidden at the end | Never, never | Never, never |
| Header links end at the button's edge, six loads (critic: wrong in 4 of 6) | 6 of 6 | n/a |
| Lowest text contrast, every 0.05 of the film, text at 92% opacity or more | 10.7:1 | 10.7:1 |
| Reduced motion | Stills, film not loaded, lowest 10.7:1 | Stills, film not loaded, lowest 10.7:1 |
| Horizontal overflow at 360 x 640, 844 x 390, 820 x 1180, 2560 x 1440 | None | |

**Film start.** First visit on a cold shader cache: 1.2 to 1.9 s from navigation on both sizes, over three fresh browsers each. The previous build measured the same way: 1.2 to 2.2 s. So this is not fixed, only trimmed. Most of it is the graphics driver compiling shaders (about 0.35 s) and building the light room (about 0.25 s). A repeat visit, with shaders cached, is live about 0.2 to 0.75 s after load. The poster's 1.6 s fade from dark covers most of the wait, so nothing visibly stalls, but the film's motion does not begin at once.

**Weak graphics.** Software graphics forced with `?gl`, phone at 2x: stills at 5.1 s after load, down from 10.9 s. That is the 4 s start budget plus the time to fetch and begin. Without `?gl`, software renderers go to stills at once. In that forced run three.js logs one console warning, that `KHR_parallel_shader_compile` is not supported.

**Not tested by anyone: a real phone, a real weak laptop, Safari or iOS.** This machine's Playwright has no WebKit. CPU and software-graphics proxies say little about a real phone's GPU, heat or 30 Hz lock, and the 4 s budget has never met one. Touch inertia on the sticky button has not been felt. Not tested: sound, because there is none. No real person has been asked what the last frame is, which is the critic's test ("if any says a record, it has failed"), or what the line is: it may say "coil" or "spring" to someone.

## Preview

`preview/*.jpg` are frames: `desktop-*` and `phone-*` held at one point of the film, `seq-*` caught mid-scroll, `*-footer` the very end of the page, `close-*` the close on four screens, `reduced-*` with reduced motion. `sonobolt-a4-*.mp4` are real-time recordings of a full scroll from `tools/shots.mjs record`, a CDP screencast, silent. They are git-ignored, so they live on this machine only.
