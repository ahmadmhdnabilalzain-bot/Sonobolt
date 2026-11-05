DEGRADED: single-context. I ran the design review and the measurements in one agent so that parallel browsers would not disturb frame timing. The isolation between assessments that the impeccable critique asks for was not kept.

# Sonobolt website v2: independent critique

Date: 5 November 2026. Scope: `site-v2/a`, `site-v2/b` (served from `dist/`) and `site-v2/c`. Skills loaded: impeccable (critique), design:design-critique, ecc:browser-qa, ecc:taste. The taste skill is about music video, so only its rule of deciding one direction and holding it applied. No site files were changed.

## Verdict

**Direction A survives. None of the three beats a real top-brand page.**

Apple, Teenage Engineering and Pioneer show a real product you can believe in, and Stripe and Linear show real proof. All three directions here show a picture and ask you to take the rest on trust. A is the only one that can stand beside those pages in a screenshot, and it still loses as soon as a visitor asks what they are buying or what it sounds like.

| Direction | Score | One-line reason |
|---|---|---|
| **A, The Instrument** | **6.5** | Closest to an Apple product page. Reads as hardware, and the hero is still until you scroll |
| **B, Sound Made Visible** | **5** | The most honest use of real audio, with lovely frames. Timid hero, long empty stretches, off-brand black, broken Price link |
| **C, Liquid metal** | **3** | Technically impressive and the wrong taste: chrome blobs, chrome WordArt, type crashing into the logo |

Scale: 10 stands next to the benchmark pages, 1 is v1. The owner's ear and eye outrank these numbers. They predict his reaction and do not replace it.

## Direction A: 6.5 out of 10

**Why.** The hero object has real weight: depth of field, a black floor reflection, and highlights that behave. The macro scene ("Then comes the hard part", 39% of scroll) is the best frame in the whole project, and it is real data. The type is large and sure of itself. It is the only direction with a confident phone hero: headline on top, object rising from the bottom edge, full-width white button. It loses points against Apple because the product shown does not exist, nothing can be heard, and motion only happens when you scroll.

**Three things that would make the owner reject it**

1. **It reads as a turntable you could buy, and turntables are old.** He asked for futuristic. Top of page, desktop and phone: a platter, spindle, knob and status light. A new visitor could reasonably look for a device to order. The knob comes back as a hero close-up in "The stage is still yours" (about 80% of scroll).
2. **The hero is dead at rest.** Top of page: in 1.2 seconds with no input, 0.03% (desktop) and 0.06% (phone) of pixels changed visibly, against 10 to 14% for B and 20% for C. For a music product, that looks like a poster. The real data that would bring it alive is unlit until 39% of the way down.
3. **The ending and the scroll look unfinished.** Final frame, footer: `[COMPANY], [ADDRESS]. Licence [LICENCE DETAILS]. [EMAIL], [PHONE]. © 2026 [COMPANY]` is on screen in both layouts. On phone, type runs over the bright platter while you scroll ("Read the story" at about 76% of scroll, "to think." at about 65%). See the stills. He called v1 messy on contrast, and these are the moments he would point at.

## Direction B: 5 out of 10

**Why.** The light is the only thing on any of these pages that is visibly sound, and the two ribbons meeting works as an idea. Text legibility is the best of the three, because the light clears behind the type. It has no product, no object and no peak near the top, so the first screen feels like a tasteful title card. Stripe's hero uses the same gesture, a ribbon of colour, with more confidence and real numbers beside it.

**Three things that would make the owner reject it**

1. **It feels too simple and empty, his first complaint about v1.** From "Put the phone down" to the price (about 62% to 88% of scroll), desktop is a thin line along the bottom and phone is a sliver cropped against the right edge, under plain text. That is a long way to scroll for very little.
2. **The hero is not monumental.** Top of page: two wisps pushed into the corners, with 46px type on phone in the gap. It is centred while the screens after it are left-aligned, so it does not lead into what follows.
3. **Visible jags and broken basics.** The thread is a coarse polygon of straight segments (`b-3`), and the silk macro has zigzag scribbles along its edges (`b-2`). The nav's Price link lands on "Put the phone down" instead of the price (measured at 62% of scroll). There is no Start a mix button at the price. The nav button is plain text, against his white-button rule. The ground is `#000000`, against his `#0B0B0C`. "How it works" and the "Hand it your tracks" line are missing.

