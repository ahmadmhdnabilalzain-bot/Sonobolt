# Sonobolt brand kit

Everything needed to put the Sonobolt brand on web, mobile and social. Start with `BRAND-GUIDE.pdf`, which is laid out to read on a phone.

## Decisions

| Item | Decision | Status |
|---|---|---|
| Name | Sonobolt | Owner's decision |
| Wordmark | Splice, tuned here | Approved; the tuning below still needs his eye |
| Colour | Near-black `#0B0B0C`, off-white `#F4F4F2`, no accent colour | Owner's decision |
| Status colours | Quiet red and green, for errors and success only | Required by the owner; values chosen here |
| Fonts | Martian Mono for headlines and numbers, Host Grotesk for body and UI | Owner's decision |
| App icon and symbol | The slit version of the slanted-step symbol on near-black | Approved by the owner. Replaceable in one file, see below |
| Primary button | White fill and black label on the black ground | My reading of "white on black". A secondary button with a white outline and white label is also defined |

## File map

| Path | What it is |
|---|---|
| `BRAND-GUIDE.pdf` | The guide, 1080 x 1350 px pages |
| `tokens.json` | The one source for colour, type, spacing, radius and motion |
| `tokens.css` | CSS variables written from `tokens.json`. Do not edit by hand |
| `contrast-results.md` | WCAG contrast results for every colour pair |
| `logo/svg/` | `sonobolt-{horizontal,stacked,wordmark,symbol}-{on-dark,on-light,currentcolor}.svg` |
| `logo/png/` | The same logos as transparent PNGs. Horizontal and wordmark at 320, 640, 1280, 2560 wide; stacked at 256, 512, 1024 high; symbol at 64 to 1024 high |
| `logo/clear-space.svg` | Clear-space diagram |
| `app/icon-source.svg` | The 1024 icon master as a vector |
| `app/ios/AppIcon-1024.png` | iOS master: square, opaque. iOS applies its own corner mask |
| `app/android/` | Adaptive foreground, background and monochrome layers (432 px, 108 dp at xxxhdpi), Play Store 512 |
| `app/web/` | `favicon.svg`, favicon 16 and 32, Apple touch icon 180, icons 192 and 512 |
| `social/open-graph-1200x630.png` | Link preview image, with its SVG |
| `social/{instagram,tiktok,youtube,x,facebook,linkedin,soundcloud}/` | Avatars and banner-size templates. Each `-template.svg` has a dashed safe-zone guide; delete that one element before exporting |
| `motion/logo-reveal.svg` | Logo reveal in pure SVG and CSS, under 2 KB |
| `motion/MOTION.md` | Motion rules |
| `fonts/` | Variable TTFs and their OFL licence texts |
| `guide/BRAND-GUIDE.html` | Source of the PDF. Page PNGs are not kept |
| `src/symbol.svg` | **The one source of the symbol** |
| `src/symbol-small.svg` | Optional optical cut for 16 px, with the slit filled. Used only by `favicon-16.png` and `favicon.svg` |
| `src/splice-wordmark-source.svg` | The wordmark as approved, before tuning |
| `tools/` | `build_kit.py`, `build_guide.py`, `tune_wordmark.py`, `check_contrast.py`, `check_kit.py` |

## Changing the symbol

Replace `src/symbol.svg`, then run these from this folder:

```
python tools/build_kit.py raster guide
python tools/check_kit.py
```

Every logo, icon, avatar, banner, the reveal and the guide rebuild from that file. Its bounds are measured in the browser, so a new shape needs no other change. If the new symbol has no thin slit, delete `src/symbol-small.svg` and the favicon follows too. Otherwise replace that file as well, with the same bounds. The scripts need Python with Pillow and numpy, and Microsoft Edge.

## What was tuned in the wordmark

Next to a solid symbol, the approved wordmark looked light. `tools/tune_wordmark.py` starts from the approved outline and does this:

