# Re-splitting the 30 prepared songs with Mega53 (DJAI-603): job `resplit-mega`, not run

Run only after the owner accepts the Mega53 parts by ear and says yes. The songs are these order numbers of
`djai-private-intro-test-inputs` (the coordinator's list, 28 December):

`01 02 04 05 06 09 11 13 16 18 20 21 22 24 26 29 30 33 34 36 40 41 42 44 46 47 48 49 50 51`

All 30 are in that release. Numbers up to 30 also exist in the playlist24 release, **with different audio** (compared by
sha256), so the playlist set is not used. The owner's words on songs 01, 02 and 04 in the ledger (DJAI-414, 415, 418)
quote file hashes that match this release. The prepared folders' `song.json` and receipts are not in the repository or
a release, so their hashes were **not** checked.

`runpod-run.yml`: job `resplit-mega`, version `mega53`, `max_usd` 1.50 (hard limit), `songs` empty for all. Rehearse first
(CPU, one 8 s clip, no spend). Output: one `NN-song.zip` per song (beat_bass, melody, vocals, 24-bit FLAC, 44.1 kHz; the
three add up to the song; one common gain if a part would pass -1 dBTP; `measuring/` holds the drums and bass heads for
grid and kick readings only) plus `batch.json`.

## Cost, to be filled

`cost = (S + A x r) / 3600 x p`

| Letter | Meaning | Value |
|---|---|---|
| r | split seconds per audio second: `whole.seconds / song_s`, mean of the songs in `splitter_bench.json` | fill |
| p | card price per hour plus disk (0.01) | fill |
| A | seconds of audio in the 30 songs | about 6,900 (231 s a song, the mean of the 7 of these in the cascade run's `batch.json`) |
| S | pod start, install, weights and input copy | about 600 (assumed; take the bench run's) |

Examples at p = 0.28: r = 0.1 gives US$0.10; r = 0.5 gives US$0.31; r = 1.0 gives US$0.58. A run that reaches its limit
keeps the finished songs; dispatch again with `songs` = `batch.json` `remaining` + `failed`.

The `r` of the bench so far was measured with four heads; the three-part recipe reads about fifty, so take `r` from a
run of this recipe.
