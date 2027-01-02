# Producer part "bass line": board row 1 (1 January 2027, DJAI-713)

Files: `src/djai/lean/producer/bass_line.py`, `tests/test_lean_producer_bass_line.py`, and small additions to `agent.py`.
Implemented and measured; **nothing has been heard**.

## How the others use it
- In a score: `"bass_line": true`, and no bass track of its own (refused). Options: `{"shape": {section: shape},
  "loop": [song bar, song bar after], "gap": bars, "hold": false, "level": false}`.
- Tracks written: **bass line** (`bass.sub`), **bass line top** (overtones from 110 Hz, octaves and fifths only), and under
  notes from C to Eb **bass line under** (a quiet sine an octave below). All duck 9 dB under the kick, back after 0.3 beat.
- **The writer owns the level and the duck** (agreed with hits and devices; the kick chooser only reports). A score should
  give the bass no bus level of its own.
- **Notes** are held to the next stroke or beat; an eighth or less of quiet before a beat counts as a note let go. Only the
  "log" and "afro" strokes keep their own short lengths. After a take ends the song's bass goes on for up to two bars.
- **Builds are the build tool's:** no bass from where a build's own high-pass, level cut or silence takes the lows out
  until the drop (the whole of a build section that says nothing). Without a build, the last bar before a drop is empty.
