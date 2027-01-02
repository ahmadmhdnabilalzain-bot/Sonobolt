# Producer: the delivery of a remix (DJAI-700, 1 January 2027)

Branch `claude/producer-ears-20270101` (on top of the lead's `producer-join`). Code
`src/djai/lean/producer/delivery.py`, tests `tests/test_lean_producer_delivery.py`.

**State: implemented, tested, run on one real song. Not merged, not heard by anyone.**

    PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.delivery RUN_FOLDER SONG_FOLDER

The second argument may be left out when `run.json` holds the song folder's path as `"folder"` (asked of the agent's
builder). In code: `delivery.make(run, song_folder) -> {"ok", "folder", "why", "checks"}`.

## What `RUN_FOLDER/delivery/` holds

| File | What |
| --- | --- |
| `1_remix.mp3` | the remix |
| `2_singer_over_new_beat.mp3` | the singer and the new drums: 8 bars of a verse and 8 of the chorus where the form allows it, else up to 16 bars of one stretch |
| `3_melody_before.mp3`, `3_melody_after.mp3` | the hook: a whole line of it as the song has it (at least 4 bars), and 8 bars of the strongest drop where it is played, by an instrument or by the singer's own loop (see "The tune in the drop"). A remix without a drop section: the melody on the new instrument or the recorded lead, as before |
| `4_melody.mid`, `4_new_parts.mid` (`4_singer_line.mid`) | the melody shown; every new part; the singer's line when the melody shown is the instrument's. Tempo and key inside, quarter tones as pitch bend |
| `5_key_and_tempo.txt` | key and tempo before and after, **read from the two recordings**, and which line "the melody" is |
| `6_voice|drums|bass|melody_before|after.mp3` | every part at the same place of the song (an "after" is missing where the remix has nothing there) |
| `7_extended|radio|instrumental|a_cappella.mp3` | the versions (board row 13), from `render_versions`; the radio edit is cut from the mix; no instrumental or a cappella without a singer |
| `page.html` | **the one thing the owner opens** (`owner_page.py`): the whole remix (256 kbps for songs up to about 5.5 minutes) with buttons to the builds, drops, break and mix-out; the singer over the new beat; the melody as notes (piano roll) with a play button and its MIDI, the original above the remix; who has the tune in each drop (a drop without it is named); key, tempo and the singer's words kept. Under 16 MB |
| `page_instrumental.html` | the instrumental as a second small page, sent with the first |
| `delivery.json` | the checks and figures |

Before and after clips are brought to one level. "Before" is the song's own stem, untouched. "After" is the new track as it
goes into the mix, before the buses and the master.

## Rehearsal of the whole delivery (store 66, the owner's song 21; 1 January)

Train 2 at 824e9d2b with this branch, craft's newest tool-only score (`tool-only-66-train2.json`), all checks passed. Nobody
has listened. The page picture of this run was replaced by the later one below.

**Score to finished folder: about 9 minutes** on this machine (CPU, no kept tracks): the remix 193 s, the delivery 342 s
(run again 2 January, with train 3 as of `cf9a5114` merged in). The slowest step is the versions, 213 s (the extended mix and
two stems); the one render that every excerpt is cut from about 30 s; MP3 35 s; tempo 19 s; page 15 s.

Two things make that time, both **measured** on this run and tested:

* the run's own render is handed on to the versions when the run kept it and its mix is the delivered remix byte for byte
  (`handed_on`), so the whole mix is not rendered twice;
* every excerpt is cut from **one** render of the remix. A render of a stretch renders the whole song and cuts it
  (`render.render`, `bars=`): with train 3's master an 8-bar stretch took about 2 minutes, and six of them made the delivery
  899 s. The test compares every MP3 in the folder with and without the hand-over, byte for byte.

**Sizes.** Page 15.2 MB (remix 192 kbps, instrumental 96 kbps inside it). Every player loaded in a browser at phone size;
not tried on a telephone. In the folder: `1_remix.mp3` 11.4 MB at 320 kbps (4:44); `7_instrumental`, `7_a_cappella` 6.8 MB;
`7_extended` 8.3 MB (5:46); `7_radio` 6.5 MB (4:29); `2_singer_over_new_beat` (0.6 MB), `3_melody_before`, `3_melody_after`
and eight `6_*` before/after parts, each under 0.4 MB; `4_melody.mid`, `4_singer_line.mid`, `4_new_parts.mid`;
`5_key_and_tempo.txt`; `delivery.json`.

