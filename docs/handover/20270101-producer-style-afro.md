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
- The branch contains the `style-club` builder's commits unchanged (`styles.py`, `club.toml`, the example scores, their tests); this part changes none
  of it.

## How it was measured
`styles.problems("afro_house")` returns nothing; their test and mine pass; ruff is clean. Drum machine: 236 hits, worst 0.013 ms
off. Composer renderer: median 0.2 to 1.5 ms, worst 4.0 ms, and the same check goes to 7 to 15 ms median when the swing is wrong.
Limits are in the research page.

## Choices made without asking
- One file, three kinds told apart by `variant` ("vocal", "melodic", "tribal") on the arrangements and on the 15 patterns that
  belong to one kind; the rest serve all three. Which pattern belongs where is our judgement.
- Shaker is role `hats` (it does the closed hat's job); congas, djembe, talking drum, toms and wood are `percussion`.
- `most_stretch` 0.12. Sources of 72 to 105 BPM therefore do not fit (`fits` scores them near 0).
- Arrangements are short enough for the checker's 2:30 to 4:00; real club versions run 6 minutes and more.

## For the lead: what the format lacks (`styles.py` not changed)
1. `variant` now sorts the kinds (done). Still no way to say which patterns are layers of one groove (call and answer); that is
   only in `want`.
2. A pattern carries no swing; which ones swing is only in `[swing] words`. Suggest an optional `swing` per pattern.
3. No triplets and no per-hit lateness in the 16-step notation.
4. `transitions.fx` cannot name a filter sweep or an echo throw (the score's `moves`); they are words only.
5. One balance per role: shaker and hats, congas and wood cannot differ.
6. Drum patterns name sound families as the other styles do (`kick`, `clap`, `rim`, `hat`, `hat.open`, `shaker`, `perc`); which
   instrument a `perc` or `kick` pattern wants (conga low or high, djembe, talking drum, tom, wood, clave, tambourine) is only in
   `want`. The drum sounds were not published when this was written, so nothing is matched to the registry.
7. Tempo coverage of the library by every style: `docs/research/STYLE-COVERAGE.md`.

## Tried on a real song
Store song 100, by hand: `docs/proof/PRODUCER-AFRO-SONG100-20270101.md` (score beside it). No fault after six rounds (32 ok,
3 unsure, 1 check crashes); the remix carries the song's own hook; not heard. The style file was corrected by it: sharp-fronted
kick and clap, darbuka for djembe and talking drum, roles for shaker and rim, master -9.0.

## Beside a released Afro house remix (example set 5)
The lead measured an Arabic song's released remix (106 BPM remixed at 118). Measured here with the style on store song 66 in that
shape (16 bars sung, lows filtered away, 16 bars drop with the song's riff on the oud); not heard:

| | As the style was | `arabic` setting | Released remix |
|---|---|---|---|
| Third octaves of the drop, rms gap | 6.3 dB | 3.2 dB | |
| Drop / sung, LUFS | -11.2 / -10.8 | -11.9 / -12.1 | -11.8 / -11.4 |
| Drop peak over average | 10.2 dB | 11.8 dB | 13 to 14 dB |

Still short: 2 to 3.15 kHz by 5 to 8 dB, and stereo width from 120 Hz to 2 kHz by about 5 dB. One reference record only, so it is
the `arabic` variant and not the default; `club` takes the values the production builder fitted to four club remixes. Width,
sends and the filter move are written into the score (a style variant cannot hold them).

## Missing
Listening. A check with the producer's own renderer when it exists. Measured stem balances and loudness of real records (the
balance is our judgement, the loudness is quoted).
