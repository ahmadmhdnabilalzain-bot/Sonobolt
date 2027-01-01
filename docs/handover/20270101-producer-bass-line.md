# Producer part "bass line": board row 1 (1 January 2027, DJAI-713)

Files: `src/djai/lean/producer/bass_line.py`, `tests/test_lean_producer_bass_line.py`, and small additions to `agent.py`.
Implemented and measured; **nothing has been heard**.

## How the others use it
- In a score: `"bass_line": true`, and no bass track of its own (refused). Options:
  `{"shape": {section name: shape}, "loop": [song bar, song bar after]}`.
- `bass_line.written_out(score, material)` returns the score with two tracks, **bass line** (`bass.sub`) and
  **bass line top** (`bass.sub_club`, 110 to 450 Hz), role bass, ducked 9 dB by the kick and back after 0.3 of a beat.
  The agent does this itself before it plays, checks or saves a score; what he hands in stays short.
- The agent's tool `bass_line` (`from`, `to`) shows the line read from those song bars.
- A section with a kick, drums or the singer gets a bass. A section whose `"why"` says `no bass` gets none: a check of
  "low end runs through" (row 2) should accept that and nothing else.
- `python -m djai.lean.producer.bass_line measure BOOTH_FOLDER SCORE.json` renders a score with its bass line and prints
  each section's low end between the kicks; exit status 1 when one lies more than 12 dB under.

## The measurement, and what it means
35 to 62 Hz in the gaps from half a beat after each kick to the next, against the whole section. The board's method was
not written down; this reading was chosen because without any bass it reads as the trial did (14 dB under or more; a
reading from a third of a beat, against the gaps alone, passed with no bass at all, on the kick's tail).

| Section (song 66, first remix score) | no bass | with the line |
|---|---|---|
| intro / beat under | -30 / -32 | -6.2 / -9.9 |
| drop 1 / beat under 2 | -19 / not read | -9.4 / -7.1 |
| drop 2 / outro | -20 / -30 | -8.2 / -6.3 |

| Section (song 99, trial score) | no bass | with the line |
|---|---|---|
| intro beat / intro riff / beat back | -16 / -17 / -17 | -2.8 / -3.7 / -6.1 |
| drop 1 / second pass / second pass full | -16 / -17 / not read | -5.3 / -4.2 / -6.0 |
| drop 2 / outro | -15 / -18 | -5.5 / -4.2 |

"no bass" columns were read with a throwaway script of the same method before the module was changed to it. A released
remix read 9 to 10 dB under: song 99 comes out heavier than that, which is for the mix (row 6) to set.

## The reading of the song's bass
| Song | agrees with a second reader (pYIN), sixteenths both read | note is the chord's root | time |
|---|---|---|---|
| 66 (G minor) | 75 % | 64 % | 2.3 s |
| 99 (D minor) | 88 % | 83 % | 2.9 s |

Most differences are a semitone at the start of a note (slides). The second reader is not a truth; no hand transcription.

## Limits
- One note a sixteenth: slides, ornaments and the song's octave are not kept.
- C2 to Eb2 (65 to 78 Hz) lie above the measured band. A section that stands only on those notes would read low although
  it has a bass.
- A quarter tone between Eb and E is placed at 80 Hz, just over the range.
- A remix bar with no take loops the song's chorus (`"loop"` chooses other bars).
