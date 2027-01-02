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

## Where the board stands, 2 January 2027, 04:32 UTC

Parts one and two are on `main` (#524, #530), part three is open as #533. What came after it is on its builders' branches and goes into `claude/producer-train4-20270101`.
"Measured" below means on renders of songs 66, 99 and 100; nobody has listened.

| Row | State |
|---|---|
| 1, 2 bass | one rule for tool and check: 35 to 80 Hz, a block is thin under -15 dB, at most 25 % thin. Seven releases reach at most 17 %, the remix the owner refused 41 %. Four-song table with the new writer being made |
| 3 kick | one rule for all styles: the key chord's note nearest 54 Hz within 38 to 66 Hz. Drum sets differ on 6 of 6 songs in all 6 styles. Kick and bass sharing 63 Hz is being measured on four songs |
| 4 builds | never under 8 bars, each drop its own build, the second of another kind; gate and checks get one reading from the released drops; what the tool offers is judged in the real mix, not in a sketch |
| 5 forms | one chooser for all styles: the form must fit (first drop 8 to 44 bars after the DJ intro and by 93 s, 70 % of the lyrics), and the drop idea follows from the song. Every style now drafts without anybody naming a form. Naming the styles that suit took over 7 minutes, now 0.08 s, not pushed yet. One form kept only 29 % of 66's singing: sent back, a form under 70 % may not be offered |
| 6 engineer | never asks more than -9 LUFS; cures tone by cuts only; makes room for the kick's attack at 2 to 5 kHz; may not undo a style's own balance. 100 meets all marks but mono; 99 lacks 0.07 dB; on 66 every cure for the tone still costs the attack. Its stage is killed at 9.5 GB on 99: memory is the open point |
| 7 levels | open: the studio must read a style's own bus tables (`[drum_bus]`), which nothing reads today |
| 9, 10 singer | 74 to 81 % of the lyrics kept on 66, 99 and 100, nine of ten first syllables within 8 ms, no jump over 3 dB. The singer is now read as it comes out of the whole chain; limits taken from five released remixes |
| 12 tune | new order for each drop: the song's own figure where surely read, else the sung hook played by an instrument, else the singer looped with an instrument in the gaps, else said plainly. Written and tested (`7dc7a5fa`); from which certainty the sung notes may be trusted is being measured on six songs. What leads stands 3 to 10 dB over the drums |
| 15 agent | reads its plan and the takes back before the first render; 99 reached 12.4 GB and was killed (aim 6 GB): each heavy step gets a process of its own |
| 16 future rave | 0 faults on 66 and 99, 1 on 100; against two released ones its lead is 7 dB too loud and its drums 5 dB too quiet: own drum rows pushed, balance being set |
| 17 amapiano | 0 faults on 66, 99 and 100 within the clip limit; 41, 95 and 123 without hand values are next |
| 18 Afro house | drafts 66 in 293 s (over 27 minutes before); table of three songs running |
| 20 instruments | missing and named as missing: oud, buzuq, ney, mizmar, zurna, riq, daff, tabl, mirwas, dhol, dholak |
| 22 one build | part two finished (green on `main`, long suite included, 04:20); part three in its last test as #533; part four being joined on `claude/producer-train4-20270101` |
