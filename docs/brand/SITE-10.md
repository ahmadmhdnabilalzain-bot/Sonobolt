# The site, from 5 to 10: dive, routine, inner pages, About

10 November 2026. DJAI-276 to DJAI-280 in `docs/USER-REQUIREMENTS-LEDGER.md`. The owner's verdict on the live intro and hub (PR #266) was "5 out of 10, I need 10 out of 10", with five points: the intro is static and does not feel like diving in; the desk's knobs move "so random"; keep the hub layout and the phone version; the inner pages are "plain, full black, white text"; About "feels dry". Then: no third-party logos (DJAI-278), photography under free licences, loading motion everywhere, no "legal" in labels (DJAI-279), a product line in the menus (DJAI-277), and "lead as the best studio would" (DJAI-280). Branch `claude/site-10-20261110`. Builds on `SITE-INTRO-HUB.md` (the hub) and `SITE-V3-BRIEF.md` (the world, the colour rule).

## Creative direction

**One instrument, one clock.** The whole site plays as a single system: the intro's flight, the desk, every inner page's drawing and every loader move on one 124 BPM grid, so nothing on screen is decoration; it is all the same set, playing. **Two sides meeting.** The brand's two colours keep their meaning from the brief (colour means "still apart"): copper always arrives from the left, cobalt from the right, and where they meet is white. It is the progress line between pages, the two waves on Questions, the two record labels on the desk, the two lights behind every inner page. **Product-grade quiet.** Huge, tight Host Grotesk headlines, numbers in Martian Mono, photographs graded to near-monochrome, hairlines that draw themselves, and nothing that claims more than is true.

## The one clock (`concepts/lib/tempo.js`)

124 BPM, 4 beats a bar, phrases of 8 bars. `kick(t)` is 1 on the beat and has died away before the next; `hat(t)` ticks on the off-beat; `move(t, a, b)` eases from beat a to beat b. Nothing reads a random number: where a spread is needed (streak positions) a fixed scramble gives the same picture on every visit and device. Used by the dive, the desk and booth, the inner pages' instruments (`src/fx.js`) and the scene loader (CSS, 0.484 s per beat).

## 1. The Enter dive (`concepts/dive.js`, `concepts/hub.js`)

A camera flight forward, drawn on one 2D canvas over the intro (no three.js, so it also runs on the still page), while the desk is built underneath.

| Time after Enter | What happens |
|---|---|
| 0 to 240 ms | The logo, Enter and Skip leave; the waveform folds into the playhead line; the line shrinks to a point (the existing CSS) |
| 200 ms | The flight canvas fades in over 220 ms from that point |
| 200 ms to about 1.0 s | Speed builds (to the 0.82 s peak): light streaks stretch with speed (motion blur by persistence), the centre light swells. The world's layers rush past, each crossing the camera on a beat: the measured waveform as a ring, a meter's scale frame, the mark, the two meter columns (copper left, cobalt right, lit to the kick), a driver's ring |
| about 1.0 s | Top speed and a white ring opening from the centre. The desk starts its own fly-in underneath (from six times its distance and above, braking over 1.6 s) |
| 1.1 to 1.6 s | The flight fades over the arriving desk: the soft landing. The hub's words land 520 ms after the hand-over; focus goes to the headline |

- Interruptible: any tap, click or key during the flight lands at once (a 220 ms fade).
- If the desk is not built yet, the flight cruises slowly on the beat instead of stopping (it is the loader), for at most 4.5 s.
- Skip and Esc: unchanged (a cut). Reduced motion: unchanged (a 150 ms fade, no flight). No WebGL or Save-Data: the flight runs and lands on the still.
- The intro's caption is now "Two songs. One mix." (no tempo numbers, DJAI-272), and the waveform loops on the site's clock.

## 2. The desk's routine (`concepts/scenes/booth.js`, `concepts/scenes/desk.js`)

The desk no longer reads the measured mix (that made the knobs twitch). It performs a written 16-bar handover, then mirrors it, about 31 s a cycle:

| Bars | Move (deck A out, deck B in; then the other way) |
|---|---|
| 1 to 2 | B is cued: its cue button blinks on the beat, its HI goes down to the cut, its platter starts on beat 4 |
| 2 to 8 | Filter sweep: B's HI opens steadily from fully cut to the centre; its MID opens over bars 2 to 7 |
| 3 | B's fader rises over two beats |
| 5 to 6 | The crossfader glides to the middle |
| 7, downbeat | The bass swap: A's LOW is cut and B's LOW comes in, in half a beat |
| 8 | The crossfader lands on B (beat 3); A's fader drops; A's platter brakes to a stop and its tonearm lifts |

