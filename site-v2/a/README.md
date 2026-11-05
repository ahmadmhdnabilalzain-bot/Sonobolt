# Sonobolt homepage, direction A: The Instrument

One dark surface lit only by real music, and then the music leaves it. Scroll drives eleven scenes, rendered live in three.js. The data pulls off the object, unrolls into one straight line, moves into its running order, closes up into the finished mix, and ends as the mark. Third round: `docs/brand/SITE-V2-CRITIC-2.md` is the fix list it answers.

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
| `tools/shots.mjs` | Localhost checks and renders: `frames`, `sheet`, `stills`, `rest`, `scroll`, `misc`, `swell`, `end`, `nav`, `contrast` |
| `assets/stills/` | Frames of the film: poster, and the fallback for weak devices and reduced motion |

## The film

| Scene | Picture |
|---|---|
| Hero: "Bring the songs. We'll play the set." | The surface, lit by the whole set |
| Statement | The light leaves the surface ring by ring and pulls out into one line. The object goes dark and is gone |
| The phone, the party | The same line from the side, running away from you, cut wherever somebody reached for the phone |
| Nothing happens | Flat and dark. A hoop crosses it and leaves the music lit behind, true gaps between tracks |
| Then it chooses | The opening lights, the segments cross on arcs into the real running order |
| The hard part | The macro: rings slip and lock. A mono readout converges with them |
| Never going to meet | The exploded stack |
| Heard all of it | The finished mix as one unbroken line, the hoop crossing it, a timecode counting to 15:35 |
| Put the phone down | The whole mix, flat and brightest, on top of the real output of the real run |
| A downbeat | Two hairline ribbons of real bars slip, lock at the tempo they really met at, and fuse on a real downbeat. Borrowed from B, drawn as a tube of hairlines |
| The stage, the founder | The one ribbon, fading. DJ Zaino gets his own beat at heading size |
| Steps, price | The mix stands on its end, quiet |
| The close | Every point goes home: the mark as a dot matrix, the finished mix's own shape lit inside it |

The line runs horizontal on wide screens and vertical on phones where the layout allows. The object appears in three scenes out of eleven.

## Real data

Everything that lights up is read from the analysis of tracks 31 to 40, the CC-licensed test tracks, and one real run of them, `work/out/lift_new10_final`. Only derived numbers ship: no audio, titles or lyrics.

| On screen | Source |
|---|---|
| The points on the surface, and the line through "Then it chooses" | Three-band loudness of all ten tracks. Gaps are real track boundaries, widths real lengths |
| Running order | That run's deck order |
| The closed line, and the shape inside the mark | That run's own `mix.mp3`, three-band loudness, measured by `derive-data.mjs` with ffmpeg |
| Tracklist at "Put the phone down" | That run: start time from `deck_spans.json`, BPM, Camelot key and energy (rounded to 1-10, as `APP-MICROCOPY.md` specifies) from each track's `profile.json`. Length 15:35 |
| "99.995 / 96.997 BPM", converging on 98.496 | Tempos of the real pair, and the real `meet_bpm` of that transition in that run's `mix_report.json` |
| Ribbons | Eight real bars of each of that pair. They lock at that same tempo |
| Hairline around the platter | That track's real drum part, through a follower with a 90 ms attack |
| Four plates | Sixteen real bars of one track: RMS of each separated part |

**One part is chosen, not measured:** where each track is cut in "the phone" scene (`CUT` in `thread.js`). It is a picture of skipping. The loudness underneath is still real.

**About that run.** The automatic check scored it 9.4/10 PASS, and the page shows no score. The owner has separately called a 9.4-pass join horrible, so this says nothing about how it sounds. It shows only that the numbers are what a real run printed. BPM, key and energy are estimates, energy a heuristic; the app's tracklist says so, and the homepage, by the owner's rule on warnings, does not.

## Decisions

- **Unrolled, not ring.** The critic proposed "one complete lit ring" at "Put the phone down". I used the unbroken line instead: a ring is another disc, and the line is the idea of the page.
- **No screen-space masking.** The clearing light that made the black rectangles is gone. In the three "line" scenes the layout measures the space it left (`.line-box`) and the film puts the line there, so type and line cannot meet. Elsewhere the keyframes place the picture away from the words.
- **Lattice, not random.** Points sit on rings at fixed stations. Random stipple read as sand. Lower quality tiers draw an even subset of the same lattice.
- **The mark sits on the pixel grid.** Otherwise the dots shimmer into moire. Its outline is walked along the symbol's own path, so the geometry is exact, upright and single. Bloom is nearly off in that frame. It does mean the closing frame's mark is built of dots, which the critic asked for; the crisp vector logo stays in the header.
- **The closing button is `position: sticky` at the end of `<main>`.** It holds the bottom of the screen through the close, then rides up with the footer. Scrolling can only bring it closer. The logo stays on throughout, and the last frame moves up ahead of the footer so nothing wipes the mark.
- **Sound demo slot removed.** The owner dropped the demo for now. `HOMEPAGE.md` section 4 still has the copy.
- **No GSAP.** Its licence is the Standard no-charge licence, not open source. The scroll timeline is about 40 lines: monotone cubic interpolation in `film.js`. No scroll hijacking.
- **Questions are not on this page.** The FAQ has rights wording, and the brief keeps the homepage to footer links on that. `/questions` must carry it.
- **"Coming later." is in the footer, unchanged.**
- **Two identical buttons never share a screen.** The header's price and button step aside whenever the page's own button is showing.

