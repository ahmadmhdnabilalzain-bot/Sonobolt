# The app pages in the Sonobolt world (design for owner approval)

9 November 2026, second version. Branch `claude/app-world-design-20261109`, draft PR #239. **Nothing here is merged or live.** It is a working prototype on the real app pages, rendered against the real app with a staged fake engine, for the owner to judge.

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

- Only for the signed-in account that placed the order. Not signed in: 401. Anyone else: the same 404 as a mix that does not exist. Expired: 410. Not ready: 409.
- Body: `{"bands": 16, "columns": 512, "duration_s": …, "data": "<base64, 16 x 512 bytes>"}`: band levels from 40 Hz to 4 kHz (log spaced), -60 to 0 dB as 0 to 255, each column the mean of up to 8 short spectra in its stretch of the mix. 16 numbers per 1/512 of the mix (about 28 s of a four-hour mix): no audio, nothing that could rebuild it, no title. About 11 kB.
- **Made once, by the job's worker, when the mix is rendered** (`pipeline.describe`), and stored in the job's result as `mix_shape`. The request only reads that record: **no web request decodes audio** (a security review asked for this: decoding on request let a few parallel requests exhaust memory on the scale-to-zero app). The worker streams ffmpeg's output (mono, 8 kHz) in fixed 64 kB blocks into a fixed-size accumulator, so memory does not grow with the mix's length, and computes at most 8 spectra per column, so the work is bounded too. A mix it cannot be read from still goes out; the page then shows its calm landscape.
- Measured on this PC on a 19-minute mix: 7.8 s in the worker, 0.5 MB peak Python memory, 10.9 kB stored. By that rate a four-hour mix takes about 100 s, inside the render's own time.
- Deleted with the mix (`retention.purge_job_audio`). Not in the job's public answer. `Cache-Control: private, no-store`.
- Tests: `tests/test_lean_web_shape.py`: the levels follow where the energy is; the size is fixed whatever the length; the accumulator holds a fixed amount for a four-hour mix; the shape is stored at finish; the request runs no ffmpeg (both `subprocess.run` and `Popen` made to fail); only the owner gets it; a mix that is not audio gets 404 and still goes out.

## Performance, measured on this PC

PERF_V2

## Content-Security-Policy

One change, in `security.page_csp` and `sitepage.csp`: `script-src` is `'self'` plus the page's own inline script hashes, for the self-hosted world modules under `/assets/w/` (served as `text/javascript` with `nosniff`). No `unsafe-*`, no other host, `connect-src 'self'` as before (the shape is fetched from the same origin). `tests/test_lean_web_site_pages.py` checks the exact `script-src`.

## With the length estimate (PR #236)

PR #236 quotes the mix from each song's length read in the browser (`song_seconds`) and holds the top of the band. The world already reads every song's real length when it draws its lane, so the build should read each file once and give both the quote and the lane the same length (today the world reads it only when it runs, and #236 must work without it: the page reads the length, the world takes it). The confirm and upload screens keep #236's words for the hold ("the most you can pay") and the exact-length bill; a zip is confirmed when the songs arrive, as #236 says.

## Open questions only the owner can answer

1. "We'll email you the moment it's ready": should it name a usual time ("usually within N hours")? Only a measured figure from real orders should go there.
2. Calm pages: keep the home page's reference landscape behind sign up, account and the documents, or plain ink?
3. Phone: is the world behind the words now strong enough on Create and Confirm, where the scrim has to keep a long form readable?

## How to see it

```
cd site-v3 && npm ci --ignore-scripts && (cd concepts && npm ci --ignore-scripts) && node build.mjs --app
python site-v3/tools/world_capture.py OUT_DIR stills clips perf     # the app with a staged fake engine; Edge; FFMPEG=path to ffmpeg
python site-v3/tools/world_sheet.py OUT_DIR                         # contact-sheet.jpg
```

Any app page takes `?hud` for a live frame readout and `?still` for the page without the world. The capture's songs are synthetic (ffmpeg tones and noise in a dance pattern at five tempos); its fake engine's mix is those songs end to end, a real file, so the Ready landscape is read by the real `/shape`. **This PC sends 17.5 MB to itself in well under a second** (neither Chrome's network throttling nor a slow relay in front of the app slowed what the browser reports), so in the stills, clips and frame times the upload's pace is scripted: the page's own request is held, the page's real progress handler is fed an even ramp, then the real request goes. Everything drawn is the page's real code; only the pace of the bytes is set. Clips are stepped at exact 1/60 s with the page's CSS animations on the same clock: true 60 fps files, which do not show that a phone draws 60 frames a second.

## Skills used

| Skill | What it changed |
|---|---|
| `frontend-design:frontend-design` | One memorable thing per page (the customer's own lanes; the upload); everything else quiet; the subject's own vernacular |
| `vectorlab-ux-skills:motion` | Only transform, opacity and the canvas animate; no bounce; short durations (reveal 0.45 s, lock flash 0.2 s, cut 0.62 s); nothing waits on an animation |
| `vectorlab-ux-skills:reduced-motion` | Still frames under reduced motion; the state always in the words too |
| `ecc:make-interfaces-feel-better` | Tabular figures on the counts, scoped transitions, no input blocked by a fade |
| `ecc:motion-advanced` | Written for React; only its rule that loops pause in a hidden tab applied (rAF does that) |

Not loaded in this phase: `ui-consistency`, `impeccable`, `design-critique`, the other `ecc:motion-*`, `animatedwebs`, `design-elevation`, `interaction-design`, `transitions`, `superdesign`, `21st-ui-explore`. No critic has judged these frames.
