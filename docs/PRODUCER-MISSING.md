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

## Where the board stands, 2 January 2027, 07:32 UTC

Parts one, two and three are on `main` (#524, #530, #533; the third merged 04:51, its long suite still to run). What came after it is on its builders' branches and goes into `claude/producer-train4-20270101`.
"Measured" below means on renders of songs 66, 99 and 100; nobody has listened.

| Row | State |
|---|---|
| 1, 2 bass | one rule and one reading for tool and check (`bass_line.gap_db`): 35 to 80 Hz, a block is thin under -15 dB, at most 25 % thin. Seven releases reach at most 17 %, the remix the owner refused 41 %. The bass is back to within 1.9 to 3.4 dB before each kick in all drops of 66, 99 and 41 (fault line 7). Still over 25 % in the amapiano versions of 66, 41 and 95 and in reggaeton on 99: in singer-only verses the tool aimed at the gate's own floor; it now has to aim 5 dB higher there. The gate is not loosened |
| 3 kick | one rule for all styles: the key chord's note nearest 54 Hz within 38 to 66 Hz; the body after 200 ms gets a row of its own in the check. How peaky our recorded kicks are (18.4 to 19.2 dB peak over average) is in line with four of five released remixes (17.3 to 20.0; one 9.2): nothing to change there. **The beat was not steady:** the hat line was different on every beat (99 reads 0.27, with one repeating cell 0.59; releases 0.61 to 0.88). The cure is being built into the drum maker, the check gets a row: under 0.50 a fault |
| 4 builds | never under 8 bars in any tool, each drop its own build, the second of another kind. Club builds keep one pitched layer up to the drop's own level and thin it out over the last two bars, as in the owner's examples (part five, "dry") |
| 5 forms | one chooser for all styles; the form must fit (first drop 8 to 44 bars after the DJ intro and by 93 s, 70 % of the lyrics). Every drop is led from its first beat. Three drop ideas in club, house, future rave, reggaeton and Afro house, four forms in amapiano. Loops of the singer are cut only where a word begins and ends; also half a bar and one beat long, laid 3-3-2. 66 has 6 clean one-bar pieces and 27 shorter ones, 99 has 3 and 7, 95 none, 100 next to none: there the drop is played. Songs at half or double time were laid at the wrong count: cured |
| 6 engineer | uses the gate's own readings; never asks more than -9 LUFS; cures tone by cuts only; a step stays only if it cures something and makes none of five things worse beyond a small margin. On 66 from 1377 to 996 s with the same mixes, aim 900 |
| 7 levels | a style's own bus tables are read by the renderer and by the engineer, and any key that nothing reads is refused by name (part four). Limiter and clip depth have one owner, no stage over 2 dB on the master |
| 9, 10 singer | 70 to 77 % of the lyrics kept on 66, 99 and 100. Every take fades outside its words, and the words keep their place to the sample (part four; before, the change could move a take by up to 60 ms, which the delivery's own check caught). "S" sounds held to 5 dB over the singer's own on every track of the singer. On 66 the words are hard to follow where the clap covers them: being cured |
| 12 tune | order for each drop: the song's own figure where surely read, else the sung hook played by an instrument, else the singer looped with an instrument in the gaps, else said plainly. What leads stands 3 to 10 dB over the drums: in twelve drops of five songs 4.4 to 6.8 now as first rendered, tone and mono inside their limits (the deep house lead of 100 is softer on purpose: 4.1) |
| 15 agent | the whole loop ran to its end on 66 and 99 with a stand-in for the thinking and refused to deliver both times (four faults left on 66, two on 99). 66 took 52 minutes and 7.9 GB (aim 6). Next: a killed run goes on without paying twice; then 95 |
| 16 future rave | 66 and 99 without a fault in the checks, loudest drop -9.7 and -9.1 LUFS |
| 17 amapiano | 66, 41 and 95: -8.7, -9.3 and -9.1 LUFS, 71 to 76 % of the lyrics, bass too thin in singer-only parts (row 1, 2). 99: -12.4 to -10.9 LUFS by softening the kick's peaks; its attack falls by 0.4 and 0.5 dB and stays at twice the floor. The low end enters at bar 9 of a long mix-in |
| 18 Afro house | three forms now, 70 to 76 % of the lyrics on 66, 99 and 100. 66: gate without a fault; the unsteady beat was a true fault (0.30), the loose ghost hits a false alarm of the check |
| 20 instruments | missing and named as missing: oud, buzuq, ney, mizmar, zurna, riq, daff, tabl, mirwas, dhol, dholak. Every sound is tried in the drop itself, in the song's chords. Chord sounds against the thin middle in 99's house drops, early figures: the hole shrinks from 20.7, 9.7, 28.8 and 10.9 dB to 6.2, 3.1, 18.4 and 2.6; the third drop is still too thin. On 66 (newest code, two drops) the check's tone fault is gone: 45 to 24, 28 to 18, limit 35 |
| 22 one build | parts one, two and three are on `main` (the third's long suite is running). Part four is [#535](https://github.com/ahmadmhdnabilalzain-bot/Sonobolt/pull/535), in test. Part five is joined locally, its suite green (3532 passed); the newest heads are being added. The draft took 24 to 70 minutes a song, most of it whole-song renders only to try chord sounds; now each drop is tried from a short piece and nothing is rendered after ten minutes: 66 takes 363 s and 2.9 GB instead of 2544 s and 6.8 GB (aim 300 s). Whole remix by the four commands: 80 minutes at last count, aim 45 |