**The builder's claims, checked**

| Claim | Result |
|---|---|
| Phone is its strength | **Half true.** The macro scenes on phone are its best frames. The phone hero and the last third of the phone page are its weakest |
| Silk macro is its strength | **True, with a caveat.** Beautiful in stills, but it reads closer to hair or an X-ray than to music, and it has the jags below |
| Hero less monumental than macro | **Confirmed**, and it is the main reason B loses |
| Jagged edges | **Confirmed**, on phone at 3x and on desktop at 1x |
| Untested on weak devices | **Still true for real devices, but it passed my harshest proxy.** With software graphics forced, it was the only direction that handed over cleanly to stills, and it then held an 8 ms median frame |

## Direction C: 3 out of 10

**Why.** The ray-marched surface is real engineering and it does hold the data. As taste, it is the first thing anyone reaches for when asked for futuristic: glossy black liquid chrome. It will date quickly, and it does not say music or say Sonobolt. The copy is the most complete of the three.

**Three things that would make the owner reject it**

1. **Chrome blobs and chrome WordArt.** Blobs fill the first half of the page, then a lumpy chrome "one" sits at about 55 to 60% of scroll, above "Put the phone down". It looks like a 1990s logo effect, the opposite of Apple-level restraint. He could fairly call it AI-made.
2. **Type crashes.** At the end of the page on desktop, "Bring the music." runs straight across the Slit symbol at 1.1:1 contrast. The symbol itself is a chrome gradient with a heavy outline, which breaks "never soften" in spirit. Headlines also appear twice: refracted inside the sphere as well as below it ("Nothing happens for a while", about 25% of scroll, and again at "You don't have to know", about 65%), which reads as a bug. Hero type and its button scroll straight through the nav at about 5% of scroll, because nothing clears behind the header: the lines measure 1.0 to 1.2:1 by bounding box. The builder's claim of no element below 4.5:1 does not hold across a real scroll.
3. **Messy arrival and little to read.** With an empty shader cache, the poster stands frozen for 10.5 to 11.4 seconds, and then the blobs visibly lurch into a different shape as the live film takes over. A first visit is the only visit that counts. On 78% of the scroll, no heading is on screen.

## Measurements

Machine: Intel Arc integrated GPU, 120 Hz, Chrome, headless. Page served gzipped from localhost. Phone is 390 x 844 at 3x with touch.

| Measure | A | B | C |
|---|---|---|---|
| Downloaded before scrolling, desktop / phone | 219 / 226 KB | 94 / 92 KB | 84 / 84 KB |
| Downloaded after a full scroll in stills mode, desktop / phone | 458 / 531 KB | 372 / 365 KB | 524 / 299 KB |
| Live film starts, empty cache, desktop / phone | 3.3 / 2.7 s | 1.4 / 1.3 s | 11.4 / 10.5 s |
| Clean 30 s scroll, median / 99th percentile frame, desktop | 8.3 / 8.6 ms | 8.3 / 16.8 ms | 8.3 / 16.8 ms |
| Clean 30 s scroll, median / 99th percentile frame, phone | 8.3 / 8.6 ms | 8.3 / 16.6 ms | 8.3 / 16.8 ms |
| Worst frame, clean run, desktop / phone | 42 / 25 ms | 50 / 33 ms | 42 / 67 ms |
| Weak-GPU proxy (software graphics forced, 2x phone) | **Stayed live: 933 ms median, 3.5 s worst, about 36 frames in 37 s** | **Handed to stills, 8 ms median** | **Stayed live at lowest scale: 767 ms median, 1.5 s worst** |
| Console errors and warnings in normal runs | 0 | 0 | 0 |
| Text contrast failures, fully arrived text, desktop / phone | 0 / 0 | 0 / 0 | **6 / 3** |
| Lowest contrast, desktop / phone | 8.04 / 5.34 | 8.25 / 10.16 | 1.1 / 1.0 |
| Reduced motion | Stills, no film. Works | Stills, no film. Works | Becomes a plain scrolling page where type runs under the nav |
| Share of scroll with no heading on screen, desktop / phone | 44 / 45% | 43 / 43% | 78 / 79% |
| Longest stretch with no heading | 1.4 screens | 2.4 screens | 1.7 screens |
| Page length, phone | 26 screens | 21 screens | 27 screens |
| Ground colour measured | `#0B0B0C` | `#000000` (wrong) | `#0B0B0B` in the film (one level off) |
| Approved copy sentences missing, of 77 | 1 | 13 | 0 |
| Slit at the end | Flat SVG on the hub, upright, once. Nav logo hidden at that point | Lit by the engine with faint streaks, upright, once | Chrome with an outline, type across it on desktop |
| Martian Mono | Step numbers only | Price line only | Step numbers only |
| Phone header tap height, Start a mix | 40 px | text link | 40 px |
| Links to Price, About, Questions on phone | Footer only | Footer only | Footer only |

