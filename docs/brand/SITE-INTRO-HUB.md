# Home page: intro, Enter dive and the places hub

> Changed on 10 November 2026 (DJAI-276 to 279, `SITE-10.md`): Enter now flies through the world (`concepts/dive.js`) instead of folding into the point and opening the desk; the intro's caption is "Two songs. One mix."; the desk plays a written routine on a 124 BPM clock and the hub camera cycles five shots; the fifth place is "Contact". The rest of this document stands.

10 November 2026. DJAI-266. Owner's request the same day: keep the animation (the desk, the speakers, the waves), lose the long scroll with gaps; on opening the site a short logo reveal over audio motion, then "Enter" so it feels like diving in, then categories (start a mix, who we are, and the rest): the same information, presented as places, more interactive, and good on a phone. He later said a 3 to 4 s intro is fine and that it goes straight to the live site (no separate prototype), and set the bar: "I want people to be amazed, like, oh, it seems like this company is really doing well and they are a high tech company and definitely not small in size." So: motion that is smooth and can be interrupted, exact type and spacing, no dead zones between places, nothing overflowing at 360 to 430 px, a working phone menu.

Where this design comes from: the lead's written decisions in the task (first visit only, Skip, deep links straight in, content stays in the HTML, reduced motion calm, still version for Save-Data and no WebGL, places reuse the scenes, phone first-class). There is no drawing. The pieces below are the site's own (`site-v3/src/css/site.css`, the header, the four scenes in `concepts/scenes/`, the cut of light in `concepts/live.js`). New pieces: the intro layer, the places list, the place panel and the story bar. The page they live on is `/` only; every other page is unchanged.

## The flow

```
first visit to /            returning visitor, /#place, a search result, or from another page of the site
      |                                 |
   INTRO  --Enter-->  DIVE  -->  HUB  <-+
      |                           |  \
      +--Skip / Esc---------------+   +--> PLACE (a panel) --Places / Esc / Back--> HUB
                                  |
                                  +--> HOW IT WORKS (five steps over the four scenes) --Places--> HUB
                                  +--> Start a mix: the app's create page (SONOBOLT_APP_URL/create/)
```

### Who sees the intro

`shouldIntro` in `site-v3/src/intro.js` decides, in a small script in the page's head, before the first paint (so neither the intro nor the page flashes):

| Case | Intro |
|---|---|
| `/`, no fragment, never entered before | yes |
| Entered or skipped before (`localStorage` key `sb-entered`; every read and write in try/catch) | no |
| Any fragment (`/#pricing`, `/#how` ...): a deep link to a place | no, that place opens |
| Any page other than `/` | no intro exists there |
| Came from another page of this site (same-origin referrer) | no: they are already in |
| Came from a search engine (Google, Bing, DuckDuckGo, Yahoo, Yandex, Baidu, Ecosia, Brave) | no: they came for an answer, and a screen to dismiss before the content is what search engines count against a page |
| `?intro` | always (for checks and screenshots); `?nointro` never |
| JavaScript off | never: the layer only shows under a class the script sets |

If storage is blocked the visitor counts as new each time they open `/` directly; moving between the site's pages still goes straight in (the referrer rule).

The layer is a layer, not a gate: every word of the page is in the HTML underneath it, in normal order, and the page works with no script at all (it is then the old single page with the places list under the headline).

### Intro (about 0.7 s to the Enter button; it waits for the visitor)

| Time | What happens |
|---|---|
| 0 | Ink. Skip (top right, always there) and the now line: a vertical hairline in the middle of the screen, the playhead |
| 0 to 9.84 s, looping | The measured mix's waveform (`concepts/data/mix.js`: both decks' peaks, 16 beats from bar 4, 8 columns a beat) scrolls right to left into the line, at the mix's own tempo (97.6 BPM). The played side, left of the line, is dimmed, as DJ software does. A CSS transform on one strip, so it runs on the compositor and stays smooth while three.js and the desk are built behind it |
| 0 to 480 ms | The kit's logo reveal (`docs/brand/kit/motion/logo-reveal.svg`): symbol halves slide in 0 to 240 ms, letters cut in 30 ms apart |
| 720 ms | Enter arrives (slides up 8 px, 240 ms, ease-snap). Focus is on the dialog itself from the start, so a keyboard reaches Skip and Enter with Tab and the Enter key enters; no focus ring is drawn on a phone |
| 0 / 1 s | three.js is fetched at once; the desk is built from 1 s, behind the layer. Building it takes the main thread, and recorded here it held the logo's letters and the Enter button back by about 3 s when it ran from the start |

### Dive (Enter)

