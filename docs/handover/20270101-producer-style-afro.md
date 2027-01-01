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

## Beside a released Afro house remix (example set 5, board row 18)
The lead measured an Arabic song's released remix (106 BPM remixed at 118). The style and its example now take its form, balance
and width: 118 BPM, beat and a plucked riff without bass, a long sung part with the lows filtered away before the drop, a drop
where a string plays the song's tune, again, outro. `club` is the harder setting. Loudness stays at the studio's -10 (one record
is not a pass mark). The example renders on store song 66 with no fault (34 ok, 9 unsure, 1 not measured); not heard.

Measured on a short test in the reference's shape on store song 66 (16 bars sung, 16 bars drop), third octaves of the drop:

| | Style before | Fitted to the remix alone (kick 35 Hz, -12 LUFS) | Style now (kick 55 Hz, -10 LUFS) |
|---|---|---|---|
| rms gap to the released drop | 6.3 dB | 3.2 dB | 5.3 dB |
| drop / sung, LUFS (released -11.8 / -11.4) | -11.2 / -10.8 | -11.9 / -12.1 | -10.3 / -9.8 |
| drop peak over average (released 13 to 14) | 10.2 dB | 11.8 dB | 10.4 dB |

Still outside the reference: 31 to 40 Hz (the kick sits at 50 to 65 Hz by the studio's rule, and in G minor no bass root falls
there), 2 to 3 kHz by 6 to 8 dB, stereo width from 120 Hz to 2 kHz, and the limiter stands at its 8 dB on the full example
(the mix engineer's work). The drum pattern and percussion of the reference are not in yet: the lead sends them.

## Missing
Listening. A check with the producer's own renderer when it exists. Measured stem balances and loudness of real records (the
balance is our judgement, the loudness is quoted).
