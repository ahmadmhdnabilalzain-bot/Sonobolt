# The close look at a scratch, and four more of the DJ's needs (28 December 2026)

`booth/closelook.py` judges each scratch on its own, in the rehearsal and after a full run. Everything below was measured on
**made-up audio**. No real song was read, nothing was listened to, no paid call was made.

## Planted faults (`tests/test_lean_booth_closelook.py`)

| Fault planted | Caught by |
|---|---|
| record moves written by hand, no pattern | `scratch_pattern` |
| starts 60 ms late | `scratch_start` |
| fader cuts it between the grid lines | `scratch_end` |
| cue inside a word | `scratch_sample` |
| cue on silence before the word | `scratch_sample` |
| the two songs 35 cents apart (retuning refused) | `scratch_tune` |
| the deck drops 12 dB under it | `scratch_level` |
| the deck is gone under it | `scratch_level` |
| the scratch 14 dB up | `scratch_level` |
| the scratch 30 dB down | `scratch_level` |
| the new song comes without its drums | `scratch_change` |

11 planted, 11 caught. Clean controls: 9 scratches, 0 false alarms. The thresholds were chosen on these sounds, so these
counts show the checks do what they are meant to; they are **not** a false-alarm rate on real songs.

## Scratch patterns the booth does not play accurately

Every name plays without a fault by the turntable's own checks. Read on the audio (a made-up word), first sound after the
beat at 105 / 120 / 128 BPM:

| Pattern | ms late |
|---|---|
| chirp, stab, forward, backward, release, chirp_out, two_beat_tease, slow_down | 0.6 to 2.2 |
| transformer, transform_out | 4.8 to 6.4 |
| baby, baby_out, combo | 16 to 18 |
| flare_1, twiddle, orbit_triplets | 25 to 30 |
| tear | 26 to 30 |
| drag | 31 to 35 |
| orbit, crab | 34 to 39 |
| spin_back | reads unsteadily (-2, 4, 37) |

The late ones start with the record at rest, so the first milliseconds are too low and soft to hear. `scratch_start` flags
them and names the "at" that puts them on the grid; the engine was not changed.

Not playable by name: **scribble** (`scratching.drag-scribble` describes it). It can only be written as hand moves, which
`scratch_pattern` flags.

## The other four

- **Word finder** (`booth/wordfinder.py`): words shared by songs of one language only, with the start measured on the voice.
  Unproven: the speech model's words and language on real songs; a word is matched as written.
- **Held tone** (score field `tones`): pitch within 2 cents, soft edges, length as written. It is not judged against the
  songs' keys.
- **Repairs handed back:** a failed rehearsal, a passage in `joins`, and a failed full run now come back with what the booth
  found by trying those bars other ways. It costs extra rendering time.
- **Ears on rehearsals:** not built (no paid listening, DJAI-647).
