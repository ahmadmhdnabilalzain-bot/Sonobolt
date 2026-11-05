# Site v2 critic, round 2: direction A at 6ec106d

DEGRADED: single-context. The impeccable critique normally runs two isolated sub-agents; this was one delegated critic. I finished the visual review before running the detector, and wrote the score before opening the earlier critic doc.

Skills: impeccable (critique), design-critique, browser-qa. ecc:taste loaded but is about music video, so it added only "coherence beats novelty".

## Score: 6.5 / 10 against the benchmarks

| Area | Score | Why |
|---|---|---|
| First impression at 2 s | 8 | Huge Host Grotesk, near-black, one lit object. It looks expensive and is there at once. Best thing on the page |
| Type and brand kit | 8.5 | Colours, white buttons, Splice, Slit and sparing Martian Mono are all as briefed. Type scale is confident on both sizes |
| Object and art direction | 6.5 | Three scenes are truly good: hero, macro, exploded stack. The rest repeat them, and the object reads as a record |
| Motion | 7 | Smooth, tied to scroll, copy and film agree. The idle swell on the phone hero is too big |
| Copy | 7 | Headlines near 8.5 ("Somebody always has the phone." / "Put the phone down."). Body lines drop to 6, and the same claim repeats |
| Stranger understands | 7.5 | Hero lede and screen 2 say it plainly. Good |
| Stranger believes | 3.5 | Nothing on screen is a mix, a result or a person. Every claim is only asserted |
| Finish | 5.5 | Black boxes behind copy, a closing button almost nobody sees white, a nav that loads wrong in most loads |

How the benchmarks beat it (looked at live, 1440x900 and 390x844):

- **Apple (AirPods Max):** similar length, 19 screens on phone against Sonobolt's 21. So length is not the fault. Apple changes the picture constantly: product, person, colour, cutaway, diagram, spec. Sonobolt shows one grey disc.
- **teenage.engineering (OP-1 field):** more eccentric and more believable, because the actual screens and the real feature list are shown.
- **Linear:** the product UI is on screen within one flick. Sonobolt never shows the product.
- **Stripe:** one live number in the hero ("Global GDP running on Stripe") does more for belief than any line here. It also has a colour field Sonobolt has chosen not to use.
- **Pioneer DJ (now redirects to AlphaTheta, CDJ-3000X):** weaker craft on phone than Sonobolt; its header collides with content while scrolling. But it opens on a macro of a jog wheel with rings. A DJ will see Sonobolt's platter in that family, and that is a hardware reference, not a future.

Honest summary: the first screen and two scenes reach benchmark level. The page as a whole does not, because it has one idea, no proof and a broken ending. No points were taken off for missing sound. The proof problem below is about what is visible, and a silent page can fix it.

## Would the owner reject it? Yes

Not as garbage. It is far from "below 1", and the hero will stop him for a few seconds. He sends it back because:

1. **"Not futuristic."** He is a working DJ, and he will see a vinyl record. The last frame is plainly an LP with a label, inside a rounded square (`a2-3`). The README flags this risk; I think it is the real outcome, not a risk.
2. **"Too simple", in a new form.** The first version was simple in layout. This one is simple in idea: the same disc for 20 screens, cropped at the screen edge with text opposite it, four times over.
3. **"Messy."** The dark rectangles behind copy look like a rendering bug (`a2-2`), and the phone hero throbs (`a2-4`).
4. **Apple-level craft.** Apple does not end a page with its button hidden.

What he would accept: legal wording is gone from the page, contrast is fixed, the fonts and colours are right. This is my prediction, not his ear. Nobody outside the project has seen this.

## The 5 highest-value problems

Scroll positions are desktop / phone, in px.

### 1. One object, and it is a record

**Where:** whole page. Worst at the side-cropped disc scenes, y 2520-5670 / 2360-5310, y 9765-10710 / 9145-10030, y 14805-16380 / 13865-15340, and the end frame, y 17325 / 16225.

**Fix:**

- Keep the hero, the macro (y 6300-7560 / 5900-7080) and the exploded stack (y 8505-9135 / 7965-8555). They are the page's best pictures.
- In "Nothing happens for a while." and "Then it chooses the opening." (y 4410-5670 / 4130-5310), break out of the circle. Unroll the same real ten-track data into one straight line, horizontal on desktop and vertical on phone, with the true gaps between tracks. A scan head crosses it in the first scene. In the second, the segments physically move into their running order. No record can do this, and it shows the idea of the product.
- Rebuild the end frame out of lit points, as in the hero, instead of groove lines. The closing image should be the mark made of data, not an LP with the logo as its label.
- Test: ask three people outside the project "what is this object?" about the last frame. If any says "a record", it has failed.

### 2. Nothing on the page is proof

**Where:** "Put the phone down." (y 11340-11970 / 10620-11210) is the promise of the whole page and has its dimmest picture: a dark slab, with about 60% of the phone screen empty. Founder proof sits in body type at y 13545-14175 / 12685-13570, about 15 screens in.

