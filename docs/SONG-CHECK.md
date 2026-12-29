# The DJ checks every finished song, and no order waits for a person (DJAI-658, 660)

28 December 2026. Built: `src/djai/lean/song_check/` with tests on stand-ins. Tried on four made-up songs with a real build and written questions.
**Not wired into the app, not tried on a real song, no paid request sent.** The change of the app below is a plan.

## How it works

1. **One sheet a song** (`sheet.py`). Every bar of the finished MP3 against its own grid (low hits and high hits of the file without its voice, and a beat
   tracker), and the checks the build read on the MP3: tempo, quantizing, intro and entry, loop joins, level, bass. Leftover voice, words and sections, ways in
   and out, and key come from the build, and the sheet says so. Each line has a value, a limit, how it was measured, and one of `ok`, `fault`, `unsure`,
   `not measured`. Only `ok` is a pass.
   **As another DJ program opens it** (`plain.py`, DJAI-662), lines read from the MP3 without our tempo map: the tempo tag against the tempo the low hits keep,
   as drift from start to end; one straight grid from the first strong low hit, with every bar's pattern read against the song's own on it, decoded with and without the encoder's start delay
   (25 ms later, and the grid with it); that first hit against our beat 1; and, against the untouched song, every low drum
   hit after the intro (missing, weaker, doubled) and how much of the song each bar takes (a bar unlike its neighbours was skipped, repeated or squeezed).
2. **The DJ** (`dj.py`) gets the sheet, the 155 pool entries on intros, analysis and finishing, and the repairs the builder can do on this song now. He answers in
   one form: usable or not (the mix may play it), approved or not (without a measured mistake, for the owner), each fault with its line and bar, one repair, what he lacks. An answer that claims to have heard the file, names a line that is
   not there or orders a repair that is not offered is refused.
3. **The loop** (`loop.py`): repair, measure again, ask again. Three rounds at most and US$0.50 a song. A repair that makes it worse is not kept.
   An intro that cannot be made right gives way to the song's own opening. A fault that does not lie in the intro (the way out, beat 1) leaves the file as it is and
   is written down as an open point, for the mix to avoid. Only a file without usable sound is left out. If the DJ does not answer, the measurements decide.
4. **Needs** (`needs.py`): all his needs as one ranked list, counts only, no titles and no words.

