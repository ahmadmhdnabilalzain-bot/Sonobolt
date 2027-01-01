# Producer part "bass line": board row 1 (1 January 2027, DJAI-713)

Files: `src/djai/lean/producer/bass_line.py`, `tests/test_lean_producer_bass_line.py`, and small additions to `agent.py`.
Implemented and measured; **nothing has been heard**.

## How the others use it
- In a score: `"bass_line": true`, and no bass track of its own (refused). Options:
  `{"shape": {section name: shape}, "loop": [song bar, song bar after]}`.
- `bass_line.written_out(score, material)` returns the score with two tracks, **bass line** (`bass.sub`, +1 dB) and
  **bass line top** (`bass.sub_club` without its sub, from 110 Hz), role bass, ducked 9 dB by the kick and back after 0.3
  of a beat. The top is cut off at 450 Hz (house 400; afro_house 300 and 6 dB under: the deep kind).
  The agent does this itself before it plays, checks or saves a score; what he hands in stays short, and no note list of a
  song goes into the repository.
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
| intro / beat under | -30 / -32 | -9.6 / -12.0 |
| drop 1 / beat under 2 | -19 / not read | -10.9 / -9.7 |
| drop 2 / outro | -20 / -30 | -10.0 / -10.0 |

| Section (song 99, trial score) | no bass | with the line |
|---|---|---|
| intro beat / intro riff / beat back | -16 / -17 / -17 | -5.2 / -5.4 / -7.4 |
| drop 1 / second pass / second pass full | -16 / -17 / not read | -5.9 / -5.5 / -7.7 |
| drop 2 / outro | -15 / -18 | -5.9 / -5.9 |

"no bass" columns were read with a throwaway script of the same method before the module was changed to it. A released
remix read 9 to 10 dB under: song 99 comes out heavier than that, which is for the mix (row 6) to set. "beat under" of
song 66 stands right at the limit.

## The bass's overtones, beside the released drop bass (`remix-parts.json`, set 1)
Shares of the bass part's own power, third octaves as `drum_judge.measure` reads them, in the drop as rendered.

| | 40-63 Hz | 125-315 Hz | 400-630 Hz |
|---|---|---|---|
| released drop bass | -3.1 | -5.7 | -14.9 |
| the line, song 66 / song 99 | -2.3 / -2.2 | -6.2 / -6.0 | -15.9 / -15.3 |
| the line before (top 9 dB under), made G minor drop | -1.5 | -13.4 | -22.3 |

The nine generator families alone (`bass_judge.judge`), against 125-315 within 3 dB and 400-630 not more than 3 dB over:

| family | 125-315 | 400-630 | |
|---|---|---|---|
| 808_long, 808_punch, 808_drill | -4.3, -3.9, -3.1 | -17.0, -13.5, -13.6 | pass |
| sub_club, reese_wide, log_drum, latin_pluck | -6.4, -5.6, -6.1, -5.4 | -21.1, -15.1, -17.5, -18.4 | pass |
| donk, khaleeji | -4.0, -4.3 | -10.0, -10.2 | 5 dB too much at 400-630 |

A pure sub (`bass.sub`, `bass.house`) reads about -15 at 125-315: never alone under a loud beat.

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
