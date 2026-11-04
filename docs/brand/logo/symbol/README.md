# Sonobolt symbol exploration

Internal concept work. Nothing here is public or cleared for use. **No trademark search has been run; a professional logo search is still needed.** Accidental-reading and look-alike notes are my own judgement from memory, so a native Arabic reader should also check them.

Open `board.html` in any browser (it makes no external requests), or view `board.png` on a phone.

## Finalists

| Symbol | The one idea | Wordmark | Weak spots |
|---|---|---|---|
| **Quadrant (pick)** | Two quadrants of a platter slide until they lock: bolt and S from one circle | Archivo | Reads as a bolt before an S. Must never be doubled. Bolt-in-circle check needed on the round avatar |
| **Taper** | A jog wheel cut by two crossfade tapers leaves an S | Sora | Most crowded category (S on a disc). Doubled it spells SS |
| **Seam** | Two blocks meet at the handover; the gap is the bolt and the S | Saira | Channel goes grey at 16 px. Cannot rotate: sideways it nears a Sig rune. Round crops read as a bolt in a disc |

**Why Quadrant:** it has the most distinctive silhouette of the three, and its corners land on whole pixels at 16, 24, 32 and 64 px, so it was the sharpest in the 16 px test. Its arcs also match the equal-power crossfade law (a² + b² = 1).

Cut from the six: Ripple (mushy at 16 px, reads as Wi-Fi), Break (nears a Sig rune when small), Cycle (no bolt, no S, weak on a square icon). Other sketches dropped earlier are listed on the board.

## Files

`logos/explore-*.svg` holds the six symbols. Each finalist has `-symbol`, `-wordmark`, `-horizontal`, `-stacked`, `-mono-black`, `-mono-white`, `-reversed`, `-app-ios` (square; the store applies the mask), `-app-android` (108 dp canvas, mark inside the 66 dp safe zone) and `-avatar`. All are filled paths with no text and no gradients; `build.py` asserts this.

The symbol grids are stated on the board and computed in `geometry.py`. All sit on a 96-unit artboard.

## Type

Fonts are SIL Open Font License 1.1, taken from the google/fonts repository. Only outlines are used, and the font files are not committed.

| Font | Copyright | Tuning |
|---|---|---|
| Archivo | 2020 The Archivo Project Authors | wdth 125, wght 560; hand kerned; b and l trimmed to cap height |
| Sora | 2019 The Sora Project Authors | wght 460; hand kerned; tops of b, l and t cut at the 1-in-4 taper |
| Saira | 2020 The Saira Project Authors | wdth 125, wght 520; hand kerned; tops of b, l and t cut at the seam's first angle |

The anodised green (`#074029`, 11.8:1 with white) is a provisional ground for icons and the reversed lockup. Every mark also works in pure black and white.

## Tested

Rendered in headless Chrome 156 at 16, 24, 32, 64, 128 and 1024 px, on a mock faceplate, in a mock app header and at phone width. The animation's start state was checked with paused frames. This shows how the marks render on screen; print, engraving and real hardware have not been tested.

## Rebuild

Needs `fonttools`, `brotli` and `skia-pathops`, plus the three fonts as `Archivo.ttf`, `Sora.ttf` and `Saira.ttf`:

`SONOBOLT_FONT_DIR=<dir> python build.py <dir of 16, 24 and 32 px PNG renders>`
