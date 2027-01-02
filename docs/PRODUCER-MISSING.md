# The producer: what is still missing, who builds it, and when it counts as finished

1 January 2027 (DJAI-711 to DJAI-713). The owner: build the missing parts first, merge them, then make the next remix.
No remix goes to the owner before this board is done and on `main`. One row, one builder. A row is finished when its proof
is a passing test **and** it is in the join. "Finished" does not mean "sounds good": that is the owner's word.

**Quality is judged by standards, not by one remix** (DJAI-712): published mixing and mastering practice
(`docs/research/PRODUCTION-CRAFT.md`) and the middle and range over all released tracks measured so far. Where a single
remix and the standard disagree, the standard wins. Forms may be taken from a remix the owner likes.

## What the owner heard in the first full-length remix, and the cause that was measured

| He said | Measured cause |
|---|---|
| the kick sounds a bit off | tuned to 49 Hz although 58 Hz (also a note of the key's chord) was there; share of 2 to 6 kHz -42 dB, so no audible click (released kick: -23 to -25); body 10 dB down after 200 ms (released: 1) |
| the build-up is short, dry, without effects | 4 bars; the beat stopped at once; level fell 2 to 4 dB under the released builds; nothing but a clap roll and one noise riser |
| the first build must differ from the second | the same function was called twice |
| almost no low bass through the song | the bass line started at 65 Hz and its key note lay at 98 Hz; under 62 Hz and between the kicks the mix was 15 to 17 dB under its whole (a released one: 9 to 10); four sections had no bass at all |
| not properly mixed or mastered | one-off chains by hand; 120 to 300 Hz 3 to 6 dB short between the kicks; section levels fought the limiter; no engineer's pass against standards |

## The board

| # | Part | Builder | Finished when |
|---|---|---|---|
| 1 | **Bass line tool**: the song's own bass, each note placed so that its lowest partial lies between 41 and 78 Hz, held long enough to be felt, rests kept; harmonics at 100 to 300 Hz for small speakers | bass | tests in 12 keys; on songs 66 and 99, 35 to 62 Hz between the kicks is at most 12 dB under the whole in every section with a beat |
| 2 | **Low end runs through**: check that every section with a beat or the singer has bass, unless the score gives a reason | checks | the first full-length remix's pattern (bass an octave high, four sections empty) is a fault |
| 3 | **Kick chooser** (steps 19, 27): root, fifth or third of the key between 50 and 65 Hz, click and body measured, phase lined up with the bass note | hits | 12 keys by 5 styles; a kick without click or with a note outside the chord is a fault in words |
| 4 | **Build-ups**: at least eight kinds, 4, 8 or 16 bars; the running beat loses its lows step by step; rolls that double; noise and pitched risers, reverse hits, falling sweeps, throws and a room that grows; a hole of half a bar to a bar; landing impact | daw-survey | each kind rendered on song 66; level stays within 3 dB until the hole; a score with two equal builds is refused |
| 5 | **Forms**: whole-song plans as data, from the measured examples (first of all the remix of 66 he likes), with DJ and radio lengths, mix-in and mix-out made, not only checked (step 34) | style-club | the producer picks and adapts a form; 70 % of the lyrics kept; no section without a job |
| 6 | **Mix and master engineer** wired to standards: per part, per section, per master; a trouble found leads to a move, then it is measured again | production | on three songs: third octaves within 3 dB of the releases' range, peak over average at least 9 dB in the drop, limiter at most 5 dB, true peak at most -1 dBTP, low end mono, nothing masked under the singer |
| 7 | **Section levels before the master**, loudness asked of the drop, clip depth in the score, a style's sends and ducks reach the sound | render | the verses' peak over average stays within 1 dB of the unmastered mix |
| 8 | **Missing devices**: gate, resonance finder and tamer, width by band and mid/side on the master, dynamic EQ keyed from another track, filters that move over a whole bus | devices | each null-tested when neutral and proved on a made fault |
| 9 | **Singer**: breaths and pops, proven de-essing, stray notes (never ornaments), cuts only at a breath (steps 12 to 14) | voice | tests on made faults and on three songs |
| 10 | **Vocal loops and chops** for drops and builds: picks the best line, offers several shapes, keeps key and swing | voice | three songs, several candidates each, none cut inside a word unless asked |
| 11 | **Reading a song from zero** (steps 3, 5, 6, 40): splits it if needed, tempo drift, emotional peak, energy dips, hook with its certainty | material | one command from a bare recording to a complete folder |
| 12 | **The tune's taste**: own recorded hook first, fitting real instrument under it, three or more candidates, chosen by the producer's written reasons and the measured checks | ears, agent | the delivery says "taste: not judged". The first wish, that the listening model lets the refused demos lose, failed in five tests on 1 January 2027 (see HANDOVER, Latest results); the owner's ear decides until a judge passes on songs it has not seen |
| 13 | **Versions** (step 49): extended, radio, instrumental, a cappella, with MIDI and before/after parts | ears | one run writes all, lengths and silence checked |
| 14 | **Checks for steps** 15, 16, 18, 31, 32, 33, 43, 44 | checks | each catches a made fault |
| 15 | **The agent uses all of it**: engineer, forms, builds, bass and kick tools; the whole pool reachable, not 60 entries; asks a person only where the steps say so | agent | dry run on song 66 passes with no paid call; brief within its size |
| 16 | **Future rave style** (example set 6) | style-reggaeton | rendered on two songs, checker green |
| 17 | **Gulf, Egyptian and Indian rhythms** chosen by song and style, not only present in a module | style-amapiano | three songs, each with a reason |
| 18 | **Afro house** set by example set 5 | style-afro | form, tone and low end inside the example's range |
| 19 | **Keys and brass** that answer velocity and do not overload | style-house | yardstick green |
| 20 | **Instruments**: softer default tone, ornaments; oud, ney, zurna, riq only from sources we can fetch ourselves (DJAI-715) | instruments | yardstick green; missing ones named, never faked |
| 21 | **Synth sounds** by the same yardstick, one octave rule (a sound sounds the note it is given) | synth | every sound's pitch tested |
| 22 | **One build** of all of it, green, merged to `main` | join | full suite 0 red, CI green on `main` |

## Where the board stands, 2 January 2027, 06:32 UTC

Parts one, two and three are on `main` (#524, #530, #533; the third merged 04:51, its long suite still to run). What came after it is on its builders' branches and goes into `claude/producer-train4-20270101`.
"Measured" below means on renders of songs 66, 99 and 100; nobody has listened.

| Row | State |
|---|---|
| 1, 2 bass | one rule and one reading for tool and check (`bass_line.gap_db`): 35 to 80 Hz, a block is thin under -15 dB, at most 25 % thin. Seven releases reach at most 17 %, the remix the owner refused 41 %. Part five: the bass is back to within 1.9 to 3.4 dB before each kick in all drops of 66, 99 and 41 (fault line 7), and every section with a beat or the singer has bass |
| 3 kick | one rule for all styles: the key chord's note nearest 54 Hz within 38 to 66 Hz. A shorter tail was tried against 63 Hz and taken out again: the body was 29 to 37 dB down after 200 ms (5 before, about 1 on a released kick), the measured cause of "a bit off". The check had passed it and gets a row for the body. 63 Hz is now being cured by level and by the bass giving way |
| 4 builds | never under 8 bars in any tool, each drop its own build, the second of another kind. Measured on the owner's examples: club builds keep one pitched layer up to the drop's own level and thin it out over the last two bars; our rule had forbidden that, part five wants it ("dry") |
| 5 forms | one chooser for all styles: the form must fit (first drop 8 to 44 bars after the DJ intro and by 93 s, 70 % of the lyrics), and the drop idea follows from the song. New: a form that opens on the hook, first drop after 46 s, keeps 72, 77 and 70 % on 66, 99 and 100. The Afro form keeps 73.8, 72.9 and 71.9 %. Every drop is led from its first beat, tested over every form. A loop that cuts a word is not allowed in any form (part five) |
| 6 engineer | uses the gate's own readings; never asks more than -9 LUFS; cures tone by cuts only. New rule: a step stays only if it cures something and makes none of attack, peaks, loudness, clarity of the words or the step into the drop worse beyond a small margin (on 100 it had cost 1.2 dB of attack). A lead that is too quiet is never cured by taking things away: louder once more, another instrument, the looped singer, else no delivery |
| 7 levels | a style's own bus tables (`[drum_bus]` and its like) are read by the renderer and by the engineer, and any key that nothing reads is refused by name (part four). Limiter and clip depth have one owner, no stage over 2 dB on the master |
| 9, 10 singer | 72 to 77 % of the lyrics kept on 66, 99 and 100. On 66 the words are hard to follow where the clap covers them (42 % of the loss in build 2, 67 % in the drop): two cures are being measured. Every take fades outside its words; that change can move a take by up to 60 ms, was caught by the delivery's own check and is being mended before part four goes in. "S" sounds held to 5 dB over the singer's own |
| 12 tune | order for each drop: the song's own figure where surely read, else the sung hook played by an instrument, else the singer looped with an instrument in the gaps, else said plainly. The line that all choruses agree on is written: it opens 41 (16 notes, 93 %); 95, 99, 100 and 123 stay under the bar of 90 %, 66 has no return. What leads stands 3 to 10 dB over the drums |
| 15 agent | the whole loop ran to its end on 99 (49 minutes, stand-in for the thinking), kept two faults and refused to deliver. 66 runs now with the cures for a quiet lead, 7.9 GB in its largest step so far (aim 6) |
| 16 future rave | the clap and snare at -2.5 dB each are rendered: drums -21.6 dB against the whole from 500 Hz to 4 kHz (a released one -22). Every style asks -9 LUFS now |
| 17 amapiano | 99 by the tools alone: gate without a fault, but -12.5 LUFS; cause: the kick's peaks, softening the kick alone gives -10.9. 100: the low end was missing in 7 of 27 blocks, it now enters at bar 9 of a long mix-in. 66 and 41 running; 95 and 123 next |
| 18 Afro house | 66 by the tools alone: gate without a fault, two faults in the checks (ghost hits more than 25 ms off, a pulse less steady than the song's), 72 % of the lyrics, -10.1 LUFS, attack 5.5 and 7.8 dB. 99 runs again with the form that keeps 72.9 % |
| 20 instruments | missing and named as missing: oud, buzuq, ney, mizmar, zurna, riq, daff, tabl, mirwas, dhol, dholak |
| 22 one build | parts one, two and three are on `main` (the third's long suite is running). Part four is closed (`fffc8f0d`): 3,385 passed, 27 red with one cause, being mended; then one push. Part five is being joined locally. Whole remix by the four commands: 66 in 80 minutes, aim 45 |
