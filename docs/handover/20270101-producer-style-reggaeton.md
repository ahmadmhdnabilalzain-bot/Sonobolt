# Producer part: the reggaeton style (1 January 2027)

## What it does

`src/djai/lean/producer/styles/reggaeton.toml`: the style in the club builder's format, read by `styles.style("reggaeton")`.
88 to 112 BPM (usual 95), four variants (classic, pop, moombahton, perreo: the format's `variant` key and `[variants.*]` tables), 42 drum
patterns (one an empty bar: the kick leaves), 6 bass and 5 chord rhythms, maqam rule, four arrangements, transitions, balance, duck, sends, width, -8.5 LUFS.
Research and sources: `docs/research/STYLE-REGGAETON.md`. The branch stands on the club builder's commit (`c1249db8`);
`styles.py` is unchanged; their later commits up to `2ae8dc32` are merged in. Ledger number of the style work: DJAI-685
(my first two commit messages say 686, copied from the format's first version).

## How it was measured

`python -m pytest -q tests/test_lean_producer_style_reggaeton.py tests/test_lean_producer_styles.py`: 31 passed in 3.6 s;
`ruff check` clean; `styles.problems("reggaeton") == []`. Every drum pattern rendered with `booth.drummachine` lands within 0.0 ms
of its written place (95 and 108 BPM, and with swing). That says the notation is right, nothing about the sound.

## Proof on a real song

`docs/research/STYLE-REGGAETON-PROOF.md`: a hand-written score for store song 44, six renders, no fault left, not heard; what the run
found in the other parts is listed there.

## Limits

Nobody has heard it. Balance, loudness and effects are quoted or our judgement, none measured on a record. Several sources are
vendor pages, five of them read only as excerpts.

## For the lead: what the format lacks

1. All shakers, congas, Arabic lines and timbales share the role `percussion`; a section picks among all of them by name.
2. A variant cannot narrow `fits`' other marks (maqam, swing, words a second); only tempo differs there.
3. The drum sounds are asked for by family (`kick`, `snare`, `clap`, `hat`, `hat.open`, `perc`) with the instrument named in
   `want`. The drum and recorded-hit builders' names for those are not known to this file; the producer has to pick them.

## Missing

Listening; measured balance and loudness on real reggaeton records (none is known in the song store).

## Later: the general club rules (1 January 2027)

The other styles' builder asked for the club rules to apply where they hold. `styles/reggaeton.toml` now has `[rules]`:
`drop_lead`, `layer_under_db`, `light`, `under_singer_db`, `bass_with_beat`, `lines_kept`. Refused: `new_chords` (plucks,
guitar and pad under the singer are the style's sound), `build_bars` (often a short pre and no build), `bass_line_match`
(the bass is written on the dembow). Open: `examples/reggaeton.json` (another builder's file) does not keep
`under_singer_db` or `bass_with_beat`; no test runs the rules on it. Found with a stand-in song, not a real one.
