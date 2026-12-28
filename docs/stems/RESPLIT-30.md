# Re-splitting the 30 prepared songs with Mega53 (DJAI-603): job `resplit-mega`, not run

Run only after the owner accepts the Mega53 parts by ear and says yes. Assumed to be the 30 songs of
`djai-private-playlist24-inputs-20261015`; if "the 30 prepared songs" are another set, change the job's release and index.

`runpod-run.yml`: job `resplit-mega`, version `mega53`, `max_usd` 1.50 (hard limit), `songs` empty for all. Rehearse first
(CPU, one 8 s clip, no spend). Output: one zip per song (drums, vocals, bass, melody, 24-bit FLAC, 44.1 kHz; the four add up to
the song; if a sample would pass 0.98 all four are lowered by one gain, as in the cascade's sets) plus `batch.json`.

## Cost, to be filled

`cost = (S + A x r) / 3600 x p`

| Letter | Meaning | Value |
|---|---|---|
| r | split seconds per audio second: `whole.seconds / song_s`, mean of the songs in `splitter_bench.json` | fill |
| p | card price per hour plus disk (0.01) | fill |
| A | seconds of audio in the 30 songs | about 7,200 (assumed 4 min a song) |
| S | pod start, install, weights and input copy | about 600 (assumed; take the bench run's) |

Examples at p = 0.28: r = 0.1 gives US$0.10; r = 0.5 gives US$0.33; r = 1.0 gives US$0.61. A run that reaches its limit
keeps the finished songs; dispatch again with `songs` = `batch.json` `remaining` + `failed`.
