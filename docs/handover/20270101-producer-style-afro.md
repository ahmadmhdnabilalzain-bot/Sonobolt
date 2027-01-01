# Producer, Afro house style (builder `style-afro`), 1 January 2027

**State: implemented. Pattern positions measured. Nobody has heard anything.**

## What is here
- `src/djai/lean/producer/styles/afro_house.toml`: words, what kills it, tempo and source mapping, swing, 42 drum patterns
  (kick, clap and rim, hats, shaker, hand drums, hand percussion, fills), 5 bass figures, chords with voicings and the maqam
  rules, hook, 4 arrangements (two vocal, one melodic, one tribal; 88 to 120 bars), 6 transitions, balance, duck, sends, width,
  master -8.5 LUFS.
- `docs/research/STYLE-AFRO-HOUSE.md`: the research, sources, how remixes of Arabic and pop songs are made.
- `tests/test_lean_producer_style_afro.py`: variant counts, layers that must not collide, hit positions in two renderers
  (about 10 s).
- The branch contains the `style-club` builder's commit unchanged (`styles.py`, `club.toml`, their test); this part changes none
  of it.

## How it was measured
`styles.problems("afro_house")` returns nothing; their test and mine pass; ruff is clean. Drum machine: 236 hits, worst 0.013 ms
off. Composer renderer: median 0.2 to 1.5 ms, worst 4.0 ms, and the same check goes to 7 to 15 ms median when the swing is wrong.
Limits are in the research page.

## Choices made without asking
- One file, three kinds told apart by the arrangement names ("vocal:", "melodic:", "tribal:") and the words.
- Shaker is role `hats` (it does the closed hat's job); congas, djembe, talking drum, toms and wood are `percussion`.
- `most_stretch` 0.12. Sources of 72 to 105 BPM therefore do not fit (`fits` scores them near 0).
- Arrangements are short enough for the checker's 2:30 to 4:00; real club versions run 6 minutes and more.

## For the lead: what the format lacks (`styles.py` not changed)
1. No way to say which patterns are layers of one groove or belong to one kind. It is only in the names and `want`. An optional
   `with = [...]` or `kinds = [...]` on a pattern would let the producer be told.
2. A pattern carries no swing; which ones swing is only in `[swing] words`. Suggest an optional `swing` per pattern.
3. No triplets and no per-hit lateness in the 16-step notation.
4. `transitions.fx` cannot name a filter sweep or an echo throw (the score's `moves`); they are words only.
5. One balance per role: shaker and hats, congas and wood cannot differ.
6. Drum `sound` names here (`kick`, `clap`, `snare.rim`, `hat`, `hat.open`, `shaker`, `perc.conga_low`, `perc.conga_high`,
   `perc.conga`, `perc.bongo`, `perc.djembe`, `perc.talking`, `perc.tom`, `perc.wood`, `perc.clave`, `perc.tambourine`) and hook
   sounds (`pluck`, `marimba`, `kalimba`, `flute`, `lead`) are wishes; the registry had no drum module when this was written.
   Whoever joins the parts should map them or rename.
7. Songs near 95 BPM fit neither this style nor `club`; check that another style takes them.

## Missing
Listening. A check with the producer's own renderer when it exists. Measured stem balances and loudness of real records (the
balance is our judgement, the loudness is quoted).
