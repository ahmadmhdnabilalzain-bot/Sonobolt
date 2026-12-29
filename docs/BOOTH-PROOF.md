# The booth's engine, proven by someone who did not build it, and what is still missing (DJAI-549, 558)

Branch `claude/booth-proof-20261227`, 27 December 2026. `engine.py` was not edited. **Synthetic songs only; nothing heard.**

## Proven against the score (`tests/test_lean_booth_controls.py`, 58 tests)

Parts off and on at their bar line; levels within 0.5 dB (-12 to +6) and ramps half way in dB at half way; each EQ band kills its own
part (30 dB or more) and leaves the others within 0.5 dB, without moving the beat; hp, lp and a sweep; loops of 1 bar, a beat, half
a beat and a 16th, passes alike to -40 dB, no click; reverse; key -3 to +3 within 0.5 % with drums in time; half and double time;
hits within 5 ms through tempo jumps and glides; echo within 2 ms of its beats at 0.55 per repeat; a reverb tail that dies; all
eight effects over by their beat (downlifter starts on it); a scratch's note on the mix beat; true peak under -1 dBTP with four
6 dB boosts. Seven planted faults (20 ms grid error, drifting loop, slow jump, wrong echo feedback, late effect, swapped EQ band,
ignored key) are each caught by the intended assertion.

## Faults and surprises to decide on

| # | What | Measured | Size of a fix (lines, estimate) |
|---|---|---|---:|
| 1 | A key change moves bass, voice and melody against their own drums (the drums are not shifted) | about 1.9 ms a semitone, 4.7 ms at 3 | 10 |
| 2 | Under 2 % the pitch follows the tempo (`stretch.warp` resamples), and the score's writer is not told | 1.5 % at 121.8 on 120: 26 cents | 5 |
| 3 | "-60 is off" is -60 dB, not silence, unless every point of a part is -60 | from the code | 5 |
| 4 | A first-sound reading of a stretched few-millisecond click is early by up to 10 ms; on kicks within 2 ms | test signals | none |

## Should the stretched audio be shifted by the steady offset?

Yes for the fixed part, **on everything that goes through Rubber Band, not the drums alone** (drums only would put them out of step
with their own bass), and only above 2 % (below, it resamples). The offset is `31.4 ms x (1 - 1/tempo ratio)` for tempo and the
mirror of it for key. p95 of the hit error before and after that shift, at 6 %:

| material | slower | faster |
|---|---|---|
| kick | 2.2 -> 0.2 | 2.0 -> 0.2 |
| hats | 2.2 -> 0.2 | 5.5 -> 3.7 |
| dense toms | 3.7 -> 1.7 | 4.8 -> 3.0 |
| kick over a ringing 808 | 5.7 -> 3.6 | 4.8 -> 3.0 |

On your real songs the offset was 1.7 to 4 ms at 5 %; this shift takes about 1.5 of it, leaving 0.2 to 2.5. **It does not fix the
songs at 8 ms and more**: that is scatter. I would not correct each song by its own measured number; the meter's reading on ringing
or dense material is itself loose by several ms. Not measured on real songs by me.

## Gap list against his wishes (`docs/AGENT-TOOLS-ASKED-20261227.md`)

**He now has:** order and placement of every song, entry and exit (bar fractions), loops, levels of each part with moves, overlap,
bass handover (fixed at 150 Hz), EQ, filters, echo, reverb, reverse, key, half and double time, tempo plan, effects, scratches,
per-bar levels, voice beats and chord estimate (`sheet`), rendering a few bars with a run-up, refusals in words.

**Blocking the showcase mix (nothing outside `booth/` calls it):**

| Missing | Size |
|---|---:|
| a step that makes the song folders `song.load` reads (`song.json`, arrays) from a built song | 60 |
| a command that reads a score, renders, writes the file (MP3) and runs `check.check_mix` on it | 80 |
| `sheet` given to him, and `check_mix`'s findings handed back to him | 40 |

**Still missing against priority 1:**

| Wish | State | Size |
|---|---|---:|
| an answer back per move: asked, did, differs, measured (BOOTH-INTERFACE) | only scratches have it | 150 |
| set beat 1, metre, pin beats | no control; 4 beats a bar only | 60, other metres 200 |
| polarity | missing (nudge is possible by bar fractions) | 10 |
| crossfade shape and length of a cut, curve shapes of moves | fixed 4 ms; straight lines in dB | 40 |
| voice map with words and ms | beats only | 60 |
| ears on any passage | renders, but no listening call in the booth | 80 |
| energy 1 to 5 across songs; section sureness | bar loudness and section names only | 50 |
| bass handover frequency; mix loudness target | fixed 150 Hz; per-song trim only | 20 |

**Priorities 2 and 3:** missing: drum layer with the song's swing (`beat_layer` exists, not wired, 60), a sound or fill lifted from
the song as one hit (20: a short play does most of it), ducking (40), roll and gate as one control (loops give the roll; gate 30),
record stop and spinback (closed), straighten a drifting song (done when the song is prepared, not in the booth), mono check of the
bottom (10), rhythm family, tuning and notes that clash (computed elsewhere, not on the sheet, 60), stem quality on the sheet (30),
compare two versions at matched loudness (30).

Sizes include tests and are estimates from similar pieces here, not measured.
