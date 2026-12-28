# The close look at a scratch, and four more of the DJ's needs (28 December 2026)

`booth/closelook.py` judges each scratch on its own, in the rehearsal and after a full run. Everything below was measured on
**made-up audio**. No real song was read, nothing was listened to, no paid call was made.

## Planted faults (`tests/test_lean_booth_closelook.py`)

| Fault planted | Caught by |
|---|---|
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

10 planted, 10 caught; four more planted on hand-written scratches (cut +31 and -28 ms, cue inside the word, 12 ms late), all caught. Clean controls: 9 scratches, 0 false alarms. The thresholds were chosen on these sounds, so these
counts show the checks do what they are meant to; they are **not** a false-alarm rate on real songs.

## `scratch_pattern` is advisory

It fails nothing (the owner wants strokes that differ, any length, judged by sound: DJAI-286, 287, 639). For hand-written
moves it says which documented strokes they are made of (length within 30 %, speed within 40 %) and which match none.

## On the real rejected sample (run by the coordinator, not by this session)

Controls renamed, bass moves dropped. All 4 scratches failed: all four hand-written (advisory since); 1: cue inside a
running sound, cut +31 ms off the grid; 2: cut -28 ms; 3: cut -17 ms, the incoming song without drums on its first beat;
4: cue inside a running sound, first sound +12 ms, the incoming song without drums. Tuning, level and holes passed on all.
No clean real scratch has been tried, so **false alarms on real songs are unknown**.

## Named scratches are heard on their beat (`tests/test_lean_booth_heard_starts.py`)

Strokes that start with the record at rest were heard 15 to 40 ms late. The turntable now runs the record ahead of the
fader by the delay measured on the sound it is playing (`"raw": true` in a spec leaves it). From each place a note is due (a
fader opening, or a turn with the fader open) to the first sound after the silence there, made-up word, 95 / 120 / 128 BPM:

| Pattern | first note, ms | median, ms | worst, ms |
|---|---|---|---|
| forward, release, slow_down, spin_back | 0 to 0.5 | 0 to 0.5 | 0.5 |
| backward, chirp, chirp_out, two_beat_tease, stab, transformer, transform_out, scribble | up to 1.6 | 0.2 to 1.3 | 1.7 to 3.0 |
| tear | 3.4 | 1.5 | 3.4 |
| baby, baby_out, flare_1 | up to 1.5 | 0.8 to 1.1 | 6.5 |
| drag, orbit, crab | up to 1.5 | 0.7 to 3.4 | 8.3 |
| combo | 0.6 | 0.7 | 11.7 |
| twiddle, orbit_triplets | 1.4 | 0.9 | 48 to 60 (90th percentile 6) |

The two large worst values are one click just before the record is back at the cue: with a sound that starts at its cue,
there is nothing under that click. `scribble` is new (16 turns a second at 120 BPM). Unproven: real words (their attacks
differ; the delay is measured on each sound, but only the first fader opening and the turns are used) and the ear.

## The other four

- **Word finder** (`booth/wordfinder.py`): words shared by songs of one language only, with the start measured on the voice.
  Unproven: the speech model's words and language on real songs; a word is matched as written.
- **Held tone** (score field `tones`): pitch within 2 cents, soft edges, length as written. It is not judged against the
  songs' keys.
- **Repairs handed back:** a failed rehearsal, a passage in `joins`, and a failed full run now come back with what the booth
  found by trying those bars other ways. It costs extra rendering time.
- **Ears on rehearsals:** not built (no paid listening, DJAI-647).
