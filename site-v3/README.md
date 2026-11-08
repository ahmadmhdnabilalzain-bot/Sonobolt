# Sonobolt site v3

Static site, no framework. The home page at `/` is one scroll through four scenes, Desk, Lock, Driver and Range, then a close with the start-a-mix call (owner decision DJAI-186). The working pages follow. Every page carries an "Under development" mark. Words: `docs/brand/copy/v3/`. Brand: `docs/brand/kit/`.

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
| `src/pages/*.mjs` | One module per page: home (`home.mjs`), create, pricing, questions, about, contact, terms, privacy, copyright, sign-in, sign-up, my-mixes, 404 |
| `src/chrome.mjs`, `src/nav.js`, `src/css/site.css` | Header, dropdown, phone sheet, footer, tokens, and the "Under development" mark |
| `src/create/app.js`, `src/ui/parts.js` | Create a mix. A plain progress/range line and loudness bars on canvas 2D |
| `src/legal/` | Terms, Privacy and Copyright texts, rendered as written; `<!-- -->` notes are stripped and the build fails if one reaches a page. `*.ar.md` are the Arabic copies at `/ar/terms/`, `/ar/privacy/`, `/ar/copyright/` (right to left, Arabic chrome, language switch); for now short placeholders until the English text is final |
| `src/consent.js` | The analytics question (PostHog). Built only when `SONOBOLT_POSTHOG_KEY` (`phc_...`) and `SONOBOLT_POSTHOG_HOST` (`https://eu.i.posthog.com` or `https://us.i.posthog.com`) are set at build time. Without them no banner, no script and nothing of PostHog reaches a page. With them: nothing loads until Accept; Reject, Do Not Track and Global Privacy Control send nothing; "Cookie settings" in the footer withdraws; session replay off until a staging check with a real key; an allowlist, closed by default: only `$pageview` and `$pageleave`, only named properties whose values have the expected type and shape, only from the site's own pages; URLs cut to origin and path, a referrer from any other Sonobolt address drops the event, anyone else's referrer keeps its origin; autocapture, flags and surveys off. `.github/workflows/site-tests.yml` runs the tests and both builds on every PR. Pages with `noFooter` get a slim footer: identity, cookie settings, language |
| `src/limits.js` | `MAX_HOURS`, the longest mix every page and the order screen offer. Must equal the app's cap |
| `test/` | `npm test`: the legal renderer, and what the PostHog filter (`src/consent-filter.js`) lets through |
| `src/pages-js/` | Forms and My mixes behaviour |
| `concepts/journey.js` | The home page's runtime: one renderer, scroll to scene, loading and freeing scenes, the cuts, the quality ladder, `?hud` |
| `concepts/scenes/` | `desk.js`, `lock.js`, `driver.js`, `range.js`. Each builds its own scene and camera path and frees them on request |
| `concepts/lib/`, `concepts/data/mix.js` | Shared maths, materials and depth of field; the measured numbers of one real mix (no audio) |
| `concepts/tools/` | `stills.mjs` (renders `assets/scenes/*.webp`), `perf.mjs` (frame times per scene), `derive.py` (makes `data/mix.js`) |
| `concepts/finalists/`, `concepts/shots/` | Clips and stills of the separate prototypes, kept as the record `docs/brand/SITE-V3-CONCEPTS.md` cites. Never deployed |
| `assets/scenes/` | One still per home section, phone and wide, at most 45 KB each |
| `tools/` | `fonts.mjs` (font subsets), `serve.mjs` |

## The home page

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

- **Create a mix runs on sample data only.** Nothing is uploaded, nothing is charged, and no mix is made. It has no connection to any API. An earlier wiring to a real upload API exists only in tag `archive/website-v1-20261105`.
- Sign in, Sign up, My mixes and the contact form are previews and say so.
- The scenes carry no sound. Their numbers come from one real test run of the product, and nobody has confirmed that run sounds good (see `docs/brand/SITE-V3-CONCEPTS.md`).
- **No phone has run any of this.** The 60 fps target on iPhone 13 and Galaxy S22 is not established; the measured numbers in `docs/PROGRESS.md` come from this PC's Intel Arc in Chrome. Open the preview with `?hud` on the phone to read the real figures.
- The legal pages are drafts. Accounts, payments, licence details and the founder portrait are not built or not supplied.

## Deploy

`.github/workflows/site-preview.yml` builds this folder and deploys `dist/` to the Cloudflare Pages project `sonobolt-preview` when `site-v3/**` changes on `main`, or by hand. It sets `noindex` headers and `Disallow: /`, refuses audio or secrets in `dist/`, and never attaches a custom domain.
