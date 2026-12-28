# Re-splitting the 30 prepared songs with Mega53 (DJAI-603): job `resplit-mega`, not run

Run only after the owner accepts the Mega53 parts by ear and says yes. The songs are these order numbers of
`djai-private-intro-test-inputs` (the coordinator's list, 28 December):

`01 02 04 05 06 09 11 13 16 18 20 21 22 24 26 29 30 33 34 36 40 41 42 44 46 47 48 49 50 51`

All 30 are in that release. Numbers up to 30 also exist in the playlist24 release, **with different audio** (compared by
sha256), so the playlist set is not used. The owner's words on songs 01, 02 and 04 in the ledger (DJAI-414, 415, 418)
quote file hashes that match this release. The prepared folders' `song.json` and receipts are not in the repository or
a release, so their hashes were **not** checked.

`runpod-run.yml`: job `resplit-mega`, version `mega53`, `max_usd` 1.50 (hard limit), `songs` empty for all. Rehearse first
(CPU, one 8 s clip, no spend). Output: one `NN-song.zip` per song, 24-bit FLAC, 44.1 kHz, to the private draft release:
`instrumental` and `beat_bass` (what the service delivers), and under `measuring/` `vocals`, `melody` and the raw
`drums` and `bass` heads, for lyrics, kicks and key. One common gain for a song's files if one would pass -1 dBTP. Plus
`batch.json` (numbers only).

Songs 48 and 36 go first. Each song's zip is uploaded as soon as it is finished, so a stop loses no finished song. All
51 heads are read: recipe B takes the loudest of every pitched head per bin, so none can be left out without changing
the output.

## Cost and time with all heads on a 24 GB card (estimate, 28 December)

| What | Figure | Basis |
|---|---|---|
| Measured | 61 to 85 s a song, 5 GB card memory, four heads | the paid bench |
| Per song with 51 heads | 90 to 200 s (**not measured**) | the mask heads add roughly a third to two thirds to the network's work, and cleaning 51 heads on the CPU more |
| 30 songs, with 10 minutes setup | about 1 to 2 h | the line above |
| Card money | about US$0.30 to 0.60 at US$0.28/h; US$1.60 at the job's price ceiling of US$0.80/h for 2 h | |
| Cap | US$1.50 (`dispatch_max_usd`), 2 h (`max_hours`) | `tools/runpod/jobs.json` |
| Card memory, all heads | **not measured**; 13 to 16 GB by parameter and tensor arithmetic | |

If the first song does not fit, the job stops by itself and lists the rest as `remaining`; on a card that only just
fits, the loader halves the batch first. A run that reaches its time or money limit keeps the finished songs; dispatch
again with `songs` = `batch.json` `remaining` + `failed`.
