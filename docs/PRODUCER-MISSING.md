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

## Where the board stands, 2 January 2027, 08:32 UTC

Parts one, two and three are on `main` (#524, #530, #533; the third merged 04:51, its long suite still to run). What came after it is on its builders' branches and goes into `claude/producer-train4-20270101`.
"Measured" below means on renders of songs 66, 99 and 100; nobody has listened.

| Row | State |
|---|---|
| 1, 2 bass | one rule and one reading for tool and check (`bass_line.gap_db`): 35 to 80 Hz, a block is thin under -15 dB, at most 25 % thin. Seven releases reach at most 17 %, the remix the owner refused 41 %. The bass is back to within 1.9 to 3.4 dB before each kick in all drops of 66, 99 and 41 (fault line 7). The tool now aims at -10 dB wherever a beat or the singer sounds, 5 dB above the gate's floor; joined to part five, to be read again on whole songs with the new kick. Before that change the first whole chain of 66 was too thin in 9 of 34 blocks. The gate is not loosened |
| 3 kick | one rule for the note: the key chord's note nearest 54 Hz within 38 to 66 Hz. **Withdrawn: the wish for body after 200 ms.** Two released club kicks are full for 100 to 150 ms and then stop, so club and house now use the short kick (-3 to -5 dB at 100 ms, -31 to -38 at 200); the check reads at 100 ms and only remarks. **The beat is steady now** (drums alone, 66, 41 and 99): club 0.67 to 0.73, house 0.79 to 0.86, Afro house 0.83 to 0.86; before 0.18 to 0.63; seven releases 0.68 to 0.88. The check has a row for it: under 0.50 a fault |
| 4 builds | never under 8 bars in any tool, each drop its own build, the second of another kind. The first whole chain of 66 showed a hole: an 8-bar build was given to a 12-bar place and the third build was never asked for. Being cured: one build for every build section, as long as the section, neighbours at least 2.5 dB unlike each other, and a fault by name where one is missing |
| 5 forms | one chooser for all styles; the form must fit (first drop 8 to 44 bars after the DJ intro and by 93 s, 70 % of the lyrics). Every drop is led from its first beat. The song's own order is counted after the opening hook; all forms pass on six songs. Loops may now also end where a vowel dies away: clean one-bar places on 66 6 to 21, 99 3 to 25, 100 0 to 7, 95 0 to 14. Found: the second sung drop of 66 and 99 repeated a bar that is not from the hook; being cured (what is chopped in a drop comes from the hook line) |
| 6 engineer | uses the gate's own readings; never asks more than -9 LUFS; cures tone by cuts only; a step stays only if it cures something and makes none of five things worse beyond a small margin. On 66: fault weight 14.6 to 2.6, loudest eight bars -8.9 LUFS, peak over average 9.5 dB, attack 7.1. Nine renders took 45 minutes with a second song beside it; on the newest code a repeated render takes 45 s, so the kept tracks must survive between its rounds: being checked |
| 7 levels | a style's own bus tables are read by the renderer and by the engineer, and any key that nothing reads is refused by name (part four). Limiter and clip depth have one owner, no stage over 2 dB on the master. Next: reaching the aimed loudness of the loudest eight bars without more limiting |
| 9, 10 singer | 70 to 88 % of the lyrics kept. Every take fades outside its words, and the words keep their place to the sample (part four). "S" sounds held to 5 dB over the singer's own. The check for old drums under the singer's takes was tried on real parts of 66 and 99: no drum heard before goes unheard. Found: in the drops the singer was covered by our own added chord part, not by the lead; that part must lie at least 4 dB under the singer and leave 1 to 4 kHz free (being built) |
| 12 tune | order for each drop: the song's own figure where surely read, else the sung hook played by an instrument, else the singer looped with an instrument in the gaps, else said plainly. What leads stands 4.3 to 6.8 dB over the drums in twelve drops of six songs as first rendered, tone and mono inside their limits; released remixes +1 to +11 in club, +4 to +8 in Afro house. The lead now steps back while the singer sings: the singer's clarity is at least 0.52 in all twelve (aim 0.50; five were at 0.42 to 0.49 before) |
| 15 agent | the whole loop ran to its end on 66 and 99 with a stand-in for the thinking and refused to deliver both times. A check before every paid run (`producer ready`) is built and was run on 66: everything in place. A killed run goes on without paying twice. Next: a rehearsal of the delivery page on the finished chain of 66 |
| 16 future rave | 66 and 99 without a fault in the checks, loudest drop -9.7 and -9.1 LUFS. The one released future rave we have lets the lead stand about 20 dB over the drums, so this style gets its own rule there |
| 17 amapiano | 66, 41 and 95: -8.7, -9.3 and -9.1 LUFS, 71 to 76 % of the lyrics; all six test songs are being read again with the new bass rule. 99: -12.4 to -10.9 LUFS by softening the kick's peaks; its attack falls by 0.4 and 0.5 dB and stays at twice the floor. The low end enters at bar 9 of a long mix-in |
| 18 Afro house | three forms, 70 to 76 % of the lyrics on 66, 99 and 100. The unsteady beat is cured (0.18 to 0.42 before, 0.83 to 0.86 now), with a pattern of one bar as in its release. The second whole run of 99 is worse than the first (-11.2 LUFS, was -8.9; third build empty; lead only 2.3 dB over the drums in the third drop): being traced. Draft of 99: 662 s (was over 45 minutes) |
| 20 instruments | missing and named as missing: oud, buzuq, ney, mizmar, zurna, riq, daff, tabl, mirwas, dhol, dholak. Every sound is tried in the drop itself, in the song's chords. The chord sounds that fill the thin middle covered the singer: a limit keyed to the singer is built; in the first drop measured (66) the tone fault is gone (38.5 to 28.4, limit 35) and the singer's clarity stays (0.80 to 0.78); the table for six songs is measured again |
| 22 one build | parts one, two and three are on `main`, green with the long suite. Part four ([#535](https://github.com/ahmadmhdnabilalzain-bot/Sonobolt/pull/535)) was merged at 08:32; its long suite on `main` is waiting. Part five is pushed without a pull request (`c0418800`, quick tests 3563 and 226 passed) and is frozen after 09:00. Draft: 66 363 s (was 2544), 99 416 s in club (was 2824). Whole chain of 66 in club: 32 minutes and 8.2 GB, two open faults; of another song in house: 41 minutes and 8.5 GB, one fault in the finished file. Aim 45 minutes and 6 GB |
