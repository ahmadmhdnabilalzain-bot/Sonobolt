# Stream-only delivery: spec (3 Dec 2026)

Status: **proposal, no code**. Written 3 Dec 2026 by a helper session for the coordinator. Ledger and checklist entries
for this instruction are **not** added here (the brief allowed one file); the coordinator adds the DJAI number and the
`docs/CHECKLIST.md` line in the first implementation PR (DJAI-131).

**Owner decisions taken 3 Dec 2026 (relayed by the coordinator; ledger DJAI-334):** (1) **Every output (mixes and Intros) is kept 30 days from the moment it is ready, then permanently deleted**; the
30-day rule is shown on the order page before payment. Owner: "we keep the mixes for a month and we mention the same when
someone makes the order". (This replaced an earlier same-day decision of account-lifetime retention.) Songs and stems
are still deleted when the mix is ready (DJAI-157). **Dormant accounts** (12 months without sign-in) are deleted after a
30-day email notice. **No business accounts**: sign-up is for individuals only. (2) The UI is a **simple player** (play/pause, seek, lock-screen
controls) with invisible protections behind it (no download button or file URL, sign-in, short-lived signed stream
pieces, rate limits); **no DRM**. Watermark and AES-128 HLS below stay recommendations, not decisions. (3) **Stream-only covers every product,
Intros included.** A customer who wants a file must show the record label's or rights holder's written authorisation
(the "licensed download" exception, section 4a). Owner, 3 Dec: "even for the intro its just stream. if they wanna
download, they have to share the copyright approval from record label."
Legal text for this is drafted separately in `docs/legal/TERMS.md` and `docs/legal/COPYRIGHT.md` (another PR); this spec
does not edit them and only references them.

Owner, 3 Dec 2026, verbatim: "another fundamental change to the app. no more downloading option. people can stream from
the app only. but we need to make sure that it keeps working even if someone minimize the window on phone or laptop if
he played a file. the same way spotify works".

**Method and limits of this document.** Repo facts were read on `main` at 49fd1f21 (files named below). Browser facts
come from web searches on 3 Dec 2026; most hits were developer-forum and bug-tracker threads, not vendor documentation,
and are marked "reported". Nothing here was run on a phone. **Implemented = nothing; measured = nothing; listening
accepted = nothing.** Costs are indicative list prices from third-party pages, not quotes.

## 0. Short answer

1. Background playback of a long mix in a **plain `<audio>` element plus Media Session** is the standard web pattern and
   works on Android Chrome and desktop browsers. On iOS it works in Safari; **installed-PWA (home-screen) mode is the
   weak spot**, with 2025 to 2026 bug reports (section 1). Plan on testing real devices before promising "like Spotify".
2. Format: **HLS with AAC in fMP4 segments** (Safari plays it natively, other browsers through hls.js) or, as the cheap
   first step, **progressive MP3 with Range**. Both are served from our own host behind per-request auth (section 2).
3. "No download" on the web means **no download button and no full-file URL**. It is a speed bump, not protection: any
   stream can be recorded (section 3). Real DRM costs money and still does not stop recording; not recommended now.
4. The legal pages change in many places: "24 h link, download it, no backup" becomes "available to stream for 30 days
   after it is ready, then permanently deleted" (section 4). Storage for 30 days is trivial (about US$0.008 per 8 h mix).
5. Offline listening and guaranteed background behaviour on every phone need a **native app** (Capacitor or React Native);
   that is later work (docs/OWNER-LATER.md lists mobile apps and in-app purchase).

## 1. Playback that survives minimise and lock screen

