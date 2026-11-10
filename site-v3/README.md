# Sonobolt site v3

Static site, no framework. The home page at `/` is the places hub (DJAI-266, `docs/brand/SITE-INTRO-HUB.md`): a first-visit intro, then the headline, Start a mix and five places shown one at a time over the four scenes, Desk, Lock, Driver and Range (DJAI-186). Without scripts it is one plain page with every word in flow. The working pages follow. Every page carries an "Under development" mark. Words: `docs/brand/copy/v3/`. Brand: `docs/brand/kit/`.

The Zip concept was rejected on 5 November 2026 and lives only in tag `archive/website-rejected-20261105`. The four separate concept pages that the home page replaced live only in tag `archive/site-v3-concepts-20261108`.

```
cd site-v3
npm ci --ignore-scripts
(cd concepts && npm ci --ignore-scripts)   # three.js, for the scenes
node build.mjs                             # writes dist/, bundles the scenes, fails on a placeholder or banned word
node tools/serve.mjs 4320                  # http://localhost:4320/   add ?hud for a frame readout, ?still for the still page
```

## What is here

| Path | What it is |
|---|---|
| `src/pages/*.mjs` | One module per page: home (`home.mjs`), pricing, questions, about, contact (email and phone, no form: the app has no endpoint for messages), terms, privacy, copyright, 404 (built to `dist/404.html` only, which Cloudflare Pages serves with status 404). Create, sign-in, sign-up and my-mixes are not here: they are the app's own pages (`src/app/`, below) |
| `src/chrome.mjs`, `src/nav.js`, `src/css/site.css` | Header, dropdown (with a safe triangle: moving diagonally to a panel never switches or closes it), phone sheet, footer, tokens, the phone's bottom "Start a mix" bar (`sticky: true` pages), and the "Under development" mark |
| `src/seo.mjs` | Everything search engines and link previews read, in one place: each marketing page's title (at most 60 characters) and description (110 to 160, unique; the build refuses others), canonical, `hreflang` alternates (absolute), Open Graph and the share card, JSON-LD (Organization with the operator's legal details, WebSite, Service with the AED-per-hour offer, FAQPage, BreadcrumbList, the founder), Speculation Rules pre-rendering, `sitemap.xml` and the `Sitemap:` line of `robots.txt`. One build serves sonobolt.com and sonobolt.ae: English pages are canonical on .com and Arabic pages on .ae (`SONOBOLT_AR_ORIGIN`), with the alternates pointing both ways (DJAI-247, `docs/SEO-OWNER.md` step 4). The keyword each page owns: `docs/SEO-AUDIT.md` |
| `src/app/` | The pages that talk to the app: `copy.mjs` (every word, English and Arabic), `pages.mjs` (the four pages in both languages), `css.mjs` (with `polish`, on every app page), `ui.js` (the screen change by view transition, the toast with Undo, the withdraw question as a swipe-down bottom sheet on phones, the tab's stale-while-revalidate cache that signing out clears), the page scripts `auth.js` (sign up, sign in), `create.js` and `mixes.js`, and `api.js` (same-origin calls, the CSRF header, the wording of refusals). `src/ui/parts.js` is the canvas range / progress line |
| `src/legal/` | Terms, Privacy and Copyright texts, rendered as written; `<!-- -->` notes are stripped and the build fails if one reaches a page. `*.ar.md` are the Arabic copies at `/ar/terms/`, `/ar/privacy/`, `/ar/copyright/` (right to left, Arabic chrome, language switch); for now short placeholders until the English text is final |
| `src/consent.js` | The analytics question (PostHog). Built only when `SONOBOLT_POSTHOG_KEY` (`phc_...`) and `SONOBOLT_POSTHOG_HOST` (`https://eu.i.posthog.com` or `https://us.i.posthog.com`) are set at build time. Without them no banner, no script and nothing of PostHog reaches a page. With them: nothing loads until Accept; Reject, Do Not Track and Global Privacy Control send nothing; "Cookie settings" in the footer withdraws; session replay off until a staging check with a real key; an allowlist, closed by default: only `$pageview` and `$pageleave`, only named properties whose values have the expected type and shape, only from the site's own pages; URLs cut to origin and path, a referrer from any other Sonobolt address drops the event, anyone else's referrer keeps its origin; autocapture, flags and surveys off. `.github/workflows/site-tests.yml` runs the tests and both builds on every PR. Pages with `noFooter` get a slim footer: identity, cookie settings, language |
| `src/limits.js` | `MAX_HOURS`, the longest mix every page and the order screen offer. Must equal the app's cap |
| `test/` | `npm test`: the legal renderer, what the PostHog filter (`src/consent-filter.js`) lets through, the app pages, and the search metadata (`seo.test.mjs`: titles, descriptions, canonical, alternates, JSON-LD, sitemap, robots, share card, image alt text) |
| `concepts/journey.js` | The home page's entry: starts the hub, then the live scenes (`live.js`: one renderer, loading and freeing scenes, the cuts, the hub's travel and jumps, the quality ladder, `?hud`) or the stills |
| `concepts/hub.js`, `src/intro.js` | The hub: intro, Enter dive, places, panels, the five steps, history, focus, keyboard and swipe. `src/intro.js` decides who sees the intro (run in the page's head) and is tested in `test/intro.test.mjs` |
| `concepts/scenes/` | `desk.js`, `lock.js`, `driver.js`, `range.js`. Each builds its own scene and camera path and frees them on request |
| `test/` | `npm test`: the legal renderer, what the PostHog filter (`src/consent-filter.js`) lets through, the app pages, the search metadata (`seo.test.mjs`: titles, descriptions, canonical, alternates, JSON-LD, sitemap, robots, share card, image alt text), the intro gate (`intro.test.mjs`) and the home page (`home.test.mjs`) |
| `concepts/journey.js` | The home page's entry: starts the hub, then the live scenes (`live.js`: one renderer, loading and freeing scenes, the cuts, the hub's travel and jumps, the quality ladder, `?hud`) or the stills |
| `concepts/hub.js`, `src/intro.js` | The hub: intro, Enter dive, places, panels, the five steps, history, focus, keyboard and swipe. `src/intro.js` decides who sees the intro (run in the page's head) and is tested in `test/intro.test.mjs` |
| `concepts/scenes/` | `desk.js`, `lock.js`, `driver.js`, `range.js`. Each builds its own scene and camera path and frees them on request. `booth.js`: the desk's turntables and speakers, the routine they all play (`score`) and the hub's five shots |
| `concepts/lib/tempo.js`, `concepts/dive.js` | The site's one clock (124 BPM, `kick`, `hat`, `ease`), shared by the scenes, the dive, `src/fx.js` and the loaders; the Enter dive, drawn in 2D |
| `src/fx.js`, `src/pages/_stage.mjs` | The inner pages: the stage (photo, title, the page's instrument), and the motion module (photos fading in, sections landing, the instruments), built to `/js/fx-*.js` |
| `src/photos.mjs`, `assets/photos/`, `tools/photos.py`, `assets/press/` | Photographs: `photos.json` (sources, licences, sizes), the graded AVIF and WebP files, the tool that makes them, credits in `assets/photos/CREDITS.md`. Press photos of DJ Zaino go in `assets/press/` (a missing file means no slot) |
| `concepts/lib/`, `concepts/data/mix.js` | Shared maths, materials and depth of field; the measured numbers of one real mix (no audio) |
| `concepts/tools/` | `stills.mjs` (renders `assets/scenes/*.webp`), `perf.mjs` (frame times per scene), `derive.py` (makes `data/mix.js`) |
| `concepts/finalists/`, `concepts/shots/` | Clips and stills of the separate prototypes, kept as the record `docs/brand/SITE-V3-CONCEPTS.md` cites. Never deployed |
| `assets/scenes/` | One still per home section, phone and wide, at most 45 KB each |
| `tools/` | `fonts.mjs` (font subsets), `serve.mjs` |

## The home page

### Intro and places (DJAI-266)

| What | How |
|---|---|
| Intro | First visit to `/` only: the kit's logo reveal over the reference mix's measured waveform, scrolling at its tempo into a playhead; Skip at top right, Esc skips. Enter folds it into a point; the canvas opens the desk out of that point with the camera diving in. Returning visitors (`localStorage` `sb-entered`), any `#place`, a visit from another page of the site or from a search result go straight in. `?intro` forces it, `?nointro` turns it off |
| Hub | Headline, Start a mix (the app's create page), and five places: How it works (`#how`, the five steps below over the four scenes), Who we are (`#who`, Driver), Pricing (`#pricing`, Range), Questions (`#questions`, Lock), Contact and legal (`#contact`, the desk). Each place has its own address and history entry |
| Moves | Steps travel along the camera path through the page's own cuts; a place in another scene closes into the point of light and opens into that scene's own shape. Any move can be interrupted. One scene is held outside a cut |
| Without | No scripts: the plain page (headline, places as links to the full pages, the five steps, the four places' summaries). Reduced motion: nothing moves, Enter fades (150 ms), stills. Save-Data, no WebGL2: stills |

### The scenes

| Scene | Words over it | Picture | Cut out of it |
|---|---|---|---|
| Desk | Bring the songs. We'll play the set. / Your songs. One mix. | A mixer whose faders, knobs and meters move from a real mix's measured levels. The camera settles in over 1.8 s from the first frame, then travels down channel 1 to its lit meter | The meter's lit column becomes a vertical line, shrinks to a point |
| Lock | Then comes the hard part. | Both decks' waveforms run to the now line; the camera rises to look straight down the lanes, where the beat lines meet | The point opens into the now line, which later shrinks back to a point |
| Driver | The stage is still yours. | The point opens into the ring of a driver's frame; the camera moves in to the cone, moved by the mix's low band, and ends on the dust cap | The cap's ring shrinks to a point |
| Range | Put the phone down. / Bring the songs. (close) | The point opens into the slit of light across the mix's spectrogram, cut as a landscape; the camera rises and pulls back behind the closing call | none |

How it loads: three.js and the Desk chunk are preloaded with the page. Each other scene (code and only the measured arrays it reads) is fetched and built 0.35 of a section before its cut, and the scene behind is freed 0.4 of a section after it. Outside a cut exactly one scene is held. If a scene is not built by its cut, the point of light holds until it is.

Reduced motion, Save-Data, no WebGL2, a lost context or `?still`: three.js is never fetched. Each section shows its still, swapped with a 150 ms opacity fade. The hero's still is also the first paint before Desk is built, from the same camera and time, so the live scene takes over without a jump.

Quality ladder (only at rest, after 300 ms with no scroll, never recompiling): depth of field, then one pass, then a 0.8 and 0.66 canvas. A steady 30 Hz is treated as Low Power Mode and left alone. `?level=0` pins full quality.

## What works, and what does not

- **Sign up, Sign in, Create a mix, My mixes and the download are real, and served by the app, not by this site** (see "The app's pages" below). A customer can sign up with the emailed code, send songs, pay when Stripe is on, follow the job, see the account's mixes and download. What has been run: one browser test (`tests/test_lean_web_site_e2e.py`: Chromium, a local server, the fake engine, the mail dry-run file, no payment). **Not run:** a real mix from these pages, a Stripe test-mode payment from them, a phone, Arabic read by a native speaker. Server refusals that are not a known status (a 400 about a field, a country refusal) keep the server's English sentence.
- The contact form is still a preview and says so.
- The scenes carry no sound. Their numbers come from one real test run of the product, and nobody has confirmed that run sounds good (see `docs/brand/SITE-V3-CONCEPTS.md`).
- **No phone has run any of this.** The 60 fps target on iPhone 13 and Galaxy S22 is not established; the measured numbers in `docs/PROGRESS.md` come from this PC's Intel Arc in Chrome. Open the preview with `?hud` on the phone to read the real figures.
- The legal pages are drafts. Accounts, payments, licence details and the founder portrait are not built or not supplied.

## The app's pages

The marketing pages stay static on Cloudflare Pages. The pages that talk to the app (`/create/`, `/sign-in/`, `/sign-up/`, `/my-mixes/`, and `/ar/...` for each) are built from this folder into `src/djai/lean/web/static/site/`, committed, and served by the app itself (`routes/public.py`), so every call is same-origin: the `__Host-` cookies, the CSRF token, the Origin check and the app's script-hash CSP apply unchanged, with no CORS. Each page carries its one script inline (allowed by its hash) and one self-hosted module, the living canvas behind the words (`src/app/world/`, built to `/assets/w/`, allowed by `script-src 'self'`; see `docs/brand/APP-WORLD.md`); fonts come from the app's `/assets/`.

```
node build.mjs --app                                       # rebuild static/site/ after changing src/app/ (site-tests fails if it is stale)
SONOBOLT_APP_URL=https://app.sonobolt.com node build.mjs   # marketing build: links to the app host (default http://127.0.0.1:8000)
DJAI_SITE_URL=https://sonobolt.com                         # app setting: where the app pages link back to (default https://sonobolt.com)
```

The marketing build also writes `dist/_redirects`, so the old `/create/`, `/sign-in/`, `/sign-up/` and `/my-mixes/` addresses send visitors to the app host. The production Pages build must set `SONOBOLT_APP_URL`; `site-preview.yml` does not yet, so the preview links to the local dev server.

The order: the page sends `POST /api/jobs` with the files, `preset`, `hours`, the four ticks, `statements_sha256` (the wording it showed, from `/api/config`) and an `Idempotency-Key` made once per attempt and reused on a retry. If the answer carries `checkout_url` the page goes to Stripe, which returns to `/#job=...`; `/` redirects to `/create/` and the browser keeps the fragment. Prices, limits and the tick words are the server's. There is no "pick hours": the page shows "Your mix: about 1 h 20 min · AED 132" from the songs added, updates it as songs are added or removed, and the order sends that length (the held amount is the server's quote for it, "at most"). **The length is a stub** (`guessMinutes` and `estimate` in `src/app/create.js`: songs times the server's average per song, a .zip counted at one song per 5 MB; the price is the server's `POST /api/quote` for that length). It is to be replaced by the server's estimate (`claude/length-estimate-20261109`, `docs/LENGTH-ESTIMATE.md`, "API") by swapping that one function. Songs can go in as single files, as one `.zip` with many songs, or both in one order; the zip is opened and checked by the server (`zipsafe.py`), and a refusal comes back in the order's error line. `/account` (also `/account/delete`) is the account page: details, accepting a new Terms version, and deletion with an emailed code. `/` redirects to `/create/`, and an expired mix's link answers 410 with a page built from this folder (`expired`, English and Arabic, filled in by `routes/mixes.py`). The older plain `static/index.html` and `static/account.html` are gone. Not on these pages: the clean-mix option (hidden by the server), reading song lengths in the browser (the song-count estimate uses the server's average), and per-file progress from the server (the files travel in one request, so each file's percentage is read from the bytes sent). The documents the app serves (`/terms`, `/privacy`, `/copyright`, takedown receipts) are the `doc` template built here (`static/site/doc`) with the text put in by `compliance.page`; the printable invoice (`invoices.py`) is a white page in the site's typography. Only the emails (`mail.py`) are still plain text. The app pages carry no "Under development" mark; `SONOBOLT_DEV_MARK=1 node build.mjs --app` would add it to a preview build (the committed build has none).

## Deploy

`.github/workflows/site-preview.yml` builds this folder and deploys `dist/` to the Cloudflare Pages project `sonobolt-preview` when `site-v3/**` changes on `main`, or by hand. It sets `noindex` headers and `Disallow: /`, refuses audio or secrets in `dist/`, and never attaches a custom domain.

`site-production.yml` deploys `dist/` to sonobolt.com (manual, typed confirmation); it checks out full history so the sitemap's `lastmod` dates are real. `search-console-dns.yml` writes Google Search Console's verification TXT record on the zone (`docs/SEO-OWNER.md`).
