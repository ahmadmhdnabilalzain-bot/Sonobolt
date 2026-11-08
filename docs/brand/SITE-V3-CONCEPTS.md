# Sonobolt site v3: four audio concepts

5 November 2026. Replaces the zip, which the owner rejected after seeing it live and asked to drop entirely. None of its metaphor is reused.

**Scores in this document come from AI models looking at frames. No person has judged any of this, and no real phone has run it.** Only the owner's eye and his phone settle it. The four prototypes were published under `/concepts/<name>/` until 8 November 2026, when the combined journey (DJAI-186, PR #207) replaced the index and the separate pages were removed; they live in the tag `archive/site-v3-concepts-20261108`. The site is marked "Under development" on every page.

## Owner decision, 5 November 2026

He likes all four concepts (Desk, Lock, Driver, Range) and the Zip is rejected. **Combine all four in one journey: Desk hero (the mixer moves itself) -> the camera follows a lit channel into Lock (two waveforms locking is the mix moment) -> Driver (the sound leaves through a speaker) -> Range (the whole set seen as a landscape) -> close. Requirements: background alive on every screen, professional and neat; headline on two lines; hero visibly moving; 60 fps on iPhone 13 and up; only one scene's weight loaded at a time. The combined build has not started.**

## Result

| | Finalist | One sentence |
|---|---|---|
| 1 | **Lock** | Two real tracks as blue, amber and white waveforms run to a now line on black glass, with their beat lines meeting and the run's real tempo and beat offset printed by the line. |
| 2 | **Desk** | A DJ mixer in macro whose faders, EQ knobs and LED meters move by themselves from a real mix's measured levels, with no hands on it. |

Files, all under `site-v3/concepts/`:

| What | Where |
|---|---|
| Contact sheet of all four | `shots/contact-sheet-all-four.jpg` |
| Lock clip, stills | `finalists/lock-phone-10s-60fps.mp4`, `lock-still-hero.jpg`, `lock-still-screen3.jpg` |
| Desk clip, stills | `finalists/desk-phone-10s-60fps.mp4`, `desk-still-hero.jpg`, `desk-still-screen2.jpg` |
| Prototypes | Removed 8 Nov 2026; recover with `git show archive/site-v3-concepts-20261108:site-v3/concepts/<name>/...` |

Clips: H.264, 780 x 1688, 60/1 fps, 600 frames in 10.00 s. An ffmpeg `mpdecimate` pass found no duplicate frames (`hi=0:lo=0:frac=0`, 600 of 600 passed). Lock is 6.2 MB, Desk 2.6 MB. Each frame was rendered at a set time and scroll position, so **the clip is a true 60 fps file but does not show that a phone runs at 60**. The thumb in the clips is a scripted flick. There is no sound in the page or the clips.

## What a working DJ recognises

The reasoning that picked the four. A DJ reads three things all night: the waveform on the screen, the mixer under the hands, and the sub in the room.

| Concept | What he sees | Why it might work | Why it might not |
|---|---|---|---|
| **Lock** | His own screen, the 3-band waveform and beat grid | The exact thing he stares at. Two grids lining up is the job | It is a screen and not an object |
| **Desk** | The mixer, driven with no hands | The product's essence: a mix made without touching a fader | Could read as a hardware shop |
| **Driver** | A sub cone at excursion, then a wall of them | Everyone can name a speaker | Says sound system, not DJ |
| **Range** | The spectrogram as solid terrain, with kicks as ridges | Nobody has this | Needs explaining, which is the zip's failure again |

Rejected without building: vinyl, particles, cymatic sand (beautiful, but a stranger asks what it is), a goniometer (mastering engineers know it, DJs mostly don't), and an empty booth with CDJs (Pioneer's silhouette).

## The owner's new note: "the background is dead"

He said the site was plain black with text here and there and needs more life, neatly. So each concept is now a full page and not a hero alone. A fixed canvas runs behind the words on every screen, the words stay in normal page flow, and the scroll moves the camera directly with no smoothing. Each has the hero plus three further screens, using lines from `SITE-V3-BRIEF.md` section 8.2:

| Screen | Line | Desk | Lock |
|---|---|---|---|
| 1 | Bring the songs. We'll play the set. | Fader and lit meter in macro, a live analyser bridge out of focus behind the words | Both lanes running to the now line, tempo and offset on the glass |
| 2 | Your songs. One mix. | Along the meter, fader in front | Low across the lanes |
| 3 | Then comes the hard part. | EQ knobs, where the bass swap happens | Straight down, like vertical waveforms in DJ software |
| 4 | Put the phone down. | Top-down across all channels, meters running | Long view up the lanes |

The clips cover all four screens. The analyser bridge was added to Desk because of this note. It also adds the most DJ-readable detail on the page.

## Real data, and what it does and doesn't mean

Source: one real run of the product, `work/out/e2e_data/final/full/jobs/486778e4.../out`, whose report has per-deck signals. It is an end-to-end test run, **and nobody has confirmed that it sounds good**. The window is 27.04 s around the first join: 11 whole bars, with the bass swap at 14.7 to 19.7 s and the handover at 24.6 s. `tools/derive.py` writes numbers only to `data/mix.js`. No audio, titles or lyrics ship.

