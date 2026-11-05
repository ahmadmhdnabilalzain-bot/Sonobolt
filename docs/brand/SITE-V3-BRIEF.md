> **REJECTED: the Zip concept in this brief.** The owner rejected it on 5 November 2026. It is not live and is not to be rebuilt. The code, stills and critic notes live only in tag `archive/website-rejected-20261105`. Only the research, the structure and the tokens below are still in use. Read `SITE-V3-CONCEPTS.md` for what replaced it.

# Sonobolt site v3: research and creative brief

Date: 5 November 2026. Status: brief only, nothing built or deployed. The owner rated the last build 3 out of 10 and said the next revision is "one shot and done".

What this rests on, and what it does not:

- 22 real sites opened in Chrome this session (`site-v3/references/sites/`).
- Our own build read line by line and its recordings measured.
- A throwaway zip prototype rendered in three.js and shown blind to a model six times (`site-v3/references/concept-test/`).
- **No real phone and no real person has seen any of this.** Every frame number here comes from this machine's Intel Arc GPU. The real-device and real-person gates in sections 11 and 13 are not optional, and they come before material work and before the full build.

---

## 1. The concept

> **A zip made of sound: two songs are its two sides, and your thumb closes them into one mix.**

The object is a zip. Everybody on earth has closed one. On a phone the thumb moves along it: thumb up, teeth up, and they close as they pass through the slider.

| Part of the zip | What it means | Why it works |
|---|---|---|
| Left side, copper | One song | Two colours say "two different things" before any word is read |
| Right side, cobalt | The next song | Same |
| Teeth | Beats. One left tooth and one right tooth make one beat | A zip only closes if both rows are in step, and so does a mix. This is a picture of being in step and not a diagram of a beatmatch: matched kicks land together, so nothing on the page may say beats fall between each other |
| Lit bars on the tape, outer edge of the tape | That song's real loudness, beat by beat | The bars are what makes it sound and not clothing |
| Slider | The mix being made | Nothing about the method is shown. Scrolling back reopens it, as a zip does |
| Closed part above the slider | The mix | Colour is gone, the two different edges have settled into one shape, the seam closes up |
| Pull tab | Sonobolt | The Slit symbol sits on it, solid, upright, hard-edged. A branded metal zip pull is a thing people already recognise as expensive |

**The blind test, and what it changed.** A separate model with no context was shown each still with no copy and asked what it was. This is a weak stand-in for people, but it caught a real failure before the owner could:

| Version | Blind answer | Verdict |
|---|---|---|
| First try: long thin rods from a spine, wedge slider, Slit as the pull | "Grey mechanical spine sculpture", ribcage, fishbone. "Ordinary" | **Failed.** The exact fault he reported. Kept as `rejected-first-try-reads-as-spine.jpg` |
| Real zip: short teeth, solid tape, proper slider, plain tab carrying the Slit | "A partly opened zipper". Fashion or luggage brand. "Expensive" | Object solved, music missing |
| Same, plus thick lit bars on tinted tape | "Split zipper". Bars read as "an equalizer". Fishbones return as a third guess | Thick bars rejected |
| Same, thin bars on black tape, straight on | "A metal zipper slider". Bars: "audio equalizer". **"Audio or music gear or software"**. "Expensive". Asked directly for anything awkward: spine, wings, **"an open fly"** | Best read, but a symmetrical V down the middle of a phone carries that risk |
| Strong perspective, zip receding | **"Dark corridor with a grey door"** | **Failed.** Too much depth destroys the object. `rejected-strong-perspective-reads-as-corridor.jpg` |
| **Tilted about 18 degrees, mild depth, tab upright** | "A 3D zipper with a metal slider". "Polished and fairly expensive". Fashion, luggage or hardware. Asked directly: DNA, spine, open fly | **Current direction.** The tilt breaks the symmetry and shows depth. Audio slipped back behind fashion, so the words and the arrival have to carry "songs" |

What this shows, plainly:

- The zip now reads every time when framed sanely, and each change moved the read. One model seeing a still is noise on small differences. It is not evidence that people will understand it.
- No still can show direction. Every reader said "unzipping". The arrival has to show it closing.
- "Open fly" appeared only when the question invited something awkward, but that is exactly what a DJ's friends would joke about. It is a real risk with a conservative audience, and a model cannot settle it. Row 2 in section 13 tests it on people, before anything expensive is built.
- **Concept risk is the largest risk left in this brief.** If people say fashion or laugh, the fallback is thumbnail 2, and the speed, navigation, upload, colour and copy work all survive that change.

A limit on the metaphor, and we accept it: a zip runs two sides together for their whole length, while a mix is many songs with short overlaps. The picture shows one meeting at a time, and scene 5 shows the whole run as one line. Nobody needs the zip to be literally accurate, and it must not be explained.

**The prototype stills are not the look.** They prove the read, the framing and the colour logic. Flat geometry and a procedural light are why the blind reader said "more graphic than tactile". Materials are specified in section 9.

### The owner's fixed rules, and how this holds them

| Rule | Held by |
|---|---|
| Near-black `#0B0B0C`, off-white `#F4F4F2`, white buttons | Section 4. Copper and cobalt never touch a button or text |
| Wordmark Splice | Header, unchanged |
| Symbol Slit, exact path, never softened, doubled or rotated, solid | On the tab: flush inlay, no bevel, no dots. The tab translates and never turns, in any scene. Parallax is translation only. One per view (section 9.1) |
| Martian Mono sparingly, Host Grotesk | Mono for numbers only (section 9.4) |
| "Bring the songs. We'll play the set." | Hero, on two lines |
| AED 100 per hour | Hero, price scene, phone menu |
| Process hidden | The zip shows a result. Stages keep their existing plain words. Nothing says stems or how a join is made |
| No legal warnings on the homepage, no "first in the world", no client logos | None appear. Legal lives under Support and in the footer |
| UAE launch | English at launch, AED, UAE networks in the budget. Arabic is not in this brief because he has not asked for it |

### Three thumbnails, ranked

Still: `site-v3/references/concept-test/three-thumbnails.jpg`. Framing in the zip stills is not final, and the headline must not cross the teeth.

| Rank | Concept | For | Against |
|---|---|---|---|
| **1, chosen** | **The Zip.** Two rows of sound, one pull | Universal object. Thumb gesture matches scroll. One object from first frame to last. Cheap to draw: under 12 draw calls, no post. Holds the Slit naturally. Keeps the method hidden | May read as fashion before the words land. Needs real material work to look expensive |
| 2 | **The Splice.** Two strips of tape cut on a diagonal and joined | Echoes the wordmark's name, and every old producer knows it | People under about 35 have never seen it. It is one moment, not a continuous gesture. It shows the cut, and the method is meant to stay hidden |
| 3 | **The Meeting.** Two rivers of light become one | Beautiful, and instantly "two into one" | No object to hold. Fluid is costly on a phone and turns into a screensaver. It is the closest of the three to "white stuff that moves", which he has already rejected |

---

## 2. Why the last build failed

Critique method: `design:design-critique`, then the code. Findings are ranked by how much they explain his words.

### 2.1 "Extremely slow and laggy"

There are four separate causes. Any one would be enough, and we cannot yet tell how much each contributed on his phone.

**The GPU work is out of proportion to a phone.** `site-v2/a/src/engine.js`, at his screen size (428 x 926 at 3x, capped to 856 x 1852):

| Cost per frame, top tier | Value |
|---|---|
| Full-screen render passes | 13, or 14 with depth of field (scene, 6 bloom down, 5 up, final, optional blur) |
| Scene target | RGBA16F with 4x MSAA and a sampled depth texture: about 51 MB of colour alone |
| Depth-of-field reads | Up to 48 taps x 2 textures on 396,000 pixels: up to about 39 million texture reads |
| All post reads | Up to about 57 million per frame, about 3.4 billion a second at 60 fps |
| Materials in deck scenes | `MeshPhysicalMaterial` with clearcoat and anisotropy, 3 dynamic lights, one 2048 px shadow map (redrawn only when the stack moves) |

