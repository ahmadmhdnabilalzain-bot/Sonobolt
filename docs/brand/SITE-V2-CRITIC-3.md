# Sonobolt homepage A: third critic round

DEGRADED: single-context. The impeccable critique method asks for two isolated sub-agents. I ran the design review and the evidence pass in one context, because the machine had 0.4 to 2.8 GB free and a second browser was a real risk. I formed the review before running the detector.

Judged: `site-v2/a` at commit `ee680a2`, branch `claude/site-v2-20261105`, served read-only on `127.0.0.1:4391` without rebuilding `dist/`. Normal load, no test flags, unless stated. Skills: impeccable critique, design-critique, browser-qa. `ecc:taste` was loaded but covers music videos, so it added little. The score below was written before I opened the earlier critic documents. One leak: the README quotes a few numbers from them (see "Not independent of").

## Score: 7 out of 10

| Benchmark, looked at this session | My score | What it has that Sonobolt lacks, or the reverse |
|---|---|---|
| apple.com AirPods Pro | 9.5 | Every scene has its own idea and motion. You always see the thing you would own. |
| teenage.engineering | 8.5 | One object and one joke, total confidence. Far less machinery than Sonobolt, more personality. |
| linear.app | 8.5 | Shows the real product within one scroll, then customer logos. Sonobolt shows neither. |
| stripe.com | 8.5 | Shows the output, the UI and named customers. Its hero copy is weaker than Sonobolt's. |
| pioneerdj.com | 6 | Nearly blank at 2 s on both sizes, then a cookie wall. 46 MB fetched on desktop, 36 MB on phone. Sonobolt is clearly better than the site its own customers know best. |

**By part:**

| Part | Score | Why |
|---|---|---|
| Idea and art direction | 8.5 | The only one of the six whose graphics are made from its own subject. The hero disc, the deck macro and the exploded platters would hold up on Apple's page as stills. |
| Typography, desktop | 8 | Large, calm, disciplined. Host Grotesk and Martian Mono are used as briefed. |
| Motion | 7 | Tied to scroll, smooth, and the story is real. But it has one transition, and too much of the page is dim or empty. |
| Phone | 6 | Where most users are, and the weakest part. Hard collisions at the close, and the owner's line is broken into four lines. |
| Copy | 7 | Headlines are top-company standard. Body lines are uneven. |
| Stranger understands | 8 | The first screen says what it is, what you do and what it costs. |
| Stranger believes | 5.5 | Nothing shows what you do or what comes back. The one proof is a list a DJ will question. |
| Engineering | 8.5 | No site console errors, light, proper fallbacks. |

It no longer looks like an AI site. It looks like a very good studio's first cut. What keeps it from 9 is finish on the phone and proof, not the direction.

## Would the owner reject this? Yes

He would send it back, but as a fix list, not a restart. His four old complaints are mostly answered: it is not simple, contrast is fine, it looks futuristic, and there are no legal warnings. Two things will stop him:

1. **He will open it on his phone.** His own line arrives as "Bring the / songs. / We'll play / the set." The last thing he sees has "the music." running across his logo, then the symbol touching the wordmark at rest. He asked for Apple-level craft, and that is the kind of error Apple does not ship.
2. **He is a working DJ.** The only proof on the page reads 128, 70, 148 BPM with keys 10B, 5B, 9A. He will read that the way a chef reads a menu.

This is a prediction, not a measurement. His ear has overruled good scores before.

## Top 5 remaining problems

### 1. Phone: the closing frame crashes into the logo

- **Where:** `src/main.js` `clearForFooter()`, `.copy--end`, `.flank`, header. At 390 x 844 the words overlap the wordmark from scroll 16763 to 17011, which is 248 px of a normal flick. At rest the symbol's curve touches the "t" of the wordmark. At 360 x 640 the symbol sits behind the logo and the button. In landscape, "music." sits under the nav. Still: `a3-3`.
- **Why it matters:** this is the frame the page exists to end on. The header has no background, so anything moving up meets it.
- **Fix:** tie `.copy--end` opacity to footer rise, reaching 0 before its top reaches the header's bottom (about 60 px). Clamp the stage's upward move so the symbol's top never goes above that line, and scale the symbol down on short screens instead. Keep the logo clear at every scroll position on 360, 390 and landscape, and test it with rectangle overlap. The symbol's edges also stair-step at rest, because the canvas is 2x on a 3x screen. Lay a crisp SVG outline over it once it has settled.