| On screen | Measured source | Honest limit |
|---|---|---|
| Waveforms (Lock) | Each deck's low, mid and high peaks, 120 columns a second | Colours follow the trade's convention. The mapping to height is an aesthetic curve |
| Beat lines, bar numbers | The run's own bar bounds | Bar numbers count within this window, not the mix |
| 97.60 BPM, -8.0 ms | `meet_bpm` and `incoming_beat_align_ms` from the report | True of this one join only |
| Faders (Desk) | Deck level over about a beat | **The engine has no fader.** This shows a measurement on a desk. It does not show what the engine did |
| EQ knobs (Desk) | Deck's one-bar band level against its full level | Same. It is a reading, not an EQ setting |
| LED meter (Desk) | 30 ms level with meter ballistics | The scale is tightened to fill the ladder, so the printed dB marks are not calibrated |
| Bridge (Desk) | The mix's spectrum, 40 of 96 log bands | Tilted so highs read, as an analyser's display can be |
| Cone (Driver) | Mix low-band envelope plus the low-passed signal, per frame | Excursion scale is chosen for the eye |
| Terrain (Range) | Mix spectrogram, 30 columns a second, 96 bands | Height is exaggerated and mirrored about the lows |

The EQ and fader wording matters if "no hands on the faders" ever becomes a technical claim. It is a picture of the idea.

## How it was judged

Each round used two fresh Sonnet critics at high effort, with no reasoning given and letters instead of names. One was a harsh design critic, the other briefed as a working club DJ. They saw phone screens, six hero frames 0.1 s apart, frames during scrolling and desktop screens, plus real site stills: Apple iPhone and AirPods, Pioneer DJ, Teenage Engineering, Oryzo, Igloo and Lando Norris. They answered: what is this, is it about audio, does it look advanced, does it look AI-generated, does the background feel alive throughout, and a score out of 10. **They saw frames, never motion.**

| Round | Lock: design / DJ | Desk: design / DJ | Driver | Range |
|---|---|---|---|---|
| 1, all four | 6.5 / 8 | 7 / 7 | 5 / 5 | 4 / 4 |
| 2, raised | 5 / 7 | 7 / 6 | | |
| 3, delivered build | **6 / 7** | **7.5 / 6** | | |

**Be plain about this table.**
- Neither finalist reached the owner's 7 to 8 from both critics.
- **The raises did not clearly raise the scores.** Lock's DJ score fell from 8 to 7 and Desk's from 7 to 6. Fresh critics differ, so this may be noise, but it is not evidence of gain. Desk's design score rose half a point.
- A third round was added beyond the one raise you asked for, because round 2's complaints were cheap to fix and I wanted the scores to describe the build being delivered.
- The critics split. The DJ prefers Lock each time ("the one I'd send to other DJs"). The design critic prefers Desk ("closest to Pioneer DJ and Teenage Engineering"). That split is the real finding, and it is the owner's decision.

What they said about the delivered build:

| | Praise | Complaint |
|---|---|---|
| Lock, DJ | Reads it instantly, palette is right, BPM and ms is "a good, real detail" | Waveform too tidy for a real song. Show two decks crossing, so the hard part is shown and not stated |
| Lock, design | Alive and consistent throughout | Neon blue and gold on black is the stock AI-music look. Flat texture, no object, no material |
| Desk, DJ | Gear in one second, tactile | "Generic DJM clone", a render, says hardware and not technology. Where is the product? |
| Desk, design | Closest to a real product shot. Alive and clean | Dim and grey next to Apple. Wants one sharp lit focus and a stronger accent |

Both said the hero barely changes across 0.5 s of frames. Part of that is the medium, as a meter can't show motion in six stills, but it is a real risk. **Watch the clips before trusting it.**

Answers to "does the background feel alive throughout": yes for both finalists in the final round, with desktop Desk called very dark.

What changed from each round:
- **Lock:** a dark area behind the words, because text collided with the waveform. Raised terraces tried, then removed, because stair-steps looked like an error. Tempo and offset added. Hero reframed to fill the bottom.
- **Desk:** meters moved beside the faders so one is in focus in the hero. Faders now follow level over a beat, so they visibly move. Amber cue bar added. The last screen went from a small boxed mixer to a full-frame view.

Driver and Range stopped at round 1. Their files are the round 1 builds. Range is the clearest failure: both critics called it mush and could not say it was audio.

## My recommendation

Show him **both clips and let him choose**, on his phone, with Low Power Mode off. If he wants one now: **Lock**, because the only critic briefed as a DJ preferred it in all three rounds, and it is the only one that shows what the product does and not what it resembles. Its best next step comes from the DJ critic: stage the crossover so the outgoing lane visibly hands over to the incoming one on "Then comes the hard part." Its risk is the design critic's: blue and gold on black can read as stock.

A combination is untested but worth a question: Desk's material as the world, with Lock's waveform on a real screen inside it.

## Speed

Chrome on this PC's Intel Arc, 390 x 844 with touch emulation, canvas 780 x 1688, real touch flicks through every screen for 12 s. rAF ran at 120 Hz.

