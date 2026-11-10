# The app pages in the Sonobolt world

Design approved by the owner on 10 November 2026 ("Build it"), as version 2 below. Branch `claude/app-world-design-20261109`, PR #239. This page says what each app page shows, what real data drives it and its limits, the `/shape` answer, the measured frame times and the security policy.

## What the owner asked

- 9 Nov, first brief: the app pages are "practical, but very basic, extremely basic … I want the whole web app to look like someone is diving into the future of music, technology, something really, really advanced." Every motion at 60 frames a second.
- 9 Nov, on the first prototype: drop the mix-progress experience. "When he's uploading, there should be a type of animation showing how your songs are being uploaded, get ready for your mix … elegant, in a very professional language … But after that, songs upload completed, and that's it. I don't want to show him how I'm analyzing and a percentage for the progress … no one will stay 1 hour waiting."
- Coordinator, same day: the world full screen behind the words on phones; no long frames during upload, song reading and page changes; build the proposed `/shape` answer so the Ready page shows the actual mix.

So the first version's tour of the job (Desk, Lock, Driver, Range driven by the job's percent) is gone, with every percentage and stage on the customer's pages. **The upload is the hero.**

## Page by page

| Page | The world | What drives it | Limits |
|---|---|---|---|
| Create, empty | The Lock glass and its now line | Nothing yet | |
| Create, adding songs | One lane per song, the waveform in the trade's colours (blue lows, amber mids, white highs), drawn out from the now line in 0.45 s when the song has been read | **The customer's own files, read in their browser** (WebAudio, decoded at 11 kHz, `src/app/world/peaks.js`); the lane's length is the song's real length. The camera pulls back as lanes are added | The bands are a one-pole split at 200 Hz and 2.5 kHz: a picture of the song, not a measurement. Nothing is uploaded by this code |
| Create, a .zip | A sealed slab with a lit outline | Its length from its size (40 kB a second) | The zip is not opened in the browser: it says less on purpose |
| Confirm | The whole set from above | | |
| **Upload (the hero)** | The screen clears to the title "Sending your songs", one line ("2 of 5 in") and the world. Each lane fills with light along its length as its own bytes go, a bright edge at the front; when every byte of a song is there, the lane locks with a flash and rests brighter, sealed at both ends. The camera rises from the glass to above the set with the share of bytes sent | **The browser's real upload progress** (`xhr.upload`), per file in the order they travel | |
| Upload, checking | "All in. Checking your files. This can take up to a minute and a half." One line of light scans every lane together | All bytes sent, the answer not yet back: the server's malware check (up to about 90 s when the scanner starts cold) | The scan line is a sign of work going on, not progress: nothing is known about how far the check is |
| Your songs are in | "Your songs are in." / "We're making your mix now. You can close this page: we'll email you the moment it's ready." The locked lanes rest, a slow light moving down them | The order answer | **No percent, no stage, no tracklist while it is made.** After a reload the page has no songs read, so it shows the calm landscape |
| Ready / download | **The finished mix as a landscape**: its own band levels, lows down the spine, about 150 s of it in view, the slit of light running through the whole mix in 60 s | `GET /api/jobs/{id}/shape` (built in this version, below) | Sped up, and said so here. If the shape cannot be read, the calm landscape stays |
| My mixes | Calm landscape. Each mix says "Being made", "Ready …" or that it has expired, with no percent | The account's own mixes | |
| Sign up, sign in, account, Terms, Privacy, expired link | Calm landscape: the home page's measured mix (`concepts/data/mix.js`, numbers only) | | It is the home page's reference mix, not the customer's |

Desk and Driver stay on the home page; on the app pages they would have needed numbers the app does not give the customer without showing the process.

Phone: the world runs full screen behind the words, its centre a little below the middle, so the title and the line sit above the lanes. A scrim keeps the words on ink; while the page scrolls into reading, the world quietens (`--w-dim`). On the upload and "songs are in" screens the scrim is lighter, because the world is the subject there. Desktop: the words keep their side (left; right in Arabic), the world the other half. Arabic: the first song's lane is on the right.