On this song the singer over the new beat is **14 bars**, not 16: no longer stretch of one take lies over the drums. The page
says so. The page cannot name the song's own instrument (nothing here reads instrument names), so it says "the song's own
instrument".

**Proven on sound:** the singer-over-beat file holds 32 kicks in 32 beats, one every 0.480 s, 94 % within 15 ms of one grid.

**The low thumps in the a cappella** (68 read this time, at 25 dB under the mix's kick; heuristic sorting): 32 are onsets of
the singer's words, 35 the low end of the singer's own held notes, and **1 is unclear** (remix bar 18.9, song bar 7.9, 13.4 s
into the song). First reported here as drum left in the vocal stem; **that does not hold**. Measured again on a fresh build:
below 150 Hz the vocal and drum stems share a quiet sound there (likeness 0.86 at no lag, 13.30 to 13.45 s, voice -40 dB,
drums -47 dB), but it is not shaped like the song's kicks (0.15 to 0.27, where its loud kicks match each other 0.64 to 0.97)
and the next real drum blow starts about 0.1 s later. Which part it belongs to is not known. Nothing was changed.

## Rehearsal on a house remix (store 99, 2 January)

Train 3 at `ef645745` with this branch, house's proof score (`docs/proof/producer-house-s99/score.json`). **Measured; nobody
has listened.** No current song 99 house score gives the tune to a new instrument (they lead the drop with the recording), so
it was run twice: as it is, and **a copy edited for this test**, where the recorded hook is replaced by a qanun playing the
song's returning figure.

| | as it is (recording reused) | edited (qanun) |
| --- | --- | --- |
| All checks | pass | pass, after the fix below |
| Page | 14.3 MB, remix 224 kbps | 14.3 MB, remix 224 kbps |
| Delivery (remix already made) | 739 s | 638 s, of it versions 492 s |
| Singer's words kept | 74 % | 74 % |

* The remix itself took 498 s the first time (nothing kept) and about 120 s after. From a cold start: about 19 minutes.
* The instrumental does not fit on the page with a 5:38 remix; the page says so and it stays in the folder.
* **What was wrong:** the note check refused the qanun at 25 of 32 notes. All seven were the string struck just before, still
  ringing over a short note; the written notes were right. Such a reading now counts as unread, not as wrong.
* Also fixed before this run: the page would have named a house piano "a house" and a nylon guitar "a nylon".

The page picture (`20270101-producer-delivery-page.png`) is now this run's, with the qanun.

## Rehearsal on craft's tools-only draft of store 66 (2 January)

`docs/research/producer/draft-66-1eb49141.json` (craft `07e06ea7`) on this branch with train 3 at `1eb49141`. **Measured;
nobody has listened.** Every check passed. Remix 4:56, made in 356 s; delivery 565 s. Page 14.3 MB, remix 256 kbps, singer
16 bars, 72 % of the words kept. Read at a phone's size in a browser, not on a telephone.

Fixed in the page afterwards: it said the drop's melody was the song's own recording, and no drop of this draft plays it (it is
heard in the two choruses); the "after" clip left out the qanun that plays along with the recording; and a melody drawing the
pitch reader could hardly fill (three dashes) was drawn anyway.

**The versions' time, measured on song 66** (train 2 score, every remix track kept from before): the remix render 142 s, the
**extended mix 252 s** (all 68 tracks are made again: it is longer, so each lies elsewhere, and its master is searched anew),
instrumental 36 s, a cappella 21 s, radio nothing (a cut of the mix). Instrumental, a cappella and radio already share all
they can. Sharing with the extended mix would give different samples, so it was left.

## The page and the time (2 January, later)

**Time, song 66 (craft's draft `07e06ea7`, this machine, 4 cores):** delivery was 572 s, of it the extended mix 366 s, the
instrumental and a cappella 56 s, the excerpt render 40 s, MP3 34 s, checks with the tempo reader about 55 s, pages 12 s.
The extended mix is now rendered in a second process beside everything else (the same samples, tested; not where under 8 GB
is free), the MP3s are encoded side by side, and the tempo reader keeps to one core meanwhile: **416 s**. The remix itself
took 335 s with nothing kept. **Delivery is still about 80 s longer than the remix**, because the extended mix is a whole
render of its own (every track made again, its master searched anew). Shorter only by changing it: at the remix's levels
(no search), or made after the page has gone out.

**Page, read at a phone's size (390 px, touch) in a browser, not on a telephone:** no sideways scroll; both piano rolls drawn;
14.3 MB at 256 kbps; the instrumental page 12.6 MB.

## The page goes first (the lead's word, 2 January)

The folder and the page are written and handed over (`make(..., ready=...)`; the command line prints "page ready to hand over")
before the extended mix is made. The extended mix follows in a process of its own, onto a page of its own
(`song21-long-version.html`, or `long-version.html` without a number). `delivery.json` says how it went (`"extended"`:
"being made", "ready" or "failed: why"); the remix stays delivered either way (tested for a crash, a silent and a short mix).

* **The page as a file** (the default): no button and no state. One sentence, "The long version for DJs comes as its own file
  a few minutes after this one.", and that file's name. The page is never rewritten. If the extended mix fails, whoever
  hands over must say so: `delivery.json` has it, and the sentence on the page is then not true.
* **The page served by the app** (`served=True`, `--served`): the button, "being made" and then "Extended mix", or the
  sentence that it could not be made. The page in the folder is rewritten; an open page shows it when loaded again.

**Measured on song 66** (craft's draft `07e06ea7`): **186 s from the finished render to the page in hand** (excerpt render 40 s,
instrumental and a cappella 57 s, checks with the tempo reader about 50 s, MP3 and pages about 30 s). The extended mix was
ready 403 s after that. This replaces the 416 s above, where the page waited for it. Not done: taking the extended mix's
tracks from the render's cache (later, with render's builder).

## The checks (nothing is written unless all hold; `delivery_refused.json` says which did not)

* **tune in the drops** (first, before any render): see below.
* **beat:** the song's own kicks (`booth.kicks`, median error 0.5 ms on material with known times), stretched to the new
  tempo, each piece of the song counted once however often it is looped, lie within 5 ms of the remix's grid; and the rendered singer lies within 5 ms of the score's take.
* **notes:** the new instrument's line, rendered alone, read by the tune reader's pitch tracker: at least half its notes
  readable and 85 % of those the written note (octaves aside).
* **notes in key:** at least 85 % of the time of the new pitched notes lies in the song's key, moved as the singer is (a minor
  key takes its raised seventh). **tuning:** the score's `cents` are within 25 of the song's. Not checked for a maqam.
  Where these and the singer's key hold and only the key reader disagrees, hearing a fifth away with the claimed key as its
  second reading (brass stabs do that), the remix is delivered and the key is written as **unsure**.