| Platform | What works (reported) | Risks |
|---|---|---|
| Android Chrome | `<audio>` keeps playing in a background tab. Chrome exempts a tab from timer throttling while audio is audible ([Chrome blog](https://developer.chrome.com/blog/background_tabs)). Media Session gives notification and lock-screen controls ([web.dev](https://web.dev/articles/media-session)). | Background-tab suspension on Android is documented only by a 2016 blink-dev note (5 minutes), too old to rely on. **Not verified in 2026.** Test on a device. |
| Desktop Chrome / Edge | Same as above; audible tabs are not throttled. | None known. |
| Desktop Safari, Firefox | Not researched in this session. `<audio>` plus Media Session is expected to work; **unverified**. MDN labels Media Session "Limited availability, not Baseline" ([MDN](https://developer.mozilla.org/en-US/docs/Web/API/Media_Session_API)), so feature-detect and degrade. | `seekto`, `previoustrack`, `nexttrack` support differs by browser; check the MDN table at build time. |
| iOS Safari (a tab) | `<audio>` continues after leaving Safari or locking the screen; Media Session fills the lock screen ([dbushell 2023](https://dbushell.com/2023/03/20/ios-pwa-media-session-api/), [WebKit 198277](https://bugs.webkit.org/show_bug.cgi?id=198277)). | Reports of `ended` not firing and `play()` doing nothing when backgrounded, so the next-track jump must not depend on JS running while locked (see below). |
| iOS installed PWA | Works in some versions, broken in others: a standalone PWA's `<audio>` stopped when leaving the app ([WebKit 198277](https://bugs.webkit.org/show_bug.cgi?id=198277)); reports on iOS 26 of `<audio>` failing after reopen ([Apple forum 805900](https://developer.apple.com/forums/thread/805900), [WebKit 295518](https://bugs.webkit.org/show_bug.cgi?id=295518)); lock-screen controls dead after ~30 s paused ([Apple forum 762582](https://developer.apple.com/forums/thread/762582)); Now Playing card opening the wrong PWA ([Apple forum 852546](https://developer.apple.com/forums/thread/852546)). | **Highest risk.** Do not promise PWA parity. Recommend "open in Safari" on iPhone until a device test passes, and the native app after that. |

**`<audio>` vs Web Audio.** Use the HTMLMediaElement. Media Session works with media elements, not with audio routed only
through Web Audio ([report](https://www.github.com/E-Kuerschner/useAudioPlayer/issues/138)); an `AudioContext` goes
silent after a PWA returns from the background and has background-stall reports on iOS betas
([Apple forum 836531](https://developer.apple.com/forums/thread/836531)). The player must not touch `AudioContext`
(no analyser waveform from live audio; draw the waveform from precomputed peaks produced at render time).

**Design rules that follow**
- One long `<audio>` element and one HLS or MP3 source per mix. An 8 h mix is **one** track, never a playlist of files, so
  no `ended` event has to fire while the phone is locked. Seek inside it; no JS timers drive playback.
- Start only from a user tap (autoplay rules: [MDN autoplay guide](https://developer.mozilla.org/en-US/Web/Media/Autoplay_guide)).
- Media Session: set `metadata` (title "Your mix", artwork from the brand kit), handlers `play`, `pause`, `seekto`,
  `seekbackward` and `seekforward` (30 s), `previoustrack` and `nexttrack` mapped to chapter jumps (the plan already
  knows song boundaries), and update `setPositionState` on `timeupdate`. Feature-detect each action; unsupported ones throw.
- Interruptions (call, alarm): the OS pauses the element; do nothing clever. Resume only on a user action or a
  `play` Media Session event. No wake lock needed for audio.
- Memory: the element streams; never `fetch()` the file into a Blob. With hls.js keep `maxBufferLength` about 30 s and
  `backBufferLength` about 30 s so an 8 h mix holds under a minute of audio in RAM. Progressive MP3 needs no JS buffer.
- Remember position per mix (server side, per account) so a reopened app resumes where the customer stopped.

**Needs a native app.** Offline listening, playback guaranteed through iOS PWA changes, headphone and CarPlay/Android Auto
integration, and background behaviour independent of WebKit bugs. Cheapest route: Capacitor around the same web player
with a native audio plugin; React Native only if the whole app is rewritten. Decision belongs with the later mobile work.

## 2. Format and server

| Option | Pros | Cons |
|---|---|---|
| **A. Progressive MP3 + Range** (today's `FileResponse`, `routes/mixes.py:90`) | Zero new tooling; every browser and iOS Safari plays it; works as-is behind auth. | One URL for the whole file (easy to save: "Save audio as"); no bitrate change; long seeks cost an extra Range request. Cookie auth must be enforced on every Range. |
| **B. HLS, fMP4/AAC, 6 s segments** | Safari native and iOS lock screen friendly; no single file URL; per-segment auth and short URLs; adaptive bitrate if wanted; hls.js elsewhere. Apple's spec suggests about 6 s targets and AAC-LC/HE-AAC (a summary on [Radiant](https://www.radiantmediaplayer.com/blog/an-update-to-apple-hls-best-practices-end-2024.html); confirm in Apple's [authoring spec](https://developer.apple.com/documentation/http-live-streaming/hls-authoring-specification-for-apple-devices)). | New render step; hls.js dependency; AAC priming at segment edges must be tested for gaps (a mix is gapless by design). |

**Browser matrix for B.** Safari (macOS and iOS) plays HLS natively through `<audio src="x.m3u8">`. Chrome, Edge and
Firefox need hls.js with MSE. iPhone Safari before 17.1 has no MSE, but there it plays HLS natively anyway; hls.js
supports iOS 17.1+ through ManagedMediaSource since 1.5.0 ([hls.js](https://github.com/video-dev/hls.js/),
[WebKit 17.1](https://webkit.org/blog/14735/)). Rule: use native HLS when `audio.canPlayType('application/vnd.apple.mpegurl')`
is truthy, else hls.js, else fall back to option A. Native HLS on iPhone keeps lock-screen behaviour on the OS
path, which is a reason to prefer it there.

**Decided (coordinator, 3 Dec): progressive audio with Range first (A); HLS (B) later, only if needed.** A delivers the
owner's visible change (no download option, background playback) in days and is the simplest thing that plays on every
browser and on the iOS lock screen. B stays in this spec as the later option (S3, not a launch item). Bitrate: one rendition, **AAC 128 kbps** (about 58 MB per hour, 461 MB for
8 h) or MP3 192 kbps (86 MB per hour, same sound class). A ladder (64/128) only helps weak mobile data; skip at launch.

**Where it is served. Decided (coordinator, 3 Dec): Azure, the same as the app (UAE North from T-3, DJAI-342; RunPod is GPU-only before launch).** Cloudflare R2 is not used at launch. Today the app is FastAPI on Azure with the file on disk (`web/jobs.py`, `retention.py`).
- *Segment endpoint in the app* (`GET /api/jobs/{id}/hls/{name}`) plus the existing Caddy (deploy/Caddyfile): simplest,
  auth check is one session lookup per request; fine at launch volumes.
- *Azure Blob + short-lived SAS URLs or Front Door:* offloads bandwidth. Azure egress is not free; third-party pages put it
  at roughly US$0.08 to 0.12 per GB (indicative, unverified) and Front Door Standard has a US$35 monthly base fee
  ([Azure Front Door pricing](https://azure.microsoft.com/en-us/pricing/details/frontdoor/)). Azure CDN (Microsoft classic)
  retires on 30 Sep 2027, so do not build on it.
- *Cloudflare in front or R2:* R2 egress is reported as zero and storage about US$0.015 per GB-month
  ([shattered.io summary](https://shattered.io/cloudflare-r2-vs-aws-s3-pricing-2026/), third party). Cloudflare's rules on
  proxying non-HTML media are **not researched here**; check the Self-Serve terms before routing audio through the free
  proxy. The site already uses Cloudflare Pages (`sonobolt-preview`) and `Referrer`/CORS rules in `web/app.py`.

**Cost per streamed hour (arithmetic, one rendition, AAC 128 kbps = 57.6 MB per hour).** At US$0.09 per GB egress: about
US$0.005 per listener-hour, US$0.04 for one full 8 h listen. Against AED 100 an hour (about US$27) that is under 0.1 percent.
Storage at about US$0.018 per GB-month: US$0.001 per mix-hour per month. **Cost is not the constraint; abuse is** (a link
shared to many listeners). Cap bytes served per mix (for example 4 times its duration per rolling day, tunable) and
rate-limit segment requests per session.

**Auth and URLs.** Today the customer gets `/download/{token}`, a bearer link valid 24 h (`routes/mixes.py:100`, token hash
in `jobs.py`). Stream-only moves playback behind the **account session**: signed-in cookie (SameSite=Lax, existing
`routes/auth.py`), then per request: session valid, account owns the order, mix not expired, not withdrawn or taken down.
Playlist and segments carry a short **HMAC token in the path** (5 to 10 minutes, bound to job id and session id) that the
player refreshes; segments need no cookie, which also lets native Safari HLS fetch them (native HLS does not forward
custom headers, so the token-in-path form is required there). Keep the emailed link only as "open your mix" (a page behind
login), never as a file URL.

## 3. "No download": what is achievable

Be plain with the owner: **a browser must receive the decrypted audio to play it, so any stream can be recorded** (system
audio capture, loopback cable, screen recorder). Options by protection level:

| Level | What it stops | What it does not stop | Cost |
|---|---|---|---|
| 0. Hide the button, keep `mix.mp3` | Casual users | Right-click save, URL copy, `curl` | none; **not acceptable** for "stream only" |
| 1. Remove all download UI and `download=1` and `/download/{token}`; auth on every Range or segment; short-lived signed URLs; no full-file URL (HLS); per-session byte cap and rate limit; `Cache-Control: no-store`; `Content-Disposition` never `attachment` | Link sharing, casual save, scraping, hotlinking | A person who installs a segment downloader (hls.js streams are easy to fetch while the session is valid) or records output | engineering only |
| 2. Level 1 plus **per-customer watermark** on the audio | Does not prevent a copy; lets us **trace** a leaked copy to an account | A determined attacker re-encodes or processes the audio | The code has an inaudible-mark invoice watermark, off by default (`Settings.watermark`, `DJAI_WATERMARK=1`, `pipeline.py:338`, DJAI-301). It runs on the render master, so one mark per order, already per customer. Its survival of AAC and re-recording is **not measured**. |
| 3. Level 2 plus **encrypted HLS (AES-128)** with the key behind the session | Casual `curl` of segments (key needs auth) | Same player-side capture; key is visible to the page | small; the key URL gets the same auth |
| 4. **Real DRM** (Widevine, FairPlay, PlayReady via EME) | Saving the stream file in the clear on supported browsers; raises effort for tool-based copying | Analogue/loopback recording (always); some audio-only hardware paths are weaker than video L1 | Licence service US$100 to 500 a month for multi-DRM from vendors that publish prices (EZDRM about US$300, PallyCon usage-based, [Gumlet 2026 survey](https://www.gumlet.com/learn/video-drm-cost/)); packaging per codec; Safari needs FairPlay, which needs an Apple Developer deployment package approved only for a service "providing a streaming service to consumers" ([Apple FPS](https://developer.apple.com/streaming/fps/)); Widevine Cloud License Service retirement dated 13 Apr 2027 in one report, so vendor choice matters |

**Owner decided: simple player, no DRM. Launch protection (coordinator, 3 Dec): short-lived HMAC tokens, a per-user ID
written into the file metadata, and server-side access logs** (levels 1 and a light form of 2: the ID is in the metadata of any
licensed download, so a leaked file can be traced unless someone strips the tags, which is easy; it is a deterrent and a
record, not protection). **AES-128 HLS and an inaudible audio watermark come after launch and are not launch blockers.** Reasons for no DRM: the customer paid for **their own mix of their own songs**
(Terms: users must hold the rights); the threat is leaked copies and link sharing, not mass piracy of a catalogue, so
traceability matters more than perfect prevention; DRM adds vendor, Apple approval and months for little extra safety.
Revisit DRM only if the owner later sells mixes of third-party catalogue. State "Streaming only; copies cannot be made
through Sonobolt" in the Terms, never "cannot be copied".

## 4. Product and legal consequences

**How long can the customer stream? Decided: 30 days from ready, for every output, then permanent deletion.** Today: link
24 h from the email, mix deleted at 24 h, hard cap 48 h from the order (`MAX_LIFE_H`, `retention.py`; `app.py:130`). New
rule: a finished mix or intro is streamable for 30 days counted from the moment it is **ready** (not from the email, which
removes today's "email send time" dependency in `jobs.py`/`mail.py`), then it is permanently deleted and the deletion is
logged as today. The library shows "available until <date>". The rule is shown **on the order page before payment**
(S5) and in the "ready" email. Songs and stems are still deleted at render ready (DJAI-157): only the finished output
lives 30 days.

**Storage sizing (arithmetic; Azure hot LRS about US$0.018 per GB-month, third-party figure, unverified).** AAC 128 kbps is
57.6 MB per audio hour, so one hour of mix kept for the full 30 days costs about US$0.001:
| Output | Size | Storage for 30 days |
|---|---|---|
| 1 h mix | 58 MB | US$0.001 |
| 8 h mix (the maximum) | 461 MB | US$0.008 |
| A customer's 5 maximum mixes live at once | 2.3 GB | US$0.04 |
Against AED 100 an hour (about US$27) that is well under 0.1 percent of the price. Retention length is not a cost
question; it is a product and privacy question, and the owner has set it.

**What changes in the build (S4):**
- **Storage rule:** the mixes container gets a lifecycle rule that deletes blobs 31 days after creation, as the **second
  safeguard** behind our own sweep (today's rule is 2 days for all audio, `PRIVACY.md` line 77, `infra/check-audio-store.sh`).
  Uploads and stems keep the 2 day rule; mixes and HLS segments move to their own container so the rules do not collide.
  Our deletion job still runs at 30 days and writes the deletion log (SHA-256, size, time).
- **Backups:** Terms keep "we make no backup". A lost mix inside its 30 days is re-run or refunded (Terms 10.7); the
  spec adds no redundancy. (No longer an open decision: 30 days of storage does not justify it.)
- **Optional reminder (proposal, not decided):** one email **3 days before expiry** ("your mix is deleted on <date>").
  Cheap, reduces "my mix vanished" complaints, and the mail path already exists (`mail.py`). Adds one mail template and
  one flag on the job so it is sent once; it must not contain a link to audio (only to the account page).
- **Dormant accounts (owner: 12 months, then deletion after notice; "as per the standards" is left to us):** a daily job
  in S4 finds accounts with no sign-in for 12 months (needs a `last_sign_in` timestamp written by `routes/auth.py` and
  stored in `accounts.py`; accounts that never signed in again use the last order or sign-up date), emails a **30-day
  notice** that the account and its remaining data will be deleted, and deletes it if no sign-in happens in those 30
  days. Deletion means the same as a customer closing the account (Terms 5.5): audio gone, account details deleted
  within the time the Privacy Policy states, order, invoice, evidence and deletion-log records kept for their legal
  periods. A sign-in during the notice period cancels it. The 12 months plus 30 days sits inside the common
  storage-limitation principle of the UAE data law ("keep no longer than needed"); I have not researched a statutory figure,
  so the Privacy text should cite the research in PR #331 rather than a number from here.
- **Deletion proof:** the deletion log and the hash block list for takedowns apply to the 30-day outputs as today.
  A takedown disables streaming at once and deletes the output.
- **Account closure:** closing the account deletes any output still held (Terms 5.5 already says so); the sign-up flow and
  the closure screen say so plainly.
- **Copyright exposure** is small: third-party music inside mixes is held
  30 days, not years. The "private tool, no catalogue, no sharing" position in `COPYRIGHT.md` still holds because
  streaming is private to the account. The research report (PR #331) covers it; the owner decided no lawyer will review
  (DJAI-336).
- **No business accounts (owner):** sign-up and Terms are for **individuals acting for private purposes only**: the sign-up
  form states it (`site-v3/src/app/auth.js`, `account.js`), the checkout declaration repeats it (5a (b)), and no company
  fields (company name, trade licence, VAT number) are collected. This is a statement of use, not a verification; we
  cannot detect a business buyer, and the Terms give us the right to close such an account (wording in the legal PR, #328).

**Wording that must change (every place found):**
- `site-v3/src/legal/TERMS.md` clauses 1 summary (lines 15 to 16), 3.3, 5.5, 9 (title "Download period and deletion",
  9.1 to 9.4, 9.8, 9.9), 10.5, 10.7, 11 (the "post your download link" line), 12.2, 17.2, 17.4. Delivery becomes "ready to stream for
  30 days, then permanently deleted"; the "download in time" risk language (9.2, 9.8) becomes "stream within the 30
  days"; the "no backup" sentence stays; "copy" remedies need
  a streaming equivalent (re-run or refund when the stream is faulty).
- `PRIVACY.md` retention table lines 77 to 82, clause on tokens (about 120), the "download links" in the processors table (60 to 62), and a
  new row: stream logs (session id, bytes served, time) with a retention period. Streaming adds a data category (listening
  position, bytes served, IP in access logs).
- `COPYRIGHT.md` line 9 and line 47 ("disable the download link": now "disable streaming access"), plus `docs/legal/*`
  mirrors and the `.ar.md` Arabic versions (all six pairs). Legal check for "stream only" as consumer terms in the UAE: the research report (PR #331),
  not a lawyer (owner, DJAI-336: "my lawyer wont review. do your own research").
- A consumer-fairness point for the owner: someone who paid AED 800 for an 8 h mix and **cannot keep it** may complain.
  The refund path (Terms 10.7) should cover "stream faulty or unavailable", and "streaming only, kept while your account exists" must be stated before payment.
- Mail templates (`web/mail.py`): "download link, 24 h" becomes "your mix is ready, listen in your account".
- Site copy: `site-v3/src/app/copy.mjs`, FAQ and pricing pages that say "download" or "24 hour link".

**Intros product (PR #324 branch `claude/intros-product-spec-20261203`, AED 5 per track, `docs/products/INTROS-PRODUCT.md`).
Decided: stream-only too.** Each intro is a short clip played in the same player and kept 30 days like a mix. A DJ who
needs the file for their own software uses the licensed download exception below. Product risk to note: this makes
Intros less useful to the DJs who would buy them, so expect the exception path to carry real volume for that product; the
INTROS spec's delivery section needs the same edit when #324 rebases.

**4a. Licensed download exception (owner, 3 Dec).** The default path stays stream-only. A customer may get a file only
by showing written authorisation from the record label or rights holder of **every song in that job**.
1. Customer opens the job, chooses "Request a file", uploads the authorisation (PDF or image, size and type allowlist,
   virus scan as for uploads in `avscan.py`) and states the rights holder, the songs covered and the date.
2. The upload goes to a separate **authorisation store** (not the audio store; never public; own container).
3. An **admin reviews** it (`routes/admin.py`): approve or refuse with a reason. The audit record holds who, when, which
   document (SHA-256 and id), which job, the decision and the reason; it is append-only like the deletion log.
4. On approval the customer gets a **short-lived signed download for that job only** (single use or a few uses, 10
   minutes, bound to the session). Every download is logged. The right can be revoked (a takedown or a bad document) and
   revocation also ends any future download.
5. Downloaded files carry the **per-user ID in their metadata** at launch (decision 4); the inaudible watermark joins them
   when S6 ships. Metadata is easy to strip, so say in the Terms only that downloads are marked, not that they are
   traceable with certainty.
6. Honest limits: we cannot verify a label's letter is genuine; the admin checks form and consistency, and the customer
   warrants the document is genuine in the Terms. Approval is our decision, not a legal finding about the licence.
**Retention of authorisation documents:** kept as long as the download right exists, plus a claims period; **length to be set
from the research (#331)** (propose the same period as the evidence record in `PRIVACY.md`, to be confirmed). A refused
request's document is deleted after the refusal and any appeal window. The documents hold personal and commercial data,
so they go in the Privacy retention table and the processors list. Terms wording is in the separate legal PR.

**Offline listening.** Spotify-style offline needs an encrypted local cache in a native app (Keychain/Keystore key, licence
expiry, periodic online check). Not possible reliably in a web page (a Service Worker can cache segments, but the user can
read the cache and iOS may evict it). Out of scope until the native app.

**Other effects.** Takedown becomes simpler (disable one access check, nothing to chase). Support load changes: "I cannot
save my mix" tickets, and customers on poor data want a low-bitrate rendition (see section 2). Marketing line must not
say "you own the mix file".

## 5. Implementation plan

Files exist today: `src/djai/lean/web/{app.py, jobs.py, retention.py, mail.py, pipeline.py, settings.py}`,
`routes/{mixes.py, auth.py, orders.py, public.py}`; site: `site-v3/src/app/{mixes.js, create.js, api.js, copy.mjs, pages.mjs}`,
`site-v3/src/legal/*`, `site-v3/build.mjs`. **No service worker exists** (only `site.webmanifest`, `chrome.mjs:185`), so
the site is installable but has no offline behaviour; do not add one for audio.

| PR | Title | Owner of files (one Sonnet session each) | Notes |
|---|---|---|---|
| S1 | Streaming endpoint behind account auth | `web/routes/mixes.py`, new `web/streamauth.py`, `web/settings.py` (byte cap, rate limits), `tests/` for these | New `GET /api/jobs/{id}/stream` (A, Range, `no-store`, `inline`), HMAC path token helper, per-session and per-mix byte cap, access log (account, job, bytes, time, IP as the Privacy text states). Per-user ID in the file metadata (ID3 tag on the served MP3/AAC and on any licensed download; written at stream time or at render, not a watermark). Remove `download=1`, `/download/{token}` returns 410 with a "listen in your library" page; keep `job_for_token` for old links during one release. |
| S2 | Player component and Media Session | `site-v3/src/app/player.js` (new), `site-v3/src/app/mixes.js`, `site-v3/src/css/*`, `copy.mjs` | One `<audio>`, controls, chapters from the plan, `setPositionState`, resume position (S1 API `PUT /api/jobs/{id}/position`), keyboard, RTL, no `AudioContext`. Remove the download button (`mixes.js:30`). |
| S3 | (later, not a launch item) HLS render and delivery | `src/djai/lean/web/hls.py` (new, ffmpeg), `pipeline.py` (one added step after the critic), `routes/mixes.py` (playlist and segment routes), `site-v3/src/app/player.js` (hls.js branch, behind S2) | `ffmpeg -i mix.wav -c:a aac -b:a 128k -f hls -hls_time 6 -hls_segment_type fmp4 -hls_playlist_type vod`; optional AES-128 key file via `-hls_key_info_file`. Delete segments and keys with the mix in `retention.py` (add them to the allowlist, log hashes as today). Vendor hls.js locally, pinned, no CDN (`site-v3/build.mjs` copy list, CSP in `_headers`). |
| S4 | Retention, mail, dormant accounts | `retention.py`, `settings.py` (`retention_hours` 720, measured from ready), `jobs.py` (expiry from ready, not email time), `mail.py`, `notices.py`, `routes/auth.py` + `accounts.py` (`last_sign_in`), new `web/dormant.py`, `infra/` (mixes container with a 31 day lifecycle rule), tests | Section 4: 30 days from ready for every output then permanent deletion and a deletion-log entry; library shows "available until <date>"; "ready" email states the date; optional 3-day expiry reminder (if the owner agrees); daily dormant-account job: 12 months without sign-in, 30-day email notice, deletion unless the account signs in; "delete this output now" action. Update `app.refuse_unready_production` limits (`app.py:126 to 135`): the 48 h cap stays for songs and stems only. Tests: expiry boundary at 30 d, dormant notice then cancel by sign-in, reminder sent once, lifecycle rule present (`infra/tests`). |
| S5 | Legal, copy, order page and checkout declaration | `site-v3/src/pages/{pricing,questions,home,about}.mjs`, `site-v3/src/app/copy.mjs`, `site-v3/src/app/create.js` (30-day rule shown before payment), `site-v3/src/app/{auth,account}.js` (individuals-only sign-up statement), `web/routes/orders.py`, `web/accounts.py` / `statements.py` (declaration audit record), `site-v3/src/legal/*` and `docs/legal/*` **only by reference** | See section 5a. Terms, Copyright and Privacy text (EN+AR) come from the separate legal PR (#328); do not edit those clauses here. Compliance tests that check the 24 h strings are updated with the text. |
| S6 | (after launch) Inaudible watermark on by default, AES-128 HLS key, listening position cleanup | `pipeline.py`, `settings.py`, `docs/SETUP.md` | After owner supplies the key (OWNER-LATER item 5). Measure survival through AAC 128 kbps first (a unit test on a synthetic signal plus one owner-listened real mix; both reported separately). |
| S8 | Licensed download exception | `web/routes/admin.py`, new `web/authorisations.py`, `web/routes/mixes.py` (signed single-job download route, after S1), `web/retention.py` (authorisation store rule), `site-v3/src/app/mixes.js` (request form and status), admin page in `static/`, tests | Section 4a. Depends on S1 (signed URL helper) and S2. The Terms and Copyright text come from the separate legal PR; S5 only references it and must not edit those clauses. Can run in parallel with S3 to S7. |
| S7 | Device test report | `docs/STREAM-DEVICE-TEST.md` (new) only | Owner or local session runs the manual checklist below on real phones (including the installed iOS PWA) and writes results. **Release copy says only "keeps playing when minimised or locked on supported browsers" and makes no background-playback promise for the installed iOS PWA until this test passes** (coordinator, 3 Dec). Gate before the words "like Spotify" appear anywhere. |

S1 and S2 can run in parallel (S2 mocks the API). S3 depends on S1 and S2. S4 and S5 are independent of S3. S8 needs S1 and S2. Intros
(PR #324) rebases onto S1 and drops its file delivery.

**5a. Release gate and copy that must change together (coordinator, from the legal research in PR #331; owner rule DJAI-338: personal, non-commercial use only).**
Stream-only must not go live piecemeal. These ship in **one release**, and the release is blocked until all are done:
- **(a) Copy.** Every line that promises a download or implies commercial or gig use changes with the product:
  `pricing.mjs`, `questions.mjs`, `app/copy.mjs` ("24 h download"), and the lines the legal research flagged
  (`home.mjs:312` "hours when nobody is at the decks", `home.mjs:334`, `about.mjs:80` and `:91`). Line numbers are the
  coordinator's and were not re-checked here; S5 greps for `download`, `24 h`, `gig`, `set`, `club`, `event` and `decks` on all
  EN and AR page sources. The mail templates (`web/mail.py`) change in S4.
- **(b) Checkout declaration.** A **required tickbox** before payment (`create.js`, enforced server side in
  `routes/orders.py`; an order without it is refused): "I own or am licensed to use these recordings and will use the output
  only for my own private, non-commercial use." It writes a **stored audit record**: account id, order id, time, the exact
  text and its version (`TERMS_VERSION` and a declaration-text version), and the Terms version accepted; append-only,
  same retention as the evidence record in `PRIVACY.md`. It is a statement by the customer, not a check by us, and the
  spec makes no claim that it verifies rights.
- **(c) Version gate.** Terms, Copyright and Privacy pages (EN+AR, PR #328) and `TERMS_VERSION` (`web/accounts.py`,
  `statements.py`) are bumped **in the same release**; existing accounts must re-accept the new Terms at next sign-in
  (the stream-only change removes the download they paid for under the old Terms, so silent change is not acceptable).
  CI check: the site build fails if a legal page changes without the version bump, or if any page still contains the
  forbidden strings from (a).
- The **licensed download exception** (4a) is the one path to a file and is described in the Terms as a private-use
  licence the rights holder has approved; its wording is in the legal PR, not here.

**Tests**
- Unit (CI, `pytest`): token HMAC and expiry; wrong account 403; expired 410; Range 206 with `Content-Range`; byte-cap 429;
  no `Content-Disposition: attachment` anywhere; `/download/{token}` gone; segment names allowlisted (no path traversal);
  retention deletes `hls/` and keys; legal strings consistent (existing compliance tests).
- ffmpeg integration (CI has ffmpeg, per the lyric-video test): render 20 s of sine to HLS, check playlist and segment
  count, and that the concatenated decode has no gap longer than one sample at the segment joins (the gapless check).
- Playwright (site-v3, Chromium, **headed under Xvfb** because headless audio output is unreliable in reports
  ([Chromium headless thread](https://groups.google.com/a/chromium.org/g/headless-dev/c/zxPyN5f8MAQ))): launch with
  `--autoplay-policy=no-user-gesture-required`, load a fixture 60 s tone, start playback, open a second page and bring it to
  the front so the first reports `document.visibilityState === 'hidden'`, wait 10 s, assert `audio.currentTime` advanced by
  about 10 s and `audio.paused === false`; also assert `navigator.mediaSession.metadata` and `playbackState`.
- **What CI cannot test:** a locked iPhone or Android screen, real OS audio focus (calls, other apps), iOS PWA
  standalone behaviour, Bluetooth and car controls, WebKit-on-iOS specifics (Playwright WebKit on Linux is not iOS
  Safari), 8 h memory growth on a real phone. These are the manual checklist in S7: (1) iPhone Safari tab, lock, 10 min,
  then 1 h, controls work, seek works; (2) iPhone installed PWA, same; (3) Android Chrome tab and installed PWA, screen off,
  1 h; (4) incoming call mid-play, resumes after; (5) 8 h mix with the screen off overnight on a charger (watch memory and
  tab kills); (6) desktop Chrome, Safari, Firefox, Edge: minimise and hidden tab 10 min; (7) network drop 30 s, recovery;
  (8) AirPods and Bluetooth buttons. Real-device cloud services could automate some of this; **not evaluated**.

## 6. Owner decisions

Already taken (3 Dec): retention 30 days from ready for every output (shown before payment); dormant accounts 12 months then
deletion after 30-day notice; no business accounts; simple player, no DRM; Intros stream-only; licensed download exception.

Decided by the coordinator on 3 Dec (technical items; no open owner decisions remain in this spec):
1. **Terms wording:** handled in PR #328 (EN+AR, research #331); this spec only references it.
2. **Expiry reminder:** yes. One email 3 days before deletion, no audio link, sent once (S4).
3. **Release gate and declaration:** yes, as in section 5a (checked by research, #331).
4. **Watermark and AES-128:** not at launch. Launch uses short-lived HMAC tokens, a per-user ID in file metadata
   (licensed downloads carry it too) and server access logs. AES-128 HLS and the inaudible watermark come later (S6).
5. **Authorisation documents:** retention as set by research #331 (the legal session uses its number, or 12 months after
   the right ends if it gives none). Approver: the owner's admin account. One authorisation may cover a whole order only if
   it lists every recording; otherwise it is per song.
6. **iPhone:** no background-playback promise for the installed iOS PWA until a real-device test passes (S7). Copy:
   "keeps playing when minimised or locked on supported browsers". Native app (Capacitor) date stays in OWNER-LATER.
7. **Format order:** progressive MP3/AAC with Range first; HLS later if needed.
8. **Hosting:** Azure, same as the app (UAE North from T-3, DJAI-342); RunPod is GPU-only before launch.

## Sources (web, read 3 Dec 2026, snippets only; follow the link before relying on a figure)

[Chrome: background tabs](https://developer.chrome.com/blog/background_tabs) ·
[web.dev Media Session](https://web.dev/articles/media-session) ·
[MDN Media Session](https://developer.mozilla.org/en-US/docs/Web/API/Media_Session_API) ·
[MDN autoplay guide](https://developer.mozilla.org/en-US/Web/Media/Autoplay_guide) ·
[WebKit 198277](https://bugs.webkit.org/show_bug.cgi?id=198277) · [WebKit 295518](https://bugs.webkit.org/show_bug.cgi?id=295518) ·
[Apple forums 762582](https://developer.apple.com/forums/thread/762582), [805900](https://developer.apple.com/forums/thread/805900),
[836531](https://developer.apple.com/forums/thread/836531), [852546](https://developer.apple.com/forums/thread/852546) ·
[dbushell iOS PWA media session](https://dbushell.com/2023/03/20/ios-pwa-media-session-api/) ·
[hls.js](https://github.com/video-dev/hls.js/) · [WebKit 17.1](https://webkit.org/blog/14735/) ·
[Apple HLS authoring spec](https://developer.apple.com/documentation/http-live-streaming/hls-authoring-specification-for-apple-devices) ·
[Apple FairPlay Streaming](https://developer.apple.com/streaming/fps/) · [Gumlet DRM cost](https://www.gumlet.com/learn/video-drm-cost/) ·
[Azure Front Door pricing](https://azure.microsoft.com/en-us/pricing/details/frontdoor/) ·
[R2 vs S3 2026 (third party)](https://shattered.io/cloudflare-r2-vs-aws-s3-pricing-2026/).
