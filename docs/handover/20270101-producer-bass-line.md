# Producer part "bass line": board row 1 (1 January 2027, DJAI-713)

Files: `src/djai/lean/producer/bass_line.py`, `tests/test_lean_producer_bass_line.py`, and small additions to `agent.py`.
Implemented and measured; **nothing has been heard**.

## How the others use it
- In a score: `"bass_line": true`, and no bass track of its own (refused). Options: `{"shape": {section name: shape},
  "loop": [song bar, song bar after], "gap": bars, "level": false}`.
- `bass_line.written_out(score, material)` returns the score with two tracks: **bass line** (`bass.sub`, +1 dB) and
  **bass line top** (`bass.sub_club` without its sub, from 110 Hz, octaves and fifths only), role bass, ducked 9 dB by the
  kick and back after 0.3 of a beat. The top is cut off at 450 Hz (house 400; afro_house 300 and 6 dB under).
  No note list of a song goes into the repository: the score holds only `"bass_line"`.
- **The level is the tool's own.** One measuring render a score (about as long as playing it), then a level move per
  section on both tracks; their `"why"` says what was set and from which reading. Where the bass is most of a sparse mix,
  the level is solved from the rendered parts, not assumed to move with the reading.
- The last bar before a drop has no bass (`"gap"`, 0 to 4). A section with a kick, drums or the singer gets a bass; one
  whose `"why"` says `no bass` gets none, and a check should accept that and nothing else.
- The agent's tool `bass_line` (`from`, `to`) shows the line read from those song bars.
- `python -m djai.lean.producer.bass_line measure BOOTH_FOLDER SCORE.json` prints each section's low end and what was set.

## The one measurement
`bass_line.between_kicks(score, rendered)`: 35 to 62 Hz of the mastered mix in the gaps from **half a beat** after each
kick to the next, each gap read on its own (Hann window), against the mean power of the whole section, kicks and all.
A section without a kick is read whole, two beats at a time. Released remixes, read the same way: 9 to 10 dB under in
drops. `checks._between_kicks` still starts a third of a beat after the kick: it should call this function instead.

| Where | aim |
|---|---|
| section with a kick | -9.5 |
| other drums, no kick | -10 |
| the singer alone | -15 |

## Measured on three songs, whole, with the kick chooser's kick in the beat
Read on train 3 (`61b4c3f9`). Scores: 66 the first remix score, 99 the trial score, 100 the amapiano score with its log drum
replaced by the line. For this reading only, four sounds whose recordings are gone were swapped for their named stand-ins
(nay rack, violin rack, riq, oud).

| | 66 | 99 | 100 |
|---|---|---|---|
| sections with a kick, dB under between the kicks | 9.5 to 9.7 | 8.9 to 9.4 | 9.6 to 10.3 |
| sections without bass | none | none | none |
| 100 ms before a drop kick, under the drop's average (at most 6.5) | 5.4 dB | 4.7 dB | 0.7 dB |
| bass at the kick in a drop, under its level between | 24 dB | 23 dB | 6 to 7 dB |
| bass back after (aim: half a beat, an eighth note) | 0.28 beat | 0.29 beat | 0.2 beat |
| kick + bass against kick alone, mono 40 to 120 Hz, worst kick | -0.5 dB | -0.2 dB | 0.0 dB |
| low end 40 to 120 Hz in a drop, on the beat / between | -10 / -18 dBFS | -8 / -17 dBFS | -19 / -23 dBFS |
| voice rubbed by new instruments (fault over 35 %) | 11 % | 10 % | 17 % |
| checks `low_runs`, `kick_bass`, `kick_phase` | ok | ok | ok |

The 23 dB in 66 and 99 is the duck and the drop's rhythm together: it leaves the first sixteenth of a beat empty.
The only stretch without bass in all three is the last bar before each drop. Before the level step, sections with a kick
read 9.0 to 11.3 (66), 5.7 to 8.4 (99) and 3.7 to 6.5 (100) dB under (read on train 2). The intro and outro of 100 end at
10.3, 0.3 past the aim of 2 dB inside the limit of 12.

## The bass's overtones, beside the released drop bass (`remix-parts.json`, set 1)
Shares of the bass part's own power, third octaves as `drum_judge.measure` reads them. Released: 40-63 Hz -3.1,
125-315 Hz -5.7, 400-630 Hz -14.9. The line's drop reads -2.4, -6.0 and -21.3 on song 66 and -2.1, -5.9 and -22.3 on
song 99: the body matches; above 400 Hz it is 6 to 7 dB quieter than the released one, the price of leaving out the fifth
and seventh harmonics.

The nine generator families alone, against 125-315 within 3 dB and 400-630 not more than 3 dB over: all nine pass
(donk -3.8 and -12.0, khaleeji -2.9 and -20.8 after their cure). A pure sub reads about -15 at 125-315: never alone under
a loud beat.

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
- The level step's render is one more full render per new score.
- A sung verse without drums may stop at the largest turn down (12 dB) short of its aim; it stays well inside the floor.
- The amapiano log drum is that style's own bass; replacing it with the line was done for this report only.