- A section with a kick, drums or the singer gets a bass; one whose `"why"` says `no bass` gets none.
- The agent's tool `bass_line` (`from`, `to`) shows the line read from those song bars.
- **Cost:** writing a score out takes one measuring render, and a second one where a section moves 4 dB or more.
  The levels are kept by song, line, sections, kick and style (craft's store), so the same line is measured once.

## How the level is found
Per section with a kick, from the rendered parts: the bass is turned until both readings are at least met, and the one
that needs more bass decides (so a room already full is never emptied):
- the 100 ms before a kick under 120 Hz against the section's average (`devices_room`): 3 dB under in a drop, 4.5 elsewhere;
- the low end between the kicks (`gap_db`, the checks' own reading, `gate.SUB_HZ`): 9.5 dB under the whole.

It is not raised past the kick's attack floor (5 dB) or 9 dB of peaks over average; a mix already under a floor as written
is raised only out of the gate's fault (6 dB under before the kick). It is never left more than 10 dB under the kick. A
section without a kick is read whole and turned to -10 where other drums play, and to -14 under a bare voice, never more
bass than -12 there, cutting up to 24 dB. A move of 4 dB or more is rendered again and corrected by what that reads. What was found is in the bass tracks' `"why"`.

**Every 16 beats** (2 January, the lead's order): each stretch in which a beat or the singer sounds, but for the first and
last 8 bars and builds, is read on its own and set right: with a beat raised where thin, under a bare voice raised or cut
to -14 (read two beats at a time there, whatever blows the audio seems to hold). The gate takes which stretches those
are from the same function (`bass_line.heard_blocks`); its limits are unchanged. Where the song's bass leaves 4 bars next
to empty while something plays, the chord's root is held. A section whose `"why"` says `no bass` still gets none.

## Measured, whole songs, with the kick chooser's kick
Scores: 66 the first remix score, 99 the trial score, 100 the amapiano score with its log drum replaced by the line, 41 a
plain club score with one build, on a song not used before. Sounds whose recordings are gone were swapped for stand-ins.
66 and 99 are read on the pushed writer; 100 and 41 before its last two mends (overshoot and the layer below).

| | 66 | 99 | 100 | 41 |
|---|---|---|---|---|
| room before the kick in drops, dB under (gate: 6.5 / 7) | 1.9 to 2.0 | 3.0 to 3.4 | full | 2.9 |
| kick attack, lowest section (floor 5) | 6.5 | 7.6 | 4.0 | 8.2 |
| peaks over average, drops (floor 9) | 9.3 to 9.6 | 8.3 to 8.5 | 10.9 to 11.4 | 10.3 |
| kick + bass against kick alone, mono 40-120 Hz, worst | -0.6 dB | -0.3 dB | -0.9 dB | -0.1 dB |
| voice rubbed by new instruments (fault over 35 %) | 12 % | 11 % | 17 % | 5 % |
| `low_runs`, `kick_bass` | ok | ok | ok | ok |

- Every section with a beat or the singer has bass; build bars have none.
- Song 99 reads 8.55 dB of peaks over average in its drops with the bass left as written: under the floor without it.
- Song 100's sections of kick attack under 5 dB are so as written; less bass raises it.
- Checked on the first three songs' earlier, short-note writer: the drops read 2 to 4 dB under before the kick on 66 and 99.

## Craft's tool-only score of song 66
- Voice clash: 40 % on the train 2 writer, 10 % now. All of the difference was the overtone layer's fifth and seventh
  harmonics. In three of the named bars the notes read agree with the song's own bass part; in bar 55 the line had jumped
  to the chorus loop after a take ended (mended).
- The 63 Hz third stays at -3 dB (releases -22 to -6), and it is the kick: the kick alone reads -3.9, the bass alone -12.5,
  without any bass -4.0. A change of the kick's note or length is needed; moving the bass cannot do it.

## A layer an octave below, for the notes C to Eb (65 to 78 Hz)
Made drop, four bars on C2, C#2, D2, Eb2; the layer ducked like the bass. Releases: -25.6 and -21.4 dB in the 40 Hz third.

| layer | 40 Hz third | under 45 Hz | peaks over average | kick attack | kick's first 50 ms |
|---|---|---|---|---|---|
| none | -31.8 | -30.5 | 9.32 | 8.98 | -9.5 dBFS |
| level -12 | -19.5 | -17.0 | 9.30 | 9.78 | -9.6 |
| level -15 | -22.2 | -19.7 | 9.33 | 9.67 | -9.6 |
| **level -16 (taken)** | -23.1 | -20.6 | 9.33 | 9.61 | -9.5 |

## The bass's overtones and the nine generator families
Released drop bass (`remix-parts.json`, set 1), shares of the part's own power: 125-315 Hz -5.7, 400-630 Hz -14.9; the
line's drop reads about -6 and -21. All nine families pass 125-315 within 3 dB and 400-630 not more than 3 dB over, through
train 3's finish chain for a club bass (donk's knock is cut lower for that).

## The reading of the song's bass
| Song | agrees with a second reader (pYIN), sixteenths both read | note is the chord's root | time |
|---|---|---|---|
| 66 (G minor) | 75 % | 64 % | 2.3 s |
| 99 (D minor) | 88 % | 83 % | 2.9 s |

Most differences are a semitone at the start of a note (slides). The second reader is not a truth; no hand transcription.

## 2 January: speed, 63 Hz, songs 99 and 100

- **Speed (song 66, 148 bars, made tracks kept).** The master is 92 % of a render's time. A render of kick and bass alone
  was no faster than the whole score (106 s against 96 s) and read differently (gaps by up to 1.5 dB, attack by up to
  1.9 dB), so every track stays. The measuring render now masters in two rounds: 85 s to 66 s, drop readings within
  0.1 dB of the full loop (one round: 54 s, up to 0.4 dB off; not taken).
- **63 Hz in the sung drops, on the parts** (train 2 score, kick as written at 58 Hz): -3.2 to -3.8 dB, allowed -6. On
  beats with a bass note from Bb1 to C#2 the bass lies about 2.6 dB under the kick in that third; on other beats 16 dB
  under. The bass giving way there for the whole drop reads -3.8 to -4.2, only 250 ms after each kick -3.6 to -4.0. The
  kick carries it. Nothing was changed in the sound: the gain is small and C2 would lose its fundamental.
- **Song 99:** peaks over average 8.5 dB (bars 65-81) and 8.3 (113-121), floor 9. The kick leads at the bar peaks.
- **Song 100:** kick attack 7.2 dB or more in every section with kicks, on train 4 with the kick at its full length; the
  table above (4.0) is from before.

## 2 January: the -10 aim (04029014)

| | 66 | 41 |
|---|---|---|
| `running_bass` before | pass, 6 of 33 thin | fault, 5 of 16 thin |
| `running_bass` now | pass, 5 of 33 | pass, 3 of 16 |
| what is still thin | 4 in hooks the form marks `no bass`, 1 build | 2 builds, bars 61-64 |

- 41, bars 61-64: the bass plays as in the bars around, but the gate finds one blow in 16 beats of kicks, reads one window
  after it (in a rest) and says -28.7 dB; with the score's kicks it reads -5.0.
- 66, singer-only parts read -3 to -10 dB even at the full 12 dB cut; released sung parts hold -14 to -19.
- With the shorter club kick (hits, bdbf2a9d, not yet joined) 63 Hz in 66's drops reads -4.1 to -4.8 dB.

## 2 January: the kick finder and the bare voice (a5692938)

- **The gate's blow finder** missed kicks: the bass coming back after its duck rises as much as the kick, and blows within
  200 ms were thinned to the bigger before the off-beat ones were dropped. Every blow found before is now kept, and an
  on-beat rise thinned away is taken back where it lifts the level by a quarter (8d23ae8f). Song 41: 311 of 316 score
  kicks (was 200); song 66: 398 of 408 (was 365). The lead's proof: the released remixes hold the same share of thin
  blocks, the refused one is still at fault.
- **Bare voice, song 66:** -11.2 to -14.1 dB read two beats at a time (was -3 to -10). In bars 29-36 the gate reads -7,
  from one stray blow; its rules there are floors only.

## 2 January: songs 95 and 100, tools only, club (train 6, d90f1dfa)

| | 95 | 100 |
|---|---|---|
| gate | `running_bass` fault, 8 of 29 thin | `running_bass` fault, 8 of 30 thin |
| thin bars | 9-16, 37-44, 93-100, 117-124 | 9-16, 37-44, 97-104, 121-128 |
| checks | no fault | no fault |
| loudest 8 bars, peak over average, attack | -10.0 LUFS, 10.5, 8.4 and 8.0 dB | -10.0 LUFS, 10.6, 8.9 and 8.5 dB |
| time, most memory | 26 min, 10.7 GB | 29 min, 8.6 GB |

The thin bars are the form's 16-bar mix-in and mix-out marked `no bass` (only 8 bars may be thin) and the builds. The
cure belongs to the form; `low_runs` passes what the gate fails there.

## Limits
- One note a sixteenth: slides, ornaments and the song's octave are not kept.
- The short reading window puts some notes up to 50 cents low; they still snap to the right note unless at the edge.
- A quarter tone between Eb and E is placed at 80 Hz, just over the range.
- The level step takes the master to answer linearly; on a second render it follows a straight line, once.
- The amapiano log drum is that style's own bass; replacing it with the line was done for this report only.
