# Sonobolt site v3: The Zip

Static site, no framework. Spec: `docs/brand/SITE-V3-BRIEF.md`. Words: `docs/brand/copy/v3/`. Not deployed.

```
cd site-v3
npm install
node build.mjs            # writes dist/, fails if a budget or placeholder rule breaks
node tools/serve.mjs 4320 # http://localhost:4320/
```

## Files

| Path | What it is |
|---|---|
| `src/zip/engine.js` | The zip. Raw WebGL2, one forward pass, 7 draw calls, about 52,000 triangles, no post |
| `src/zip/film.js` | Scroll to picture. No smoothing on position. rAF stops 300 ms after rest |
| `src/zip/quality.js` | Canvas size steps, at rest only. Run `node src/zip/quality.js` for its self-check |
| `src/hud.js`, `speedcheck/` | Frame log. `/speedcheck/` on a phone, `/?hud` on the real page, `/?soak` to loop |
| `src/ui/parts.js` | Small zip and track-row teeth, canvas 2D |
| `src/create/app.js`, `src/pages/create.mjs` | Create a mix, real interaction on sample data |
| `src/nav.js`, `src/chrome.mjs`, `src/css/site.css` | Header, dropdown, phone sheet, footer, tokens |
| `src/pages/*.mjs` | One module per page |
| `tools/` | `derive-zip-data.mjs` (real per-beat loudness, numbers only), `fonts.mjs`, `stills.mjs`, `shots.mjs`, `perf.mjs` |
| `?force` | Runs the live zip on a software renderer, for tests. Normal visits get stills there |

## Where this departs from the brief, and why

| Brief | Built | Why |
|---|---|---|
| three.js `WebGLRenderer`, baked matcap | Raw WebGL2, a studio computed in the shader | A tree-shaken three.js renderer is over the 110 KB engine limit. Engine is 21 KB gz. Panels are positioned in space, so highlights travel along the teeth, which one matcap can't do. No texture reads for light |
| Canvas `position: sticky` | `position: fixed`, 100lvh, covered by solid sections | One canvas, two film stretches. Same cost, simpler |
| Tilt 18 degrees one way | Desktop leans the other way | The open sides fall away from the words, so type and teeth never meet |
| Header `rgba(11,11,12,.86)` | `.95` | Words were readable through it |
| No "Sign in" until accounts exist | Header link to a page that says plainly that accounts aren't open | The owner's request for this build asks for Sign in and My mixes as real pages |
| Scene 5: teeth widen until the seam is gone | Teeth stay real teeth, and the seam goes by distance as the camera pulls back | The independent critic called the morph "broken and cheap" |
| Column fades out in its last 15% | The solid section wipes over it through a feathered edge | A fade left a dead black screen |
| At most 8.5 screens | About 9 to the end of the close, plus the footer | Copy file has more screens than the brief's storyboard |
| Row: three lines in the copy's example | One line, plus a thin strip of teeth | The owner asked for one line per track |

## Where words depart from `docs/brand/copy/v3/`

| Place | Change |
|---|---|
| Storyboard | The drive and the party sit on scenes 3 and 4, as the copy file has them. "Your songs. One mix." comes from the brief and is kept once, to say the zip out loud |
| Scene 4 | `Apart`, `Locked`, "Tap to close it." come from the brief, not the copy files |
| Scene 5 | `00:00 of 40:43` comes from the brief. 40:43 is the real length of `set28_v1`, which the owner has not yet chosen |
| Hero, Screens 2 to 7, 9 to 12 | As written. Screen 11 drops "A three-hour mix is AED 300. Eight hours is AED 800." because the range control now shows the sum |
| Screen 8, "Hear one." | Not built: no cleared demo exists |
| Create a mix | Added: "Use sample songs", "See the other screens", the preview notes. All say preview |
| Nav sublines | Written from the copy's own lines |
| Questions | The language and genre question is withheld, marked MUST BE TRUE in `FAQ.md` |
| Footer | Licence details are absent, still the owner's to give |

## Launch blockers this build does not solve

- `docs/legal/TERMS.md` still says US$50 per hour, a 6-hour limit and 48-hour upload retention. It contradicts Pricing and the FAQ. Legal pages render the documents exactly and carry a Draft note.
- Accounts, payments, uploads, the per-track BPM, key and energy API: none is built. All these screens run on sample data and say so.
- Licence details, founder portrait, and his approval of the About note.
- Image and trademark search for zip marks (brief 3.5).
- Canonical URLs, `og:image`, Twitter card and JSON-LD: added at launch, when the domain is settled (Front-End Checklist findings, deliberately left).
- **No phone has run this.** See below.

## Measured, and what it doesn't prove

Measured on this PC with `tools/perf.mjs`: Intel Arc GPU, Chrome headless, real `scrollTo` on the real film path, Chrome CDP CPU throttling. It proves the JavaScript is light and the frame shape is clean. It says nothing about an A15 or a Snapdragon GPU, heat, or Safari. `tools/perf-home.mjs` runs real touch scroll gestures on the real homepage. Latest on this PC, 390 x 844 at 3x, canvas 780 x 1688: 1x, 4x and 6x CPU all at 120 Hz with p50 8.3 ms and p95 at most 8.5 ms, worst 42, 17 and 25 ms, JS p50 0.2, 1.2 and 2 ms. Under 6x the JS is over the brief's 2 ms line at p95 (3.6 ms). rAF calls at rest: 0. Mobile load profile (150 ms RTT, 1.6 Mbps, 4x CPU): LCP 632 ms, CLS 0, 51 KB. SwiftShader, no GPU at all: 24 Hz, p95 58 ms, which is why software renderers get stills. The real test is `/speedcheck/` on the phone, Low Power Mode off.
