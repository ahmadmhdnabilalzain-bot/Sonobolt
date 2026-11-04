# Visual identity: three directions

Status: concepts for the owner to choose from (DJAI-093). Nothing here is cleared for public use. Open `brand-board.html` in any browser; it makes no external requests.

"DJAI" is a placeholder. `docs/brand/NAMING.md` says it fails as a final name because it sounds like djay. The board also sets that file's top three names: Mixanta, Mixaveo, Mixvanta.

## The directions

| | Overlap | Ear | Lock |
|---|---|---|---|
| Idea | Where two songs overlap, an arch appears: the mix is the part they make together | An ear and a question mark in one stroke: it questions its own mix before you hear it | Two beat grids locked on the one, drawn with the discipline of square Kufic script |
| Geometry | Two quarter circles in a square | One arc and one reversed arc, tangent, plus a dot | Rectangles on a 16-unit grid |
| Ground | Cobalt `#1530E6` | Citron `#D2CE63`, the colour of a lit VU meter | Garnet `#2A0710`, a red-lit booth |
| Latin type | Geologica | B612, drawn for Airbus cockpits | Anybody (wide), Archivo; DJAI wordmark drawn on the grid |
| Arabic type | Alexandria | Zain | Changa |
| Motion | Wings slide in, the arch rises from their overlap | Stroke draws, dot answers with one ring | Combs close one step per beat, light on the one |
| Voice | Warm, plain, about the music: "Where two songs become one." | Dry, exact, a little sceptical: "It hears the mix before you do." | Short and certain: "Every transition, locked." |

Full palettes with WCAG results, type specimens, app icon, phone splash, web hero, avatar and Arabic lockup for each are on the board.

## Recommendation: Lock

- **The mark is also a system.** The combs stretch to any screen shape, and the same grid gives the wordmark, layouts and loader.
- **It is the closest fit to "extremely futuristic and professional".** It reads as a precise machine, not a friendly app.
- **It is the strongest at small sizes.** Every edge lands on a pixel at 16, 32 and 64 px.
- **It sits naturally beside Arabic**, because of its square Kufic logic.
- **All three shortlisted names start with M**, which the upper comb already suggests.

Overlap is second. It has the best colour and the most graceful geometry, and I would pick it if testing shows nobody reads a religious building in it. Ear is the best idea about the product, since the engine really does listen to its own work, but a question mark on "the smartest DJ system" sends the wrong signal.

This is one designer's judgement. It has not been tested with listeners.

## Could a mark be mistaken for an existing brand?

I compared them by eye with the four sites below and from what I know of the category. **That is not a clearance. A trademark search on the logo, by a lawyer, is needed before any public use.** I did not run one.

- **Overlap:** reads as a pointed window or doorway, so some people will see a church or a mosque. Not seen on the four sites.
- **Ear:** reads as a question mark first, which means "help" in software, and possibly as a hearing clinic. AlphaTheta, behind rekordbox, uses a swirl mark. I would not call them alike, but an examiner should see both.
- **Lock:** reads as an M with a U inside it, with a hard monogram feel in the same family as Native Instruments' angular mark, though the shapes differ. An Arabic calligrapher must confirm it does not resemble a word, because it echoes square Kufic.

## What the competitors taught

Checked live on 4 November 2026 at 1280 x 800. Numbers come from one load each, about four seconds in, so treat them as indicative.

| Site | First screen | Measured | Take from it | Avoid |
|---|---|---|---|---|
| Pioneer DJ | Black curtain with a tagline | About 42 MB transferred | Confidence of a single line | Heavy video, slow arrival |
| rekordbox | Crowd photo carousel behind a cookie wall | 20 video elements, 335 images | Showing the real interface | Purple and magenta, carousels |
| Serato | Black, grotesque, product in use | 110 requests, about 456 KB | Clear headline, one action | Black and Helvetica as the identity |
| Native Instruments | White, product over a chrome-purple render | 197 requests, about 2.4 MB | Plain navigation | Purple 3D renders |

All four sell gear or the people using it. This product sells a finished mix and the judgement behind it, so no direction uses decks, platters, waveforms or crowds. None of their marks is reproduced anywhere here.

