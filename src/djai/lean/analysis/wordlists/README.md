# Explicit word lists

Used by `analysis/explicit.py` (PR-8, `docs/analysis/ANALYSIS-SPEC.md` section 3.2). Each list file starts with
`# version:`; the record stores that version and the file's SHA-256 under `lyrics.wordlists`.

| File | Version | Entries | Source of the entries | Licence | Status | Checked |
|---|---|---|---|---|---|---|
| `en.txt` | `en-v1` | strong words and slurs only | Written for this project. No third-party list text copied. | Ours | Provisional; not reviewed by a second person | 3 Dec 2026 |
| `ar.txt` | `ar-v1` | strong words and slurs only | Written for this project by a non-native author. No third-party list text copied. | Ours | **Pending native-speaker review** | 3 Dec 2026 |

## Pending native-speaker review (Arabic)

`ar.txt` has not been reviewed by a native speaker. It is MSA-leaning with common Gulf, Egyptian and Levantine
forms, is not exhaustive, and does not cover Arabizi (Latin-script Arabic). **The product must not sell Arabic
clean versions until a native speaker has reviewed `ar.txt` and the review is recorded here.** The English
list is also provisional (strong words and slurs only, the coordinator's first choice).

## Third-party list checked: LDNOOBW

"List of Dirty, Naughty, Obscene, and Otherwise Bad Words" (Shutterstock), repository
`LDNOOBW/List-of-Dirty-Naughty-Obscene-and-Otherwise-Bad-Words`, files `en` and `ar`.

- Licence: Creative Commons Attribution 4.0 International (CC BY 4.0). Verified on 3 Dec 2026 from the
  repository's `LICENSE` file and the licence line of its `README.md`. CC BY 4.0 allows commercial use if
  attribution is given and changes are indicated.
- Use here: **none of its entries were copied.** The spec named it as a seed, but it is a "what would we not
  suggest in search" list (many mild or non-lyric words), so the lists above were written from scratch for
  strong words and slurs. If entries are ever copied from it, add the attribution here first
  ("Contains material from the Shutterstock LDNOOBW list, CC BY 4.0, changes made") and bump the list version.

## Format

`term | severity | flags`, one per line, `#` for comments. Severity is `strong` or `slur` (`mild` is parsed
but v1 lists none, and mild words would not be cleaned). Flags: `verb` (English: also -ed, -ing, -in, -er,
-ers), `exact` (that spelling only; English: no plural; Arabic: no clitics), `fuzzy` (also one edit away, terms
of 7+ letters only). Plurals are added for English entries unless `exact`.

## Matching rules (see `explicit.py`)

- Whole tokens only. No substring matching, so words that merely contain a listed string never match.
- English: case, accents and punctuation ignored; repeated letters squeezed as a second try ("fuuuck").
- Arabic: tashkeel and tatweel removed; alef forms unified; alef maqsura to ya; taa marbuta to haa; hamza on
  waw/ya dropped; Persian/Urdu letter variants mapped; then common prefixes (and, so, the, for, with, will) and
  pronoun suffixes stripped, but never below 3 letters and never for `exact` entries.
- ASR split of one word into two adjacent tokens (gap under 0.15 s) is joined unless both parts are ordinary
  short words.

## Known limits

- Not exhaustive; lists change over time; some words are explicit only in one dialect, or only as a slur.
- Ambiguous listed words are flagged wherever they appear as a whole word: `dick`, `cock`, `coon`, `chink`,
  `dyke`, `fag`, `paki`, `pussy`, and in Arabic `خول`. The owner decides whether any of them should come off.
- Multi-word terms are not matched as phrases, only the single words in them.
- Latin-script tokens use the English list only; French, Spanish, Arabizi and other languages are not checked.
- A word ASR never wrote, or spelled further away than a listed variant, is not found. "No explicit word found"
  never means "clean".