### 2. Phone: the owner's line is broken, and the hero has no room

- **Where:** `style.css:182`, `h1 { font-size: clamp(3rem, 13.4vw, 7rem) }`, plus `text-wrap: balance`. Stills: `a3-2`, `a3-4`.
- **Why it matters:** the line is two sentences with a turn between them, and it needs two lines. At 52 px it misses the 342 px column by 8 px on the first sentence and about 35 px on the second. Four lines also use the height that the lede needs: at 360 x 640 the lede's last line sits on the disc and cannot be read. With an approximated phone browser toolbar, the button sits on the disc too.
- **Fix:** `clamp(2.6rem, 11.9vw, 7rem)` with `white-space: nowrap` on each span. Measured from the desktop render, "We'll play the set." is about 7.2 em wide, so 46 px at 390 gives 334 px, and it also fits at 360. It is only about 10% smaller, gives two clean lines and frees about 100 px. Check on a real iPhone, since toolbar height is the part I could only approximate.

### 3. Nothing proves it, and the one proof works against it

- **Where:** `index.html:144-156` (tracklist), `:180` (founder), scene 9.
- **Why it matters:** with no sound by decision, the page has to earn belief another way. It never shows the upload, the link or the file, where Linear and Stripe show the product within a scroll. The tracklist jumps 128, 70, 148 BPM across unrelated keys and says "Titles removed", which reads as hiding something. "Energy 5" means nothing to a stranger. The founder credit, the strongest trust signal here, arrives about 15 screens in.
- **Fix:** have the owner choose a run he would defend, and show it as an arc rather than a table. Add one real product frame to step 3: the delivered link with file name, length and the 24-hour expiry. Move "founded by DJ Zaino" with his credits up beside "Sonobolt makes the whole DJ mix". Drop "Titles removed" or say why in plain words.

### 4. One transition and too much dead air

- **Where:** the `data-t` timings and `--len` values in `index.html`, especially scene 8 (`--len: 3.2`, lines 162-184).
- **Measured:** 20 screens of scroll, on both sizes. Share of scroll by state of the heading: 63.5% fully legible, 15% half-faded, 21.5% none.
- **Why it matters:** every block uses the same fade and 26 px rise, so by screen 10 the rhythm is predictable. Apple changes the move scene by scene. Half-faded grey headings also read as a loading state. Scene 8 is the longest, the most text-heavy (five paragraphs) and has the weakest graphic, a faint ribbon. The first coil can read as a Slinky until it pays off at "Put the phone down".
- **Fix:** take "The stage is still yours" out to `/about`, keeping one sentence. Cut scene 8 to about 2 screens and aim for about 15 in total. Halve the fade windows so headings spend under 8% of the scroll half-faded. Give two moments their own entrance: let "Locked" snap with the readout, and let "Put the phone down." land hard as the line straightens. Remove empty stretches that are not a deliberate reveal.

### 5. Body copy falls short of the headlines

**Where:** `index.html`.

| Line | Problem | Direction |
|---|---|---|
| `:56` "listened to from start to finish" | Passive. Listened to by whom? It is the first thing a stranger reads after the line. | "It returns one continuous DJ mix, and it listens to the whole thing before you do." |
| `:119` "sounds intended" | Weak end to the page's boldest claim. | End on what the listener hears. |
| `:128` "reworked or held back" | Vague. | Say what happens to the customer: "If it isn't good enough, you don't get it." Only if that is true of the product. |
| `:166` and `:174` | "no song plays much past two minutes" next to "at full length" reads as a contradiction. | Say "the full mix" in the second. |
| `:193` "The method stays with us" | Sounds guarded next to a page asking for trust. | Cut it. |
| `:210-211` "Bring the music." | Dilutes the owner's chosen line at the moment it should return. | Close on "Bring the songs." |

Also small but visible: `.price-num span` inherits `word-spacing: -0.05em`, so "per hour of mix." reads as "perhourofmix" (`style.css:34`, `:160`). Set `word-spacing: 0`. The phone header carries wordmark, a 12 px price, button and menu in 390 px for most of the page: drop the price there, since the hero and scene 9 already state it.