## When it does not run

| Case | What the customer gets |
|---|---|
| `prefers-reduced-motion: reduce` | The same world as still frames, drawn once per change (a song read, a lane locked, the check started): no drift, no reveal, no scan movement, no cut. The words always say the state too |
| No WebGL2, Save-Data, `?still`, a lost context | three.js is never fetched; the page is plain ink |
| The module fails | Nothing: page scripts post their state to `window.__sbw` and never wait for an answer |

## The `/shape` answer (built)

`GET /api/jobs/{id}/shape` (`src/djai/lean/web/shape.py`, route in `routes/mixes.py`):

- Only for the signed-in account that placed the order. Not signed in: 401. Anyone else: the same 404 as a mix that does not exist. Expired: 410. Not ready: 404. Ready but its shape could not be read: 204 (nothing to draw, not an error).
- Body: `{"bands": 16, "columns": 512, "duration_s": …, "data": "<base64, 16 x 512 bytes>"}`: band levels from 40 Hz to 4 kHz (log spaced), -60 to 0 dB as 0 to 255, each column the mean of up to 8 short spectra in its stretch of the mix. 16 numbers per 1/512 of the mix (about 28 s of a four-hour mix): no audio, nothing that could rebuild it, no title. About 11 kB.
- **Made once, by the job's worker, when the mix is rendered** (`pipeline.describe`), and stored in the job's result as `mix_shape`. The request only reads that record: **no web request decodes audio** (a security review asked for this: decoding on request let a few parallel requests exhaust memory on the scale-to-zero app). The worker streams ffmpeg's output (mono, 8 kHz) in fixed 64 kB blocks into a fixed-size accumulator, so memory does not grow with the mix's length, and computes at most 8 spectra per column, so the work is bounded too. A mix it cannot be read from still goes out; the page then shows its calm landscape.
- Measured on this PC on a 19-minute mix: 7.8 s in the worker, 0.5 MB peak Python memory, 10.9 kB stored. By that rate a four-hour mix takes about 100 s, inside the render's own time.
- Deleted with the mix (`retention.purge_job_audio`). Not in the job's public answer. `Cache-Control: private, no-store`.
- Tests: `tests/test_lean_web_shape.py`: the levels follow where the energy is; the size is fixed whatever the length; the accumulator holds a fixed amount for a four-hour mix; the shape is stored at finish; the request runs no ffmpeg (both `subprocess.run` and `Popen` made to fail); only the owner gets it; a mix that is not audio gets 204 and still goes out.

## Performance, measured on this PC

**No phone was tested.** Microsoft Edge (Chromium) on this PC's Intel Arc, headless with the GPU on, `?level=0&stats` (quality ladder off, so the full cost), a 390 x 844 phone viewport at device scale 2 and a 1440 x 900 desktop, at normal and at 4x slower CPU (which slows JavaScript and layout, not the GPU). The display ran at 120 Hz, so 8.3 ms is a full-rate frame. Each row is about 5 s in the page's own live mode (`site-v3/tools/world_capture.py perf`), the real app with the staged fake engine and five synthetic songs; the upload row feeds the page's own progress handler an even ramp over 4 s (see "How to see it"); the Ready row starts after the server has finished the mix, so the server's work on the same CPU is outside it.

