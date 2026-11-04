# Sonobolt public site

Plain HTML, CSS and JS, with one small Node build script and no dependencies. Astro would add a toolchain to a single page and no bytes saved.

```
cd site
node build.mjs --serve 4173    # builds dist/ and serves http://localhost:4173/
```

Cloudflare Pages: build command `cd site && node build.mjs`, output directory `site/dist`. `dist/` is not committed. The build copies `site/app/` (owned by the app screens) as it is.

## What the build does

- Prepends `docs/brand/kit/tokens.css` to `site.css`, so tokens stay single-source.
- Copies logos and icons from the kit, and generates holding pages for Terms, Privacy, Copyright and 404.
- Fails on banned copy (the `docs/legal/RED-TEAM.md` phrases), on missing "only music you have rights to", and on critical JS over 100 KB.

## The hero

`lock.js` is one fragment shader with analytic ray-disc tests: no mesh, library or assets, 4.9 KB gzip. The Slit symbol is two quarter discs of radius 48 with centres 24 units apart, so the platters are the symbol's own geometry. Timeline, in beats at 125 BPM: symbol opens, platters run free at 121 and 129 BPM, tempos meet at 125, and on the downbeat blades cut them to the symbol, which rests with nothing being drawn.

The page is complete without it: `index.html` carries the same symbol as an inline SVG, and the rest frame matches that SVG to sub-pixel. `main.js` loads `lock.js` after `load`, on idle, only when the hero is visible. It stays off for `prefers-reduced-motion`, Save-Data, 2 GB memory or less, 2 cores or less, and software renderers. It pauses off-screen and in hidden tabs, has a pause button, and on sustained frames under 24 fps drops resolution, then gives the hero back to the SVG.

The symbol is shown upright and flat only. Tilt and spin apply to the platters before the cut.

Query flags for testing: `?gl` skips the device checks, `?beat=N` holds one pose (0 to 32; `10` free, `20.12` the cut, `21` the symbol).

## Slots and open items

- **Demo:** replace `.demo-slot` in `index.html` with `<audio controls preload="none" src="...">` once every song in the demo is licensed for this use.
- **Legal pages:** `/terms`, `/privacy` and `/copyright` are holding pages because `docs/legal` still has placeholders and no lawyer review. Replace them in `build.mjs` before launch. The company name and contact details are also absent from the footer for the same reason.
- **Domain:** none is decided. When it is, add `<link rel="canonical">` and `og:url`, and make `og:image` absolute.
- **Next tool:** add a list item under "Tools" in the phone menu and one to `.nav-links`.

## Fonts

`fonts/*.woff2` are subsets of the kit's OFL fonts: Basic Latin plus a few punctuation marks. Martian Mono keeps `wdth` 75 to 87.5 and `wght` 400 to 700; Host Grotesk keeps `wght` 400 to 600. Made with `subset-font` 2 (harfbuzz). The build copies the licence texts next to them.

## Measured (local server, Lighthouse 12 mobile, simulated throttling)

| Runs | Performance | LCP | CLS | TBT | Accessibility | Best practices | SEO |
|---|---|---|---|---|---|---|---|
| 2 runs on this build, 3D active | 98 and 100 | 1.4 s | 0 | 30 and 40 ms | 100 | 100 | 100 |

One run on an earlier build scored 94, with 210 ms TBT, so expect some spread. Page weight 52 KiB, critical JS 1.6 KB gzip. On a desktop Intel Arc GPU the animation held 120 fps with no frame over 25 ms. It has not been run on a real phone or a weak GPU; the fallback was tested by faking slow frame times.

# Customer app (`site/app/`)

The screens customers order and collect a mix on. Vanilla ES modules with no build step and no dependencies, served at `/app/`. JavaScript is 72 KB before compression, without the fake (`test/jobview.test.mjs` holds it under 100 KB). Fonts are its own Latin subsets of the kit's fonts, 47 KB.

## Run it

```
node build.mjs --serve 4173        # from site/
http://localhost:4173/app/?fake#/new
```

`?fake` runs the whole flow on a fake engine. Any state opens directly at `#/mix/<state>`: `queued running analysis rendering check review stopping failed badcheck withdrawn done clean soon expired missing offline`. `?fake=slow` slows the upload; `?fake=down` breaks everything. `?api=http://localhost:8000` points at a local engine. Both work on localhost only, so a link can never send uploads to another server.