## What works, keep it

- The hero line with the disc on a 1440 screen. In the first second you get black, words, then the object.
- The deck macro with the live BPM readout closing on "Locked". The most futuristic moment on the page, and it is real data.
- The exploded platters, and the line straightening into the full waveform at "Put the phone down."
- Headlines: "Somebody always has the phone." "Then comes the hard part." "Three steps. One of them is ours."
- No legal warnings, white buttons, near-black ground, price stated up front, a phone menu with large targets.

## Evidence

**First 2 seconds, cold browser.** Desktop: 380 ms logo and nav on black, 529 ms type at partial opacity, about 800 ms type solid and disc rising, film settled by about 1.3 s. No visible jump from poster to film. Phone: first paint at 564 ms with lede and button up but no headline. The headline paints from about 620 ms and is white at about 1.3 s. The page's own opacity values show headline and lede in step, so this may be a paint delay in emulation. Check it on a real phone, because the line should never arrive last.

**Motion over time.** I reviewed frame sequences from real wheel and touch scrolling: 8,874 frames on desktop, 7,722 on phone. Hero to line (9 s to 10 s in the desktop recording) and line to symbol (96.6 s to 97.4 s) are the strongest moves. On phone, the deck to platters transition briefly passes a disc through ghosted copy (35.5 s).

**Frame times, clean runs without recording.** These are main-thread rAF on this machine's Intel Arc GPU, not a phone. CPU throttling does not slow the GPU, so these are optimistic.

| Run | Median | 99th pct | Worst | Canvas at end |
|---|---|---|---|---|
| Desktop | 8.3 ms | 16.7 | 67 | 1440 x 900 |
| Desktop, CPU 4x | 8.4 | 25 | 83 | 1440 x 900 |
| Desktop, CPU 6x | 8.3 | 33 | 108 | 1440 x 900 |
| Phone layout, CPU 4x | 8.4 | 33 | 117 | 639 x 1384 |
| Phone layout, CPU 6x | 16.5 | 50 | 242 | 405 x 877 |

At 6x the canvas falls to about a third of the phone's width. That is the correct survival behaviour, but it will look soft. An 858 ms stall in one recorded desktop run did not recur without recording, so I treat it as a capture artefact.

**Software graphics.** Without `?gl` the film never starts (canvas stays 300 x 150) and the scroll stays usable. With `?gl` under SwiftShader, three.js logs one `KHR_parallel_shader_compile` warning. I did not time the handover to stills, because my probe failed on that run.

**Slow network, phone layout.**

- 1.6 Mbps with CPU 4x: first paint 1.0 s, film live at 6.5 s, poster holding well until then.
- 0.4 Mbps with CPU 6x: black for about 3 s, and the default "Details" disclosure text flashes beside the button until the markup finishes parsing. The poster then paints with a hard horizontal edge for about 2 s. At 14 s the film had still not started. Scrolling in that state keeps the hero picture behind every later scene, with copy still readable.

**Reduced motion.** Stills on both sizes, engine not loaded, no console errors. A faithful version of the page, not a lesser one.

**Contrast.** Copy hidden, brightest film pixel read under each text block at over 92% opacity, 53 positions on each size. Lowest: 10.59:1 desktop, 9.36:1 phone. It passes comfortably. The contrast problem he complained about is gone, apart from the small-screen overlap in problem 2.

**Weight.** About 340 KB gzipped for the first view, calculated by gzipping the files rather than measured in transfer, including the 175 KB engine and a 120 KB poster. Lighter than Stripe or Apple, far lighter than Pioneer. Page height 19,045 px desktop, 18,023 px phone.

**Console and network.** 0 site errors or warnings on normal loads, no failed requests. Nav anchors land correctly on "Sonobolt makes..." and "AED 100". `/start`, `/about`, `/questions` and the legal links have no pages in this homepage build, so I did not judge them.

**Keyboard.** The skip link works, focus rings show, and focus scrolls the right scene into view. The price button took focus at 0.4 opacity, because focus arrives mid-fade.

**Detector.** One advisory, "numbered section markers", triggered by the tracklist timestamps. A false positive. No banned patterns found.

**Not tested, by anyone here:**