* **key** and **tempo** of both recordings (`setplan.estimate_key`; Beat This) are the ones claimed: the same notes (a
  relative key passes), tempo within 1 % (half and double pass). A maqam with half-way notes is not checked for key.
  Whenever the reader's first choice is another key than the claimed one (a relative key is the same notes), the page says
  "Our key reading is not sure: C major or G minor" and no longer calls the key measured; it is not a fault.
* **singer moved:** a take of the singer is moved only by its own `pitch`; more than 2 semitones is refused unless the play
  or its track carries a `why`. `5_key_and_tempo.txt` says how far the singer was moved.
* **singer's key:** the song's tune on a new instrument follows the score's `key`. Where that lands it away from where the
  singer sings it, the remix is refused. The stub run on song 33 (club example, A minor over a D minor song, singer not
  moved) had this fault: the tune was 5 semitones away from the singer, and earlier versions delivered it.
* **midi:** both MIDI files are read back and hold the tempo and the number of notes written.
* **versions:** each lasts what its bars say (within 0.25 s) and is not silent; they are checked for clicks with the rest.
  `5_key_and_tempo.txt` ends with every file, its length, key and tempo.
* **singer over the beat:** the window shown is one where a drum track plays under the singer (at least half its bars),
  the song's chorus first among those; a remix whose singer is never over its beat is refused.
* **clicks:** no narrow jump of the wave (the rule of `checks`) in anything we make, judged at its level in the remix. A sharp
  spot in the song's own stems (the "before" files) is reported, not removed.