**Fix:**

- At "Put the phone down.", show the finished thing: the whole mix as one complete lit ring from real data, then the real output of one real run in Martian Mono. The page already promises it: "Each track comes back with its BPM, key and energy on one line." Show those lines. They must come from an actual run, never invented. Check with the owner that this does not break "the method stays with us"; a result is not a method.
- At "Then comes the hard part." the rings already slip and lock at the real 99.995 and 96.997 BPM, and nobody can know that. Add one small mono readout that converges as they lock. It makes the real data readable as real, which is the point of the owner's request, and it is the most futuristic thing available.
- Give "DJ Zaino. Expo 2020 Dubai, MOTN Festival, Panorama FM" its own beat at heading size, with his portrait if one is approved.

### 3. The ending loses the button and the logo

**Where:** "Bring the music." (y 16938-17573 / 15944-16641). Measured:

- The closing button is fully white for only about 175 px on desktop and 140 px on phone, out of 18,473 and 17,485 px of page. One normal flick jumps it (`d-055`, `m-054`, `m-055` show it grey or under the footer's fade).
- The footer then covers it completely. The header's button stays hidden, because the code still counts the covered button as showing. The logo is hidden too.
- So for the last 200 px on desktop and 360 px on phone, the page offers no button and no logo. The phone shows only a menu icon (`a2-3`).

**Fix:**

- Make the closing button part of the footer block, in normal flow and above the fade (`.foot::before`), so scrolling can only bring it closer.
- Reveal it sooner: `data-t` from `0.52 0.72` to about `0.35 0.5`.
- Bring the logo back as soon as the footer starts to rise.

### 4. Black rectangles behind the copy

**Where:** most visible at "You don't have to know what a downbeat is." (y 12600-13230 / 11800-12390) and "The stage is still yours." (y 13545-14175 / 12685-13570). Fainter at the price, around x 640. On phone, cut stubs of platter show at the right edge (`m-041`).

The clear-light approach did solve contrast: settled copy measures about 11:1 almost everywhere, worst real case 3.26:1 on an 80 px heading. But the platter visibly stops at a straight edge with rounded corners, and a stub of it reappears on the other side of the text (`a2-2`). It looks like a failed render.

**Fix:** stop masking in screen space (`clear` in `main.js` and the post pass in `engine.js`).

- First choice: in those keyframes (`film.js`), move the camera so the object never passes behind the text, as the exploded stack scene already does. That scene shows it works.
- Where overlap is unavoidable, dim by the object's own geometry, ring by ring and angle by angle, so light falls off along the disc and never along a rectangle.
- Remove the stubs. Nothing should reappear on the far side of the words.

### 5. The phone hero throbs

**Where:** the first thing most users see, y 0 on phone. Over 9 s at rest, mean brightness of the platter band swings from 42 to 101 out of 255, a factor of 2.4, roughly every 3 s (`a2-4` is the peak). Desktop is calmer, 50 to 69, but jumps up to 18 levels in a single captured frame on the beat. With no sound on the page, the viewer sees a surface surging for no reason. On a slow phone the film arrives about 13 s in, and that swap can read as a flash of light (slow 4G plus 4x CPU).

**Fix:**

- `engine.js` around line 435: the follower has an instant attack, `Math.max(beat * beat, ...)`. Give it an attack of at least 80 ms.
- Stop lighting the whole surface. Keep the pulse to the hairline and the points near the sweep, and hold the band's mean within about 10%.
- I did not trace why the tall layout swings so much further than the wide one. Start with the phone keyframes in `film.js`.
- Start the live film at the poster's brightness so the swap cannot be seen.

## Smaller, quick

- **Desktop nav hole.** In 4 of 6 loads the links stop at x 1107, leaving a 270 px gap at the right, in the hero and at the end (`a2-1`). Cause: `measure()` in `main.js` reads the links' position with the `.cta-off` transform already applied, so a re-measure after fonts load gets the wrong `--buy` (seen 283.8, 11.5 and 0). Measure with the transform removed.
- **Copy repeats itself.** "First bar to last" appears in scene 2 and scene 7; "Give Sonobolt your music" in the hero and scene 4; "has heard" in the hero and scene 7.
- **Weak lines, owner's call since this is approved copy:**
  - "It plays as if a DJ were playing, and it does not stop to think." Clumsy. Try "It plays like a DJ is playing. It never stops to think."
  - "The move from one to the other sounds intended." Hedged.
  - "The method stays with us." Sounds defensive in a friendly list.
  - "What falls short is reworked or held back." Makes a buyer ask what gets held back.
- **Slow-device path.** At 6x CPU, these devices wait 6 to 10 s for the film, drop through quality tiers while the user reads, then fall back to stills anyway. That is 162 KB gzipped for a film they lose, and the picture changes mid-read. Decide once, earlier.
- **Stray light.** The white blob at `m-003` and the one at the foot of `d-044` belong to nothing.
- **Desktop hero button** is about 680 px from the lede it belongs to. Fine by rule, but it leaves the eye nowhere to end.

## What works; don't lose it

- Poster-first loading: on slow 4G with 4x CPU, type and picture were up in the first capture (about 2 s) with no layout shift (CLS 0 to 0.0001).
- Copy and film never disagree during a scroll.
- Headline voice, price clarity, one button per screen, phone menu.
- Exploded stack: the one scene that looks like nothing else in this category.

## Evidence

| Check | Result |
|---|---|
| Console | No errors or warnings on normal load, either size |
| Local links | `/start`, `/about`, `/questions` and others are not in this folder, so not tested. `#mix` and `#price` land on the right scenes |
| Weight, first load | 755 KB desktop, 743 KB phone, uncompressed (static server, no gzip). The engine is 614 KB raw, 162 KB gzipped |
| Page length | 20.5 screens desktop, 20.7 phone. About 22% of scroll stops show no readable copy |
| Frame time, desktop GPU | 117 fps desktop viewport, 113 fps phone viewport, p95 under 9 ms. Max 33 ms / 158 ms |
| 6x CPU | Film live at 6.1 s / 9.9 s, drops to tier 3, then to stills during the scroll. 35 / 41 frames over 50 ms in 25 s |
| 20x CPU | Stills at about 22 s. Scroll loop 13 fps |
| Software graphics (SwiftShader) | Stills at once (0.7 s / 0.2 s). Forcing the film with `?gl`, it gives up within about 5 frames. Safe |
| Reduced motion | Stills, no slide, copy fades only. Works and looks fine |
| No JavaScript | Plain readable page |
| Keyboard | Sensible order; each scene is brought into view when focused; focus never lands on invisible copy |
| Targets and type | 44 to 54 px controls, except the inline "Read the story" on desktop at 24 px. Smallest text 12 px, the phone header price |
| Contrast | About 11:1 settled. Mid-fade frames are excluded by design. My first run reported 1:1 on the header price; that was a measurement fault (the hide transition), not a page fault |
| Detector (impeccable, `index.html`) | No findings |

**Not tested, so not established:**

- Real phones of any kind: their GPUs, heat, low-power 30 Hz lock, touch inertia.
- Safari and iOS: WebGL behaviour, `100lvh` and `svh` with the collapsing address bar, overscroll.
- CPU throttling does not slow the GPU, so the throttled results are optimistic for a real cheap phone. The 113 fps "phone" figure is this desktop's GPU drawing a phone-sized canvas.
- Sound.
- Any real person's reaction.

Stills: `site-v2/critic-stills/a2-1-desktop-hero-nav-hole.png`, `a2-2-desktop-black-box-behind-copy.png`, `a2-3-phone-closing-no-button.png`, `a2-4-phone-hero-swell-peak.png`. Frame names like `d-055` are from my scroll captures in the session scratchpad and are not in the repo.

## Against the earlier critic

Written after the score above, which I have not changed. The earlier critic also gave A 6.5. That match is a coincidence of number, not a sign of no progress: that 6.5 was earned by being the best of three, with visible bugs. This one is held down by idea and proof, and most of the bugs it listed are gone.

**Improved**

- **Placeholders** are off the page. The footer now shows `© 2026 Sonobolt`. The real legal details are still needed before launch.
- **Type over the platter while scrolling** is fixed. Copy and film now share one value.
- **Dead hero** is fixed: the real data is lit from the first frame.
- **Phone menu** added, works, and is good. The phone header button is now 44 px.
- **Length** down from 26 to 21 screens on phone.
- **Slow-device exit** now acts on the clock. Under forced software graphics it gives up within about 5 frames; before, it stayed live at about 1 s a frame.
- **First paint** fixed: type and poster arrive at once.
- **Display type** tightened, and the dropped BPM, key and energy line is back.

**Not improved**

- **"It reads as a turntable."** The knob, LED and spindle are gone, which was the right call. The object now reads as a record, so the same objection survives in a new form. The five-person test the earlier critic asked for has not been run.
- **No proof.** Still nothing real to see. The earlier critic pinned this on the sound demo, which remains blocked. I think that lets the page off too easily, because visible proof does not need sound.

**New problems, caused by the fixes**

- Clearing light for type caused the black rectangles (problem 4).
- Bringing the hero alive overshot into the phone throb (problem 5). The earlier target was only "5% of pixels change", and it does not limit how much.
- Hiding the header button whenever a page button shows caused the empty ending (problem 3) and, with its link slide, the desktop nav hole.

**Numbers I could not compare directly:** its 45% of scroll with no heading and my 22% use different thresholds and steps, so do not read that as a halving. Its weights were gzipped and mine are raw. Settled contrast on phone is up, from 5.34 to about 10.9 worst case. On desktop the worst heading is down, from 8.04 to 3.26, still a pass for 80 px type.
