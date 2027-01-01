# Future rave: what the style file rests on

Style file: `src/djai/lean/producer/styles/future_rave.toml`. Worked example on a made song:
`src/djai/lean/producer/examples/future_rave.json`. Written 1 January 2027. Nobody has listened to any of it.

## The owner's example (the strongest source, S0)
Measured by the lead from two finished files (an original and its remix), not split and not listened to: tempo 126.05 to
126.67 BPM; sung parts of 36 and 34 bars without steady drums over long low notes; builds of 8 and 7 bars that hold a level
of -13.2 to -14.5 dB, strokes only in the last bar (13 to 15); drops of 7 bars, -8.4 dB in every bar, 16 strokes a bar,
50 Hz -5 and 63 Hz -7 dB of the whole, peak over average 8.9 dB, low end mono, wide above 500 Hz, the second brighter and
wider. Full figures: `docs/research/producer/drop-and-melody-lessons.md`. One remix is an example, not a quality mark.

## Public pages (search-result excerpts only; the session could not open them)
- [Melodigging: Future Rave](https://www.melodigging.com/genre/future-rave): 126 to 130 BPM, minor keys, saturated
  supersaws, reese or rolling basses, offbeat stabs, cinematic builds, a steady kick with tight sub, rolling eighths or
  syncopated sixteenths in the bass.
- [Wikipedia: Future rave](https://en.wikipedia.org/wiki/Future_rave): from big room, trance, techno, tech house and
  progressive house; a slight shift in syncopation.
- A breakdown page on musicore.co: plucked saw bass with saturation; a drop that starts with the kick alone and adds drums in
  its second half; downlifter and crash on the one.
- [Sonic Academy, "Rave Stab"](https://www.sonicacademy.com/courses/tech-tips-volume-77-with-protoculture/tutorial-767-rave-stab):
  a stab whose tone is opened by one control.

## Our judgement, marked in the file
Drum and bass patterns, octave jumps in the lead, arrangements with DJ ends and longer drops (the owner asks for more
energy than the example's 14 drop bars of 103), balance, ducking, sends, width, loudness.

## Loudness and builds (the lead's rules of 1 January 2027)
Loudness gives way, not the hits: drops keep 9 dB or more of peak over average and the drums' attack loses 1 dB at most
against the unlimited mix. On song 66 that puts the master at -11 LUFS (-10 lost 2.1 dB of attack, -12 lost 1.0 dB with the
first, thinner balance), with the bass and stabs up and the clap down. The worked example takes both builds from the
studio's `build_up` tool, two kinds (the song's riff through an opening filter, then a doubling snare roll). The tool keeps
the beat running while its lows leave, which the owner's example does not (near silence until a roll in the last bar): where
an ear prefers the example's held build, take the style's "build: quiet" and "build: last bar roll" patterns instead.

## Not settled
No source gave a bass figure, a lead rhythm or mixing levels of the style. The lead is splitting the example's first drop;
kick, bass rhythm and lead are to be revised from it. No new synth sound was needed for this version: `lead.rave`,
`bass.reese`, `stab.saw`, `chords.supersaw` and `rack.kick_festival` were there.
