# Explicit word list and clean-version policy: sources and licences

Used by `analysis/explicit.py` (PR-8, `docs/analysis/ANALYSIS-SPEC.md` section 3.2). `en.txt` and `policy.json`
each carry a version; the record stores both, with the SHA-256 of each file, under `lyrics.wordlists`.

| File | Version | Entries | Source of the entries | Licence | Status | Checked |
|---|---|---|---|---|---|---|
| `en.txt` | `en-v1` | English words in seven categories (see below) | Written for this project. No third-party list text copied. | Ours | Provisional; not reviewed by a second person | 3 Dec 2026 |

`policy.json` is data written for this project (category to `trim` or `keep`), same licence.

## Policy (owner, 3 Dec 2026, relayed by the coordinator)

- Words are cut. No song is refused or flagged for its themes.
- Trimmed categories: `profanity`, `slur`, `religious_expletive`, `sexual`, `drug_alcohol`, `lgbt`.
- **Religious expletives (coordinator's call, 3 Dec, under the owner's category): fixed exclamation phrases
  only, never single words.** Listed: "oh my god", "omg", "god damn" / "goddamn", "jesus christ", "for god's
  sake", "for christ's sake", "swear to god", "christ almighty", "oh lord". Single "god", "jesus", "christ",
  "lord", "damn" and "hell" are not trimmed, because a list cannot separate an oath from a hymn.
- **"sex", "sexy", "sexual" are not trimmed (coordinator's call, 3 Dec):** ordinary pop vocabulary, not explicit.
- `violence` is kept (never trimmed); it has no entries.
- **There is no Arabic list.** A song whose lyrics are mainly Arabic (more than half of its Arabic- and
  Latin-script words are Arabic script) is always clean by policy: `lyrics.explicit` is `false`, there are no
  spans, and `lyrics.explicit_reason` is `arabic_song_clean_by_policy`. The English matcher is not run on such
  a song, including its English words (one place to change: `explicit.apply`). In any other song the English
  matcher runs on its English words.
- The policy is one table in `policy.json`: set a category to `keep` to stop trimming it. A category missing
  from the table is trimmed. The research note `docs/analysis/UAE-RADIO-STANDARDS.md` (PR #342) did not read
  the primary law texts, so the list and table are provisional until it is final.

## Third-party list checked: LDNOOBW

"List of Dirty, Naughty, Obscene, and Otherwise Bad Words" (Shutterstock), repository
`LDNOOBW/List-of-Dirty-Naughty-Obscene-and-Otherwise-Bad-Words`.

- Licence: Creative Commons Attribution 4.0 International (CC BY 4.0). Verified on 3 Dec 2026 from the
  repository's `LICENSE` file and the licence line of its `README.md`. CC BY 4.0 allows commercial use if
  attribution is given and changes are indicated.
- Use here: **none of its entries were copied.** If entries are ever copied from it, add the attribution here
  first ("Contains material from the Shutterstock LDNOOBW list, CC BY 4.0, changes made") and bump the version.

## Format of `en.txt`

`term | category | flags`, one per line, `#` for comments. Flags (comma separated): `verb` (also -ed, -ing, -in,
-er, -ers), `exact` (that spelling only, no plural), `fuzzy` (also one edit away, terms of 7+ letters only),
`needs:a/b/c` (match only if one of those words is within 3 words), `unless:a/b/c` (do not match if one is).
Plurals are added unless `exact`. A new category must exist in `policy.json`, or the list fails to load.

## Matching rules (see `explicit.py`)

- Whole tokens only. No substring matching, so words that merely contain a listed string never match.
- Case, accents and punctuation ignored; contractions are cut at the apostrophe ("who're" is not the listed
  word); repeated letters squeezed as a second try ("fuuuck").
- Ordinary words with a second meaning (weed, coke, joint, blunt, pot, crack, pills, molly, ecstasy, gin,
  ass, hoe, gay, queer) are matched only with their context rule.
- Phrases (entries with spaces) match consecutive ASR words; the span covers all of them.
- ASR split of one word into two adjacent tokens (gap under 0.15 s) is joined unless both parts are ordinary
  short words.
- Each span records the ASR start and end of the matched words and has `aligned_start_s` / `aligned_end_s`
  set to `null` for PR-9 to fill after forced alignment (`time_source` is `asr` until then).

## Ambiguous words: ambiguous, kept

These can be innocent in some songs. They stay flagged as whole words, because the clean version errs towards
cutting. Each is "ambiguous, kept"; the owner can remove any of them from `en.txt`.

| Word | Other meaning | Status |
|---|---|---|
| dick, cock, pussy | a name, a rooster, a cat | ambiguous, kept |
| coon, chink, dyke, fag, paki | an animal, a crack ("chink in the armour"), a sea wall, a cigarette, short for Pakistani | ambiguous, kept (slurs) |
| ass | a donkey | ambiguous, kept, except near donkey / mule / jackass |
| hoe | a garden tool | ambiguous, kept, except near garden / rake / shovel / dig / down |
| drug, wine, rum, beer, drunk | ordinary words | ambiguous, kept (policy trims drug and alcohol words) |
| gay, queer | "cheerful", "strange" | ambiguous, kept, except near the old-sense words in `en.txt` |
| weed, coke, joint, blunt, pot, crack, pills, molly, ecstasy, gin | garden, drink, meeting, direct, cooking pot, a gap, medicine, a name, joy, a spirit/machine | ambiguous, kept only with a drug context word within 3 words |

## Not covered on purpose

- Single-word religious expletives (see policy above), insults to the state or rulers, religious mockery:
  themes or ordinary words, not fixed phrases.
- Phrases other than the religious ones ("drag queen", "pour one out"), slang and euphemism ("snow", "lean").

## Known limits

- Not exhaustive; context rules are word lists, not understanding: they miss slang and flag some ordinary uses
  (see the ambiguous-words table).
- Latin-script tokens are checked as English; French, Spanish, Arabizi and other languages are not.
- A word ASR never wrote, or spelled beyond a listed variant, is not found. "No explicit word found" never
  means "clean". Nothing here is measured on real songs yet.