| Time | What happens |
|---|---|
| 0 to 120 ms | Logo, Enter and Skip leave (opacity, 120 ms, ease-exit) |
| 0 to 240 ms | The waveform folds into the line (scaleY to 0, ease-exit) |
| 120 to 360 ms | The line shrinks to a point (scaleY to 0.01, ease-exit), and a soft dot like the canvas's point of light grows on it (120 ms from 240 ms), so the handover has no empty frame |
| 360 ms | The layer goes; the canvas is already drawing ink and the same point (the site's cut of light) |
| then | When the desk is built (usually during the intro), the point opens into the desk's lit meter column and fades (520 ms) while the camera dives in from far back and above, fast then settling (1.6 s, cubic ease-out). If the desk is not built yet, the point holds until it is, as at every cut |
| 600 ms after the opening | The hub's words arrive: headline lines and places slide up 12 px, 240 ms, 40 ms apart |

Skip and Esc: the layer cuts out (60 ms) and the desk settles in as for a returning visitor (the existing 1.8 s arrival). Both set the flag.

### Hub (the first screen for everyone after the intro)

The hero, turned into the place list. Reading order:

1. Headline, two lines: "Bring the songs. / We'll play the set." (the page's `h1`)
2. Lede: "One continuous DJ mix, made from your music."
3. Start a mix (the white button: the first place is an action, so it goes to the app's create page) and the price line
4. The places, `nav` labelled "Places", an ordered list. Each place: number in Martian Mono, name, one line.
   - 01 How it works: From your songs to one mix.
   - 02 Who we are: Started by a DJ.
   - 03 Pricing: AED 99 per hour of mix.
   - 04 Questions: The mix, the price, your songs.
   - 05 Contact and legal: support@sonobolt.com

Each place is a link with a real address (`#how`, `/about/`, `/pricing/`, `/questions/`, `/contact/`), so without the script, and for search engines, they go to real content. With the script a click opens the place in the page.

Phone: the words at the top, the places as full-width rows at the bottom (56 px each, a hairline between), thumb reach. Desktop (900 px and up): the words at the top left, the five places as a strip of channels along the bottom, like a mixer's channel numbers; hover or focus lights a hairline over the channel (120 ms).

The scene is the desk at its hero camera, as now.

### A place

| Place | Scene behind it | How it opens | Content |
|---|---|---|---|
| How it works | Desk meter, Lock, Driver, Range, close: the four scenes in order | Five steps, the existing five sections' words, one at a time | "Your songs. One mix." ... "Bring the songs." with Start a mix on the last step |
| Who we are | Driver (the speaker) | Panel | About's opening, two lines of the story, link "Read the story" to `/about/` |
| Pricing | Range (the whole set as a landscape) | Panel | AED 99 per hour, up to 4 hours, one file; the price for 1 to 4 hours; the quote is the most you pay; link to `/pricing/`; Start a mix |
| Questions | Lock (the waveforms) | Panel | Four questions from the Questions page, read from the same source (`GROUPS` in `questions.mjs`), as disclosure rows; link "All questions" |
| Contact and legal | Desk, over the meter | Panel | Email, phone, company; Terms, Privacy, Copyright, Refunds; link "Write to us" |

Moving between scenes: to a different scene, the picture closes into the point of light (240 ms), the scene behind is swapped, and the point opens into that scene's own shape (desk: its meter's vertical line; Lock: the horizontal now line; Driver: the ring; Range: the horizontal slit), 520 ms. Within one scene (hub to Contact, or the story's steps on the desk) the camera travels instead. Story steps travel along the page's own camera path, 1.1 s ease-in-out, passing through the existing cuts. Only one scene is held outside a cut, as before; going back to the hub from Lock, Driver or Range rebuilds the desk, and the light holds while it does.

Panel: phone, a sheet from the bottom up to 72% of the screen, ink with a hairline top and a 20 px top radius, its own scroll, the scene visible above it. Desktop: a column on the left, `min(560px, 42vw)`, the full height under the header, the scene to its right. It slides in (24 px, 240 ms, ease-snap) at the moment the picture is in ink, and leaves in 120 ms. Its top row: the place number and a "Places" button that goes back.

Story bar (How it works), fixed at the bottom: "Places", the step count ("02 / 05", Martian Mono, read out politely), Previous and Next. Words of the step above it, where the section placed them. Arrow keys, Page Up and Page Down step; a swipe (40 px, either axis) or one wheel gesture steps; Esc goes back.

History: each place has its fragment and its own entry, so the phone's back gesture closes it; the wordmark on `/` goes back to the hub.

## Still version and reduced motion

| Case | Intro | Hub and places |
|---|---|---|
| `prefers-reduced-motion: reduce` | Shown, but nothing moves: the full logo, the waveform at rest, Enter at once. Enter, Skip and Esc fade the layer out (150 ms). No dive | Stills (three.js is never fetched, as now); each place shows its scene's still, swapped with the existing 150 ms fade; panels and steps appear without sliding |
| Save-Data, no WebGL2, `?still`, a lost context | Shown, with the waveform moving (CSS only, no data cost). Enter fades the layer (240 ms); no dive | Stills, as above, with the panels' slide |

Nothing waits on an animation to become usable: the panel, the step words and the buttons are in place and focusable when they are shown; the scene catches up.

## Accessibility

- The intro is a modal dialog (`role=dialog`, `aria-modal`, named "Welcome to Sonobolt"); everything else is inert while it is up. Enter and Skip are buttons, 48 px and 44 px high, keyboard reachable, Esc skips. Focus goes to Enter when it arrives, and to the headline after.
- Places are links. Opening one moves focus to its heading; closing returns focus to the place that opened it. The hub is inert while a place is open.
- Every target is at least 44 px (rows 56 px, the story's buttons 44 px).
- Words over a scene keep the site's ink scrim and shadow; panels are solid ink.

## Mobile

- Portrait first: the dive, the hub and the panels are drawn for 390 x 844 and checked at 375 x 667. No horizontal scroll at 390 px. Safe areas respected at the bottom (the story bar and the sheet).
- The intro's motion is one compositor transform; the canvas draws nothing while the intro covers it, but the desk is built behind it, so Enter usually lands at once.
- Budget as `docs/brand/SITE-V3-CONCEPTS.md` and `APP-WORLD.md` (branch `claude/app-world-design-20261109`): 95% of frames at or under 16.7 ms at normal CPU, one scene held outside a cut.

## Search engines

- All the words stay in `dist/index.html`: the headline, the five steps, the four panels, and links to the full pages. A test checks this on every build (`site-v3/test/home.test.mjs`).
- The intro adds no words of its own beyond the wordmark's name and the two buttons; it is never shown without the script, nor to a visitor from a search result.
- The full pages (`/about/`, `/pricing/`, `/questions/`, `/contact/`, legal) are unchanged and are what the places link to.

## Measured here (10 November 2026)

Headless Chromium, Playwright, on a cloud machine with **no GPU** (WebGL by SwiftShader, software). Screenshots and clips: `/home/user/research/site-intro/` (outside Git).

| Check | iPhone 14 (390 x 664 visible) | iPhone 15 (393 x 659) | Pixel 7 (412 x 839) | Android 360 x 720 | 430 x 739 | 1440 x 900 |
|---|---|---|---|---|---|---|
| Horizontal overflow (intro, hub, each panel, each step) | none | none | none | none | none | none |
| Hub fits the visible screen (last place's bottom / height, px) | 648 / 664 | 643 / 659 | 823 / 839 | 704 / 720 | 723 / 739 | 844 / 900 |
| Place rows (px high) | 52 | 52 | 52 | 52 | 52 | 80 |
| Phone menu opens and Esc closes it | yes | yes | yes | yes | yes | (desktop menus) |
| Tab in the intro: Skip, then Enter; Enter key enters; the flag is stored | yes | yes | yes | yes | yes | yes |
| Each panel: its address, focus on its heading, the hub inert; closed by Back, Esc and the button, focus back on its place | yes | yes | yes | yes | yes | yes |
| How it works: 01 to 05 by arrow key, Next off on the last; Esc closes | yes | yes | yes | yes | yes | yes |
| Returning visit: no intro. `/#questions` in a new browser: no intro, the panel open | yes | yes | yes | yes | yes | yes |
| Script errors | none | none | none | none | none | none |

Reduced motion (iPhone 14): no waveform motion, the full logo at once, Enter fades the layer (opacity 0.38 at 80 ms, gone by 150 ms), stills. No scripts: the intro never shows; every place's words are on the plain page.

Reveal timing in the recording, live mode: last letter of the wordmark visible by 600 ms, Enter by 900 ms (phone and desktop).

**Frame times are not measured.** With software WebGL the canvas draws at 3 to 5 frames a second here, so the clips show this machine and not a phone, and the page's own frame readout (`?hud`, `window.__stats()`) is meaningless on it. The JavaScript the hub adds per frame is a few arithmetic steps; the cost on a phone is the scenes', as measured before on a PC GPU (`SITE-V3-CONCEPTS.md`).

## Limits

- No phone has run it. Open the live site with `?hud` on the phone to read real frame times.
- The desk is rebuilt each time the visitor goes back to the hub from another scene; on a phone that is the known main-thread build (about 1 s measured earlier on the PC at 4x slower CPU). The light holds while it happens.
- The waveform in the intro is the reference mix's measured peaks (numbers only, no audio), the same mix the scenes use; nobody has confirmed that run sounds good.
- The search-engine referrer rule is a choice made here; it is one line in `shouldIntro` to remove.