| Page, moment | View | CPU | Frames | rAF Hz | p50 / p95 / p99 / worst ms | Over 17.5 ms | JS p95 ms | Draws | Triangles | Canvas |
|---|---|---|---|---|---|---|---|---|---|---|
| create, empty | phone | 1x | 605 | 120 | 8.3 / 8.4 / 8.6 / 33.3 | 0.33% | 0.5 | 1 | 2 | 780x1688 |
| create, adding 5 songs (read in this browser) | phone | 1x | 964 | 120 | 8.3 / 8.4 / 8.7 / 50 | 0.21% | 0.9 | 1 | 2 | 780x1688 |
| create, 5 lanes at rest | phone | 1x | 604 | 120 | 8.3 / 8.4 / 8.6 / 9.6 | 0% | 0.9 | 1 | 2 | 780x1688 |
| create, scrolling | phone | 1x | 561 | 120 | 8.3 / 8.5 / 25 / 208.3 | 1.43% | 1 | 1 | 2 | 780x1688 |
| create -> confirm (page change) | phone | 1x | 383 | 120 | 8.3 / 8.4 / 8.6 / 50.6 | 0.78% | 0.9 | 1 | 2 | 780x1688 |
| upload: songs travelling (progress ramp over 4 s) | phone | 1x | 482 | 120 | 8.3 / 8.4 / 8.6 / 33.4 | 0.41% | 0.6 | 1 | 2 | 780x1688 |
| upload: checking your files | phone | 1x | 334 | 120 | 8.3 / 8.5 / 25 / 156 | 1.5% | 0.9 | 1 | 2 | 780x1688 |
| your songs are in (page change, then at rest) | phone | 1x | 520 | 120 | 8.3 / 8.5 / 25.1 / 181.6 | 1.35% | 0.4 | 1 | 2 | 780x1688 |
| ready: the mix's landscape (cut, then at rest) | phone | 1x | 726 | 120 | 8.3 / 8.4 / 8.6 / 33.4 | 0.41% | 0.4 | 1 | 88000 | 780x1688 |
| sign-up | phone | 1x | 603 | 120 | 8.3 / 8.4 / 8.5 / 8.6 | 0% | 0.7 | 1 | 88000 | 780x1688 |
| my-mixes | phone | 1x | 601 | 120 | 8.3 / 8.4 / 8.6 / 16.7 | 0% | 0.9 | 1 | 88000 | 780x1688 |
| account | phone | 1x | 600 | 120 | 8.3 / 8.4 / 8.5 / 25 | 0.17% | 0.4 | 1 | 88000 | 780x1688 |
| create, empty | phone | 4x | 552 | 120 | 8.3 / 8.5 / 33.4 / 50 | 3.08% | 2.6 | 1 | 2 | 780x1688 |
| create, adding 5 songs (read in this browser) | phone | 4x | 901 | 120 | 8.3 / 16.7 / 33.3 / 125 | 3.33% | 2.6 | 1 | 2 | 780x1688 |
| create, 5 lanes at rest | phone | 4x | 570 | 120 | 8.3 / 8.5 / 33.3 / 58.3 | 2.11% | 2.4 | 1 | 2 | 780x1688 |
| create, scrolling | phone | 4x | 560 | 120 | 8.3 / 16.6 / 33.3 / 41.7 | 2.14% | 2 | 1 | 2 | 780x1688 |
| create -> confirm (page change) | phone | 4x | 361 | 120 | 8.3 / 8.5 / 25 / 66.7 | 2.22% | 1.9 | 1 | 2 | 780x1688 |
| upload: songs travelling (progress ramp over 4 s) | phone | 4x | 484 | 120 | 8.3 / 8.5 / 25 / 50 | 1.86% | 1.8 | 1 | 2 | 780x1688 |
| upload: checking your files | phone | 4x | 346 | 120 | 8.3 / 8.5 / 24.9 / 33.3 | 1.16% | 1.8 | 1 | 2 | 780x1688 |
| your songs are in (page change, then at rest) | phone | 4x | 2618 | 120 | 8.3 / 8.4 / 25 / 66.7 | 1.26% | 2 | 1 | 2 | 780x1688 |
| ready: the mix's landscape (cut, then at rest) | phone | 4x | 620 | 120 | 8.3 / 16.6 / 50.1 / 108.4 | 3.71% | 2.6 | 1 | 88000 | 780x1688 |
| sign-up | phone | 4x | 518 | 120 | 8.3 / 24.9 / 33.3 / 50 | 5.02% | 2.6 | 1 | 88000 | 780x1688 |
| my-mixes | phone | 4x | 558 | 120 | 8.3 / 8.8 / 25.1 / 41.6 | 2.33% | 2.5 | 1 | 88000 | 780x1688 |
| account | phone | 4x | 543 | 120 | 8.3 / 16.6 / 33.4 / 66.7 | 3.31% | 3.2 | 1 | 88000 | 780x1688 |
| create, empty | desktop | 1x | 603 | 120 | 8.3 / 8.4 / 8.6 / 17.1 | 0% | 0.5 | 1 | 2 | 1440x900 |
| create, adding 5 songs (read in this browser) | desktop | 1x | 983 | 120 | 8.3 / 8.4 / 8.6 / 33.3 | 0.41% | 0.4 | 1 | 2 | 1440x900 |
| create, 5 lanes at rest | desktop | 1x | 593 | 120 | 8.3 / 8.4 / 16.6 / 41.7 | 0.34% | 0.3 | 1 | 2 | 1440x900 |
| create, scrolling | desktop | 1x | 612 | 120 | 8.3 / 8.4 / 8.5 / 25 | 0.33% | 0.4 | 1 | 2 | 1440x900 |
| create -> confirm (page change) | desktop | 1x | 385 | 120 | 8.3 / 8.4 / 25 / 58.3 | 1.04% | 0.4 | 1 | 2 | 1440x900 |
| upload: songs travelling (progress ramp over 4 s) | desktop | 1x | 512 | 120 | 8.3 / 8.4 / 8.5 / 25.1 | 0.39% | 0.4 | 1 | 2 | 1440x900 |
| upload: checking your files | desktop | 1x | 346 | 120 | 8.3 / 8.5 / 41.5 / 84.4 | 1.45% | 0.4 | 1 | 2 | 1440x900 |
| your songs are in (page change, then at rest) | desktop | 1x | 546 | 120 | 8.3 / 8.4 / 16.8 / 68.5 | 0.92% | 0.3 | 1 | 2 | 1440x900 |
| ready: the mix's landscape (cut, then at rest) | desktop | 1x | 710 | 120 | 8.3 / 8.5 / 16.6 / 33.3 | 0.42% | 0.4 | 1 | 88000 | 1440x900 |
| sign-up | desktop | 1x | 604 | 120 | 8.3 / 8.4 / 9 / 25 | 0.33% | 0.4 | 1 | 88000 | 1440x900 |
| my-mixes | desktop | 1x | 591 | 120 | 8.3 / 8.4 / 8.6 / 56.8 | 0.51% | 0.5 | 1 | 88000 | 1440x900 |
| account | desktop | 1x | 569 | 120 | 8.3 / 8.5 / 24.9 / 103.3 | 1.05% | 0.4 | 1 | 88000 | 1440x900 |
| create, empty | desktop | 4x | 557 | 120 | 8.3 / 8.6 / 25.1 / 86.2 | 1.8% | 2.8 | 1 | 2 | 1440x900 |
| create, adding 5 songs (read in this browser) | desktop | 4x | 862 | 120 | 8.3 / 16.7 / 41.6 / 166.6 | 3.36% | 2.5 | 1 | 2 | 1440x900 |
| create, 5 lanes at rest | desktop | 4x | 571 | 120 | 8.3 / 8.5 / 25.1 / 80.3 | 1.93% | 2.5 | 1 | 2 | 1440x900 |
| create, scrolling | desktop | 4x | 566 | 120 | 8.3 / 8.5 / 25 / 41.5 | 1.24% | 2.4 | 1 | 2 | 1440x900 |
| create -> confirm (page change) | desktop | 4x | 353 | 120 | 8.3 / 16.6 / 25.1 / 99.9 | 2.83% | 2.6 | 1 | 2 | 1440x900 |
| upload: songs travelling (progress ramp over 4 s) | desktop | 4x | 497 | 120 | 8.3 / 8.5 / 33.3 / 66.5 | 2.41% | 2.5 | 1 | 2 | 1440x900 |
| upload: checking your files | desktop | 4x | 358 | 120 | 8.3 / 8.4 / 25 / 25.2 | 1.4% | 2.4 | 1 | 2 | 1440x900 |
| your songs are in (page change, then at rest) | desktop | 4x | 528 | 120 | 8.3 / 8.5 / 25.1 / 58.3 | 1.89% | 2.4 | 1 | 2 | 1440x900 |
| ready: the mix's landscape (cut, then at rest) | desktop | 4x | 698 | 120 | 8.3 / 8.4 / 16.7 / 87.8 | 0.72% | 2.5 | 1 | 88000 | 1440x900 |
| sign-up | desktop | 4x | 552 | 120 | 8.3 / 13.8 / 33.4 / 41.6 | 2.72% | 2.9 | 1 | 88000 | 1440x900 |
| my-mixes | desktop | 4x | 580 | 120 | 8.3 / 8.5 / 16.7 / 58.3 | 0.69% | 3.1 | 1 | 88000 | 1440x900 |
| account | desktop | 4x | 572 | 120 | 8.3 / 8.5 / 24.9 / 92.1 | 1.4% | 2.8 | 1 | 88000 | 1440x900 |