- A real phone, Safari or iOS. Playwright here has no WebKit.
- Real `svh` and `lvh` behaviour with moving toolbars. I approximated it with test-only CSS injected into the page, not in the site.
- A real weak GPU, heat, or a 30 Hz lock.
- Touch inertia as a thumb feels it. My swipes were synthetic.
- Whether a real stranger reads the coil as a coil. "Understands" and "believes" above are my judgement, not user research.

**Not independent of.** The README cites the earlier critic documents and quotes a few of their numbers, and I had to read it to run the site. That may have nudged what I measured, such as the end-of-page collision, though the collision itself is on screen in my own captures.

## Files

- Stills: `site-v2/critic-stills/a3-1-desktop-hero.png`, `a3-2-phone-hero-line-broken-into-four.png`, `a3-3-phone-closing-words-over-logo.png`, `a3-4-phone-small-lede-over-disc.png`
- Recordings: `site-v2/a/preview/sonobolt-a3-desktop.mp4` (80.6 s, 21.5 MB, 1440 x 900, played at 1.3x, CDP capture of real wheel scrolling), `site-v2/a/preview/sonobolt-a3-phone.mp4` (78.8 s, 20.1 MB, 780 x 1688, real time, CDP capture of synthetic touch swipes in phone emulation). H.264, silent. Both report the right length and showed the correct frames at five seek points in Chrome. Neither has been played on an iPhone or in WhatsApp. Chrome's encoder wrote one wrong duration field, which I patched. If one misbehaves when sent, that is the first place to look.

## Against the earlier critics

Written after everything above, and the score has not changed. Scores so far: 6.5, 6.5, 7. All three rounds used different methods, so read the figures as direction only.

**Improved**

- **The record problem (round 2, problem 1).** This was the main objection, and it is largely answered. The data now unrolls into a line, moves into its running order and closes as the full waveform. The last frame is the mark built from points, not an LP. The disc remains as the hero, which I think is right. The three-person test ("what is this object?") has still not been run.
- **Black rectangles behind copy.** Gone. Lowest settled contrast is now 9.36:1 on my method, against 3.26:1 in round 2.
- **The hidden closing button and missing logo.** The button now stays fully available and the logo stays on screen.
- **Desktop nav hole.** The links sat correctly in every desktop capture I took. I did not repeat the six-load test.
- **Stranger believes.** Up from 3.5 to my 5.5, because the readouts and tracklist put real output on screen.
- **Copy repeats.** The repeated "first bar to last" is gone.
- **Film start.** First paint and poster arrive quickly. On slow 4G with 4x CPU the film was live at 6.5 s, where round 2 reported about 13 s, though the two throttle setups may not match.

**Not improved**

- **The founder's position.** He now has his own beat at heading size, as asked, but still about 15 screens in, with no portrait.
- **Showing the product.** Rounds 1 and 2 both said nothing shows the real thing. The tracklist is the only answer so far, and there is still no view of what a customer does or receives.
- **The four weak lines round 2 flagged.** "as if a DJ were playing", "sounds intended", "The method stays with us" and "held back" are all unchanged. It is approved copy, so this is the owner's call. He should be asked directly.
- **The real-device gap.** Three rounds, and still no real phone or Safari. Since this is now mainly a phone problem, it is the largest unknown left.
- **The phone headline arriving late.** Round 1 flagged it. The CSS delay is gone, yet it still paints after the lede in my emulated captures, by a smaller margin.

**New problems, caused by the fixes.** This is the third round where that has happened.

- Moving the last frame up ahead of the footer fixed the hidden button, and caused the collision with the logo (my problem 1).
- The tracklist was round 2's own request, "must come from an actual run". It was done honestly, but nobody checked how that particular run reads to a DJ (my problem 3).
- Round 1's `word-spacing: -0.05em` tightened the headlines and is what collapses "per hour of mix."

**Where I differ from the earlier critics.** Round 2 said length was not the fault, since Apple is about as long. I agree on length alone, and my problem 4 is about variety and dead air: Apple changes its picture and its move constantly over those screens, and this page has one transition. Round 2 also saw the phone hero throb as its fifth problem. I saw only a mild swell in my frames, but I did not repeat its brightness measurement. The README reports 11.8%.