## Owner's call

- **Copy I changed to stop repeats** (the critic's list; approved copy, so reversible): hero lede now "It returns one continuous DJ mix, listened to from start to finish."; "It listens first."; "Sonobolt listens to the finished mix, end to end."; the founder line split into a heading and a line.
- **The four weak lines the critic flagged are untouched,** because they are approved copy: "It plays as if a DJ were playing...", "The move from one to the other sounds intended.", "The method stays with us.", "What falls short is reworked or held back."
- **"Bring the music." at the close** now sits close to the hero's "Bring the songs." I left it as a bookend.
- **Showing the tracklist.** A result, not a method, so I read it as inside "process stays hidden". The critic asked that the owner confirm.
- **`HOMEPAGE.md` still has the old hero line.** That file is outside this folder.

## Before launch

- **Legal details are not on the page.** Terms 1.1 and Stripe's website checks need this in the footer: company name, address, licence details, email and phone. They render nowhere today, the footer shows `© 2026 Sonobolt`, and `build.mjs` refuses to build if a bracketed placeholder reaches the HTML. Fill in the real values from the owner. Until then this page cannot launch.
- **Black point** is the brand's `#0B0B0C`, including in the render, so the film and page share one ground.

## Fallbacks

Stills, not WebGL, for `prefers-reduced-motion`, Save-Data, 2 GB memory or less, 2 cores or less, and software renderers. Starting the film gets one budget of 4 s from the moment its code has arrived; past it, stills stay for that visit and the compile that was running is thrown away. Once running, the engine judges speed on the clock: over 50 ms a frame in the first second goes straight to stills; later it steps down through four tiers, then hands back to stills. A lost WebGL context does the same. A locked 30 Hz, as on a phone in low-power mode, stops the stepping. Links to anchors, focus and the copy all work without the film. With no JavaScript the copy, the tracklist and the readouts read as a plain page.

The budget is a guess. It could send a good phone with a cold shader cache to stills, and only a real phone can say. It is `START_BUDGET` in `main.js`.

## Test flags

`?gl` skips device checks. `?still` forces stills. `?gl&freeze&p=4.7` holds one frame, where `p` is scene plus progress. `window.__sb.seek(p)` jumps there.

## Measured

Localhost, this machine only (Intel Arc integrated GPU, 120 Hz panel, Chrome headless, not gzipped by the dev server). Scrolling the whole page in 30 s, top quality tier held, 0 console errors or warnings on a normal load. The phone numbers are a desktop GPU with a phone viewport.

| | Desktop 1440 x 900 | Phone layout 390 x 844 at 3x |
|---|---|---|
| Median / 99th percentile / worst frame | 8.3 / 16.6 / 25 ms | 8.3 / 8.6 / 17 ms |
| Page length | 20.8 screens | 20.8 screens |
| Share of scroll with no heading | 23.8% | 23.9% |
| Hero at rest: brightness of the picture band over 9 s (critic: swing of 2.4 times on phone, target about 10%) | 2.2% | 11.8% |
| Closing button fully white and hittable (critic: 175 / 140 px) | 800 px of scroll, then to the end | 920 px of scroll, then to the end |
| Button covered, logo hidden at the end | Never, never | Never, never |
| Header links end at the button's edge, six loads (critic: wrong in 4 of 6) | 6 of 6 | n/a |
| Lowest text contrast, every 0.05 of the film, text at 92% opacity or more | 10.7:1 | 10.7:1 |
| Reduced motion | Stills, film not loaded, lowest 10.7:1 | Stills, film not loaded, lowest 10.7:1 |
| Horizontal overflow at 360 x 640, 844 x 390, 820 x 1180, 2560 x 1440 | None | |

The contrast and frame-time sweep ran one build before the final layout touches: the mark's size, the last frame moving ahead of the footer, and a wider gap under "Put the phone down." The end-of-page check and that scene's contrast were rerun on the final build.

**Film start.** First visit on a cold shader cache: 1.2 to 1.9 s from navigation on both sizes, over three fresh browsers each. The previous build measured the same way: 1.2 to 2.2 s. So this is not fixed, only trimmed. Most of it is the graphics driver compiling shaders (about 0.35 s) and building the light room (about 0.25 s). A repeat visit, with shaders cached, is live about 0.2 to 0.75 s after load. The poster's 1.6 s fade from dark covers most of the wait, so nothing visibly stalls, but the film's motion does not begin at once.

**Weak graphics.** Software graphics forced with `?gl`, phone at 2x: stills at 5.0 s after load, down from 10.9 s. That is the 4 s start budget plus the time to fetch and begin. Without `?gl`, software renderers go to stills at once. In that forced run three.js logs one console warning, that `KHR_parallel_shader_compile` is not supported.

**Not tested by anyone: a real phone, a real weak laptop, Safari or iOS.** This machine's Playwright has no WebKit. CPU and software-graphics proxies say little about a real phone's GPU, heat or 30 Hz lock, and the 4 s budget has never met one. Touch inertia on the sticky button has not been felt. Not tested: sound, because there is none. No real person has been asked what the last frame is, which is the critic's test ("if any says a record, it has failed"), or what the line is: it may say "coil" or "spring" to someone.

## Preview

`preview/*.jpg` are frames: `desktop-*` and `phone-*` held at one point of the film, `seq-*` caught mid-scroll, `*-footer` the very end of the page, `reduced-*` with reduced motion. There is no scroll recording: Playwright here lacks its recorder and nothing was downloaded.
