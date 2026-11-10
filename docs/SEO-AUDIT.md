# Site audit: search, speed, phones (10 November 2026)

What was checked on https://sonobolt.com (live since 10 November) and on the local build, what was fixed on branch
`claude/site-seo-ui-20261110`, and what is left. The owner's steps (Search Console, sitemap, backlinks, sonobolt.ae) are
in `docs/SEO-OWNER.md`.

**Method and limits.** The live pages were fetched with Firecrawl (raw HTML, status codes); `app.sonobolt.com` does not
resolve. The local build (`site-v3/dist`, and the app pages in `static/site/` served by a plain static server with the
API answered by fixtures) was checked with Lighthouse 12.8.2 in headless Chromium 1243 (no GPU, so the home page's
WebGL runs in software and its blocking time is not a phone's), and in Playwright with iPhone 14, iPhone 15, Pixel 7 and
a 360 px Android profile (104 checks, `/home/user/research/site-seo/device-checks.json`, screenshots beside it). No real
phone was used. Keyword "difficulty" is read from who ranks today (Firecrawl and TinyFish searches, UAE location):
no search-volume tool was connected (the Ahrefs and Similarweb connectors failed to connect), so volumes are not known
and the ranks below are judgements, not measurements. Nothing here has been seen by the owner.

## Summary

The pages were already fast (Lighthouse 100 on every inner page, LCP 0.9 s on a throttled phone), accessible and
crawlable: every word is in the HTML, each page has one H1, and no internal link was broken. What search engines could
not get was **metadata**: one-word titles ("Pricing", "Contact"), short descriptions, no canonical, no sitemap, no
`Sitemap:` line, no structured data, no share image, relative `hreflang`. All of that is now generated from one file
(`site-v3/src/seo.mjs`) and guarded by the build and `npm test`.

The two problems that remain are not code on this site:

1. **Every "Start a mix", "Sign in" and "My mixes" link goes to `app.sonobolt.com`, which does not resolve** (139
   links in the build). Visitors who press the main button get a browser error, and crawlers count a dead link on
   every page. It ends when the app goes live (`app-domain.yml`).
2. **The home page's H1 has no search phrase** ("Bring the songs. We'll play the set."). The home page belongs to the
   intro/hub branch (`claude/site-intro-hub-20261110`); its title and description are now set from `seo.mjs` (below),
   and the suggestion for its words is under "For the home page".

## Keyword map: one phrase, one page

Read from the UAE results on 10 November 2026: "custom DJ mix" is served by a few single DJs abroad (konovidovic.com,
djpeepsproductions.com, Fiverr gigs) and DJ schools, with no UAE service; "online DJ mix maker" and "automix" belong
to free apps (YouDJ, edjing, RaveDJ, DJ.Studio), which is a different intent (software, free); Arabic "ميكس دي جي" is
listening intent (YouTube mixes), while "ميكس خاص" / "طلب ميكس" returns UAE event-DJ agencies (altahany.com, cueup.io).

| Phrase (intent) | Competition seen | Page that owns it | Where it sits |
|---|---|---|---|
| custom DJ mix from your own songs, UAE (transactional) | low: no UAE service ranks | `/` | title, description; H1 is the home branch's |
| DJ mix price / cost in AED (commercial) | low | `/pricing/` | title "DJ mix price in the UAE: AED 99 per hour", description, Service + Offer data |
| how many songs for a DJ mix; automix vs DJ mix; can I play a mix at an event in the UAE (informational) | low (forums, YouTube) | `/questions/` | title, description, FAQPage data with all 31 answers |
| DJ Zaino; who founded Sonobolt (navigational, E-E-A-T) | none | `/about/` | title, description, Person data linked to the Organization |
| Sonobolt contact, phone, address (navigational) | none | `/contact/` | title, description, ContactPage + Organization data |
| wedding mix, party mix, villa / desert camp mix, car mix (commercial, by occasion) | medium: UAE DJ agencies and YouTube | the category hub (intro/hub branch) | **not** used on any page here, so the hub has no competitor inside the site |
| طلب ميكس خاص، ميكس من أغانيك (Arabic, transactional) | low to medium | an Arabic home page (does not exist yet) | not targeted: the only Arabic pages are the legal ones and the app's (noindex) |
| online DJ mix maker, automix app (software intent) | high, intent mismatch | none | deliberately not targeted; the Questions answer "How is this different from automix?" covers the comparison |

No two pages share a title, a description or a target phrase (the build refuses a repeated title or description).

## Titles and descriptions, before and after

| Page | Title before (chars) | Title now (chars) | Description before → now (chars) |
|---|---|---|---|
| `/` | Sonobolt. Bring the songs. We'll play the set. (46) | Custom DJ mix from your own songs, UAE \| Sonobolt (49) | 69 → 145 |
| `/pricing/` | Pricing (7) | DJ mix price in the UAE: AED 99 per hour \| Sonobolt (51) | 66 → 140 |
| `/questions/` | Questions (9) | DJ mix questions: songs, price and rights \| Sonobolt (52) | 67 → 141 |
| `/about/` | Started by a DJ. (16) | About Sonobolt, started by DJ Zaino in Dubai (44) | 125 → 158 |
| `/contact/` | Contact (7) | Contact Sonobolt: email, phone and address (42) | 103 → 146 |
| `/terms/`, `/privacy/`, `/copyright/` | the document name | the document name \| Sonobolt (25 to 39) | 41-62 → 140-153 |
| `/ar/terms/` and the other two | the Arabic document name | the same \| Sonobolt (22 to 28) | 25-59 → 119-155 |
| 404 | | noindex | |

The words keep the site's voice (the home description opens with the hero line); the legal texts are untouched.

## What was checked, what was done

| Owner's item | State | Evidence |
|---|---|---|
| Titles under 60 characters | **Done** | `seo.mjs` `HEAD`; `check()` fails the build over 60; `test/seo.test.mjs` |
| Unique meta descriptions (~150) | **Done** | 110-160 enforced, no repeats; table above |
| Canonical | **Done** | absolute `https://sonobolt.com/...` on every indexable page; none on the 404 page (noindex) |
| hreflang en/ar and the .com/.ae plan (DJAI-247) | **Done** | Both domains serve one build (sonobolt.ae is attached to the same Pages project on `claude/site-ae-20261110`), and each page names one canonical address on both domains: English on sonobolt.com, Arabic (`/ar/...`) on sonobolt.ae. The alternates are absolute and point both ways (`en` on .com, `ar` on .ae, `x-default` on .com). The sitemap lists each page once, at its canonical address. The two domains therefore never compete. DJAI-247's fuller `en-AE` version needs a second build and project (`SEO-OWNER.md` step 4) |
| No method in public text (DJAI-272) | **Done for these pages; two lines elsewhere** | Titles, descriptions, JSON-LD, alt text and the new pages state outcomes only: no model, library, step or threshold. Questions, two answers rewritten in outcome words: "Sonobolt orders your songs by energy and BPM" became "Sonobolt sets the running order", and "If that check fails" became "If something looks wrong" (the privacy fact that a person may review a flagged mix stays). The FAQPage data repeats the page, so it changed with it. Still on other branches' pages: the home page's "Sonobolt sets the tempo and builds the transition between them" (intro/hub branch). The tracklist's BPM, key and energy stay: they are what the customer receives |
| Schema markup | **Done** | JSON-LD graph on every indexable page: Organization (legalName quotesdone technologies, DET licence 1633275, Botanica JVC address, phones, emails, as in the footer and invoices), WebSite, Service with Offer AED 99 per hour (`UnitPriceSpecification`, unit HUR, area UAE) on `/` and `/pricing/`, FAQPage on `/questions/` (31 questions, plain text), Person (founder, DJ Zaino) on `/` and `/about/`, BreadcrumbList on inner pages. Not on the app pages (noindex, and their CSP test allows only two plain scripts) |
| sitemap.xml + robots.txt | **Done** | `dist/sitemap.xml`: 11 indexable pages, `xhtml:link` alternates, `lastmod` from git (production checkout now fetches history). `robots.txt` ends `Sitemap: https://sonobolt.com/sitemap.xml`. Live before: sitemap 404, no Sitemap line |
| 404s | **Done** | Branded `404.html` (status 404 on Pages), English and Arabic, links to start, pricing, questions, contact, noindex. The `/404/` copy that answered 200 is no longer built |
| Broken links | **Done inside the site; one outside** | 0 broken internal links in the build. All 139 links to `app.sonobolt.com` are dead until the app is live |
| Orphan pages | **Fine** | every indexable page is in the header or footer of every page; only the 404 page has no inbound link, by design |
| H1/H2 structure | **Fine, one note** | exactly one H1 on every page (tested); H2s in order under it; the footer's column titles are H2 after the content. Home H1: see "For the home page" |
| Crawlable JavaScript | **Fine** | all marketing text is in the HTML; the home scenes are decoration over HTML text; FAQ answers are in `<details>` in the HTML. The app pages draw with JS and are noindex |
| Thin / duplicate pages, cannibalization | **Fine** | no thin indexable page; Arabic legal pages are shorter summaries and are linked as their translations. No phrase on two pages (map above). Nothing to merge |
| Original content, E-E-A-T | **Partly** | About carries the founder's credits; Person and Organization data tie them to the company. More would need the owner: a photo, his profiles linking back (`SEO-OWNER.md` rows 18-20) |
| Compressed images | **Already compressed; AVIF not shipped** | scene stills are WebP, 13-44 KB, one per orientation; share card PNG 20 KB; icons 0.3-5.6 KB. AVIF at q50 would save 26% (275 KB → 202 KB for all twelve, 13.1 → 9.3 KB for the hero) but re-encoding a lossy WebP adds loss; the stills belong to the home/world code, so the numbers are handed to that branch (render AVIF from `concepts/tools/stills.mjs`, add `<source type="image/avif">`). No `<img>` lacks `alt` (decorative stills have `alt=""`, tested) |
| Core web vitals | **Fine on inner pages** | Lighthouse table below. CLS 0 to 0.001. The home page's blocking time comes from WebGL in software rendering; the hub branch owns it |
| Mobile friendly, no horizontal scroll | **Done** | 0 px overflow on every page at 360, 390, 393 and 412 px, English and Arabic, app pages included (Playwright) |
| Favicon set, theme colour | **Done** | `favicon.svg`, 16 and 32 px PNG, `apple-touch-icon` 180, `site.webmanifest` with 192 and 512 icons, `theme-color` and `color-scheme` (from `docs/brand/kit/app/web`, copied at build, nothing duplicated in Git) |
| Social share image | **Done** | `og:image` 1200x630 (brand kit), `og:url`, `og:site_name`, `og:locale`, `twitter:card summary_large_image` on every page |
| Clickable email and phone | **Already there** | footer on every page: `mailto:` and `tel:+971567918605`, the Arabic copy with `dir="ltr"` on the number; Contact and Questions pages too |
| Real contact details, no placeholders | **Already there** | operator details as in `chrome.mjs` `ID` and `invoices.py`; the build fails on `[PLACEHOLDER]` text; a grep of the build for lorem, TODO, xxx, "coming soon" found none; the contact form that said "This form doesn't send yet" is removed |
| Mobile menu | **Checked, one fix** | opens, page behind inert (focus stays in the menu), scroll locked, Escape closes and returns focus, on all four phones. Fixed: the open menu's button was labelled "Close menu" in English on Arabic pages |
| One CTA above the fold | **Already there** | header "Start a mix" on every page; the page's own button hides the header one while both are on screen (`data-own-cta`) |
| Sticky mobile CTA | **Done** | a bottom bar on Pricing, Questions and About on phones: appears after the first screen, hides over the footer, while the menu is open, while the cookie question shows and while a page button is in view; safe-area insets; inert when hidden |
| Forms show errors inline | **Done** | Sign up and sign in now say each problem under its field (`aria-describedby`, `aria-invalid`, focus on the first one), the code field too; server refusals stay in the form's line. The contact page has no form (next row) |
| Thank-you page | **Contact: no form, so none; sign-up: in place** | The app has no endpoint that takes a contact message (only `/copyright` takes notices), and a form that cannot send must not be live, so the contact page's preview form is gone. The page offers clickable email and phone and the reply time the footer already promises ("We aim to reply within 14 days"). A new account lands on Create with "Your account is ready. Bring the songs." once |
| Cookie banner, privacy link, analytics | **Already there, off** | the banner exists only when the build has a PostHog key; production passes the key only with `posthog_dpa_signed`. Reject and Accept are equal buttons, nothing pre-ticked, Privacy Policy linked from the banner and every footer. Today: no key, so no banner and no analytics. Pre-rendered pages now count only once opened |
| Error messages | **Done** | 404 page bilingual; app: a server fault no longer shows "Internal Server Error": the mixer-busy sentence is said in both languages, other faults use the page's own "Something went wrong on our side. Please try again." in Arabic and the server's sentence in English when it has one |
| Empty states | **Checked** | My mixes with none: "No mixes yet. Bring the songs, and your first one will appear here." and a Start button; signed out: sign in / create account. Fixed: rows with no invoice showed a bare "AED" |

## App pages (site-v3/src/app)

| Item | What was done |
|---|---|
| Skeleton loaders | My mixes, Account and Create show the shape of what loads (bars, still under reduced motion); the job screen shows bars in its title and line until the first answer |
| Stale-while-revalidate | My mixes and a job's screen draw what this tab last saw at once, then the fresh answer (sessionStorage, ends with the tab, cleared on sign-out, never used for a payment) |
| Optimistic updates | Removing a song is instant with Undo. Nothing involving money, withdrawal or the account is optimistic |
| Undo toast | "Removed song.mp3. Undo", 6 s, above the order bar; withdraw keeps its confirmation (a withdrawal cannot be undone server-side) |
| View transitions | between app pages (`@view-transition`) and between the screens of Create (`startViewTransition`, interruptible); the header holds still; off under reduced motion; the old fade stays as the fallback |
| Swipe-to-dismiss sheet | the withdraw question is a bottom sheet on phones: follows the finger, closes past a third or on a flick, springs back otherwise, backdrop tap and Escape close it (tested with touch events) |
| Hit areas | song remove button 32 → 44 px, invoice links 32 → 44 px |
| Safe areas | page side padding respects the notch in landscape; toast, sheet and bottom bars respect the home indicator |
| One-time code | `autocomplete="one-time-code"` was already there; added `pattern="[0-9]*"` for the numeric keypad |
| Tabular numbers | prices, lengths, times, percentages and file sizes |
| Balanced headlines | statuses and ledes balanced (headings already were) |
| Continuous corners | `corner-shape: squircle` on fields, cards, toast and sheet where the browser supports it (Chromium 139+), plain radius elsewhere |
| Safe triangle | desktop menus: while the pointer travels from a tab toward its open panel, nothing switches or closes. On today's menu geometry a slow diagonal already stayed open without it (tested before and after); it guards slower paths |
| Pre-rendering | Speculation Rules on the marketing pages: an inner page is pre-rendered after ~200 ms of hover; the home page is only prefetched (rendering it would start WebGL unseen) |
| Idempotency keys | verified, not changed: `create.js` makes one `Idempotency-Key` per order attempt, reuses it on a network retry, drops it when the order changes or after a 4xx other than 409 |
| Command menu, shortcut hints | skipped (lead's decision): there is no search to open |
| Predictive back | not applicable on the web; view transitions give the same continuity |
| Blur-hash placeholders | not applicable here: the app pages have no images; the home stills are the home branch's (its hero still is already the first paint) |

## Lighthouse (local build, headless Chromium, no GPU)

| Page, profile | Before: perf / a11y / best practice / SEO | LCP | CLS | TBT | After: perf / a11y / best practice / SEO | LCP | CLS | TBT |
|---|---|---|---|---|---|---|---|---|
| / mobile | 59 / 100 / 100 / 100 | 2.2 s | 0 | 167,550 ms | 60 / 100 / 100 / 100 | 1.3 s | 0 | 170,520 ms |
| / desktop | 62 / 100 / 100 / 100 | 0.3 s | 0 | 38,470 ms | 63 / 100 / 100 / 100 | 0.3 s | 0 | 39,710 ms |
| /pricing/ mobile | 100 / 100 / 100 / 100 | 0.9 s | 0.001 | 30 ms | 100 / 100 / 100 / 100 | 1.1 s | 0 | 0 ms |
| /pricing/ desktop | 100 / 100 / 100 / 100 | 0.2 s | 0.001 | 0 ms | 100 / 100 / 100 / 100 | 0.3 s | 0.001 | 0 ms |
| /questions/ mobile | 100 / 100 / 100 / 100 | 0.9 s | 0 | 0 ms | 100 / 100 / 100 / 100 | 1.1 s | 0 | 10 ms |
| /questions/ desktop | 100 / 100 / 100 / 100 | 0.2 s | 0 | 0 ms | 100 / 100 / 100 / 100 | 0.3 s | 0 | 0 ms |
| /about/ mobile | 100 / 100 / 100 / 100 | 0.9 s | 0 | 0 ms | 100 / 100 / 100 / 100 | 0.9 s | 0 | 0 ms |
| /about/ desktop | 100 / 100 / 100 / 100 | 0.2 s | 0 | 0 ms | 100 / 100 / 100 / 100 | 0.2 s | 0 | 0 ms |
| /contact/ mobile | not run | | | | 100 / 100 / 100 / 100 | 1.1 s | 0 | 0 ms |
| /contact/ desktop | not run | | | | 100 / 100 / 100 / 100 | 0.3 s | 0 | 0 ms |
| /terms/ mobile | not run | | | | 100 / 100 / 100 / 100 | 1.1 s | 0 | 40 ms |
| /terms/ desktop | not run | | | | 100 / 100 / 100 / 100 | 0.3 s | 0 | 0 ms |
| app /sign-up/ mobile | 100 / 96 / 96 / 50 | 1.3 s | 0 | 0 ms | 100 / 96 / 96 / 50 | 1.3 s | 0 | 20 ms |
| app /my-mixes/ mobile | 100 / 100 / 96 / 50 | 1.2 s | 0 | 0 ms | 100 / 100 / 96 / 50 | 1.3 s | 0.031 | 50 ms |
| app /create/ mobile | 100 / 100 / 96 / 50 | 1.4 s | 0 | 0 ms | 100 / 100 / 96 / 50 | 1.5 s | 0 | 0 ms |

Before = `origin/main` at ed8263d3; after = this branch. Mobile is Lighthouse's default (Moto G Power, slow 4G, 4x CPU),
desktop its desktop preset. The app pages ran against a plain static server, so the API answers 404 and they show their
signed-out state; their SEO 50 is the deliberate `noindex`.

- Inner pages: 100 in all four categories before and after. The 0.9 s → 1.1 s mobile LCP on Pricing and Questions is
  run-to-run spread, not this change: the unchanged `main` page, served from the same server, measured 0.9 s in the
  first run and 1.1 s when it was run again among the after-runs (1,051 ms against this branch's 1,053 ms).
- Home: mobile LCP 2.2 s → 1.3 s in this run, but this branch changes only its head and the shared header script, so treat it as spread too. Its 60 and its
  170 s of blocking time come from three.js in software rendering (no GPU here), the home branch's.
- My mixes, mobile: CLS 0 → 0.031. The skeleton holds the list's place, and the signed-out panel that replaces it is
  shorter. That is below the 0.1 "good" line. A signed-in visitor with mixes gets the list where the skeleton was.


## For the home page (intro/hub branch)

- Title and description now come from `seo.mjs` `HEAD['']`; `home.mjs`'s own `title` and `description` are no longer
  read and can be dropped there.
- H1: keep the hero line, and let the first line under it carry the phrase, e.g. "One continuous DJ mix, made from your
  own songs." (the lede already says almost this).
- The category hub should own the occasion phrases (wedding, party, villa, desert camp, car); one hub page per occasion
  only if each has its own words, otherwise one hub. Add each new indexable page to `HEAD` in `seo.mjs` (the build
  checks length and uniqueness) and it joins the sitemap by itself.
- AVIF for the stills: numbers above.