Apple's own guidance is that each pass costs a tile load and store on these GPUs, and Arm says post effects that sample neighbouring pixels force a flush to memory ([WWDC20](https://developer.apple.com/videos/play/wwdc2020/10602/), [Arm](https://developer.arm.com/community/arm-community-blogs/b/mobile-graphics-and-gaming-blog/posts/picking-the-most-efficient-load-store-operations)). This pipeline is the most expensive shape available on that hardware. Reviewers report the A15 throttling within minutes under sustained load (AnandTech, search excerpt only), so a phone may start fine and then fade. Nobody measured this on a phone.

**The quality system punished iPhones.** `main.js:238` picks the start tier from `navigator.deviceMemory`, which to my knowledge only Chromium browsers expose (not re-checked today), so an iPhone starts at the top. `engine.js:489` steps down when a frame averages over 23 ms, and every step builds a new `Post`: all render targets reallocated, and a new depth-of-field program because the tap count is a compile-time define. `ResizeObserver` also reallocates every target on any size change (`engine.js:352`). **So each step-down is likely a visible stall, whenever it trips and often during the first scrolls, followed by a softer picture. This is read from the code and not measured on a phone.** Low Power Mode caps rAF at 30 ([WebKit, 2020](https://bugs.webkit.org/show_bug.cgi?id=215745); not re-tested on iOS 26), which trips the same check once before the lock detector notices. Past 50 ms in the first second, or a 4 s start budget, the page swaps to crossfading stills. If that happened on his phone, it is a slideshow, and "extremely slow" would be fair. We do not know whether it did.

**Everything on screen hung from one frame loop.** Almost nothing on the page really scrolled. Copy was pinned, and its opacity and position were set from the film's `onFrame` (`main.js:232-234`). One missed frame froze words and picture together, with nothing moving to hide it. Apple and Stripe keep text in normal flow, where the browser moves it even when JavaScript is late.

**The scroll itself lagged, by design.** `smoothed += (target - smoothed) * (1 - exp(-dt * 7))` is a 143 ms time constant, about 430 ms to reach 95%. The picture and the words trailed his thumb by up to half a second, at any frame rate. This was read as "cinematic" on a desktop and is read as lag on a phone. iOS scrolling already runs off the main thread and JS cannot keep frame-accurate with the finger ([WebKit 246048](https://bugs.webkit.org/show_bug.cgi?id=246048)), so smoothing added delay on top of an existing gap.

**And it was slow even at 60 fps.** 14,521 px at his size: 15.7 screens, 11 pinned scenes of 1 to 1.8 screens each. Most of that time the words sit still while something dim changes slowly behind them.

### 2.2 What our recording hid

`preview/sonobolt-a4-phone.mp4`, measured with ffmpeg:

| Fact | Value | Consequence |
|---|---|---|
| Container | 30 fps | It could never show 60. If this is what he watched, 30 is the most he could see |
| Unique frames | 1,663 in 62.6 s: **26.6 per second** | Below even that |
| Gaps between unique frames | Median 33 ms, 99th percentile 100 ms, worst 400 ms | Visible hitches in the file itself |
| Bitrate | 2.7 Mbps at 780 x 1688 | Messaging apps recompress further |
| Scroll in the recording | Scripted, 300 px every 1.38 s: about 217 px/s | A crawl, set by `tools/shots.mjs`. It made the page look far slower than a thumb would, and it also hid how the page behaves under a real flick |
| Hardware | Intel Arc, Chrome headless, 120 Hz, screenshot loop | Not a phone GPU, not Safari, no heat, no toolbar, no tier steps, no touch latency |

**We do not know whether he judged the video or the live page, on what connection, or with Low Power Mode on.** The next hand-off is a live link only, never a video, and the check in section 11 reads these facts off his phone.

The critic's table of 8.3 ms medians was true and meaningless: that machine's GPU, 120 Hz. Three rounds wrote "not tested on a real phone" and shipped anyway. That is the process failure underneath the technical ones.

### 2.3 "Those white stuff that moves... I didn't understand what they are forming"

He was right and the warning was already in our files. The README says: "it may say 'coil' or 'spring' to someone". Critic 3 says: "the three-person test has still not been run".

Look at `site-v2/a/preview/phone-1_5.jpg`, `phone-3_4.jpg` and `phone-11.jpg`. The picture changes between a disc, a lattice, a line, a stack of white hairline rings that reads as a coil or a lamp, two ribbons and a dot-matrix logo. Six forms in eleven scenes, all honest data, all meaningful only to the person who knows the data. **Every site in section 3 that holds a stranger on a phone shows one thing they can name.** A24: a disc. Oryzo: a cork coaster. Igloo: an igloo. Apple: a headphone, a lens.

### 2.4 "10 or 15 years ago"

- Grey hairlines and points on black is the look of data visualisation from around 2012.
- Each phone screen is a slide: headline at top, picture below, crossfade. No object has weight, a shadow or a surface you could touch.
- Nothing answers a touch. The only input is scroll, and it answers late.
- Rectangular button, small grey body text, a hamburger, and "Mix / Price" as tabs. It looks like a template.

### 2.5 Skills

He asked whether his skills were being used. Section 15 lists each one and what it changed. Honest answer about the last build: the critic rounds used three of them and scored stills and desktop numbers. None of them replaced a phone.

---

## 3. What real sites do

Looked at in Chrome at 428 x 926 and 1440 x 900 with a phone user agent. Stills for each at `site-v3/references/sites/<slug>-<phone|desktop>-<1s|3s|scroll1|scroll2|nav>.jpg`. Consent banners were left alone or declined.

### 3.1 What each one is

| Site | First 3 seconds on a phone | The one idea | The object, and why a stranger gets it | Copy shape, and what it never says |
|---|---|---|---|---|
| Apple iPhone 18 Pro | Black, "Pro further.", one point of light. Then a lens macro: "Eye-opening control." | This camera | Real-time WebGL in a bounded canvas (856 x 1280). A phone and a lens | 2 to 3 words, a period, often a pun. "If you know, you pro." Never "innovative solution" |
| Apple AirPods Max 2 | The headphone, huge, on white. "Listening. Remastered." | Same shape, better sound | Video and images, no WebGL. You know a headphone | "Unmake some noise." "Superior sound down to a science." Verb first, then proof |
| Apple Vision Pro | A face wearing it | Wear this | Video. The person explains it | Plain nouns, specs in sentences |
| Pioneer DJ | **Blank at 1 s and 3 s here**, then a cookie wall | The range | Product photos. His own trade's site is 45 MB on a phone | Category labels, not sentences: "Products", "DJ types" |
| AlphaTheta | Cookie wall, then people at decks | Scenes of people playing | Real kit with real people | "Redefining how DJs perform", "Your sound, your flow". Soft |
| Native Instruments | Flat purple, "Beyond Massive" | One product launch | No 3D. Grid of kit | Product pun, then one plain line |
| Teenage Engineering | One lit machine on black. "life is fantastic! 399 usd. agree!" | Confidence and a joke | Photo. 1.2 MB, LCP 452 ms: fastest brand here | Lower case, deadpan. Never sells |
| Sonos | Faces in headphones | The holidays | Photos, one small canvas | "Hear how sound should sound." "Fill the room everyone's about to be in." Best sound copy of the set |
| Bang & Olufsen | Dark film, cookie wall | Gifting and heritage | Video | "Thoughtfully chosen for the people who matter most." Long, formal |
| Linear | Headline blurring into focus, app screen below | The product itself | No 3D. The UI is the object | One long plain noun phrase. Quote from a named customer |
| Stripe | Moving gradient, real customers | Scale and trust | WebGL gradient, not an object | "Financial infrastructure to grow your revenue." Literal |
| Vercel | One black triangle | The mark is the object | A plain shape, drawn fast, 3.7 MB | "Agentic Infrastructure." Trend word |
| Oryzo (Lusion) | A blueprint draws itself, then a real cork coaster in a hand: "Powered by AI*" | A joke: selling a coaster as AI | **Real-time WebGL. A coaster. Nobody has to be told** | Deadpan, parodies tech copy |
| Messenger (abeto) | Loading sketch, then a small 3D world with "Begin" | Walk around and deliver mail | WebGL world, 3.4 MB. A game | Almost no words |
| Lando Norris | Solid lime field, then the driver | On track, off track | WebGL and a real helmet | Short labels |
| Igloo Inc | Stone-grey, then an igloo of ice blocks | The name made literal | **WebGL, 14.6 MB. It is an igloo** | Terminal-style legal text as texture. "Scroll down to discover." |
| Spyker | Slow, white, then old cars | Heritage | Video and photos. LCP 4.8 s | Grand labels |
| A24 (concept) | A real film on a disc, spinning on white | Browse films as discs | **WebGL, 1.0 MB. A disc with the poster on it** | Credits only. Slow LCP, about 6 s |
| Grids (Obys) | Little loaded: 0.3 MB on phone and a 403 on desktop in this run | Type and motion | Little to judge. Counted, but weak evidence | None |
| Mecha | Line drawing of a machine, big wordmark | Robots | WebGL plus 11 videos | "Robotics will knock over the global economy." Strong claim, full stop |
| motionsites.ai | Grid of AI-built sites in dark, gold and glow | Prompt library | **242 MB on phone and 559 MB on desktop in this run.** Mostly images | "Unlock your AI design superpowers" |
| chaseai.io tutorial | A blog post | The flipbook method | Read for technique | n/a |

Timing read from the browser's own animation list: Apple nav 240 to 320 ms with `cubic-bezier(.4,0,.6,1)`, slow film 6250 ms. Stripe nav 150 ms. Oryzo hover 180 ms. Linear entrance 1000 ms `cubic-bezier(.25,.1,.25,1)`, a blur-in. Vercel 700 ms. Bang & Olufsen 1200 ms. **Interface motion stays under 320 ms everywhere. Long durations are reserved for one hero moment.** Scroll-linked sites have no fixed duration, so nothing more can be said from this tool.

### 3.2 The numbers

Chrome, unthrottled, this connection, this GPU, with scripted scroll. **Weight and LCP compare fairly. Frame pacing only compares sites against each other on this machine and says nothing about a phone.** Frames are on a 120 Hz clock.

| Site | Phone: MB at 6 s / after scroll | Phone LCP ms | Desktop MB | Phone frame p50 / p99 / worst ms | 3D | Videos |
|---|---|---|---|---|---|---|
| apple-iphone-18-pro | 5.7 / 21.9 | 948 | 24.1 | 16.6 / 458.2 / 800 | WebGL | 14 |
| apple-airpods-max | 21.0 / 24.6 | 1776 | 19.5 | 8.3 / 33.2 / 67 | no | 3 |
| apple-vision-pro | 2.1 / 8.4 | 1200 | 16.2 | 8.3 / 24.9 / 49 | no | 26 |
| pioneerdj | 8.2 / 45.5 | 2864 | 57.5 | 8.3 / 16.6 / 217 | no | 1 |
| alphatheta | 3.4 / 3.4 | 1572 | 4.7 | 8.3 / 8.6 / 9 | no | 1 |
| native-instruments | 3.0 / 4.0 | 1804 | 4.1 | 8.3 / 16.6 / 125 | no | 0 |
| teenage-engineering | 1.2 / 1.2 | 452 | 1.6 | 8.3 / 8.6 / 33 | no | 0 |
| sonos | 4.9 / 9.2 | 680 | 12.6 | 8.3 / 33.3 / 67 | no | 5 |
| bang-olufsen | 9.5 / 9.5 | 2692 | 7.9 | 8.3 / 8.5 / 9 | WebGL | 1 |
| linear | 2.8 / 5.7 | 2992 | 3.4 | 8.3 / 58.4 / 150 | no | 0 |
| stripe | 1.9 / 3.1 | 968 | 2.4 | 8.3 / 83.5 / 208 | WebGL | 0 |
| vercel | 2.0 / 3.7 | 448 | 3.8 | 8.3 / 16.6 / 108 | no | 0 |
| oryzo-lusion | 9.5 / 9.9 | 1208 | 15.6 | 8.3 / 24.9 / 183 | WebGL | 2 |
| abeto-messenger | 3.4 / 3.4 | none | 5.6 | 8.3 / 9.4 / 17 | WebGL | 0 |
| lando-norris | 6.5 / 8.8 | 1152 | 6.8 | 8.3 / 41.7 / 67 | WebGL | 0 |
| igloo-inc | 11.8 / 14.6 | 4988 | 14.6 | 8.3 / 9.1 / 33 | WebGL | 0 |
| spyker-sotd | 5.6 / 12.5 | 4836 | 12.8 | 8.3 / 33.4 / 83 | no | 5 |
| a24-sotd | 1.0 / 1.0 | 5984 | 1.8 | 8.3 / 8.6 / 17 | WebGL | 0 |
| grids-obys-sotd | 0.3 / 0.3 | 1136 | 0.1 | 8.3 / 8.6 / 9 | no | 0 |
| mecha-sotd | 7.6 / 7.7 | 820 | 11.0 | 8.3 / 8.5 / 25 | WebGL | 11 |
| motionsites-ai-built | 195.4 / 242.4 | 5620 | 558.8 | 8.3 / 9.1 / 50 | no | 97 |

Ours for comparison: about 340 KB gzipped first view by the critic's calculation, with an 0.64 MB engine uncompressed. **Our page was never heavy. It was expensive per frame.** That is the opposite of most of this table, and adding weight would not have helped.

Apple's iPhone page scored worst here on frame pacing (99th percentile 458 ms). A real-time 3D page can win awards and still stutter on the wrong GPU. Do not treat any of these numbers as a target. Our targets are in section 11.

### 3.3 What this adds up to

1. **One nameable object.** Every memorable one: lens, headphone, coaster, igloo, disc. Abstract forms (Stripe's gradient) only work when the brand is already known.
2. **The object is on screen before the first thought.** All within the first paint or first animation, none after a long loader except games.
3. **3D is rarely full-screen on a phone.** Apple bounds it, the A24 concept is 1 MB, and many top brands use video and photos.
4. **Text stays in flow** and moves with the thumb.
5. **Fast is a style.** Teenage Engineering at 452 ms feels more confident than Spyker at 4.8 s. His own industry's sites are the slowest here, so being fast is a real advantage with DJs.
6. **The best headlines are short and turn on one word.** See section 8.

### 3.4 How people build 3D sites with Claude now

Technique reference only, from a research pass over blogs, GitHub and tutorials. **Instagram, Reddit and X posts could not be read, so what he sees on Instagram is inferred, not observed.**

| Method | What it is | Cost and tell |
|---|---|---|
| **Scroll-scrubbed AI video** (the most taught) | AI start and end frames (Nano Banana), an AI transition video (Kling, Veo, Seedance), ffmpeg to about 180 images, Claude Code writes a canvas flipbook, often with Lenis. [ChaseAI](https://chaseai.io/blog/claude-code-nano-banana-2-3d-scroll-websites), [skill](https://github.com/zubair-trabzada/scroll-cinematic-claude) | It is a flipbook, not 3D. Looks expensive because the light was rendered offline. 120 frames measured 6.4 MB, mobile Lighthouse 78 ([Mejba](https://www.mejba.me/blog/3d-scroll-animations-ai-claude-code)). 1600 x 900 frames decode to about 1 GB for 180 if all are kept (inference). Tell: hovering product, explodes into parts, dark and gold, warping edges |
| **three.js or R3F written by Claude** | Real-time, often through community skills | Real interactivity. Quality depends on the art direction. [Playbook](https://www.claudecodehq.com/playbooks/threejs-scroll-worlds) |
| **Blender MCP** | Claude drives Blender, then exports glTF. [Listing](https://lobehub.com/en/mcp/ahujasid-blender-mcp) | Good for modelling. One guide reports 22 MB down to 1 MB after `gltf-transform` |
| **Spline embeds** | A hosted scene | Quick. Heavy runtime, and common advice is to swap to video on phones |

**Most likely explanation of his comparison:** those clips are 15 seconds of offline-rendered light with a fast thumb, played as video. **We are not using that method.** It would satisfy "looks 3D" and lose everything else: it does not answer touch, it is what everybody now has, and our critic's first complaint would return. What we take from it: light and material are what sell "3D", and one object is what stops the thumb.

Saturated by now, according to opinion sources only ([YC review](https://rosetta.to/u/ycombinator/design-experts-review-vibe-coded-websites?t=0), [GDJ](https://graphicdesignjunction.com/2026/08/did-the-2026-web-design-trends-predictions-come-true/)): purple gradients, bento grids, scroll-jacking, fade-in on scroll, glass, heavy 3D decoration, gold on dark.

### 3.5 Why this is not a copy of anything

He said: "I don't want you to copy anyone."

- **Search found no music brand, hero or product using a zip or interlocking waveforms.** Five searches, nearest hits a musical zipper patent and a page transition with no music. Instagram, Behance, Dribbble and trademark registers were not searched, so this is not proof.
- **The idea starts from the product and from his mark, not from a reference.** Beats interlocking is what a mix is. The Slit is already two parts with a slit between them. Scroll is already a thumb pulling.
- **What was taken from the research is principle only:** one object, text in flow, short headlines. No layout, scene, shader or line is borrowed.
- **Nearest neighbours, and how we differ.** Oryzo and A24 use a real everyday object in WebGL, so the principle is shared, but they sit on it as a joke and a shelf, and neither has a gesture that is the product. Copper, blue and white sits near the three-band waveform colours DJs know from CDJ screens. That is a convention of the trade and not one brand's identity, and our rule, where colour disappears on joining, is ours.
- **Copy check before launch:** an image search for "zipper website hero" and "waveform zipper logo", and a trademark check on any use of a zip as a logo. Not done here.

---

## 4. Colour: tested, and committed

He relaxed the no-accent rule, so three systems were rendered on the two real screens that matter. Still: `concept-test/colour-test-mono-accent-stripes-chosen.jpg`. These use the thin-bar, straight-on version. The final framing is tilted (section 1), and the colour logic does not depend on framing.

| System | Hero | Create-mix screen | Verdict |
|---|---|---|---|
| Black and white | Handsome, but two identical sides read as one object coming apart | Cleanest. Bars read at once | Keep for rows and all interface |
| One accent, copper | Both sides warm, so it reads as one gold object. Nearer the saturated "gold on dark" look. Near-black with one accent is also a known AI default (`frontend-design`) | Marks the active row. Works, adds little | Rejected |
| Two-colour system, every row alternating | Not applicable | **Stripes with no meaning. Noise** | Rejected |
| **Two colours on the open zip only** | **Two different things joining into one. The blind reader named this as what made it feel deliberate** | Rows stay white. Only the small zip at the bottom carries colour | **Chosen** |

**The rule: colour means "still apart". Closed or finished is white.**

| Token | Value | On `#0B0B0C` | Use |
|---|---|---|---|
| `--ink` | `#0B0B0C` | | Ground |
| `--paper` | `#F4F4F2` | 17.86:1 | Type, buttons, closed zip, all data once it is part of a mix |
| `--mute` | `#9A9A98` | 6.98:1 | Secondary type |
| `--side-a` | `#E0915A` copper | 7.84:1 | Left side of an open zip only |
| `--side-b` | `#6E9BF0` cobalt | 7.13:1 | Right side of an open zip only |

- Never on text, buttons, links, nav or backgrounds. No gradient between them. Under about 8% of any screen.
- It passes the owner's fixed rules: near-black, off-white, white buttons all stand. Copper against blue also stays distinct for the commonest colour blindness.
- The reason is meaning: of the three systems it alone says "two" before any word is read. That is my judgement and one model's read. No person has judged it.
- **He can reverse this with one line:** both tokens set to `--paper` gives the black and white version, which is complete and tested above.

---

## 5. Storyboard: phone first

Designed at 428 x 926, checked at 360 x 640 and 390 x 844. Page length: at most 8.5 screens (was 15.7).

**Three motion laws, everywhere:**

1. **We add no smoothing to the thumb.** Position is the scroll position read that frame. The canvas may still sit a frame or two behind the compositor's text ([WebKit 246048](https://bugs.webkit.org/show_bug.cgi?id=246048); size not measured), so teeth run at 0.9 of scroll speed and never line up with words, which hides the gap. Only decoration, such as tooth lean, may trail further.
2. **Words are in normal flow.** The browser moves them. If the 3D misses a frame the page still moves.
3. **Render only when something changes.** No scroll and no animation for 300 ms means rAF stops. The phone stays cool. A resting frame is a still image.

Easing tokens: `--out: cubic-bezier(.16,1,.3,1)` for arrivals, `--in-out: cubic-bezier(.4,0,.2,1)` for moves. Springs for direct manipulation only. No bounce.

The canvas is `position: sticky`, `100lvh` (so toolbar movement does not resize it), behind the text, for scenes 1 to 5 and again for 8. The zip is tilted about 18 degrees on screen with mild depth. The tab hangs upright on the screen at all times. The world rises with scroll, so the two sides feed up into a fixed slider and leave closed above it. At the very top of the page a downward thumb gets the browser's normal bounce and nothing else.

### Scene 1: Arrival (time-driven, 0 to 1400 ms, plays once)

| ms | What happens |
|---|---|
| 0 | `#0B0B0C`. Header and headline are **real text, solid, no fade**. The line is never the last thing to arrive |
| Before canvas | Nothing else. Words on black are a complete first screen, and that is the LCP |
| 0 to 500, from the first drawn frame | Canvas fades in 200 ms. Copper and cobalt sides lift in from the bottom corners, 24 px, `--out` |
| 500 to 1150 | Slider and tab come down from above the fold to rest at 30% of screen height, `--out`. **Teeth close behind it in a ripple: 6 ms per tooth.** This is what says closing and not opening |
| 1150 to 1300 | Tab overshoots 6 px and settles, spring. Light runs across the metal once, 300 ms |
| 1400 | Done. rAF stops |

If the visitor scrolls during this it finishes instantly. The arrival never holds the thumb. If the engine has not drawn within 3 s, the hero still fades in, and the arrival is skipped for that visit.

### Scene 2: Hero (at rest)

- **Picture:** closed zip above the slider, white. Open copper and cobalt below. Camera and V are set from the measured headline box, so type and teeth never meet. The prototype stills collide here, and that is the one thing the build must not keep. `concept-test/zip-hero-phone-chosen.jpg` shows the tilt, not the final framing.
- **Words:** "Bring the songs." / "We'll play the set." on exactly two lines (`white-space: nowrap`). Below: one line of lede, white button "Start a mix", then "AED 100 per hour of mix."
- **Touch:** press on a tooth and that tooth and its neighbours lift 2 px, 120 ms, ripple 30 ms each. Rest: every 6 s, until first touch, the teeth rise one tooth through the slider and settle, 500 ms. That is the only invitation, and it shows what the thumb will do. Nothing says "scroll".

### Scene 3: The pull (0 to 1.2 screens)

- **Moves:** world rises 1:1. Camera dollies from 58 to 26 units, so teeth and lit bars become the picture. The tab slides off the top. It never tilts.
- **Words:** "Your songs. One mix." Then "The whole DJ mix, first bar to last. No hands on the faders." Then "Founded by DJ Zaino. Expo 2020 Dubai, MOTN Festival, and a daily radio show on Panorama FM." Founder moves from 15 screens in to 1 screen in.
- **Touch:** sides lean with scroll speed, at most 2 degrees, trailing 80 ms. Decoration, so it may trail.

### Scene 4: The lock (1.2 to 2.4 screens). The one memorable moment

- **Moves:** the right side arrives out of step, and its teeth hit instead of entering. World slows to 0.35 of scroll speed (the words keep moving), and the slider chatters 1.5 px at the tooth rate. One word in Martian Mono: `Apart`.
- **Touch:** tap or press anywhere on the zip. The cobalt side slides into step, 140 ms, `--out`, and the slider runs on. The word becomes `Locked`. Android: `navigator.vibrate(10)`. iPhone gets no haptic: the old trick is reported patched in iOS 26.5, so the snap must read through sight alone.
- **Never a trap:** with no touch it locks by itself when scroll reaches 2.04 screens. Scrolling is never blocked. Scrolling back reopens it.
- **No tempo figures here.** Numbers converging would show how a join is made, which the owner keeps private, and visitors should not be asked to beatmatch.
- **Words:** "Then comes the hard part." "Two songs, one room, a few bars to share it. Done badly, everyone hears it. Done well, nobody does." Prompt under the zip until first touch: "Tap to close it."

### Scene 5: One line (2.4 to 4.2 screens)

- **Moves, 2.4 to 3.4:** camera runs up the closed part, straight on. Over 8 teeth the two different edges settle into one mirrored shape. Over the next 12, tooth width grows until the gaps close: **the seam goes, and you are looking at one solid line.** All colour is long gone. Martian Mono `00:00 of 40:43` follows scroll.
- **Moves, 3.4 to 4.2:** camera pulls far back. The whole run becomes one column of bars, top to bottom of the screen, no marks between songs. It fades to the page ground in its last 15%.
- **Words:** "Put the phone down." lands as the seam closes (no scroll-tied fade, it is simply there in flow, large). "One file, up to 8 hours long. It plays straight through."

### Scene 6: Three steps (normal scroll, no canvas)

"Three steps. One of them is ours."

Real interface, not pictures of it: the same components as section 7, in one phone-width frame with 1 px `#232325` border and concentric radius. Each runs once when it enters view (CSS scroll-driven where supported, threaded on Safari 26.4+, otherwise IntersectionObserver).

1. **Bring your music.** A row arrives and its teeth rise.
2. **We do our work.** Its numbers appear. The small zip moves. "It takes several minutes per song. Once your songs are up, you can close the page."
3. **Press play.** "Your mix is ready." `mix.mp3`, the real length, the 24-hour link line. White button, inert here.

Then, one line: "The stage is still yours. Sonobolt is for the hours when nobody is at the decks."

### Scene 7: Price

"AED 100 per hour."

The zip is the control. A horizontal mini-zip is a real `<input type="range">`, 1 to 8 hours, thumb 44 px. Drag right and it closes, with the total rolling in tabular numerals: `3 hours. AED 300.` Then: "Any length up to 8 hours. Always one file. You pay for the length delivered, never more than your quote, and nothing at all if we don't deliver. No subscription."

### Scene 8: The close

Canvas returns, one screen. The zip is fully closed, all white. The tab rests alone and upright, the Slit solid on it, nothing touching it, tested by rectangle on 360, 390 and landscape.

"Bring the songs." White button "Start a mix". rAF stops. Footer, with company details, follows in normal flow.

---

## 6. Storyboard: desktop

Same film, same order. 12 columns, zip in columns 8 to 11, words in columns 1 to 6, both vertically centred on the fold.

| Input | Response |
|---|---|
| Wheel, trackpad | Native. No Lenis and no scroll-jacking: the wheel steps are smoothed only by the browser |
| Pointer over the zip | Teeth within 120 px lift 2 px, 120 ms. The whole field translates at most 8 px against the pointer, trailing 90 ms. Translate only, so the Slit never rotates |
| Scene 4 | Click, or Enter on the focused zip |
| Button hover | Background stays `#F4F4F2`, shadow appears 120 ms. Press `scale(.96)` |

Hero at 1440 x 900: H1 96 px at left, slider at 34% height at right. `concept-test/zip-hero-desktop-chosen.jpg` shows the tilt, but the zip sits too far right and is cut off. Frame it inside columns 8 to 11.

---

## 7. Upload and create-mix screens

He said these are part of the design. Files: `site/app/js/screens/new.js`, `mix.js`, `result.js`, `parts.js`. Copy from `docs/brand/copy/APP-MICROCOPY.md` stays, and legal lines stay exactly as written. No WebGL on these screens: pages stay open for a long time, so rows are SVG or canvas 2D, and rAF runs only while something changes.

Rendered test: bottom-right panel of `concept-test/colour-test-mono-accent-stripes-chosen.jpg`, rows white with the coloured small zip.

| Moment | What he sees | Timing |
|---|---|---|
| **New mix, empty** | On touch screens a white button "Choose your music", since nobody drops files on an iPhone. On desktop "Drop your music here, or choose files." The small zip lies open across the screen, both sides bare | Static |
| **File refused** | The row arrives, then shows the existing line ("{filename} isn't a file type we can use." or the too-long line) with flat teeth at 26%, and leaves when dismissed. No red, no shake | 240 ms |
| **One file's upload fails** | That row holds where it stopped, says "The upload stopped. Check your connection and try again.", other rows carry on where the API allows it | 200 ms |
| **Track arrives** | A row opens from zero height (grid rows `0fr` to `1fr`). Name slides in 8 px. 64 teeth rise from the baseline, left to right, all the same low height | Row 240 ms `--out`. Teeth 3 ms stagger, 180 ms each. Remove: 160 ms |
| **Several at once** | Queue them 50 ms apart so it reads as a stream. Count in tabular numerals: `3 songs · 11:20` | 50 ms |
| **Confirm** | Unchanged. The two ticks stay as they are | |
| **Uploading** "Bringing your music in." | Each row's teeth go from 26% to 100% opacity, left to right, **driven by real bytes**, never a timer | Real time |
| **Reading** "Getting to know each song." | When a track's result arrives, **its flat teeth spring to its real loudness shape**, left to right. Then the line below appears one item at a time: `124 BPM` `8A` `Energy 7` in Martian Mono | Teeth 3 ms stagger, 420 ms spring. Items 50 ms apart, 200 ms opacity and 4 px |
| **Track still waiting** | "Waiting", flat teeth. The one being read has a soft light crossing it, 1.6 s loop, opacity only | |
| **Planning, Building, Listening** | Rows go quiet at 60%. The small zip takes over, full width, pinned at the bottom. Copper and cobalt to the right of the slider, white to the left. Label crossfades, 200 ms | See below |
| **Ready** "Your mix is ready." | Last teeth close, 900 ms. Colour is gone. All rows collapse into one long white bar of the whole mix. Download button, then tracklist lines 50 ms apart | 900 ms, then 240 ms |
| **Held** "One more listen." | Zip stops where it is. No shaking, no red | |
| **Failed** "This mix could not be made. You owe nothing for it." | Sides part slowly and rest | 400 ms |
| **Cancelled** | Sides part, rows leave | 400 ms |

**Progress that hides the process.** The labels are the five that exist already: Received, Reading, Planning, Building, Listening. "Reading 5 of 8" is a real count. There is no percentage, because we do not have a true one. Each stage owns a band of the zip. Inside a band the slider creeps on the clock, slowing toward the band's end, and **it can never pass into the next band until the server says so, and never goes back.** Nothing mentions stems, or anything about how a join is made.

**BPM, key and energy need engineering first.**

- `APP-MICROCOPY.md` already says energy is not in the track data, and defines it: a whole number from 1 to 10, a heuristic reading.
- Peaks are not sent today as far as I read; the screens show stages.
- The job poll must add, per track, as soon as known: `{bpm, key, energy, peaks: [64 numbers]}`.
- The note "BPM, key and energy are estimates. Key is in Camelot notation." stays with them (Terms 15.2).
- This is part of the v3 build and whoever builds these screens owns it, front and back. He asked for it directly, so leaving it out means his request is not met, and the hand-off must say so. Do not fake numbers in the meantime.

**Reduced motion:** rows appear with no motion, teeth jump to shape, the zip moves in steps, 200 ms opacity at most.

---

## 8. Navigation and copy

### 8.1 Navigation

He dislikes "Mix / Price". Everyone here uses the same recognisable vocabulary: Linear "Product, Resources, Customers, Pricing", Stripe "Products, Solutions, Developers, Resources, Pricing", Vercel "Products, Resources, Enterprise, Pricing".

**Desktop, left to right:** wordmark · **Product ▾** · **Pricing** · **Support ▾** · **About** · then at the right: white button **Start a mix**.

| Label | Panel or target |
|---|---|
| **Product ▾** | **How it works**: Three steps, one of them ours · **What you get**: One file, up to 8 hours · **For parties**: Nobody stuck choosing the next song · **For long drives**: Nobody passing the phone |
| **Pricing** | Goes to `/pricing` or the price scene. No panel |
| **Support ▾** | **Questions** · **Contact** · **Refunds** · **Terms** · **Privacy** |
| **About** | The story and DJ Zaino. No panel |

Left out on purpose: "Sign in", until accounts exist (the app says they are on the way, and the voice rule is "later means later"). Venues, because venue marketing is on hold until he approaches them. Price in the header: the page says it twice already.

| State | Spec |
|---|---|
| Rest | Host Grotesk 15 px, 500. `#D8D8D6` |
| Hover | `#F4F4F2`, 120 ms colour only. No underline, no pill |
| Focus | 2 px `#F4F4F2` outline, 3 px offset |
| Caret | 10 px chevron, turns over in 180 ms `--out`. This is the nav's own icon, not the Slit, so the turn is fine |
| Open | Hover intent 60 ms, or click. Items are `<button aria-expanded>` |
| Panel opens | 220 ms `--out`: `clip-path` from the top, translateY -6 to 0, opacity. Items follow 50 ms apart, 4 px and opacity. Page behind dims 30%, 180 ms |
| Between panels | Panel stays, content crossfades 160 ms, size morphs by transform 220 ms |
| Closes | 140 ms, after 120 ms outside it. Esc closes and returns focus. Arrow keys move |
| Panel look | `#141416`, 1 px `#232325`, radius 16, one soft shadow. Item title 16 px paper, line 14 px mute. Hover row `#1B1B1E`, 100 ms. Blur only on desktop |
| Header | Transparent at top. Past 40 px: `rgba(11,11,12,.86)` and hairline, 180 ms. Height 64 px |
| No JS | Panels are links to real pages |

**Phone (56 px):** wordmark left. Small white "Start a mix", hidden while the page's own button is on screen. Two-line menu icon right, 44 x 44.

| Step | Spec |
|---|---|
| Open | Two lines become an X, 260 ms. Sheet reveals by `clip-path` from top, 300 ms `--out`, solid `#0B0B0C`, no blur. Canvas rAF pauses |
| Items | Product, Pricing, Support, About, 28 px, 64 px tall rows, 50 ms stagger |
| Accordion | Product and Support expand in place, grid rows 240 ms. Chevron turns. One open at a time |
| Bottom | Pinned white "Start a mix", with "AED 100 per hour of mix." under it |
| Tap feedback | Row `#161618` at once, back in 100 ms. Sheet closes 200 ms, then navigates |
| Scroll | Page locked and `inert` behind. Close: X, Esc, or choosing a link |
| On scroll | After the hero the header slides away on scroll down (past 64 px) and returns on any scroll up, 220 ms |

### 8.2 Copy

**What the best do:** Apple and Sonos end on a turn: "Listening. Remastered." "Hear how sound should sound." Headlines are usually 2 to 6 words with a period. One idea each. Verb or noun first. The next line gives one concrete fact. **They never list adjectives, never describe the company, and never explain the technology.** Pioneer and AlphaTheta are softer ("Your sound, your flow") and we can beat them.

Rules: `docs/brand/copy/VOICE.md` stands. **"Seamless", "magic" and "journey" stay banned on the site**, even though this brief uses "seam". No claims of first, only or best. No legal warnings on the homepage.

| Place | Line | Note |
|---|---|---|
| Hero | **Bring the songs. We'll play the set.** | Owner's line |
| Hero lede | One continuous DJ mix, made from your music. | Shorter than "and it listens to the whole thing before you do" |
| Button | Start a mix | Same everywhere |
| Under button | AED 100 per hour of mix. | |
| Scene 3 | **Your songs. One mix.** | New. Says the zip out loud |
| Scene 3 body | The whole DJ mix, first bar to last. No hands on the faders. | Shorter |
| Scene 4 body | Two songs, one room, a few bars to share it. Done badly, everyone hears it. Done well, nobody does. | Ending cut to land |
| Scene 4 | **Then comes the hard part.** | Kept, critic's pick |
| Scene 4 prompt | Tap to close it. | New |
| Scene 5 | **Put the phone down.** | Kept |
| Scene 5 body | One file, up to 8 hours long. It plays straight through. | Drops "as if a DJ were playing", flagged by two critics |
| Scene 6 | **Three steps. One of them is ours.** | Kept |
| Scene 7 | **AED 100 per hour.** | The number is the message |
| Scene 8 | **Bring the songs.** | Kept |

**His decisions (sent as one question, section 14):** "If it isn't good enough, you don't get it." is cut from this draft because `CLAIMS-CHECK.md` says a rejected mix is held for a person, so it needs his word before coming back. "Somebody always has the phone." and the party story move to the For parties and For long drives pages, to shorten the home page. Which run is shown: `set28_v1` is recorded as 8.9/10 REVISE, and nobody has confirmed it sounds good. He picks.

---

## 9. Look, 3D and audio data

### 9.1 Material and light

- **Teeth:** polished nickel, flat crown, two-step chamfer that catches one hard highlight. Copper and cobalt are the same metal anodised. Teeth short and close, as in a heavy luggage zip. **Never long thin sticks: that is what read as a spine.**
- **Tape:** black woven, very dark, fine weave in shader. Outer edge cut to the song's real loudness.
- **Lit bars:** 1 device pixel thin at hero distance, 70% paper, tinted by side, inside the tape. Never longer than the tape and never beyond it. This is the fishbone guard.
- **Slider:** satin black metal, narrow at the closed end, wide where the two sides enter, one fine highlight.
- **Tab:** satin black, plain, slightly long, with a hole at the top as on a real zip pull. The Slit is inlaid flush in `#F4F4F2`: exact path, solid, no dots, no bevel, no glow, upright, one only.
- **Doubling:** the header uses the Splice wordmark alone, on every screen. The full lockup with the symbol stays in the footer and favicon. So the Slit never appears twice in one view. This changes the current header, and he should confirm it.
- **Light:** one dark studio baked offline to a single matcap (512 px, about 25 KB), plus an analytic moving highlight for the sweep. No dynamic lights, no shadow map. A soft contact darkening under the slider is baked into a sprite.
- **Ground:** flat `#0B0B0C` from the clear colour, so nothing there can band. The tooth and slider shaders add a little dither, because there is no post pass to do it.
- **Depth has to be visible.** Teeth stand proud of the tape and darken it where they meet. In scenes 3 to 5, with the tab out of frame, the camera sits 25 to 35 degrees off axis, so the zip is plainly an object in space. `zip-macro.jpg` and `zip-closing-angled.jpg` show the range. Past about 45 degrees it stops being a zip (`rejected-strong-perspective-reads-as-corridor.jpg`). The tab is always face-on and upright: it translates, and only light moves across it.

Definition of "looks right": a macro still and a hero still placed beside Apple's lens and Oryzo's coaster stills, at phone size, judged by a fresh critic who is told nothing. **If it looks like a render, the fix is the material, and no budget below may be spent to fix it.**

### 9.2 Technique

**three.js `WebGLRenderer` (WebGL2) on all devices. No WebGPU at launch.**

- The scene needs nothing WebGPU adds: no compute.
- Exynos S22s are listed as TBD for WebGPU, and iOS gets it only on iOS 26+.
- It would roughly double the engine: 171 KB against 83 KB gzip for full ESM builds, as of three.js PR 32503.
- Review after launch if a later scene needs it.

Everything is GPU-driven from one uniform set. Instance attributes: index, side, loudness A, loudness B, mix shape. Uniforms: scroll, slider, time, seam. **No per-tooth JavaScript in a frame**, unlike the prototype.

One forward pass straight to the default framebuffer with `antialias: true`, which is the cheap way to get MSAA on these GPUs. No post, no half-float, no depth read. No Lenis, GSAP or Framer Motion. CSS for the DOM.

### 9.3 How real audio data is used

From the same pipeline as `tools/derive-data.mjs`. Numbers only: no audio, titles or lyrics ship.

| On screen | Source |
|---|---|
| Tooth spacing | One tooth pair per beat of a real pair of tracks |
| Bars, tape edge on each side | Loudness per beat of those two tracks |
| Closed shape and column in scene 5 | The finished mix's loudness |
| `40:43` | Its real length |
| Upload screen | The customer's own tracks |

No sound on the homepage: the owner dropped the demo. A page about sound without sound remains a risk. His call, and it is not reopened here.

### 9.4 Type and grid

| Role | Font | Phone | Desktop |
|---|---|---|---|
| H1 | Host Grotesk 500, -0.02em | `clamp(2.6rem, 11.9vw, 6rem)`, 51 px at 428 | 96 px |
| H2 | Host Grotesk 500 | 34 px / 1.06 | 64 px / 1.04 |
| Body | Host Grotesk 400, `#F4F4F2`, at most 65ch | 17 px / 1.5 | 20 px / 1.5 |
| Small | Host Grotesk 400, mute | 14 px | 15 px |
| Numbers only | **Martian Mono**, tabular: BPM, key, energy, time | 12 px | 13 px |

No eyebrows, no numbered section markers except the real three steps, no all-caps labels. `text-wrap: balance` on headings. Remove `word-spacing: -0.05em`: it collapsed "per hour of mix".

Phone: 4 columns, 20 px margins, 12 px gutter. Desktop: 12 columns, 64 px margins, 24 px gutter, 1440 max. Buttons: white pill, 52 px on phone, 48 on desktop, press `scale(.96)` 120 ms, `transition-property` named, never `all`.

---

## 10. Reduced motion, and what happens on a slow phone

**Reduced motion** is a designed still page and not a broken one:

- Engine not loaded. Each scene has one crisp still (WebP, at most 45 KB, loaded lazily): arrival frame, macro, closed seam, whole column, final tab.
- Scene 4 shows the locked state. Readouts show final values.
- All crossfades at most 200 ms, opacity only. Nav opens instantly. Range input still works.

**Slow start and adjusting quality.** Replaces the whole old tier system:

- Device check before anything loads: `prefers-reduced-motion`, Save-Data, no WebGL2, software renderer. Those go to stills.
- **Nothing rebuilds at runtime.** There is one shader, compiled once. Quality is canvas size only: DPR 2, 1.6, 1.3. Changing it costs no compile.
- **Changes only happen when the page is at rest,** never during a scroll.
- **A steady 33 ms frame is treated as a 30 Hz lock and left alone.** Low Power Mode is not weakness. We drop quality only when frames are uneven or over budget at the lowest rate for that device.
- If even DPR 1.3 misses, or the context is lost: stills for that visit, one 200 ms crossfade, no warning.
- Screen never waits: words first, canvas fades in only when drawn, with a start budget of 3 s, then the hero still.

---

## 11. Hard technical budget

**What the facts allow, stated plainly.**

- **iPhone 13 Pro Max in Safari:** the panel is 120 Hz, but pages get rAF at 60 by default, and no JS route to 120 is known ([WebKit 272226](https://bugs.webkit.org/show_bug.cgi?id=272226), open as of September 2026). So the 3D target is **60**, not 120.
- CSS scroll-driven animation is threaded on Safari 26.4+ and may go higher ([WebKit](https://webkit.org/blog/17862/webkit-features-for-safari-26-4/); rate not stated).
- Native text scroll is the compositor's. That is why it matters so much that words stay in flow.
- **Low Power Mode caps rAF at 30.** No site can beat that. The owner should check it is off when judging.
- Base iPhone 13 is reported as 60 Hz.
- **Galaxy S22 in the UAE** is reported to be Snapdragon 8 Gen 1 ([Notebookcheck](https://www.notebookcheck.net/Samsung-confirmed-to-be-shipping-the-Galaxy-S22-Galaxy-S22-and-Galaxy-S22-Ultra-with-the-Snapdragon-8-Gen-1-in-Australia-Canada-India-South-Africa-and-the-UAE.598833.0.html)). Whether Chrome gives it 120 is unverified. Run uncapped and let it take what it can. Plan for sustained GPU 25 to 40% under peak, from one 3DMark test.

| Budget | Limit | How it is verified |
|---|---|---|
| Frame rate, scenes 1 to 5 and 8 | 60 fps sustained on iPhone 13 and Galaxy S22 class: frame p95 at most 17.5 ms, under 1% over 25 ms, scene 4 included | `?hud` overlay on the real phones (below) |
| Sustained | Same after a **10-minute** auto-scroll loop, at the same DPR | `?soak` on the real phones, reads out when done |
| 120 Hz | Where rAF offers it, run it. If frame p95 is over 8.3 ms, hold 60 evenly rather than wobble | HUD on S22 |
| CPU in a frame | At most 2 ms of JS | Chrome DevTools trace, CI |
| Render passes | **1** (was 13 to 14) | `renderer.info`, CI |
| Draw calls | At most 12 (prototype: 10) | `renderer.info`, CI, every scene |
| Triangles | At most 90,000 (prototype: about 74,000) | `renderer.info`, CI |
| Texture reads per pixel | 1 matcap read, no neighbour sampling | Code review |
| Canvas | DPR at most 2, full-screen at most 1.6 MP on phone | HUD |
| LCP | **Under 2 s** on Lighthouse mobile: 150 ms RTT, 1.6 Mbps, 4x CPU. LCP is the H1, real text | Lighthouse in CI, 5 runs, median. Real UAE networks are far faster (e& 56 Mbps, Opensignal 2025) |
| First visible motion | Under 1.5 s on the same profile, once on a repeat visit | WebPageTest or DevTools filmstrip |
| CLS, INP | CLS under 0.02. INP under 100 ms on nav and buttons | Lighthouse, in-page observer |
| JS | First paint at most 6 KB gz, inline. Engine at most 110 KB gz, lazy | CI fails the build |
| Data | At most 8 KB gz | CI |
| Fonts | Host Grotesk subset at most 45 KB preloaded with a metric-matched fallback. Martian Mono digits subset at most 12 KB, not preloaded | CI |
| Images | No poster on first paint. Fallback hero still at most 35 KB phone, 60 KB desktop, fetched only if needed. Matcap at most 25 KB | CI |
| First view total | **At most 220 KB gz before the engine, 330 KB with it.** Compare: Apple 2 to 22 MB at 6 s, Oryzo 10 MB | CI, DevTools |
| Idle | rAF stopped within 300 ms of rest | HUD counter |
| Compatibility | Safari 26, Safari 18, Chrome and Samsung Internet on Android, Chrome and Safari on desktop | Real devices where available, otherwise named as not tested |

**Device checks, in order. This is what "one shot" depends on.**

1. **The speed check, before any full build.** Just scenes 1, 2 and 4, on a live link with `?hud`, built first, on real geometry with plain materials. The owner opens it on his iPhone 13 Pro Max, Low Power Mode off, swipes for 30 seconds, and sends a screenshot. HUD shows: frames, p50, p95, p99, longest frame, DPR, browser, whether a 30 Hz lock was detected, and rAF rate. It is the only way anyone here can measure his phone, and three critic rounds failed for lack of it.

   **This is a choice for him and it should be put to him plainly.** He said one shot. He will see the zip when he opens this link, so it uses up the surprise. I recommend it anyway: a 30-second look at a plain test, labelled as a test, is far cheaper than spending the one shot on an idea or a frame rate nobody has checked. If he refuses, the build goes ahead on the desktop numbers alone, and the hand-off says that.
2. Safari Web Inspector needs a Mac, which we have not established exists here, so the HUD is the primary tool. It shows JS and frames, not GPU time. On S22: Chrome remote debugging works from this Windows machine if someone connects one.
3. **No S22 is available here.** Options, in order: owner or a friend opens the same link, or a real-device cloud such as BrowserStack. That needs an account, and cost is his decision. The in-page HUD works there because it does not need a GPU metric.
4. Anything not tested on a real device is listed as not tested at hand-off. Nothing here claims "60 fps" until the HUD does.

---

## 12. Things to keep from the last build

Lowest settled contrast above 9:1. No console errors. Honest real-data rule: no fake numbers. Native `<details>` thinking for no-JS. The skip link. "Two identical buttons never share a screen". No GSAP licence question, since it stays out. Legal footer details remain a launch blocker (`site-v2/a/README.md`).

---

## 13. Five ways this could still be rejected

| # | How he rejects it | How the brief prevents it | Gate before he sees it |
|---|---|---|---|
| 1 | **"Still laggy on my iPhone."** | One pass instead of 13 or 14. No smoothing on position. Words in normal flow, so the page moves even if 3D misses. No rebuilds at runtime. Render only on change. Low Power Mode handled and named | Speed check on **his** phone with HUD figures, before the rest is built. 10-minute soak |
| 2 | **"I don't understand what this is."** It reads as a fashion brand, or a spine | Real zip proportions, tested blind. Tilted, so not a symmetrical V. Closing shown in arrival. Thin bars inside tape. Colour says two. "Bring the songs." beside it and "Your songs. One mix." one flick away | **Before material work: three real people, on the speed-check link, live on his phone, not a video.** Ask "what is it?", "what does this company do?", "does anything about it feel off?" Pass: all three say zip, at least two link it to joining songs after reading the hero, and nobody laughs or says fly. At least one should be someone he considers conservative. No human helpers exist on this project, so this needs him to hand his phone to three people. **If it fails, the fix is the object, and thumbnail 2 is the fallback.** A model's read does not pass this gate |
| 3 | **"It looks cheap, or dated."** CG look, plain nav, boring upload | Material spec in 9.1. Blind side-by-side with Apple and Oryzo stills. Nav and upload screens are in scope and in the definition of done, with motion specified to the ms | Fresh critic, no context, compares at phone size. Below 8.5 on material alone: fix before anything else. **Do not show a critic score as evidence: his judgement overruled a 9.4 before** |
| 4 | **"The copy isn't Apple."** | Section 8.2 lines, mostly 2 to 6 words with one turn. Shorter body. Banned words enforced. Removing the weak lines critics flagged | Read aloud test. Every line against `VOICE.md`. He approves one table of lines before it is built |
| 5 | **"I've seen this", or "you copied X."** | Idea comes from the product and his mark. Section 3.5 names the nearest neighbours. No flipbook, no gold on dark, no hovering exploded product | Image search and trademark check for zip marks before launch. Critic asked "what does this remind you of?" |

**Honest expectation.** He expects 7 to 8 from a huge upgrade. Gates 1 and 2 are what stand between this brief and that score. This document cannot promise it.

---

## 14. What is needed from the owner

Asked once, together, in one message:

1. Open the speed-check link, Low Power Mode off, and send the screenshot.
2. Did he watch the last one as a video or the live page? Was Low Power Mode on?
3. Yes or no to the speed-check link, and if yes, hand the phone to three people for the three questions in section 13.
4. Approve the copy table in 8.2.
5. Choose which real run is shown. Confirm "If it isn't good enough, you don't get it." is true before it returns.
6. Copper and cobalt, yes or no. One line either way.
7. Header with the wordmark alone, so the Slit appears only on the tab: yes or no.

---

## 15. Skills used, and what each changed

| Skill | Used | What it changed |
|---|---|---|
| `skills-and-plugins-first` | Yes | Why this list exists |
| `frontend-skills-pack` | Read | Semantic HTML and contrast rules kept. Its Next.js, Framer and 21st component rules are not applied: a static page with no framework is what hits the budget |
| `impeccable:impeccable` (with `reference/brand.md`) | Yes | "Text-only is failure", name the reference, H1 ceiling 96 px, no eyebrows. It reported `NO_PRODUCT_MD` here, so its context step had nothing to read |
| `frontend-design:frontend-design` | Yes | Spend boldness in one place. Flagged near-black plus one accent as an AI default, which helped reject the single accent |
| `ecc:frontend-design-direction` | Yes | First viewport must show the object, not a mood |
| `ecc:motion-foundations` | Yes | "Responsiveness outranks smoothness" removed scroll smoothing. Reduced motion at most 200 ms. Its `motion/react` rule does not apply here: no React |
| `ecc:motion-advanced` | Yes | Springs for direct response: the snap in scene 4. Pause when hidden. Its code is React and was not used |
| `ecc:motion-patterns` | Yes | 50 ms stagger floor for lists. Exit defined with every entrance |
| `ecc:make-interfaces-feel-better` | Yes | Press `scale(.96)`, exits shorter than entrances, tabular numerals, 44 px targets, no `transition: all`, concentric radius |
| `ecc:taste` | Yes, little | Written for music videos. Only "one accent per shot" and "decide direction first" carried over. Its palette was rejected |
| `design:design-critique` | Yes | Structure of section 2 |
| `marketing:competitive-brief` | Yes | Messaging comparison in 3.1 and 8.2. Ahrefs and similar connectors need login and were not used |
| `21st:21st-ui-explore` | Method only | Its service needs login, unavailable here. Used its rule: compare options on meaningful differences, not colour alone |
| `figma:figma-shaders` | Read, not used | Figma needs login. The shader here is a few lines of GLSL and needs no Figma |

---

## 16. Sources and files

**Stills:** `site-v3/references/sites/` (internal reference only, never shipped). **Concept test:** `site-v3/references/concept-test/`, with `zip.html`, `make.html` and `thumbs.html` as prototype source. They need `three.module.js`, `three.core.js` and the fonts beside them, and they are not a starting point for the build.

**Sites:** apple.com/iphone-18-pro, apple.com/airpods-max, apple.com/apple-vision-pro, pioneerdj.com/en, alphatheta.com/en, native-instruments.com/en, teenage.engineering, sonos.com/en-ae/home, bang-olufsen.com/en/int, linear.app, stripe.com, vercel.com, oryzo.ai, messenger.abeto.co, landonorris.com, igloo.inc, spykercars.com, a24.raviklaassens.com, grids03.obys.agency, mecha-xyz.webflow.io, motionsites.ai, chaseai.io. The last four Sites of the Day came from awwwards.com/websites/sites_of_the_day on 5 November 2026.

**Device and browser facts** are linked in place. Figures marked as search excerpts or single reports are weak: AnandTech on A15 throttling, 3DMark on S22, and the iOS 26.5 haptic patch.

**Independent review.** A fresh reviewer read this brief and the code. Taken from it: the flam objection, scene 4's interaction and tempo figures, the corrected read count, the fly risk, the poster contradiction and the shorter lines. Not taken: asking him for Instagram links, since he has said he will not send them.

**Not tested by anyone:** a real iPhone, Safari, a real S22, a real person's reading of the zip, real thermal behaviour, final framing on any screen, final materials, and whether Instagram's 3D sites are in fact the flipbook method.