Every moving part follows it: faders and knobs (servo-eased, so they look driven by a hand), cue buttons, the four meters (fast up on the kick, a slower fall, a peak held), two turntables (platters at 33⅓, strobe dots on the rim, grooves that catch the light, labels in copper and cobalt carrying the mark), two speakers whose cones pump on every kick with a lit ring round each driver, and the analyser wall, which shows both decks through their EQ, so the sweep and the bass swap can be seen.

At the hub the camera cycles five shots, each held 4 bars, the move to the next starting on a bar's downbeat and landing two beats later: the desk, deck A's record, the mixer from above, a speaker, the analyser wall. Leaving the hub for How it works hands the camera back to the page's own path. A test pins the routine to the grid (`test/site10.test.mjs`).

## 3. The hub

Kept as the owner liked it (layout, phone rows). Changed: "Contact and legal" is "Contact" (the four documents sit quietly at the bottom of its panel and in the footer); the product line sits under Start a mix on wide screens and in the Who we are panel; step 2 of How it works reads "Sonobolt makes the handover." (DJAI-272). Fixed on the way: the Who we are panel's lede printed the word "undefined" since the SEO branch moved About's description; and from 900 to about 1180 px wide the headline ran under the places column (measured: its text ended at 767 to 805 px with the column starting at 436 to 716 px). The headline now sizes to its own column (checked at 900x600, 960x600, 1024x768, 1180x820, 1280x720, 1440x900 and 1920x1080), and the place rows tighten on screens under 760 px tall.

## 4. Inner pages (`src/pages/_stage.mjs`, `src/fx.js`, `src/css/site.css`)

| Page | Stage photo | Instrument over it (tied to a hub scene) |
|---|---|---|
| About | A hand on a deck | The driver: a ring breathing on the kick, one wave leaving it each beat (Driver) |
| Pricing | Light on a record's grooves | The whole set as a landscape with a playhead crossing it every 8 bars (Range) |
| Questions | A console's faders | Two waves, copper from the left and cobalt from the right, meeting at a white now line (Lock) |
| Contact | A wall of speakers | Meter columns lit to the kick, peaks held, copper at the top (Desk meters) |
| Terms, Privacy, Copyright (English and Arabic), 404 | none (the quiet stage) | One now line with a light travelling along it once a bar |

- Around every inner page: two lights (copper from the left, cobalt from the right, never one gradient between them) drifting slowly, and a fine grain over everything, so the black has a surface.
- Sections on a two-column grid with a line icon and a hairline that draws as the section arrives; the words settle an eighth of a beat later. What is on screen at load is never hidden.
- Surfaces for what a visitor acts on or compares: the receipt on Pricing (its own worked example), contact cards, the product line, the credits. Lists as icon rows.
- Pricing: each length has a line proportional to it that grows as the table arrives.
- Legal documents: the document on a raised surface; on wide screens a sticky contents rail; Arabic the same, right to left.
- Moving between pages: the header stays put and the page crossfades (View Transitions; browsers without them simply navigate); a progress line runs in from both edges, copper and cobalt, towards the middle, so a slow line never looks frozen. Start a mix shows it too.
- Photos fade in from a blurred 24 px placeholder; the stage photo (the page's largest image) is preloaded and never faded.

## 5. About

- The founder's credits as an editorial list (DJAI-288 replaced the first version's tiles): three groups (On stage, On air, In the studio) labelled in Martian Mono, each name large on its own hairline across the full width, what he did beside it, the year in Martian Mono; each row lands as it comes into view, an eighth of a beat after the one before. On wide screens a slow marquee of every name in outline runs between the crowd photo and the list (decorative, hidden from screen readers, paused on hover, still with reduced motion). No logos (DJAI-278). "These are his own credits as an artist. None of these organisations is connected with Sonobolt." closes the wall, directly below it. Never on the home page.
- The founder's note set as a pull quote; DJ Zaino's paragraph large.
- Two press-photo slots: `site-v3/assets/press/zaino-portrait.webp` (beside the DJ Zaino section) and `zaino-expo2020.webp` (on the Expo 2020 card, which then spans two columns). Drop the files in and rebuild; if a file is missing, the build writes no slot at all, and the section reads as complete without it (tested).
- A full-width photograph of a crowd between the story and the credits; the product line under What comes next, as rows on hairlines (no tiles). Contact's details and the Pricing receipt are ruled lists too: no boxed cards anywhere on the inner pages.

## 6. The product line (DJAI-277)

| Product | Line | State |
|---|---|---|
| Sonobolt Mix | Your songs, one continuous DJ set. / أغانيك في مكس دي جي واحد متواصل. | Available: links to Start a mix |
| Sonobolt Studio | From an idea to a finished track. / من الفكرة إلى مقطوعة مكتملة. | Coming soon: a pill, not a link |
| Sonobolt Visuals | Lyric videos that move with the music. / فيديوهات كلمات تتحرّك مع الموسيقى. | Coming soon: a pill, not a link |