## Usage rules, for whichever is chosen

- **Clear space:** keep at least a quarter of the mark's width empty on every side.
- **Minimum size:** 16 px on screen, 6 mm in print. Overlap should stay at 24 px or above, because its wings lose their meaning below that. Size Lock in multiples of 16 px where possible.
- **Colour:** use `-primary` on light grounds, `-reversed` on the brand ground, and `-mono` for one-colour work. Mono takes its colour from CSS `currentColor` and shows black when used as a plain image.
- **Never:** recolour outside the palette, rotate, stretch, outline, add gradients or glow, or put the mark on a busy photo without a solid ground. The only allowed stretch is Lock's tall splash form, where the teeth lengthen and their width stays the same.
- **App icons:** start from `-icon.svg`, a full-bleed 1024 px square. The stores apply their own corner masks. Android adaptive icons need a separate foreground with the mark at about 440 px on the same canvas, so its corners survive a circular mask; that file is not made yet.
- **Arabic:** the mark goes on the reading-start side, which is the right. Keep the Arabic line to the paired typeface and never stretch it to match Latin widths. No Arabic wordmark exists yet.
- **Motion:** animate transform and opacity (plus stroke offset for Ear), with no video. Always provide the still mark under `prefers-reduced-motion`.
- **Claims:** "the smartest DJ system in the world" is a comparative claim. Keep it out of the logo and lockups until `docs/legal` has reviewed it.

## Fonts

All are SIL Open Font License 1.1, with no Reserved Font Name, checked against each family's `OFL.txt` in [google/fonts](https://github.com/google/fonts/tree/main/ofl). Subsetting is therefore allowed under the original names. No font files are committed. They are subset and embedded in the board, about 95 KB in total, with copyright and licence kept in each font's name table.

| Font | Copyright | Use |
|---|---|---|
| Geologica | The Geologica Project Authors | Overlap, Latin |
| Alexandria | The Alexandria Project Authors | Overlap, Arabic |
| B612 | The B612 Project Authors | Ear, Latin |
| Zain | The Zain Project Authors | Ear, Arabic |
| Anybody | The Anybody Project Authors | Lock, Latin display |
| Archivo | The Archivo Project Authors | Lock, Latin text |
| Changa | The Changa Project Authors | Lock, Arabic |

The Latin Lock wordmark for DJAI is hand-drawn, so it needs no font. The shortlist names on the board are live text. The SVG logo files contain no text.

## Files

`logos/` holds four hand-built SVGs per direction, made only of arcs and rectangles: `{overlap,ear,lock}-{primary,reversed,mono,icon}.svg`. There are no wordmark files, because the name is not settled.

## What was verified

- Rendered in Chromium through Playwright at 1440 x 900 and 390 x 844, with screenshots reviewed. There was no horizontal overflow and no external requests. All embedded fonts loaded.
- Each logo file rendered at 16, 32 and 60 px at 1x, and each icon file at 1024 px. Motion was checked frame by frame with each animation paused at set times.
- Contrast ratios on the board are calculated from the hex values using the WCAG 2.2 formula.
- **Not done:** Safari, Firefox or a real phone; print; a trademark search; any test with DJs or clients; a native Arabic review. An AI wrote the Arabic lines, so a native speaker must check them.
- **Honest result at 16 px:** Lock is crisp. Ear holds as a hook, and its dot merges at that size. Overlap is recognisable as a shape, but its idea is gone.

## Tools

Skills used: `impeccable:impeccable`, `frontend-design:frontend-design`, `ecc:frontend-design-direction`, `ecc:brand-voice`, `design:design-system`.

Canva, Figma and CreativeClaw were not used, because they need the owner's sign-in. None would have changed the marks, which are geometry. Figma will matter for the design system handoff, and image generation would help with realistic mockups such as posters and booth screens.

## What happens next

1. The owner picks a direction, or asks for a change to one.
2. A lawyer runs a logo trademark search on the choice, alongside the name search.
3. Build the full design system with full guidelines: colour and type tokens, the wordmark drawn for the real name, an Arabic wordmark, icon set, motion rules, web and app components, and social templates.
4. Only then design the web app (DJAI-094).
