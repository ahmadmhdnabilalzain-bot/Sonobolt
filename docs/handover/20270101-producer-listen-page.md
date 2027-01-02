# Producer: the listening page (1 January 2027)

Branch `claude/producer-ears-20270101`. Code `src/djai/lean/producer/listen_page.py`, tests
`tests/test_lean_producer_listen_page.py`. The owner judges last and by ear; this is where.

**State: implemented, tested in Chromium. Not opened on a real phone, not seen by the owner.**

    PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.listen_page RUN_FOLDER SONG_FOLDER [--out page.html] [--kbps 192]

`RUN_FOLDER` is a finished run (`remix.flac`, `best_score.json`, `result.json`, `turns/`), `SONG_FOLDER` the song's booth
folder (the run keeps only its name). Default output `RUN_FOLDER/listen.html`.

## What the page does

* One HTML file, both recordings inside as MP3 at the same loudness (the louder one turned down). No network, no outside
  script. Song number only.
* One tap switches Remix and Original at the same musical place: remix bar to song bar through the score's takes, the
  singer's first. Where nobody sings it says so and counts on from the nearest take; there and back returns to the same bar.
* The sections as a strip to tap (drops dark) and as named buttons; marks where the checks or the ears said something
  (`fault` and `unsure` only), and the list of them with their words; tapping one plays from a bar before.
* "I hear a fault here" adds a line with song, bar, time, section and which version was playing; "Copy notes" copies them.
  The notes are kept in the browser (`localStorage`) until cleared; Clear asks first.
* Keys: space, S (switch), arrows (a bar), F (fault).

## Measured

* **Size:** song 33, 3:33 of remix: **12.9 MB** (MP3 at 192 kbps: remix 5.1 MB, original 4.6 MB, plus their encoding as
  text). Built in 11 s. About 3.5 MB a minute; `--kbps 128` makes it a third smaller.
* **Switch:** on made tones, measured on what Chromium actually played: 5 to 14 **micro**seconds off (limit asked: 20 ms);
  a 30 ms error put in on purpose fails the test. A phone's output delay does not enter: one audio clock plays both.
* Phone (360 x 740) and desktop (1280 x 800): no sideways scroll, every button at least 24 px and named, keyboard reaches
  them, no console error, no request but the file. Every button is pressed by the tests.
* **Real run:** song 33, the lead's join plus this branch (at 25bc31e4), the agent itself with a stub in place of the model
  and stand-in ears: club example score, real renderer and checks, a made-up hook. The page was ready in 1.1 s on this
  machine, 14 sections, 27 findings, 6 takes.
* A second agent reviewed the page (it was first shown a copy with one planted defect and found it) and found six real
  faults: a switch out of a singer-less passage and back could land far away; a tap before the audio was ready left the
  page stuck; notes were lost with the tab and Clear did not ask; a call or locked screen left "Pause" showing; after the
  original's end Play started at its very beginning; a screen reader heard Play as a toggle. All six are fixed and tested.

## Limits

* **iPhone:** as far as I know, the Files app and mail previews show an HTML file without running it. The page then says
  "open it in a web browser", but getting it into Safari is not trivial there. Send it a way that opens in a browser, or
  try it on the owner's phone first. Not tested on any real phone, nor with a real screen reader.
* Both recordings are decoded into memory: about 165 MB for 3:30. An old phone may drop the tab.
* A take is mapped linearly. Where `take` moved single phrases (a tempo change over 15 %), the switch can be off by that much
  inside a phrase.
* "Original" is the recording as the song folder holds it (one steady tempo), not the customer's file.
* The findings' text is what the checks and ears wrote: plain titles, but figures such as dB inside.
* The page holds song audio. It refuses to be written inside a Git work tree; whoever sends it decides who gets the song.