In the header's Products menu, the phone menu, the footer (Products, Company, Policies), the hub and About. Pricing left the group and stays its own tab. The Service schema is named Sonobolt Mix and is the only product in the structured data.

## 7. Photography (DJAI-278)

Five Unsplash photographs (Unsplash License: free for commercial use, no attribution required), credited anyway in `site-v3/assets/photos/CREDITS.md` with each source, author and licence. `site-v3/tools/photos.py` grades them into the brand (most colour out, deep blacks, faint cobalt in the shadows and copper in the highlights; nothing retouched: a photo that would need a sign or face hidden is replaced, and the tool refuses a blur, DJAI-288) and writes AVIF and WebP at 480, 960, 1600 and 2400 px with a blurred placeholder; the build reads `photos.json`. No recognisable faces or brands. The session could not reach the image host, so the photos were taken from 2560 px renders of their Unsplash pages (about 2440 px wide); for the full-size originals, download each `image` address in `photos.json` and rerun the tool.

## 8. Accessibility and fallbacks

- Reduced motion: the dive does not run; every instrument draws one still frame; nothing slides; page transitions and the lights' drift are off.
- No scripts: every page reads in full; nothing is hidden by the reveal (only script adds the waiting state).
- Contrast: words over photos sit on the stage's shade (90% ink behind the text column on wide screens); Lighthouse accessibility 100 on every inner page.
- The intro's dialog, focus order and Esc are unchanged; the dive ends with focus on the headline.

## 9. Measured here (10 November 2026)

Headless Chromium on a cloud machine with **no GPU**. Screenshots and clips: `/home/user/research/site-10/` (outside Git).

Lighthouse 12, mobile (simulated 4G, 4x CPU), performance / accessibility / best practices / SEO:

| Page | Before (SEO branch) | After | LCP before / after | CLS | Bytes before / after |
|---|---|---|---|---|---|
| /about/ | 100/100/100/100 | 100/100/100/100 | 0.90 / 1.36 s | 0 | 28 / 60 KB |
| /pricing/ | 100/100/100/100 | 100/100/100/100 | 1.05 / 1.43 s | 0 | 32 / 54 KB |
| /questions/ | 100/100/100/100 | 99 to 100/100/100/100 | 1.05 / 1.50 s | 0 | 31 / 62 KB |
| /contact/ | 100/100/100/100 | 100/100/100/100 | 1.05 / 1.35 s | 0 | 31 / 61 KB |
| /terms/ | 100/100/100/100 | 100/100/100/100 | 1.05 / 1.15 s | 0 | 41 / 46 KB |
| /ar/terms/ | 99/100/100/100 | 100/100/100/100 | 1.06 / 1.15 s | 0 | 45 / 50 KB |

Two runs of the final build; total blocking time on Questions read 0 ms in one and 106 ms in the other (this machine's noise), hence 99 to 100.

- No horizontal overflow on any inner page or the hub at iPhone 14, Pixel 7 and 1440 px; no script errors.
- The dive: 60 frames a second on the 1440 px desktop here, and through its first 1.6 s on the emulated iPhone; the long frames that followed were the desk's first software-rendered WebGL frames. **Phone frame rates are not measured** (no GPU here). Clips: `dive/intro-dive-{desk,iphone,pixel}.mp4` (recorded live; the desk's frames after landing are software-rendered, so slower than on a phone) and `hub/hub-routine-desktop-1280x720.mp4`, `hub/hub-routine-phone-390x844.mp4` (40 s each, rendered frame by frame from the page's capture mode at real timing, not recorded live). `INDEX.txt` in that folder lists everything.
- The pricing page's length lines grow as the table comes into view (an arrival, not a scroll-linked animation): scroll-linked storytelling was not added, to keep the pages light.

## 10. Limits

- No phone has run it. `?hud` on the phone gives real frame times for the desk.
- His two press photos are not in yet; the slots are ready (above).
- The photographs are from page renders (about 2440 px), not the full originals; sharp at the sizes used, but replace them when convenient.
- The FIFA, Expo and other names are plain text with the disclaimer, as he decided; the earlier advice in `copy/v3/ABOUT.md` (FIFA guards its marks) still applies to the words.
- The app's pages share the header and footer, so `node build.mjs --app` was rerun and its output committed; after PR #271 (the app's world timing) merges, rerun it once more.

## Added beyond the owner's list (DJAI-280)

One clock for the whole site; the dive's layers crossing the camera on beats; copper and cobalt record labels and the two-sided progress line; a lit ring round each speaker driver; strobe dots and grooves that catch the light; the analyser wall showing the sweep and the bass swap; a contents rail for the documents; the Pricing receipt and growing length lines; the beat loader while a scene builds; the hairline-then-words landing; graded photography with blurred placeholders; the fix for the hub panel's "undefined".
