# Producer: the house style (builder `style-house`, 1 January 2027)

**Files:** `src/djai/lean/producer/styles/house.toml`, `docs/research/STYLE-HOUSE.md`,
`tests/test_lean_producer_style_house.py`. Branch `claude/producer-style-house-20270101`.
**State:** implemented; drum timing measured; nobody has heard anything.

## What it is
One style file with four variants (`variant` = `piano`, `tech`, `slap`, `deep`, also in the names): 33 drum patterns with fills,
11 bass rhythms, 6 chord rhythms, four arrangements (one a variant), transitions, balance, ducking, sends, width, loudness.

## How it was checked
- The loader's own checks (`styles.problems("house")`, and the club builder's tests) against their branch at `c47f8d6`.
- Every drum pattern rendered with `booth/drummachine` (211 hits, worst 0.8 ms off) and `generative/compose` (165 hits,
  worst 3.3 ms; 46 ghost hits not measurable there). Table in the research page. The test repeats the first for all patterns and
  the second for ten.
- The club branch (`519f885`) is merged into this one, at the lead's word the first time, so its checks and ours run here.

## Limits
- The research is search-result summaries: the article pages are blocked by this environment's network settings. Every
  pattern and most numbers are our judgement, marked as such.
- Loudness targets are quoted figures of uncertain sampling; none for slap house. No record was measured.
- Sound names are families (`kick`, `hat.open`, `bass`, `keys`, `pluck`, `lead`); what each should sound like is in `want`
  and `words`. Which real sounds answer to them depends on the sound builders.

## What the shared format lacks (`styles.py` was not changed)
Variants now have their own patterns, arrangements and `[variants.<name>]` tables (tempo, swing, balance, duck, master, bass
sound); the tables were added after the promises builder showed that the words alone gave all four 124 BPM and -9 LUFS.
Left: a variant cannot change which roles play, so "slap leaves the chords out of its drops" stays words and arrangements.

## Tried on a real song
`docs/proof/producer-house-s99/`: a hand-written piano-house score for store song 99 on the joined tree, four rounds, ending
with 32 checks ok, 1 unsure, 0 faults, 2 not measured. Not heard. The style file was corrected from it: sixteenth shaker,
conga in the drops, kick until the last two bars of a build, a clap that hits on the beat, a clip on the drum bus, and an
extended arrangement `piano: the singer whole`.
