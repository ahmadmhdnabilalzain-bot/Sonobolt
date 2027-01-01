# Producer: the house style (builder `style-house`, 1 January 2027)

**Files:** `src/djai/lean/producer/styles/house.toml`, `docs/research/STYLE-HOUSE.md`,
`tests/test_lean_producer_style_house.py`. Branch `claude/producer-style-house-20270101`.
**State:** implemented; drum timing measured; nobody has heard anything.

## What it is
One style file with four variants, told apart by name (`piano:`, `tech:`, `slap:`, `deep:`): 33 drum patterns with fills,
11 bass rhythms, 6 chord rhythms, four arrangements (one a variant), transitions, balance, ducking, sends, width, loudness.

## How it was checked
- The loader's own checks (`styles.problems("house")`, and the club builder's tests) against their branch at `c47f8d6`.
- Every drum pattern rendered with `booth/drummachine` (211 hits, worst 0.8 ms off) and `generative/compose` (165 hits,
  worst 3.3 ms; 46 ghost hits not measurable there). Table in the research page. The test repeats the first for all patterns and
  the second for ten.
- The club branch (`2ae8dc3`) is merged into this one at the lead's word, so all its checks and ours run here: 71 passed.

## Limits
- The research is search-result summaries: the article pages are blocked by this environment's network settings. Every
  pattern and most numbers are our judgement, marked as such.
- Loudness targets are quoted figures of uncertain sampling; none for slap house. No record was measured.
- Sound names are families (`kick`, `hat.open`, `bass`, `keys`, `pluck`, `lead`); what each should sound like is in `want`
  and `words`. Which real sounds answer to them depends on the sound builders.

## What the shared format lacks (`styles.py` was not changed)
1. No variants: one `[tempo]`, `[swing]`, `[balance]`, `[duck]`, `[master]` a style. Per-variant values live only in words.
   A small `[variants.<name>]` table (bpm, swing, lufs, balance and duck overrides) and a `variant` key on patterns and
   arrangements would let `patterns()`, `fits()` and `manual()` use them.
2. `fits()` judges the whole 118 to 128 range, so it can call a song a good fit that suits only one variant.
3. One bass sound a style; slap (plucked bass plus sine), tech and deep need different ones (said in each clip's words).
4. Drum `energy` cannot say "only in this variant", so the arrangement check is satisfied by another variant's pattern.
