# Sonobolt font options

`sonobolt-font-options.pdf` is a 10-page portrait deck (1080 x 1350 px) for the owner to pick the brand font on a phone. It covers headlines, text and the app UI; the logo wordmark is custom-drawn. `sonobolt-font-options.html` is its source.

All fonts come from the [google/fonts](https://github.com/google/fonts) repository at commit `bbda7253fc363238b05d97515ca71f8ae49c4fa9`. For each family I read `OFL.txt` (SIL Open Font License 1.1, commercial use allowed) and `METADATA.pb` (`license: "OFL"`). The font files are not committed; the PDF embeds subsets.

Each folder below is `https://github.com/google/fonts/tree/bbda7253fc363238b05d97515ca71f8ae49c4fa9/ofl/<folder>`.

## Options

| # | Headline | Text and UI | Folders | Copyright | Weights |
|---|---|---|---|---|---|
| 1 | Sora | Sora | `sora` | 2019 The Sora Project Authors | 100-800 |
| 2 | Archivo at width 125 | Archivo | `archivo` | 2020 The Archivo Project Authors | 100-900, widths 62-125 |
| 3 | Saira at width 112 | Saira | `saira` | 2020 The Saira Project Authors | 100-900, widths 50-125 |
| 4 | Geist | Geist, with Geist Mono for data | `geist`, `geistmono` | 2024 The Geist Project Authors | 100-900 |
| 5 | Martian Mono, also for data | Host Grotesk | `martianmono`, `hostgrotesk` | 2021 The Martian Mono Project Authors; 2023 The Host Grotesk Project Authors | 100-800; 300-800 |
| 6 | Unbounded | Hanken Grotesk | `unbounded`, `hankengrotesk` | 2022 The Unbounded Project Authors; 2021 The Hanken Grotesk Project Authors | 200-900; 100-900 |
| 7 | Barlow Condensed | Barlow | `barlowcondensed`, `barlow` | 2017 The Barlow Project Authors | 100-900, separate files |
| 8 | Readex Pro | Readex Pro | `readexpro` | 2018 The Readex Pro Project Authors, Reserved Font Name "RevReading Lexend" | 160-700 |

Readex Pro has no tabular figures and its digit widths differ, so BPM columns will not align. The other UI fonts either have a `tnum` feature or equal-width digits.

## Arabic companions

Suggestions for later. The PDF shows only the word "صوت" (sound). A native Arabic reader should still check them.

| With | Arabic font | Folder | Copyright | Match |
|---|---|---|---|---|
| 1 | Alexandria | `alexandria` | 2022 The Alexandria Project Authors | Good |
| 2 | Noto Kufi Arabic | `notokufiarabic` | 2022 The Noto Project Authors | Fair |
| 3 | Changa | `changa` | 2018 The Changa Project Authors | Good in shape, weak in long text |
| 4 | IBM Plex Sans Arabic | `ibmplexsansarabic` | 2017 IBM Corp., Reserved Font Name "Plex" | Fair |
| 5 | Vazirmatn | `vazirmatn` | 2015 The Vazirmatn Project Authors | Weak |
| 6 | Readex Pro | `readexpro` | as above | Weak |
| 7 | Cairo | `cairo` | 2009 The Cairo Project Authors | Partial |
| 8 | Readex Pro | `readexpro` | as above | Same family |

These match ratings are my judgement from the rendered pages, not a test with Arabic text.

## Rebuild

1. Download the files named in `make_static_fonts.py`, plus the Barlow, Barlow Condensed and IBM Plex Sans Arabic statics named in the HTML, into `DJAI-lean/work/fonts/<folder>/`.
2. Cut fixed instances: `uv run --no-project --with fonttools python make_static_fonts.py <work/fonts>`. Chromium embeds variable fonts as nameless Type 3 outlines; fixed instances embed as named TrueType subsets, so the PDF can be checked for fallback fonts.
3. Print with headless Edge from this folder's HTML, using `--headless=new --allow-file-access-from-files --virtual-time-budget=20000 --no-pdf-header-footer --print-to-pdf=<out.pdf>`.

## Checked

Printed with headless Edge. PyMuPDF confirmed 10 pages, only the expected embedded font names on each page, and all text inside the page. I looked at every page as an image at full page size. This has not been opened on a real phone. The track names and the mix card are sample content, and the green is the provisional anodised ground from the logo work.
