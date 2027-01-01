# Producer part: the reggaeton style (1 January 2027)

## What it does

`src/djai/lean/producer/styles/reggaeton.toml`: the style in the club builder's format, read by `styles.style("reggaeton")`.
88 to 112 BPM (usual 95), four variants told apart by name prefix (classic, pop, moombahton, perreo; no prefix serves all), 41 drum
patterns (one an empty bar: the kick leaves), 6 bass and 5 chord rhythms, maqam rule, four arrangements, transitions, balance, duck, sends, width, -8.5 LUFS.
Research and sources: `docs/research/STYLE-REGGAETON.md`. The branch stands on the club builder's commit (`c1249db8`);
`styles.py` is unchanged; their later commits up to `2ae8dc32` are merged in. Ledger number of the style work: DJAI-685
(my first two commit messages say 686, copied from the format's first version).

## How it was measured

`python -m pytest -q tests/test_lean_producer_style_reggaeton.py tests/test_lean_producer_styles.py`: 31 passed in 3.6 s;
`ruff check` clean; `styles.problems("reggaeton") == []`. Every drum pattern rendered with `booth.drummachine` lands within 0.0 ms
of its written place (95 and 108 BPM, and with swing). That says the notation is right, nothing about the sound.

## Limits

Nobody has heard it. Balance, loudness and effects are quoted or our judgement, none measured on a record. Several sources are
vendor pages, five of them read only as excerpts.

## For the lead: what the format lacks

1. **No variant field.** `Style.patterns(role, energy)` returns all variants together, so anything that picks blindly could lay a
   moombahton clap in a classic bar. The names carry the variant; an optional `variant` or `bpm = [low, high]` on patterns and
   arrangements, honoured by `patterns()` and `manual()`, would settle it.
2. Tempo `usual`, swing, balance and loudness are one per style, and arrangement length is checked at `usual` only.
3. All shakers, congas, Arabic lines and timbales share the role `percussion`; a section picks among all of them by name.
4. `fits`: a stretch of exactly `most_stretch` reads as too much by rounding (80 BPM to 88 at 0.10).
5. The drum sounds are asked for by family (`kick`, `snare`, `clap`, `hat`, `hat.open`, `perc`) with the instrument named in
   `want` (shaker, timbales, darbuka dum and tek, conga, tambourine, resonant tom). The drum and recorded-hit builders' names for
   those are not known to this file; the renderer or the producer has to pick them.

## Missing

Listening; measured balance and loudness on real reggaeton records (none is known in the song store).