**95% of frames at or under 16.7 ms: met in every row at normal CPU** (the highest is 8.5 ms). At 4x, one row is over: sign up on the phone, 24.9 ms, on a page where nothing happens; it was 8.4 ms in the run before. The CPU was fully taken by other work during this run (see below), and the rows' worst frames moved by up to ten times between runs.

### The four moments (`site-v3/tools/world_moments.py`)

Adding five songs, Create to Confirm, the start of the upload and the Ready page opening, each with a devtools.timeline trace so every main-thread task over 16 ms is named (what the Performance panel shows as long tasks). The songs reach the page through a drop event built in the page from files handed to a spare input beforehand, so the test's own 17.5 MB hand-over is outside every window. The Ready window starts after the server has made the mix.

**This PC was not quiet.** During every measurement on 10 November other sessions' jobs (about 20 Python worker processes) held the CPU at 100%. That inflates every frame and makes runs disagree, so the page's own work is judged by its longest main-thread task, and the worst frame is reported beside it.

Normal CPU, three rounds after the fixes (longest main-thread task / worst frame, ms):

| Moment | Round 1 | Round 2 | Round 3 |
|---|---|---|---|
| Adding five songs | none over 16 / 42 | none over 16 / 96 | 40 / 104 |
| Create to Confirm | 20 / 25 | 22 / 33 | 49 / 92 |
| Upload start | none over 16 / 17 | none over 16 / 17 | 120 / 150 |
| Ready opening | none over 16 / 42 | none over 16 / 83 | 19 / 83 |

