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

Strokes that start with the record at rest were heard 15 to 40 ms late, and on short sounds clicks fell on silence. The
turntable now keeps the hand under the sound it is playing (the hand goes less far on a short sound, so it sounds lower;
`reach` in the receipt says how far), runs the record ahead of the fader, and moves each turn by its own delay (up to
60 ms; the fader stays on the grid). `"raw": true` in a spec leaves all of it out.

Measured on 28 December 2026 on 12 sounds at 95 / 120 / 128 BPM: eight CC0 hits from the drum box (darbuka dum hard and
soft, open, half-open and closed hat, tambourine hard and soft, soft conga; bodies 100 to 530 ms) and four synthesized
vowels with attacks of 5, 20, 40 and 70 ms (the box holds no recorded voices or stabs). "Late": from the place a note is
due (a fader opening, or a turn with the fader open) to the first sample over a tenth of the phrase's peak after the
silence there; 0 where the sound runs through the place, which pulls the medians down. "Silent": nothing within 70 ms.

| Pattern | first note worst, ms | median, ms | worst, ms | silent places |
|---|---|---|---|---|
| forward, stab, spin_back, release, slow_down | 1.5 | 0 to 0.4 | 0.7 | 0 |
| baby, baby_out, backward, drag, tear, transformer, transform_out, chirp, chirp_out, two_beat_tease, scribble | 1.5 | 0 to 0.6 | 1.5 | 0 |
| flare_1 | 1.5 | 0.3 | 1.8 | 0 |
| orbit_triplets | 1.5 | 0.4 | 4.7 | 3 of 684 |
| combo | 1.5 | 0.3 | 23.8 | 0 |
| orbit | 1.5 | 0.3 | 53 | 0 |
| crab | 1.5 | 0.4 | 53 | 1 of 756 |
| twiddle | 1.5 | 0.4 | 58 | 4 of 684 |

**Not within 5 ms, and why.** orbit, crab, twiddle and orbit_triplets click many times in one stroke: on a hit that dies
away inside the stroke (the darbuka, in twiddle also the conga), some clicks have almost nothing under them; the other
sounds stay within 5 ms for orbit and crab (twiddle: 31 ms worst on the soft darbuka). combo has one click just as the
record stops back at the cue, where the slow hand makes almost no sound (up to 24 ms, soft conga).

**Short sounds** (a body under 100 ms, the minimum `scratch.py` asks of a sample: the box's claps, shakers, rim, most
kicks and snares) are not in the table: in an earlier run of this work the soft snare and the hard kick still left clicks
on silence. Unproven: real words and stabs from songs, and the ear.

## The other four

- **Word finder** (`booth/wordfinder.py`): words shared by songs of one language only, with the start measured on the voice.
  Unproven: the speech model's words and language on real songs; a word is matched as written.
- **Held tone** (score field `tones`): pitch within 2 cents, soft edges, length as written. It is not judged against the
  songs' keys.
- **Repairs handed back:** a failed rehearsal, a passage in `joins`, and a failed full run now come back with what the booth
  found by trying those bars other ways. It costs extra rendering time.
- **Ears on rehearsals:** not built (no paid listening, DJAI-647).