| Build | CPU | Frame p50 / p95 / p99 / worst ms | Over 25 ms | JS p50 / p95 ms | Draws | Triangles |
|---|---|---|---|---|---|---|
| Desk final | 1x | 8.3 / 8.4 / 8.5 / 41.7 | 0.07% | 0.4 / 0.7 | 10 | 39,152 |
| Desk final | 4x | 8.3 / 8.4 / 8.5 / 16.7 | 0% | 2.7 / 5.0 | 10 | 39,152 |
| Desk final | 6x | 8.4 / 16.7 / 25 / 50 | 0.75% | 5.2 / 10.5 | 10 | 39,152 |
| Lock final | 1x | 8.3 / 8.4 / 8.5 / 8.8 | 0% | 0.3 / 0.4 | 3 | 28 |
| Lock final | 4x | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 1.3 / 2.7 | 3 | 28 |
| Lock final | 6x | 8.3 / 8.5 / 16.7 / 33.4 | 0.14% | 2.6 / 5.2 | 3 | 28 |
| Driver round 1 | 4x | 8.3 / 8.4 / 8.5 / 25.1 | 0.07% | 1.1 / 3.0 | 5 | 72,694 |
| Driver round 1 | 6x | 8.3 / 8.5 / 16.7 / 33.3 | 0.14% | 2.8 / 6.7 | 5 | 72,694 |
| Range round 1 | 4x | 8.3 / 8.4 / 8.5 / 8.7 | 0% | 0.6 / 1.4 | 1 | 88,000 |
| Range round 1 | 6x | 8.3 / 8.4 / 8.5 / 16.7 | 0% | 0.8 / 2.7 | 1 | 88,000 |

**What this does not prove:** an iPhone 13's GPU, Safari, heat over minutes, a real thumb, or a real network. CPU throttling slows JavaScript only. The GPU here is not a phone's. **60 fps on iPhone 13 class is not established.** The owner's earlier "phone speed test was fine" was on the zip build, not these. A live link with `window.__stats()` needs to go on his phone first, and there is no on-screen readout yet.

Against the `SITE-V3-BRIEF.md` section 11 budget:

| Budget | Limit | Desk | Lock | Verdict |
|---|---|---|---|---|
| Render passes | 1 | 2 | 2 | **Broken on purpose.** Forward pass plus one depth-of-field pass, because depth of field is what makes the macro read as a photograph. Up to 13 texture reads per pixel where blurred, 2 where sharp. The old build was 13 to 14 passes. `?nodof` drops to one pass for comparison |
| Draw calls | 12 | 10 | 3 | Within |
| Triangles | 90,000 | 39,152 | 28 | Within |
| JS in a frame | 2 ms | 0.7 ms at p95, 1x | 0.4 ms at p95, 1x | Within at 1x. Not within under throttle |
| Engine | 110 KB gz | 230 KB with data | 156 KB with data | **Over.** three.js with the standard material is the main cost. Desk also carries its data |
| Data | 8 KB gz | not measured alone | not measured alone | **Likely over**: all waveform data in one file was 95 KB gz, and each bundle now carries only its part |
| Canvas | DPR 2, 1.6 MP | 1.32 MP | 1.32 MP | Within |

Not tested: Safari, real devices, long running, load time on a slow network, the 30 Hz lock, Galaxy S22.

## Skills

| Skill | What it changed |
|---|---|
| `impeccable:impeccable` | Text in flow, reduced-motion path, type limits, bans list. No PRODUCT.md exists, so it ran from the code |
| `frontend-design:frontend-design` | Subject first: gear, trade colours, silkscreen. One memorable thing per page |
| `ecc:frontend-design-direction` | Direction written before code, the checklist that assets carry the subject |
| `ecc:taste` | Built for music video, so a little: one accent per shot, which became amber or red on Desk |
| `ecc:motion-advanced` | React-only by its own terms, so almost nothing applied here. Its "drag rules" don't reach WebGL. Hidden tabs pause via rAF |
| `design:design-critique` | Shaped the first-impression questions the critics answered |
| `figma:figma-shaders` | Loaded but **not used**: the Figma server needs authorising through `/mcp`, and shaders here are in GLSL |

Built one at a time and not by parallel agents, because this PC had about 2 GB of free memory and each capture needs a browser and the GPU. Critics ran in parallel. Browsers were closed after each run.

## Known gaps

- Reduced motion freezes time, but the camera still follows scroll. There is no fallback still and no WebGL-missing fallback.
- The menu icon and buttons do nothing. These are hero prototypes.
- Desk's silkscreen and the Slit are drawn at load from canvas. Lock's numbers likewise.
- Copy check for the mixer's look against real products was not done. It is original geometry, but the DJ critic called it a "generic DJM clone".
- `site-v3/concepts/node_modules` is ignored and needs `npm i` to rebuild. Building needs esbuild from `site-v3/node_modules` (`NODE_PATH=../node_modules node build.mjs`).
- The clips are `.mp4`, which `.gitignore` excludes, so they were force-added by explicit path, as `site-v2/b/preview/scroll.mp4` was.