Reference: the AirPods Max page is about 21 screens on phone, had pulled at least 5.5 MB by 1,400 px of scroll on desktop, and pins price and Buy on screen.

The contrast check takes the 99th-percentile brightest pixel behind each line and counts only text at 92% opacity or more, so type in mid-fade is excluded. The missing-copy count leaves out "Try to find the joins", which needs a cleared demo, and the footer lines, which only differ in layout.

**Frame timing does not separate the three on this GPU.** A first run with screenshots and other GPU work on the machine gave worse numbers for all of them (99th percentile 25 to 33 ms, A's worst 217 ms on phone), so the clean run is the one to trust. Each builder's own timing table is about this GPU and says little about phones.

**Not tested by me or anyone: a real phone, a real weak laptop, Safari or iOS.** This machine's Playwright has no WebKit. The software-graphics proxy is far harsher than a real weak phone, so read it as a test of the fallback logic rather than a prediction of frame rate.

**Benchmarks viewed in the built-in browser:** Apple AirPods Max, Teenage Engineering OP-1 field, Linear home, Stripe home and Pioneer OPUS-QUAD. Desktop and phone were both opened. Apple's desktop hero and Linear's hero visual did not paint in that pane within the 5 to 8 seconds I waited, so for those I judged from Apple's phone hero, the lower page and Linear's lower page. I left cookie banners untouched. Impeccable's detector found 0 issues in the three HTML files, but it cannot see anything drawn on a canvas.

## What the benchmarks do that these do not

1. **They let you see or hear the real thing.** Apple's hero is the product, with its price and Buy pinned. Sonobolt's product is sound, and no direction has any.
2. **Proof.** Stripe opens with a live number and customer logos. Nothing like that can be claimed here yet, and the copy rules rightly forbid faking it, which makes a demo matter more.
3. **A way around on a phone.** All five have a phone menu. None of the three directions does.
4. **Short lines that name the thing.** "Listening. Remastered." puts product and benefit in two words. "The mix that listens to itself." is close to that standard. The rest of the copy holds up, except that a headline reading "Coming later." just before the price feels unlike any of these brands.

## Fix list for A, most effect on the owner first

1. **Bring the hero alive with lit real data, and remove the hardware.**
   - In `src/film.js`, in the first two keys of both `WIDE` and `TALL`, raise `sig` from 0 to about 0.7, so the platter shows the real rings and hairlines from the first frame. Channels inherit, so add `sig: 0` at p 2.18 to leave scenes 2 and 3 as they are.
   - In `src/deck.js` `buildDeck()`, delete the dial group and the LED (lines 391 to 415). Keep the squircle body, since the final frame then reads as the app icon.
   - Replace the knob close-up at p 8.44 to 8.63 in both tables with a close-up of the lit grooves.
   - Re-render posters `d0`, `m0` and the stills.
   - Done when: at rest, at least 5% of pixels change in 1.2 seconds on phone, and five people shown the hero say "music" or "software" rather than "turntable".
2. **Add sound: section 4 of `HOMEPAGE.md`.** "Try to find the joins." with a Play button, as its own scene straight after "Then comes the hard part". Sound stays off until tapped. Drive the platter hairline from an `AnalyserNode` instead of `drumLevel()` while it plays. **Blocked:** it needs a demo in which every song is cleared for this use, and which the owner has heard and approved. Nothing else on this list would close the gap to the benchmarks as much.
3. **Remove the placeholders from what renders.** Take the `[COMPANY]...` line out of `.foot-co` in `index.html` until the real values exist, and show `© 2026 Sonobolt` as C does. The values must still be filled in before launch.
4. **Stop words and picture disagreeing while scrolling.** Copy paints instantly on scroll (`main.js` `tick`), while the film follows with a 143 ms lag (`engine.js` line 363). That lag is what puts type over the platter during a scroll: at rest, the same lines measure about 10:1. Add an `onFrame(smoothed)` callback and drive `paintCopy` from `smoothed` while the film is live, as B does. Then re-check `?gl&freeze` at p 7.4 and p 8.5 on phone. If any line still touches the deck, move the copy in, for example scene 7 `0.28 0.42` to `0.38 0.5`.
5. **Add a real phone header.** Add a menu with Mix, Price, About and Questions, using native `<details>` with no library. Hide the nav's Start a mix while the full-width hero button is visible, so two identical buttons never share the first screen. Raise `.btn--small` to 44 px. After the hero, show "AED 100 per hour" beside the button, like Apple's pinned price and Buy.
6. **Shorten the film from 26 screens to about 20, and move the best frame up.** Change each `--len` in `index.html` from 1.7, 1.7, 2.5, 2.8, 2.8, 2.5, 2.2, 1.9, 3.4, 2.8, 2.4 to 1.2, 1.2, 2, 2.2, 2.2, 1.8, 1.6, 1.4, 2.6, 2.2, 1.8. Move "Coming later." out of the film, for instance to a single footer line, which is the owner's call because it is approved copy. Done when: the share of scroll with no heading falls from 45% to under 30%.
7. **Fix the slow-device exit.** In `engine.js` around line 428, the decision waits for 45 frames, so at 1 second per frame each step takes 45 seconds. Decide on elapsed time instead, every second. If the first second averages over 120 ms per frame, go straight to `onGiveUp`. Then test on a real iPhone and a real mid-range Android before showing the owner on his own phone.
8. **Clean up the first second on phone.** The first frame I could capture on a first visit, at 2.8 seconds, had the subhead and button but no headline and no deck. Remove the 0.5 second `h1` delay in the tall layout, and add `<link rel="preload" as="image">` for `m0.webp` and `d0.webp`, as C does. Look for what holds the first paint while `engine.js` starts: capture stalled until 2.8 seconds here, against 0.7 to 0.8 seconds for B and C.
9. **Tune the display type.** At these sizes, `letter-spacing: -0.04em` leaves the word gaps looking wide ("The mix that"). Add `word-spacing: -0.05em` to `h1, h2, .huge, .flank`. Lower `h1` from `9.5vw` to about `8.4vw` so it stops crowding the nav at 1440 x 900.
10. **Restore the dropped line** in "The stage is still yours": "Each track comes back with its BPM, key and energy on one line."

## Stills

In `site-v2/critic-stills/`:

| File | Shows |
|---|---|
| `a-1-desktop-hero.png` | A's hero at 1440 x 900 |
| `a-2-desktop-macro-real-data.png` | A's best frame, the real data, 39% of scroll |
| `a-3-phone-type-on-platter.png` | A on phone while scrolling, "Read the story" over the platter |
| `b-1-desktop-hero.png` | B's hero at 1440 x 900 |
| `b-2-phone-silk-macro-jagged.png` | B's silk macro on phone. Zigzags at lower left |
| `b-3-desktop-thread-polygon.png` | B's thread: the empty frame and the coarse polygon |