* Also refused: no melody read from the song; no new instrument and no recorded lead plays it (unless the singer's own hook
  carries the drops); the singer is in no take; another song folder.

## The tune in the drop (the lead's rule, 2 January)

A drop has the tune when either:

* **an instrument** plays the song's hook: a new instrument with a `tune` play of the hook, a `hook` play, or a doubling
  (`under`) of the song bars where the hook is; or the song's own recording taken as the lead from the bars where the
  instrument plays it. It must sound for 4 bars of the drop (or half a shorter one);
* **the singer's own hook** is looped or chopped, not moved out of the key, over at least half the bars of the drop.

Where the hook is comes from one place, `material.hook_places` (the lead, 2 January): `"chop"` for the singer's takes and
loops, `"instrument"` for the recording of an instrument, either for a new instrument's tune. A take counts when at least
half of it lies in those bars. The track's name is not trusted. Written `notes` carry no source and are not counted.

The remix is **refused** when those bars, added up over all its drops, are under 8. The page says drop by drop which of the
two it is, and "No instrument plays the tune anywhere" when every counting drop is the singer's. The drop shown is the one an
instrument leads with the most bars, else the singer's with the most.

On store 66, craft's tools-only rerun (2 January, 324e6a75) looped bars that are not the hook in all three drops: refused.

## Measured

* **One real run, song 66 with the versions** (1 January, train 2 at b3d58c29 with the corrected beat grid; craft's
  tool-only score, which still has faults of its own in the checks): every delivery check passed. Kicks -0.1 ms from the new
  beat, the drop led by the recorded hook, 889 new notes in key, remix and original read G minor at 124.9 BPM. Versions:
  extended 5:46, radio 4:29, instrumental and a cappella 4:44; instrumental and a cappella are the mix's length to the sample
  with no offset (arrays and decoded MP3), the extended mix holds it at bar 17 with no offset; no drum track correlates with
  the a cappella (0.001 at most). The run showed that the singer-over-beat window could fall where no drums play: fixed after.
* **One real run, song 33** (this branch's merge f0673c7d, on the join as of 489f9106), the agent with a stub in place of the
  model (club example score with `zither.tranh` swapped for `string.qanun`, its recordings not being on this machine;
  `order=False`), nothing else stood in: delivered in 118 s. Kicks +4.5 ms from the new beat (135 hits), rendered singer
  0.0 ms from its take, 7 of 7 notes (qanun), original D minor at 110.0 BPM, remix A minor at 128.0 BPM, no click in what we
  made; one sharp spot in the song's own voice stem is reported. 14-bar chorus (song bars 41 to 55, remix bars 69 to 83).
  The page is 21 MB, the whole folder 32 MB.
* Earlier runs on two earlier joins also delivered (kicks +4.0 ms). The window and the notes shown depend on the song reader.
* **Both readers:** the delivery tests pass with the reader the join held at 04fcf5a4 for a while and with the newer one.
* Made song in the tests: kicks -0.2 ms; with the drums put 41 ms late the delivery is refused with "+40.8 ms".
* Each of the four checks was switched off on purpose once: its own test then failed.
* The tests render for real and take about 100 s (the beat tracker alone is stood in for).

## Found on the way, and who needs to know

* `material.take("voice")` on a span cut out of a long phrase can come back **nearly silent** (-65 dB for 8 bars of song 33):
  `voice.py` mutes words the ends would cut. The delivery takes "before" from the stem and compares the render with the
  whole take; the ears' trap clips now read the stems too. Anyone else who calls `take` for a short span should know.
* The club example gives the sung line to no new instrument; only its qanun plays the instrument's figure. The delivery shows
  that, says so, and writes the singer's line as MIDI besides. For the owner's "where is the melody", the producer should give
  the sung line to an instrument somewhere.

## Limits

* The 4 to 4.5 ms on song 33 is close to the 5 ms limit; the kick reader is good to about that.
* Key readers are estimates (a whole song is read right about nine times in ten): a right remix can be refused.
* The tempo reader needs the Beat This weights (downloaded once).
* The note check covers single-line notes only, and one instrument: the one that plays the melody.
* No phone has opened the page; on an iPhone the plain MP3 and MIDI files are the sure way.
