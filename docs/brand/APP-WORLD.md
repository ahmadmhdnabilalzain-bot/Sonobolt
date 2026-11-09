# The app pages in the Sonobolt world (design for owner approval)

9 November 2026. Branch `claude/app-world-design-20261109`, draft PR "Design: app pages in the Sonobolt world (for owner approval)". **Nothing here is merged or live.** It is a working prototype on the real app pages (PR #235), rendered against the real app with the fake engine, for the owner to judge before the build is finished.

Owner, 9 November: the app pages are "practical, but very basic, extremely basic … I want the whole web app to look like someone is diving into the future of music, technology, something really, really advanced", and every motion at 60 frames a second ("I don't want anything slow").

## The idea

The home page's four scenes (Desk, Lock, Driver, Range) stop being a show about a mix that someone else made. **The customer's own order travels through the same world.** One canvas sits behind the words on every app page; the words stay in normal page flow above it, on ink, never on top of the brightest part of the picture.

- Phone: the world shows through a window at the top of the page, under the header, and runs on under the words behind a scrim.
- Desktop: the words keep their side (left; right in Arabic) and the world takes the other half of the screen.
- Arabic: the world moves to the left of the screen and the cut's light follows it. Same scenes, same motion.

## Page by page

| Page | Station | What moves, and what drives it | What it does not claim |
|---|---|---|---|
| Create, empty | Lock: empty glass and the now line | Nothing yet: the line waits | |
| Create, adding songs | Lock: one lane per song | Each song's waveform in the trade's colours (blue lows, amber mids, white highs), **read in the customer's browser from the file they picked** (WebAudio decode, `src/app/world/peaks.js`). The lane's length is the song's real length. While a song is being read its lane is a thin line with light running along it; when it is read, the waveform is drawn out from the now line in 0.45 s. The camera pulls back as lanes are added, so the stack visibly grows with the estimate beside it | The bands are a one-pole split at 200 Hz and 2.5 kHz (6 dB per octave): a picture of the song, not an engineer's measurement. Nothing is uploaded by this code; the order uploads the files as before |
| Create, a .zip | Lock: a sealed slab | The zip is not opened in the browser. Its lane is a closed slab with a lit outline whose length comes from its size (40 kB a second) | Says less on purpose: no waveform for songs the page has not read |
| Confirm | Lock, from above | The whole set at once. While the order uploads, each lane fills white along its length as its own bytes go (the page's real upload progress) | |
| Order progress | Desk → Lock → Driver → Range | **Only `GET /api/jobs/{id}`**: state and overall percent (`views.public_job`). Up to 21 % (upload and the first part of the work): Desk, one channel per song. 21 to 79 %: Lock, the lanes again, with the server's own tempo for each song drawn as phrase lines once it is known. 79 % and over: Driver. "Held for a listen": Driver, still, dimmed. Ready: Range. The bands come from `views.STAGE_SHARE`, so the camera moves when the work really moves on. Each change passes through the home page's point of light (0.62 s) | Stage names are never shown (the owner keeps the process private). The Desk's meters show each song's own measured level from the browser read, one song at a time for 6 s; the faders sit at the server's energy for each song once it is known. **The engine has no faders**: as on the home page, this is a reading shown on a desk, not what the engine did. The Driver's cone moves with the current song's measured low band from the same read |
| Ready / download | Range | The finished set as a landscape: the songs end to end, each by its real length, ridges of light where one song meets the next, the slit of light running through the whole set in 60 s | **It is not the finished mix.** The API exposes no signal of the mix itself, so this is the customer's songs as read in their browser. Sped up, and said so here. See "Proposed API addition" |
| My mixes, sign up, sign in, account, Terms, Privacy, the expired-link page | Range, calm | The home page's measured mix (`concepts/data/mix.js`, numbers only, no audio), seen low from the side, dimmer, behind a heavier scrim | It is the home page's reference mix, not the customer's |

If the page was reloaded or came back from Stripe, the browser read is gone: the lanes become plain lines from the server's track list (tempo and energy only, drawn at equal length because the API gives no length per song), the meters stay dark and the cone stays still. **The motion says less; it never makes numbers up.**

## When it does not run

| Case | What the customer gets |
|---|---|
| `prefers-reduced-motion: reduce` | The same world as still frames: drawn once on each change (a song read, a stage reached), no camera drift, no reveal, no cut |
| No WebGL2, Save-Data, `?still`, or a lost context | three.js is never fetched. The page is the plain ink it is today |
| The module fails to load | Nothing: the page scripts post their state to `window.__sbw` and never wait for an answer (`ui/parts.js` `world`) |

The form never waits on the world. Song reading is time-sliced (4 ms of work, then a frame) and runs one song at a time; files over 80 MB are not read here and get a sealed lane.

## Performance, measured on this PC

**No phone was tested.** These numbers are Microsoft Edge (Chromium) on this PC's Intel Arc, headless with the GPU on (`--use-angle=d3d11`), `?level=0` (quality ladder off, so the full cost). A 390 x 844 phone viewport at device scale 2 is emulated, which tests the canvas size and layout, not a phone's GPU, Safari, heat or Low Power Mode. CPU throttling slows JavaScript only.

Each row: about 5 s of frames in the page's live mode (`site-v3/tools/world_capture.py perf`), the real app with the fake engine, 5 synthetic songs. The browser ran the display at 120 Hz, so 8.3 ms is a full-rate frame.

| Page, moment | View | CPU | Frames | rAF Hz | p50 / p95 / p99 / worst ms | Over 17.5 ms | JS p95 ms | Draws | Triangles | Canvas |
|---|---|---|---|---|---|---|---|---|---|---|
| create, empty | phone | 1x | 602 | 120 | 8.3 / 8.4 / 8.5 / 8.5 | 0% | 0.5 | 1 | 2 | 780x1688 |
| create, adding 5 songs (decoding in this browser) | phone | 1x | 960 | 120 | 8.3 / 8.4 / 8.6 / 25 | 0.1% | 0.4 | 1 | 2 | 780x1688 |
| create, 5 lanes at rest | phone | 1x | 601 | 120 | 8.3 / 8.4 / 8.5 / 8.5 | 0% | 0.3 | 1 | 2 | 780x1688 |
| create, scrolling | phone | 1x | 592 | 120 | 8.3 / 8.4 / 8.5 / 91.6 | 0.17% | 0.4 | 1 | 2 | 780x1688 |
| create -> confirm (transition) | phone | 1x | 366 | 120 | 8.3 / 8.4 / 8.6 / 8.7 | 0% | 0.4 | 1 | 2 | 780x1688 |
| confirm -> order placed, upload (transition) | phone | 1x | 560 | 120 | 8.3 / 8.4 / 8.5 / 16.6 | 0% | 0.7 | 4 | 1082 | 780x1688 |
| progress: Desk | phone | 1x | 482 | 120 | 8.3 / 8.4 / 8.5 / 8.8 | 0% | 0.4 | 4 | 1082 | 780x1688 |
| progress: cut into Lanes, then at rest | phone | 1x | 724 | 120 | 8.3 / 8.4 / 8.5 / 8.6 | 0% | 0.5 | 1 | 2 | 780x1688 |
| progress: cut into Driver, then at rest | phone | 1x | 724 | 120 | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 0.4 | 2 | 9792 | 780x1688 |
| progress: cut into Range, then at rest | phone | 1x | 725 | 120 | 8.3 / 8.4 / 8.5 / 24.9 | 0.14% | 0.4 | 1 | 88000 | 780x1688 |
| sign-up | phone | 1x | 602 | 120 | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 0.4 | 1 | 88000 | 780x1688 |
| my-mixes | phone | 1x | 601 | 120 | 8.3 / 8.4 / 8.6 / 8.7 | 0% | 0.4 | 1 | 88000 | 780x1688 |
| account | phone | 1x | 600 | 120 | 8.3 / 8.4 / 8.5 / 8.6 | 0% | 0.3 | 1 | 88000 | 780x1688 |
| create, empty | phone | 4x | 602 | 120 | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 2.6 | 1 | 2 | 780x1688 |
| create, adding 5 songs (decoding in this browser) | phone | 4x | 939 | 120 | 8.3 / 8.5 / 16.6 / 58.3 | 0.75% | 1.9 | 1 | 2 | 780x1688 |
| create, 5 lanes at rest | phone | 4x | 598 | 120 | 8.3 / 8.4 / 8.5 / 41.6 | 0.17% | 2 | 1 | 2 | 780x1688 |
| create, scrolling | phone | 4x | 603 | 120 | 8.3 / 8.4 / 8.5 / 16.7 | 0% | 1.9 | 1 | 2 | 780x1688 |
| create -> confirm (transition) | phone | 4x | 369 | 120 | 8.3 / 8.4 / 8.5 / 33.3 | 0.27% | 2.3 | 1 | 2 | 780x1688 |
| confirm -> order placed, upload (transition) | phone | 4x | 563 | 120 | 8.3 / 16.6 / 25 / 58.3 | 1.24% | 5.1 | 4 | 1082 | 780x1688 |
| progress: Desk | phone | 4x | 481 | 120 | 8.3 / 8.4 / 8.5 / 16.7 | 0% | 3 | 4 | 1082 | 780x1688 |
| progress: cut into Lanes, then at rest | phone | 4x | 492 | 120 | 8.3 / 8.4 / 8.6 / 8.7 | 0% | 2 | 1 | 2 | 780x1688 |
| progress: cut into Driver, then at rest | phone | 4x | 727 | 120 | 8.3 / 8.4 / 8.5 / 16.9 | 0% | 3.1 | 2 | 9792 | 780x1688 |
| progress: cut into Range, then at rest | phone | 4x | 724 | 120 | 8.3 / 8.4 / 8.5 / 83.3 | 0.28% | 2.6 | 1 | 88000 | 780x1688 |
| sign-up | phone | 4x | 602 | 120 | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 2.1 | 1 | 88000 | 780x1688 |
| my-mixes | phone | 4x | 601 | 120 | 8.3 / 8.4 / 8.5 / 8.5 | 0% | 1.2 | 1 | 88000 | 780x1688 |
| account | phone | 4x | 602 | 120 | 8.3 / 8.4 / 8.5 / 8.6 | 0% | 1.6 | 1 | 88000 | 780x1688 |
| create, empty | desktop | 1x | 602 | 120 | 8.3 / 8.4 / 8.5 / 8.6 | 0% | 0.4 | 1 | 2 | 1440x900 |
| create, adding 5 songs (decoding in this browser) | desktop | 1x | 966 | 120 | 8.3 / 8.4 / 8.5 / 16.6 | 0% | 0.4 | 1 | 2 | 1440x900 |
| create, 5 lanes at rest | desktop | 1x | 602 | 120 | 8.3 / 8.4 / 8.5 / 8.6 | 0% | 0.4 | 1 | 2 | 1440x900 |
| create, scrolling | desktop | 1x | 603 | 120 | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 0.4 | 1 | 2 | 1440x900 |
| create -> confirm (transition) | desktop | 1x | 358 | 120 | 8.3 / 8.4 / 16.7 / 33.3 | 0.84% | 0.5 | 1 | 2 | 1440x900 |
| confirm -> order placed, upload (transition) | desktop | 1x | 569 | 120 | 8.3 / 8.4 / 8.5 / 8.8 | 0% | 0.6 | 4 | 1082 | 1440x900 |
| progress: Desk | desktop | 1x | 481 | 120 | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 0.5 | 4 | 1082 | 1440x900 |
| progress: cut into Lanes, then at rest | desktop | 1x | 723 | 120 | 8.3 / 8.4 / 8.5 / 8.6 | 0% | 0.5 | 1 | 2 | 1440x900 |
| progress: cut into Driver, then at rest | desktop | 1x | 725 | 120 | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 0.5 | 2 | 9792 | 1440x900 |
| progress: cut into Range, then at rest | desktop | 1x | 724 | 120 | 8.3 / 8.4 / 8.5 / 41.6 | 0.14% | 0.4 | 1 | 88000 | 1440x900 |
| sign-up | desktop | 1x | 602 | 120 | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 0.4 | 1 | 88000 | 1440x900 |
| my-mixes | desktop | 1x | 603 | 120 | 8.3 / 8.4 / 8.5 / 8.5 | 0% | 0.4 | 1 | 88000 | 1440x900 |
| account | desktop | 1x | 601 | 120 | 8.3 / 8.4 / 8.5 / 8.6 | 0% | 0.4 | 1 | 88000 | 1440x900 |
| create, empty | desktop | 4x | 600 | 120 | 8.3 / 8.4 / 8.5 / 16.6 | 0% | 2.7 | 1 | 2 | 1440x900 |
| create, adding 5 songs (decoding in this browser) | desktop | 4x | 863 | 120 | 8.3 / 16.7 / 41.5 / 108.3 | 1.51% | 3.3 | 1 | 2 | 1440x900 |
| create, 5 lanes at rest | desktop | 4x | 597 | 120 | 8.3 / 8.4 / 16.6 / 16.7 | 0% | 2.7 | 1 | 2 | 1440x900 |
| create, scrolling | desktop | 4x | 589 | 120 | 8.3 / 8.4 / 16.7 / 33.3 | 0.34% | 2.1 | 1 | 2 | 1440x900 |
| create -> confirm (transition) | desktop | 4x | 376 | 120 | 8.3 / 8.4 / 16.7 / 41.7 | 0.53% | 2.1 | 1 | 2 | 1440x900 |
| confirm -> order placed, upload (transition) | desktop | 4x | 590 | 120 | 8.3 / 8.6 / 33.3 / 58.3 | 1.86% | 4 | 4 | 1082 | 1440x900 |
| progress: Desk | desktop | 4x | 472 | 120 | 8.3 / 8.4 / 16.7 / 16.8 | 0% | 4.2 | 4 | 1082 | 1440x900 |
| progress: cut into Lanes, then at rest | desktop | 4x | 723 | 120 | 8.3 / 8.4 / 8.6 / 16.7 | 0% | 2.6 | 1 | 2 | 1440x900 |
| progress: cut into Driver, then at rest | desktop | 4x | 691 | 120 | 8.3 / 16.6 / 16.8 / 33.4 | 0.87% | 4.3 | 2 | 9792 | 1440x900 |
| progress: cut into Range, then at rest | desktop | 4x | 721 | 120 | 8.3 / 8.4 / 8.5 / 41.8 | 0.14% | 2 | 1 | 88000 | 1440x900 |
| sign-up | desktop | 4x | 602 | 120 | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 2.4 | 1 | 88000 | 1440x900 |
| my-mixes | desktop | 4x | 593 | 120 | 8.3 / 8.4 / 16.7 / 16.9 | 0% | 2.9 | 1 | 88000 | 1440x900 |
| account | desktop | 4x | 598 | 120 | 8.3 / 8.4 / 8.8 / 16.7 | 0% | 2.6 | 1 | 88000 | 1440x900 |

**Against the owner's floor (p95 at or under 16.7 ms):** met in every row, phone and desktop, at normal and at 4x slower CPU. The worst p95 is 16.7 ms (desktop, 4x CPU, while songs are being read).

**Not yet met: "no long frames".** Single frames over 25 ms remain at four moments, worst under 4x CPU:
- while a song is being read (the browser's own decode and the copy of its samples; up to 58 ms on the phone at 4x, 108 ms on the desktop at 4x, 25 ms at normal speed),
- when the order starts uploading (the browser packing the files into one request; up to 58 ms at 4x),
- the first frame of the Range cut (the set's landscape is built then; up to 83 ms at 4x, 25 to 42 ms at normal speed),
- one frame of some page swaps (the page script replacing the form; up to 42 ms at 4x).
A single long frame at a cut falls under the point of light, where the picture is ink, but it is still a dropped frame. Fixes for the build: build the Range landscape a few rows per frame while the job is in the Driver; read songs one slice per frame from a worker after the browser decodes them; start the upload on the frame after the click.

Before the fixes in this branch (all programs compiled when the page opens, the landscape built without sorting, one texture reused) the first Desk frame took 58 ms and the Range cut up to 158 ms.

Budget against the home page's: one render pass (no depth of field on these pages), draws and triangles as in the table, three.js 145 kB gzip fetched once and cached (`/assets/w/live-*.js`), the calm pages' reference data 72 kB gzip, the entry module under 1 kB. The quality ladder is the home page's (a smaller canvas at rest when the 90th percentile frame is over 18.5 ms; a steady 30 Hz is left alone).

## Content-Security-Policy

One change, in `security.page_csp` and `sitepage.csp`: `script-src` is now `'self'` plus the page's own inline script hashes. That allows the self-hosted world modules under `/assets/w/` (served as `text/javascript`, with `nosniff`). Nothing else changes: no `unsafe-inline`, no `unsafe-eval`, no other host, `connect-src 'self'` as before. `'self'` would also allow any other script file this host served; the host serves only these modules, its own fonts and SVGs, JSON, and audio, and `nosniff` stops a non-script type from running. `tests/test_lean_web_site_pages.py` now checks the exact `script-src` and that the module is served as JavaScript.

## Proposed API addition (not built)

For the Ready page to show **the finished mix itself** rather than the customer's songs end to end:

`GET /api/jobs/{id}/shape`, same owner check as `GET /api/jobs/{id}`, only when the state is `ready`: `{"bands": 24, "columns": 1024, "duration_s": …, "data": "<base64, 24 x 1024 bytes>"}`, the finished mix's band levels (dB, 0 to 255) across its whole length, written once when the mix is rendered. About 33 kB as base64, no audio, nothing about how the mix was made. Optionally a `start_s` per track in the same answer, so the landscape can mark where each song comes in. Until the owner says yes, it is not built.

## Open questions only the owner can answer

1. On the phone, is the window onto the world at the top of each page the right size, or should the world run full screen behind the words (harder to read)?
2. Order progress: should the camera visit all four stations, or stay in the Lock and only change light, which is calmer?
3. The calm pages (sign up, account, legal) show the home page's reference landscape. Keep it, or make those pages plain ink?
4. The Ready landscape is the customer's songs, not the mix. Build the proposed `/shape` answer so it is the mix?

## How to see it

```
cd site-v3 && npm ci --ignore-scripts && (cd concepts && npm ci --ignore-scripts) && node build.mjs --app
python site-v3/tools/world_capture.py OUT_DIR stills clips perf     # the app with the fake engine; Edge; ffmpeg on PATH or FFMPEG=
python site-v3/tools/world_sheet.py OUT_DIR                         # contact-sheet.jpg
```

Any app page takes `?hud` for a live frame readout and `?still` to see the page without the world. `world_capture.py` holds the fake engine at each step so a still can be taken at each stage; its songs are synthetic (ffmpeg tones and noise in a dance pattern at five tempos), not anyone's music. Clips are rendered frame by frame at exact 1/60 s steps (`?capture`), with the page's CSS animations stepped on the same clock, so they are true 60 fps files; they do not show that a phone draws 60 frames a second.

## Skills used

| Skill | What it changed |
|---|---|
| `frontend-design:frontend-design` | One memorable thing per page (the customer's own lanes, then their set) and everything else quiet; the subject's own vernacular (trade waveform colours, desk, cone) instead of decoration; the plan-then-review pass that moved the world out from under the words |
| `vectorlab-ux-skills:motion` | Only transform, opacity and the canvas animate; no bounce; durations kept short (reveal 0.45 s, cut 0.62 s, camera settles in about 0.4 s) and no motion waits on the customer |
| `vectorlab-ux-skills:reduced-motion` | Reduced motion gets still frames, redrawn on each change, never a camera drift, reveal or cut; the state is always in the words too (title, percent, the list), never in motion alone |
| `ecc:make-interfaces-feel-better` | Tabular figures where numbers change (already in place), scoped transitions, nothing blocks input during a fade |
| `ecc:motion-advanced` | Loaded; it is written for React and the `motion` library, so only its rule that loops pause in a hidden tab applied (rAF does that here) |

Asked for but not loaded in this phase, for lack of time: `ui-consistency:design` and `finding-patterns`, `impeccable:impeccable`, `design-skills:design-critique`, `ecc:motion-foundations`, `ecc:motion-patterns`, `ecc:motion-ui`, the `animatedwebs` skills, `design-skills:design-elevation` and `interaction-design`, `vectorlab-ux-skills:transitions`, `superdesign`, `21st:21st-ui-explore`. No critic has judged these frames: the owner's eye is the first.
