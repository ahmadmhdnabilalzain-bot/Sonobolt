# Sonobolt wordmark study

Private working study. Open `board.html`, or `board.png` on a phone.

## Finalists

| Mark | The one idea | App icon |
|---|---|---|
| **Splice** (my pick) | The t stem steps sideways by exactly one stroke at the crossbar, like tape at a splice. Top right, step left, down: a bolt with no lightning drawn. | sb, with the same step in the b stem |
| **Transient** | One straight plane cuts the tops of b, l and t, so the outline reads as a hit and its decay. | sb, cut on the same plane |
| **Kerf** | One saw cut through the spine of the s joins its two apertures into a zigzag, in negative. | the s alone, redrawn taller |

Why Splice: the word stays clean, the t still reads as a t, and the idea needs no explanation to work. Kerf has the strongest icon, so a Splice wordmark with a Kerf-style icon is worth considering, though the two were not drawn as a pair.

## Dropped

- **Junction**: o and b share a wall. It reads as "sondbolt".
- **Flightcase**: stencilled caps. Each cut O becomes a Nordic slashed O, and SONO in caps moves towards Sonos.
- **Fault**: one line through the word. It looks like a strikethrough on the name.

## Weak spots

- **Splice**: the lightest. At a 2 mm printed height the strokes fall to about 0.24 mm, so very small silk-screen needs a test print. The step reads best from about 24 px up.
- **Transient**: the tall b makes the letters about 14% smaller in a height-limited bar. The slope can look accidental below 20 px.
- **Kerf**: below a 24 px wordmark the cut closes and it becomes a plain bold.

## Look-alike notes

These are my own visual comparisons against the live sites, not legal advice. **No trademark search has been run. A logo and name clearance search by a qualified professional is still needed before any public use.**

- **Serato**: heavy tight lowercase. Kerf is the closest of the three.
- **rekordbox**: wide, square lowercase. Splice shares lowercase and a monoline stroke, but its letters are round and normally proportioned.
- **Sonos**: wide-tracked caps. This is why no finalist is set in caps, as the name shares SONO.
- **Bolt (ride-hailing)**: never set "bolt" apart from "sono" by weight or colour.
- **Red Bull, Pioneer, Bose, Shure**: no finalist uses a bull, a heavy italic or a speed line.
- **Angular S**: a zigzag S can resemble the SS rune, so every S here stays curved. Keep it that way in later work.

## Files

- `logos/<mark>-wordmark.svg` uses `currentColor`. Also `-mono-black`, `-mono-white` and `-reversed`.
- `logos/<mark>-icon.svg` is white on a black tile, in a 1024 box. Also `-mono-black`, `-mono-white` and `-reversed`.
- `logos/dropped-*-wordmark.svg` holds the three dropped ideas.

The app stores apply their own corner mask, so export a square tile at submission.

## How it was drawn

No font was used, so there is no font licence to record. Bowls, stems and cuts are explicit lines and cubic curves. Each s comes from a stacked-ellipse centre line expanded by an elliptical pen, then fitted to cubics. paper.js (MIT) merged the shapes while drawing; it is not needed to use the files, and the drawing scripts are not committed. Treat the SVGs as the masters.

Corrections applied:

- Round letters overshoot the baseline and x-height by about 1.2 to 1.4%.
- Horizontal strokes are thinner than vertical ones.
- l and t stems are 3% thinner than round sides.
- Bowl diagonals are thinned.
- Spacing is set by pair type: round to round is tightest.

## What was checked

- Rendered in headless Chrome through a local http server, and inspected at 16, 24, 32, 64, 128 and 1024 px, on a mock faceplate and in a dark app header.
- `board.html` made no external requests and did not overflow at 390 px wide. `board.png` is 2000 px wide.
- SVGs contain no `<text>`, gradients or embedded images.

Not done: a physical print proof, store-ready icon exports, or testing on a real phone. The faceplate and header are mock-ups.

The reference sites were only looked at: Serato, rekordbox, Pioneer DJ, Native Instruments, Ableton, Shure, Sennheiser, Bose, Sonos, Focusrite, Waves and Teenage Engineering. Their screenshots are not in this folder. Pioneer DJ showed only a splash screen in the capture, so its check relies on that small logo.

Skills used: `impeccable:impeccable` (brand register and bans), `frontend-design:frontend-design` (board plan and critique), `ecc:taste` (only its advice to choose one direction and throw most away; the rest covers video).