What he can order: another passage, a longer loop, a cleaner voice-free passage, a straight shape, more beat, a clearer kick, more or less melody, a level step where a reading asks for
it, a cut note ringing out over the join, a click closed, the whole count half a beat or one, two, three beats later (once, and only while a reading doubts the 1), the phrase line before or after
as the way out, or the song's own opening (`song_repair.py`). Each has a test that it cures a fault made for it and changes nothing else. Bars off the grid are mended by the build itself.
   He can also name bars (`"repair": "lay_bars", "bars": [[62, 66], [41, 41]]`, up to 8 runs, numbers of the file): `lay_bars.py` lays each run again from the untouched song, from its own bar line
   to its own bar line at one speed. It is refused above 2 % of speed, where the lines cannot be found, or where the kicks are no better than before; nothing outside the run changes. The next sheet has a line
   `laid_bars`: done or not and why, speed, wrong kicks before and after, and how far the worst bar inside the run lies from its beats. Shown on a made-up song through the real builder with damage made on purpose
   (15 wrong kicks before, 0 after; healthy bars refused). Limits: up to 1.2 % the pitch moves with the speed; compared by low hits, not by ear; a count moved after the order can shift the told bar by one.
   Every repair starts from the samples of the first build's song at its tempo (`remade.py`), so that bars outside it stay as they were; the kept song goes when the round is over.
   The same words and section answer serve the whole round. For laid bars the intro is built on the song as it was and only the laid bars are put into the file; an intro that itself plays laid bars is made again, and the sheet says so.
   Shown on the made-up song: 0 of the 52 other bars changed.
   `kicks` compares loudness and is nearly deaf to a hit beside a kick: of 20 second hits planted 6 dB under it, 30 to 90 ms late, it named 2 to 11. Two lines stand beside it.
   `low_sixteenths` decides: the low end of file and recording, a sixteenth at a time, at one level for the whole song. It is the hand reading that named the doubled places of three real songs; where nothing was laid
   the two differ by 0.3 dB at most in two bars of each of four real songs, and by 1 to 2 dB on the loudest kicks of a whole clean song. Named from 2 dB, a fault from 4 dB (chosen). The intro is not compared.
   After it a difference is a fault where nothing was laid and where a beat was laid although the song's own drums play (`beat_layer.drums_play`, the engine's own rule: low strokes on two of the four beats, and no more than 24 dB under the song); where the song has no drums of its
   own the laid beat is named without blame. It cannot see a second hit within a kick's own sixteenth.
   `added_hits` (`residue.py`) sees those: it lays the recording under the file, takes it out and names what is left, each find fitted once more for itself. On made-up songs played faster it named hits down to
   14 dB under a kick and none that was not there; its first version was wrong on real songs, so it never says more than unsure until the repaired one was read on them.
   Two questions are asked of the DJ and kept apart: whether the FILE is approved (no fault among its lines), and the WAY OUT of a later mix (`way_out`: chosen or open, bar, voice on or off). Lines under "mix points" never stand
   against the file. With an approved file he may still order another way out; it is taken only if the MP3 stays byte for byte the same.
   Where the singing begins is told by the voice stem when it contradicts the words: a published line is matched where it is heard best, which can be a repeat. If the voice sings at full level for two bars or more
   before the first matched line, `lyric_before_entry` says "voice here, words not matched", names the later line as later, and checks against the recording's own voice whether anything is cut; a part called intro or
   break in which a voice sings is unsure. This is read from a finished build. New builds also look for the opening lines again before the place found (`song_map`). Tested on made-up words and voices only.
   Where the drums cannot time a song (`song_drift` not judged), `notes.py` reads the starts of its bass and melody notes against the sixteenths, 16 bars at a time, each part against its own middle
   (line `notes_timing`: up to 12 ms ok, over 20 ms a fault when both parts say so, else unsure). On 12 made-up drumless songs the largest false reading was 4.5 ms and stretches moved by 10 to 40 ms were found in
   their place within about 3 ms; on one real song moves of 25 and 40 ms were never read as ok (13 to 48 ms), of 15 ms in two of five blocks they were; few of them were faults, for bass and melody seldom both say so. A song beside the grid as a whole is not seen. When neither drums nor notes can time a song, it is never approved, and without
   the DJ it ends as open.
   Where the song lies in its recording comes from the build's own clock (`source_map`, `entry_source_s`), never from a search. A build that kept none is still compared by its sound; if that fits badly
   (under 0.9) the line `kicks` is unsure and says it may be comparing other bars.
   Where no phrase line to the end is free of a voice, `mix_out` says so and offers `leave_voice_off`: the same line, the voice stopped at its last rest before it (within 8 bars). Only the mixer's copy changes, not the MP3.
   A song that jumps to a second tempo (the engine's `tempo_after`): `tempo_grid.py` is the one place that turns bars into seconds. Each stretch is read by its own tempo (bars, kicks, sung lines, laid bars), the
   sheet's line `two_tempos` says "110 BPM until bar 142, from there 127 BPM", the way out is a phrase line at least a bar before the change unless he orders `leave_later`, and the tempo tag is the first tempo.
   `<song>_beats.json` beside the file holds both anchors (bar, second, BPM) for a player; it is new and nothing reads it yet. Tested on a made-up song of 110 and 127 BPM, through the real builder from a song put together
   by hand. The engine finds the change in it since 4b87ee30, with its switch on: 317 low hits of both parts compared, none wrong; at the join it leaves out 0.8 s of the recording. Its two-tempo output is off by default (`DJAI_TWO_TEMPOS=1` turns it on).
   And the tempo counted: `count_at_half` and `count_at_double` count the same sound at half or twice the tempo and make the 8 bars of intro anew (once a song, 50 to 200 BPM; no rule of ours says which is right).
   The sheet's line `count` gives him the tempo used, both others, after how many of our beats kick and clap come round, where they fall in our bar (`pattern.py`), and what 8 bars last in seconds at each.
   At half, the bar lines over which the song's chords and sections change more are kept; where that is not clear, beat 1 is no longer called known. Tried through the real builder on one made-up song.
   Limits: the pattern is the mean of the whole song; the clap band also holds what a guitar or a synth strikes.
   The count itself: `count_place.py` folds the starts of the bass, the chord changes (with and without the bass), sung lines, melody and drums on the sixteenths of our beat, over the song and by 16 bars. The line
   `count_place` is a fault where bass and chords agree on another place in every block, unsure where they are split. The build then moves its first count by itself, if beat 1 carries the chords afterwards and the low
   drum does not clearly hold our beat; by whole beats only where the reading of beat 1 hears harmony and bass on that same beat. The sheet tells the move, and the DJ can undo it or order his own:
   `"repair": "count_shift", "sixteenths": -1` (from -8 to 8). Tried by their folded numbers on six real songs (one moved, five left) and on a made-up song counted beside its beat; the limits are chosen.
   A file whose beat 1 stays open ends as `usable, beat 1 open`: held, not finished.
   `--intro-only` (sheet and round): the file is wanted as the same track with an intro. The ways out, the key, part names after the first verse and the published lyrics are then told as `for a mix only`, neither fault nor hole.
   From one bar on to the end he can order `"repair": "new_phase", "bars": [[41, 41]]`: a recording may be cut so that from there on everything is played a part of a beat beside our count. `new_phase.py` looks for the
   seam within two bars (`two_tempo.seam`), builds the rest as a song of its own on its own beat one and joins it on the bar line. What lies before stays, but for the volume of the whole file (on the made-up song: song bars before the seam alike to 52 dB under their level, intro bars to 39 dB, both through the MP3). It is refused, with the
   reason, where the beat does not move, where the rest runs at another tempo, or with less than eight bars left. The sheet suspects such a place (`new_phase`) where the last eight or more readable bars lie beside
   our beat by the same distance, and never calls it a fault by itself. Up to half a bar of the recording is heard twice or not at all at the seam: `seam_check.py` measures the join (level, spectrum and break against all other bar lines of the song, a sound cut in voice, bass or melody, the drum strokes on both sides), and the line `phase_laid` is ok, a fault with its reasons, or unsure where something could not be read.
   A silence in the intro (`intro_gaps`) is the song's own rest where the untouched song is as quiet at the same place: the sound beside it must be found there. Everything else that is silent stays a fault. A beat of ours laid under that sound can hide it, and the rest then counts as ours.
   A soft first bar of the intro (`intro_steady` fails) can be replaced by the bars four later, the same place in the phrase (`opening_four_later`); the build tries it first by itself.

Sheets of songs already built: `python -m djai.lean.song_check BUILD_FOLDER --out SHEETS_FOLDER` (numbers only; the list of names stays beside the folder and must not be sent).

## The app today (read on main 422f9abc)

- The app renders `djedit`. `DJAI_MIX_STYLE=groove` would switch it; it is off for customers. So the songs this check is for are not in the product yet.
- Nothing under `web/` asks any mind. The written DJ has three doors: the booth's through `claude -p`, the intros' through question files, and `dj_mind` and
  `set_mind` through the listening model's own account. This check uses the one door of `structure/dj_doors.py` (`DJAI_DJ_VIA`, `DJAI_DJ_MODEL`); it is off until a model is named.
- `check_quality` is code only. It is not the only hold: `check_and_finish` has three more.
- A held mix does not wait for ever: after at most 24 hours it is declined by itself, the order fails and the money held on the card is released. Its songs
  are deleted the moment it is held, so nothing can be repaired after that. **Every repair must run before the hold.**

## Plan: what stands in place of the person

Order of remedies for every fault: repair the song, another version of the change, the plainest change, the song's own opening. Releasing the money is the last.

| Where a mix or a song ends today | In its place |
|---|---|
| Critic says reject, or a blocking finding | Read which join or song it names. Song: this loop. Join: the next plainer change (the regular one, then a clean cut on the 1), render again, critic again, three rounds at most, the best round goes out. Still blocking after the plainest change everywhere: the last remedy |
| Critic did not run, or a part of it crashed | Run it once more. Still nothing: the file checks and the sheets decide; the order says "not checked by ear" and goes out if they pass |
| Two voices over each other too long | The guard's own remedies first, then a cut on the 1 at that join: one voice by construction |
| A track plays over two minutes | An earlier hand-over at the last phrase line before the limit; the owner's "no section skipped" stays, the song only leaves sooner |
| A clean version was ordered and is not confirmed | Mute the marked words by the voice stem and check again. Not confirmed after that: the last remedy, for the explicit file is never sent |
| A song without chorus, analysis, key or steady beat | Done on main (DJAI-658): it plays plainly (`play_plain`). Still open: the critic may hold the mix for it, see below |
| A song is refused: unreadable, silent, damaged, false length | Stays refused: that is sound quality. The customer is told which song and why |
| The renderer refuses a song | Done on main: up to four tries, that song plainly, the last try all plain |
| A groove song its build holds is left out (`_screen_held`) | This loop; after it nothing is held |
| Fewer than two songs left, no mix file, too old | As today: the order fails and the money is released |

**Built, off by default: `web/settle.py`** (`DJAI_SETTLE=1` turns it on). One step between the render and the hold, for all four holds:

1. It collects every reason with the song it belongs to: over two minutes, two voices, not proven clean, the checker's verdict.
2. The DJ, by his one door, says which songs play plainly, or that the mix goes as it is. What must be mended (the first three) he cannot wave through. No DJ, a crash, an answer out of
   form or a spent cost cap (`DJAI_SETTLE_CAP_USD`, 0.50): the rule answers, first the named songs, then all.
3. New render, new check. The better mix is kept, the one before is put aside whole, so a worse or failed render costs nothing. Three renders at most; the last is all songs plain with plain fades.
4. A check that does not run is run once more and then holds nothing: the order page says "not checked".
5. A clean order that is not proven clean is made from the songs' parts (`clean_song.py`): published words that were matched and are sure sing; a line with a marked word, a line that is not sure
   and singing outside every line play without the voice; a song whose words are not known well enough plays without it throughout. Songs mainly in Arabic sing as they are (the owner's policy).
   Every song of such a mix plays plainly. The order says how many songs that touched.
6. A song without parts is separated once more. Without parts a normal mix still goes out: whole songs joined by plain fades. In a clean mix that song is left out; with fewer than two left
   the order fails and its money is released at once: the only end without a mix.

The order's record (`job["review"]["settled"]`): every round with its reasons, who decided and why, what was played plainly, the outcome, which render went out, what stayed open, and the
cost. No title and no word. Tested with a stand-in engine, checker and DJ, and twice through the real web job, renderer and checker with three made-up songs (their parts and words given): an order with a forced
"two voices" was mended and sent, and a clean order was made from the parts. That render showed one song keeping its edit, cut from the full voice; now every song of a clean mix plays from
its clean parts, for the mixer's voice guard too. In the mixed MP3 the best match with each song's voice is 0.26 to 0.30, against 0.96 where the voice is there. No real recording has been through it. The list of marked words is
English and provisional.

**What has to change with it:** the texts that promise "a member of our team" (`web/quality.py`, the site, the terms); `review` as a job state (kept only to read old
jobs); the songs are deleted after the last remedy, not at the first hold; an hourly count of orders that end in the last remedy, with an alarm.
**Order of work:** 1. the groove files in the app behind the switch; 2. this loop before `render`; 3. `settle` after the critic (built, off); 4. the texts; 5. the holds go last, when the ends above
are counted on real orders.

**Risks said plainly:** the critic has never been shown to agree with the owner's ear, so a loop that pleases it is not a loop that pleases customers. More rounds
mean more time on the machine: one song took 90 to 300 seconds to build here, next to other work. Without any person, a fault that no check knows goes out.

"Approved" is not his alone: a failed check, a beat 1 that is not settled or an entry nobody could time rule it out in code.

## Tried on four made-up songs (28 December)

Built here with the real builder; beat 1 is known exactly, because the songs were made. The DJ read sheets and heard nothing.

- **His first round: none of the four ready.** Beat 1 not proven on three; on all four the way out is only a counted bar.
- **He was right about one:** the finished file of w07 is half a beat off (matched to its source by its sound: source beat 63.499 where 64 belongs). `bar_check` called
  all its bars right, because a count half a beat off is as steady. On s05 it was `beat_one` that was wrong, and on s02 it could not tell. The first strong low hit placed
  beat 1 rightly on all four. Four songs are no proof of that rule: a pickup or a bass note before the 1 will mislead it.
- **Another program's grid:** every one of the 224 bars could be read, the worst 4 ms off, drift 0 to 4 ms over the song, on all four; two bars moved by 40 ms were named, and only those. A tag wrong by 0.3 BPM showed as 270 to 480 ms of drift.
- **Kicks:** 768 compared, none reported missing, weaker or doubled. Then 52 kicks were spoiled on purpose in each of six ways: missing (26 dB down) 52 found, 7 dB weaker
  52, a second hit after 20 ms 43, after 35 ms 47, after 50 ms 52, after 80 ms 47. No bar was named that had not been spoiled.
- **A fifth song made to sway** (its tempo pulled 4.4 % either way, more than most players do), built by the same engine: not clean. The build flagged bar 54 and its own
  tempo grid; the source comparison named bars 16 and 52 as taking more or less of the song than their neighbours. No bar is more than 20 ms from the song's own pattern on a plain grid.
- **Five real songs** (28 December, read by another session, numbers only) showed that the first form of the plain grid was wrong: it judged each hit by its distance from a beat and
  charged hand drums played beside the beat, 20 to 70 % of the hits. It now compares whole bars. An earlier note of "22 hits up to 61 ms off" on the swaying song came from that form and is withdrawn.
- **His second round, on sheets worded after his remarks:** still none "ready". One (c09) is held by the way out alone, two by beat 1 and the way out, and w07 he now takes for
  wrongly counted, which it is. No repair fitted, so all four end as "open points" and keep their intros. His most frequent blocking needs: a sure place to leave the song (4 of 4), a
  sure beat 1 (3 of 4). The songs were built without the section map, which is where a way out comes from; with it that need may shrink. Not tried.
- **With complete sheets** (deck, key with its margin, sung lines, beat 1 by the engine) a DJ who did not know the truth approved c09, which is clean; called s02 usable but not approved,
  because nothing ruled out half a beat then; and ordered "two beats later" on w07. The real builder rebuilt it, its new sheet had no fault, and he approved it: the first whole round of check, repair,
  check on a built file. No other repair has been ordered on a built file yet.
- **Half a beat without words:** where singing begins after a rest lies on our beats in five right builds (100 %) and half a beat beside them in the build that was half a beat off (100 %). Real singers
  are not so exact; where the drums start on our beat this line only casts a doubt.
- **The count moved on order:** built again with the engine of the same evening, w07 lost its half beat but started two beats late, and the engine's own reading said so without acting. "Count
  from two beats later", ordered through the real builder, put it exactly on the 1 (source beat 64.0 where 64 belongs), and the lines on beat 1 passed. The other new repairs are tested on made faults only.

## What no measurement here can show

- No DJ program was run. Which hit it takes for its first beat, and whether it cuts the start delay, is its own affair; the grid can sit about 25 ms (or 51 ms,
  when the header is played as silence) off a beat 1 stored by another one. A grid the program works out itself moves with the audio.
- The tag is written as a whole number (`groove_export`). That is right only while the file's own tempo is whole; the first line would show it if not.
- A low hit is a kick, a bass note or a hand drum. The kicks of a made intro have no source to be compared with; its loop, gap and click checks stand for them.
- Whether a kick sounds right: its tone, punch and click are not judged. A second hit closer than about 20 ms, or much quieter than the first, can pass.
- All four songs were made on a machine at one whole tempo. **A live recording, a hand-drum rhythm or a real customer's file has not been tried.**

`bars_off` and its neighbours read the song part without the intro (`bar_check.check_song_apart`): its hits, its pattern and the tracker's beats come from the song alone, and the intro is held against the song's pattern.
Before, one bar with the same sound read 36 ms off beside one intro and clean beside another. A song bar that is off by the pattern of the whole song and in place by that of its first or second half is disputed, not a fault.
Shown on made-up drums with three intros: every song bar read the same. The engine's own mending still uses the old reading.

## The listener beside the sheet

`song_check/hearing.py` (DJAI-676): before the DJ is asked about a file, the house's listener (`listen_api`, Qwen) hears it: the whole intro through eight bars after the entry, and in a second request the end of the file and
up to six places: first where our own beat plays under the song, then where the sheet is unsure. Our beat after the entry can be ordered 6 dB softer, twice (`less_beat_after`). Mono sound goes out with one fixed question; no title, no words of the song and no reason why a place is sent. The DJ reads the answer as his block HEARD and may have more bars
listened to before he decides (the look `hear`, below); he may claim to have heard only what stands there (`"heard": [1, 3]`).

A lead is no fault. Each place is measured again: a fault line of the sheet at that place confirms it, or after the entry a sixteenth that differs from the recording by 4 dB or more in the low, middle or high band and by clearly
more than the song's own do. Confirmed after the entry, it becomes the fault line `heard_confirmed`; else it is noted and holds nothing back. Hearing nothing clears no fault. The listener failed its trap test on 28 December 2026
(3 of 8 planted faults named, 4 of 4 clean clips faulted), and the DJ is told so.

Two tries, then the record says `heard: false` and why. Money: `--listen-usd` a song and `--most-listen-usd` over all songs of the folder, kept in `listening.json`; a file once heard is not sent again. It needs `DJAI_LISTENER=qwen`,
`DJAI_QWEN_API_KEY` and `DJAI_QWEN_ENDPOINT`; `--no-listen` leaves it out. Tried with a stand-in listener only: the cost of a real song is not measured.

## The DJ's own looks

`song_check/looks.py` (DJAI-677): before he answers, the DJ may order looks, up to four at a time and three times for a file, within the money limit of the song: `fold` (chord changes, bass, sung lines and low drum by beat of our
bar, over the song and by 16 bars), `returns` (the beat on which the drums come back after a break and the voice after a rest), `hits` (strokes of named bars against our lines), `compare` (named bars against the same bars of
the original in three bands) and `hear`. Where beat 1 is open on the sheet, the first two are made before he is asked: they cost nothing.

Every look says which of our beats its witnesses take for the 1, or that they say nothing. His word on beat 1 is `right`, `wrong` or `open`. The code takes `right` and `wrong` only when he cites two witnesses of different kinds
(chords and bass count as one) that really said so, with at least twice as many kinds for as against among all looks made; with `wrong` the order must be the `count_shift` that puts the count there. A settled word takes a doubt off
the sheet and never a fault. `open` holds the song, with the looks on the record.

From the second turn about the same sheet on, he reads only what is new: lines that passed are named and no longer spelled out, and his last answer stands there in short. In an intro-only round the knowledge on effects, mixer
units, decks, transitions and dance floors is left out (76,500 to 62,100 characters). The knowledge is the same bytes for every song and turn, so that the client can read it from its cache; what that saves is not measured.

Tried on a made-up song counted right and counted two beats beside its 1 on purpose: chords and drum returns named the real 1 both times. Not tried on a real song, and the cost is not measured. The DJ is asked in text, so he gets
no picture of the grid.

## The final run

`tools/ops/final_run.py` builds, measures and judges a list of songs by one engine commit, one song at a time, and can be split over machines:

```
python tools/ops/final_run.py run OUT --songs LIST.txt --share 3/10 --commit <sha> --also 123 --approved 123=<sha256> --most-usd 5
python tools/ops/final_run.py table OUT
python -m djai.lean.cli intros pack OUT/finished --approvals OUT/finished --names intro-inputs.json --out part-03.zip
```

`--share i/n` gives every n-th number of the ordered list from the i-th on: the same list and 1/10 to 10/10 cover it once. A song with a fault on the sheet (`--intro-only`) is recorded and held, never mended there; the
others go to the DJ, whose round may order repairs. It goes on where it stopped, and it refuses another commit, changed files, or a switch that changes a build. What it leaves: `finished` (approved), `held`, `sheets`, and `records`
with numbers only. The listener hears every file the DJ is asked about; `table` names the songs that were judged without being heard. It stops under 6 GB of free disk, at its money limit, when the DJ is silent twice in a row, and when the test song of the machine (`--also`) comes out as other bytes than the owner approved; any other approved song (`--approved`) that does so is held and reported. Exactly the approved bytes are finished by the owner's word, recorded `by` "owner" beside the sheet, without asking the DJ. Two store numbers of one recording are built once: `intros pack --same 130=110` puts the one file in under both names. The song file keeps its original name while it is built,
because the build takes its random seed from it. Tried with stand-ins for the release and the DJ, and once through the real builder on a made-up song without the DJ; not yet with the private release.
