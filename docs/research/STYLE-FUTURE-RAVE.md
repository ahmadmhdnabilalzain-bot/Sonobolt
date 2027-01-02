# Future rave: what the style file rests on

Style file: `src/djai/lean/producer/styles/future_rave.toml`. Worked example on a made song:
`src/djai/lean/producer/examples/future_rave.json`. Written 1 January 2027. Nobody has listened to any of it.

## The owner's example (the strongest source, S0)
Measured by the lead from two finished files (an original and its remix), not split and not listened to: tempo 126.05 to
126.67 BPM; sung parts of 36 and 34 bars without steady drums over long low notes; builds of 8 and 7 bars that hold a level
of -13.2 to -14.5 dB, strokes only in the last bar (13 to 15); drops of 7 bars, -8.4 dB in every bar, 16 strokes a bar,
50 Hz -5 and 63 Hz -7 dB of the whole, peak over average 8.9 dB, low end mono, wide above 500 Hz, the second brighter and
wider. Full figures: `docs/research/producer/drop-and-melody-lessons.md`. One remix is an example, not a quality mark.

## The example's first drop (S5, the lead; not listened to)
The first reading (from split parts) was withdrawn: the splitter had put the kick's body and part of the bass into "other".
Measured again on sums that do not depend on it: 126.0 BPM, 8 bars (7 and one without lows), then the singer over the bass
alone, narrow (side -8 dB). Kick first, lows second (under 120 Hz everything but the drums -10.1 dB, all over 120 Hz -15.5),
lead third, like any club record. Kick on every beat with its own top above 7 kHz, long (to 3/8 of the beat); the bass fills
the rest and rises 2.5 dB to the next kick, notes mostly 62 to 70 Hz. A bright backbeat, soft on 1; no hats or percussion. A
lead on every sixteenth, pumped 6 to 8 dB in the first quarter of each beat. The last build: music steady at -15, top up 3
dB, width opening -2 to +1 dB, lows thinning only 2 to 3 dB, a soft noise rising to -27.5; the last bar lows cut 10 dB,
width closing to -5, one sung line alone at -21; then the drop, wide and 8 dB louder. One form among others; notes and
sounds here are our own.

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
studio's `build_up` tool, two kinds: `widen_then_alone` (the quiet build the example has: daw-survey's tool kind) and a
doubling snare roll over a running beat. The example script adds to the tool's output what the checker's build rule asks of
it: a third effect (a reverse into the drop), the lows leaving in steps, and a declared hole in the last bar.

## Not settled
Only one record gave a bass figure, a lead rhythm and levels (S5). No new synth sound was needed for this version: `lead.rave`,
`bass.reese`, `stab.saw`, `chords.supersaw` and `rack.kick_festival` were there.