Before the fixes, the same probe named the page's own work: Ready opening 30 to 57 ms tasks (a date formatter made in the opening frame; the browser's audio-player controls built in the opening frames; a class change on `<html>` restyling the whole page; the reference landscape's data decoded with a call per byte), adding songs 24 to 36 ms tasks (the whole list rebuilt each time a song's length arrived, and the list and the form laid out in one frame).

In rounds 1 and 2 no moment has a task of the page's over 22 ms, and the frames over 33 ms in them contain no main-thread work at all. Round 3's larger numbers came with the CPU fully taken (its upload-start task is mostly the test's own click dispatch). **The 33 ms worst-frame floor is therefore met by the page's own work in two of three rounds and not proved on this PC**; it needs a quiet PC or a phone.

At 4x slower CPU (two rounds; longest task / worst frame, ms): adding five songs 129-140 / 192-242, Create to Confirm 118-154 / 133-175, upload start 50-72 / 75-108, Ready opening 33-270 / 42-273. At that speed the browser's own layout of a new screen is the floor: the confirm screen's layout alone is 100 ms or more.

What was done: in the page, date formatters made once and warmed while idle; the audio player's controls built once out of sight on "your songs are in"; the Ready page's player and track list two frames after its title; the hero class on the scrim, not on `<html>`; the song list built in one fragment and not rebuilt when a song's length arrives; the options, estimate and bar a frame after the list; idle work given a deadline (a page that draws every frame may never be idle); the progress line sized by a `ResizeObserver`; `scrollTo` only when not at the top; blocks below the first screen with `content-visibility:auto`. In the world: songs decoded at 11 kHz in 3 ms slices, every shader compiled when the page opens, the set's texture made once and refilled, base64 decoded with a plain loop, the reference landscape made while idle. Decoding itself is not a cause: the browser decodes off the main thread (worst frame 17 ms during a decode at 4x).

## Content-Security-Policy

One change, in `security.page_csp` and `sitepage.csp`: `script-src` is `'self'` plus the page's own inline script hashes, for the self-hosted world modules under `/assets/w/` (served as `text/javascript` with `nosniff`). No `unsafe-*`, no other host, `connect-src 'self'` as before (the shape is fetched from the same origin). `tests/test_lean_web_site_pages.py` checks the exact `script-src`.

## With the length estimate (PR #236)

PR #236 quotes the mix from each song's length read in the browser (`song_seconds`) and holds the top of the band. The world already reads every song's real length when it draws its lane, so the build should read each file once and give both the quote and the lane the same length (today the world reads it only when it runs, and #236 must work without it: the page reads the length, the world takes it). The confirm and upload screens keep #236's words for the hold ("the most you can pay") and the exact-length bill; a zip is confirmed when the songs arrive, as #236 says.

## Decided (10 November 2026)

1. "We'll email you the moment it's ready" names no usual time until real orders have been measured.
2. The calm pages keep the home page's reference landscape.
3. The phone keeps the world's strength as approved (full screen, quieter behind forms).

## How to see it

```
cd site-v3 && npm ci --ignore-scripts && (cd concepts && npm ci --ignore-scripts) && node build.mjs --app
python site-v3/tools/world_capture.py OUT_DIR stills clips perf     # the app with a staged fake engine; Edge; FFMPEG=path to ffmpeg
python site-v3/tools/world_sheet.py OUT_DIR                         # contact-sheet.jpg
```

Any app page takes `?still` for the page without the world. `?hud` (a frame readout), `?stats` (`window.__stats`) and `?capture` (the world's clock set from outside) fetch `world/debug.js`; a customer's page never loads it. The capture's songs are synthetic (ffmpeg tones and noise in a dance pattern at five tempos); its fake engine's mix is those songs end to end, a real file, so the Ready landscape is read by the real `/shape`. **This PC sends 17.5 MB to itself in well under a second** (neither Chrome's network throttling nor a slow relay in front of the app slowed what the browser reports), so in the stills, clips and frame times the upload's pace is scripted: the page's own request is held, the page's real progress handler is fed an even ramp, then the real request goes. Everything drawn is the page's real code; only the pace of the bytes is set. Clips are stepped at exact 1/60 s with the page's CSS animations on the same clock: true 60 fps files, which do not show that a phone draws 60 frames a second.

## Skills used

| Skill | What it changed |
|---|---|
| `frontend-design:frontend-design` | One memorable thing per page (the customer's own lanes; the upload); everything else quiet; the subject's own vernacular |
| `vectorlab-ux-skills:motion` | Only transform, opacity and the canvas animate; no bounce; short durations (reveal 0.45 s, lock flash 0.2 s, cut 0.62 s); nothing waits on an animation |
| `vectorlab-ux-skills:reduced-motion` | Still frames under reduced motion; the state always in the words too |
| `ecc:make-interfaces-feel-better` | Tabular figures on the counts, scoped transitions, no input blocked by a fade |
| `ecc:motion-advanced` | Written for React; only its rule that loops pause in a hidden tab applied (rAF does that) |

Not loaded in this phase: `ui-consistency`, `impeccable`, `design-critique`, the other `ecc:motion-*`, `animatedwebs`, `design-elevation`, `interaction-design`, `transitions`, `superdesign`, `21st-ui-explore`. No critic has judged these frames.