Set the engine's host in `js/config.js` (`API_BASE`). The engine needs `DJAI_ALLOWED_ORIGINS` set to the site's origin.

```
node --test test/jobview.test.mjs   # from site/app/
NODE_PATH=<folder with playwright> PW_CHROME=<browser> node test/screens.mjs <out-dir>
```

`screens.mjs` needs `site/` served on 127.0.0.1:5173. It walks every state at 390 and 1440 px, and checks overflow, tap targets, reordering by keyboard, button and drag, playback, withdrawing and the console.

## How it is built

- Screens are single-column stacks with one action in a bar at the bottom; there are no hover-only actions. That is the structure a native app can copy. On wide screens the same parts sit in two columns.
- `js/jobview.js` turns a job into what the customer sees, with no DOM or network, so a native app can port it line for line. `tokens.css` is the kit's, with font paths changed; a test keeps it equal to the kit.
- `js/api.js` is the only door to the engine. `js/account.js` is the only place for sign-in and payment. It is a clearly marked stub: no provider is contacted, Apple and Google buttons say sign-in is not available.
- One graphic device, the slanted segment, carries coverage, progress, the seek bar and the radio marks. Cells change only when the engine reports something, so progress is honest and calm; there is no countdown and no invented percentage. The check has no numbers from the engine, so it shows as one undivided lane.
- A job's link is a hash route, so its secret id stays out of server logs and referrers. It is also kept in `localStorage` under Your mixes.

## What the backend still needs

The app targets branch `claude/backend-e2e-20261105`, which is local only: withdrawal and CORS come from it.

1. **Resumable upload.** A mix is one multipart POST of up to 4 GB. A dropped phone connection restarts it. The app keeps the screen awake and offers a retry, but cannot resume.
2. **A `check` stage.** The check is only `rendering` with the detail text "checking the mix", which `jobview.js` reads. It uses a `check` stage as soon as one exists.
3. **`terms_statement` in `/api/config`**, beside the rights and age wording. Until then `confirm.js` holds a copy, with its version, that must change with `TERMS_VERSION`.
4. **EU and UK tick:** request for immediate start (Terms 10.10). Not shown, as `POST /api/jobs` would not record it.
5. **Email:** order confirmation and "your mix is ready". Without it, the private link is the only way back.
6. **Customer-safe errors.** `job.error` can hold raw exception text, and song errors can start with `renderer:`. The app hides both, the server should not send them. A 500 also leaves without CORS headers, so the browser can only report a lost connection.
7. **Sonobolt name:** invoice numbers and seller (`DJAI-`, "DJAI Mix"), the `djai-mix-*.mp3` file name, the 410 page and the legal pages' footer. `status_note` is developer wording, so the app writes its own.
8. **Bridge notes** in `result.transition_notes`. The app shows whatever arrives there; only tempo cuts and left-out songs do today.
9. **Cloud stems:** Terms 9.5 requires naming the provider and a per-job opt-in before any upload leaves. `/api/config` exposes neither. Keep it off until it does.
10. **Terms 3.3** says an expired link shows the name, email and song titles. The API serves only status and invoice, which is better. The wording should follow.
11. **Windows only:** `atomic_write_json` needs `PYTHONUTF8=1`, or a "≈" in a job crashes `POST /api/jobs`.

For the site: `_headers` covers only `/`. When the engine's host is known, give `/app/*` a CSP with `connect-src` and `media-src` for it. `test/` and `js/fake.js` ship with the copy; they do nothing off localhost and can be excluded.

## Verified, and what was not

Fake mode: all states at 390 and 1440 px through `test/screens.mjs`, on Edge. axe-core: no violations on the 15 screens it covered, at both widths.

Real API: once, against the app from `claude/backend-e2e-20261105` over CORS with the tests' `FakeEngine`: quote, parse, upload, stages, reload mid-job, result, invoice, download header, legal pages, held for review, withdrawal, a job with no usable songs, a 400 refusal and a 404.

Not done: the real engine with real audio through this app; Safari, iOS or any real phone (`wakeLock`, `share`, drag by finger and lock-screen controls are untested there); a screen reader by hand; uploads anywhere near the limit; Arabic titles beyond one sample, which fall back to a system font. The BPM and key notice describes the engine's estimates and has not been checked against measured error.
