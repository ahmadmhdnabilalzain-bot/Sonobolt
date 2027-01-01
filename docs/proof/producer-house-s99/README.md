# The house style tried on a real song: store song 99 (1 January 2027)

A score written by hand in house's piano variant, no paid model, rendered and checked on the joined producer tree
(`claude/producer-join-20270101` at `bcc45db3`). **Measured. Nobody has heard it.** The audio is not in Git.

- `score.json`: the score (numbers, note names, chord names, sound names).
- `checks.json`: the 35 lines of the last round, as `checks.check` wrote them.

## The song and the remix
Song 99: 124 BPM, 155 bars, D minor, 5 cents above A 440; sung almost throughout, with one rest of 14 bars. The remix is
124 BPM and 168 bars (5:25): the singer at speed 1.0 and own pitch in two long passages in the song's order (song bars 12.5
to 60.5 and 90.25 to 136.5), one 2-bar line coming back four times where he is otherwise silent, every instrument and drum
new. Where he sings, the chords are the song's own (the material's reading, bar by bar); elsewhere an 8-bar loop of ours.

## Rounds
| | ok | unsure | fault | not measured | master (asked -9) |
|---|---|---|---|---|---|
| 1 | 27 | 3 | 3 | 2 | -10.8 LUFS |
| 2 | 29 | 4 | 0 | 2 | -9.3 |
| 3 | 30 | 3 | 0 | 2 | -9.4 |
| 4 | 32 | 1 | 0 | 2 | -9.4 |

What each round changed:
- **Faults of round 1.** Onsets 4.7 a second against 7.0 in the original: a sixteenth shaker everywhere the drums play.
  `clap.house` 35 ms "late": its body peaks 32 ms after its start; `clap.tight`, then `clap.snap`. Nothing told before a
  drop: the kick leaves at the end of each build.
- **Loudness.** A clip on a drum bus (relative ceiling -5 dB) took it from -10.8 to -9.4; the limiter still stands at 8 dB.
- **Rounds 3 and 4** (unsure lines only): a conga in the drops, a thinner second verse, rolls into sixteenths.

## What is left
- `energy_hits` unsure: 6.3 onsets a second against 7.0 (2.8 times as much attack a second).
- `hook` and `tune` not measured: the material on this tree reads no tune (`tunes.py` is a stand-in), so no instrument
  plays the song's melody. The returning sung line is the only hook.
- No sections were read: the word transcriber's model was incomplete on this machine (`IncompleteSnapshotError`). Sections
  were judged from the chords, the voice's phrases and the level of each part per bar.
- The chords are an estimate; `pitch_clash` found no fault, which is not the same as their being right.
- The renderer warns that the piano may be masked in bars 52, 85, 128 and 153.

## Time on this machine (4 cores, `OMP_NUM_THREADS=2`)
Booth folder from recording and parts: 19 minutes (beat model downloaded on the way). One round: render about 170 s, checks
about 100 s.