| Change | Before | After |
|---|---|---|
| Stem width, on a 746-unit-high source | 87.3 | 105.3 (+21%) |
| Crossbar and curve thickness at top and bottom | 77 | 95 |
| Gaps between letters, ink to ink: s-o, o-n, n-o, o-b, b-o, o-l, l-t | 50, 60, 60, 50, 50, 64, 62 | 52, 68, 68, 67, 52, 60, 52 |
| The s | 36 curve pieces from a trace, with a small kink beside each terminal | 14 pieces with nodes at its extremes, within 2.3 units of the approved outline |

The letters are the same; each outline is moved 9 units outward, checked by `check_kit.py`. The l and t are rebuilt from the new stem so the t's upper stem still sits exactly one stroke to the right of its lower stem. Letter gaps are set by measuring the average white between letters across the x-height. Round pairs that this would crowd have a floor of 52.

In the horizontal lockup the symbol is the wordmark's full height, and the gap between them is 190 units.

## Clear space and minimum sizes

Clear space is `x`, the height of the letter o, on every side of a lockup or the wordmark. That is 0.69 of the wordmark's height. For the symbol alone, use half its height.

| Logo | Smallest on screen | Smallest in print |
|---|---|---|
| Horizontal | 20 px high | 5 mm high |
| Stacked | 48 px high | 12 mm high |
| Wordmark | 16 px high | 4 mm high |
| Symbol | 16 px high | 4 mm high |

These come from checking renders on screen. They have not been test-printed.

## Symbol rules

These come from the look-alike check in `docs/brand/logo/LOOKALIKE-CHECK.md`. The rejected symbol and wordmark concepts it covers (Quadrant, Taper, Seam, Kerf, Transient) are removed from `main`; they are kept at tag `archive/brand-rejected-20261105`.

- Keep its hard corners. Never soften them: that moves it towards Suno's icon.
- Never double it.
- Never rotate it.
- Keep the slit open. It softens at 16 px, so only the 16 px favicon uses the filled cut.
- Do not use an `sb` monogram icon. Entain uses "sb".

## Font licences

Both fonts are under the SIL Open Font License 1.1, which allows commercial use, embedding and bundling. Their full licence texts are kept next to them and must stay with the fonts. The PDF embeds the glyphs it uses from both.

| Font | Copyright | Licence text | Source |
|---|---|---|---|
| Martian Mono | Copyright 2021 The Martian Mono Project Authors (https://github.com/evilmartians/mono) | `fonts/OFL-MartianMono.txt` | google/fonts `ofl/martianmono`, commit `bbda7253fc363238b05d97515ca71f8ae49c4fa9` |
| Host Grotesk | Copyright 2023 The Host Grotesk Project Authors (https://github.com/Element-Type/HostGrotesk) | `fonts/OFL-HostGrotesk.txt` | google/fonts `ofl/hostgrotesk`, same commit |

The files are the unmodified variable fonts, renamed only to drop the brackets from their file names. Neither copyright line declares a Reserved Font Name.

## Limits

- **No legal clearance.** No trademark search has been run on the name or these logos. The look-alike check was by eye and is not legal advice. Its write-up covers the earlier Quadrant shape. A later screening of the slit version, also by eye, rated it MEDIUM, lower than the unslit slanted step, whose closest mark is Suno's icon. A professional search is still needed before public use.
- **Round crops.** Instagram, TikTok, YouTube and X crop avatars to a circle. A bolt in a dark disc is a crowded kind of mark, according to the look-alike check.
- **Social sizes.** The sizes and safe zones are common published values, not rechecked against each platform on this date. Instagram and TikTok have no banner, so post, story and cover templates stand in. Check them when the accounts are set up.
- **Web fonts.** The fonts are TTF. Convert them to WOFF2 before shipping on the web.
- **Arabic.** Not covered. Neither font has been chosen or tested for Arabic.
- **Icons on real devices.** Not checked on a phone or in a store listing.
- **Contrast.** The check covers token pairs, not real screens.
