# Performance view: rekordbox 7, Serato DJ Pro 5, VirtualDJ, and our booth screen

Read 27 December 2026. Serato DJ Pro's current release is 5.2.0 [S3], so "5" is right. rekordbox: the 7.2.8 manual [R].
"not shown" = not mentioned in the text read about that screen (pictures were not inspected). Serato's help pages answered
403 and its manual download leads to a host this session cannot reach [S4], so Serato rests on its product pages; a feature
they list without saying it is on screen is "not read". "Ours" = `src/djai/lean/booth_screen/`; its column was brought up to date after that work was built.

| Item | rekordbox | Serato | VirtualDJ | Ours | Note |
|---|---|---|---|---|---|
| Record / platter position | shown [R p125-126] | not read [S4] | shown: jog wheel [V1] | on ours | Real movement comes from the turntable position curve |
| Scratch named patterns, strokes | not shown [R] | not read [S4] | not shown [V1,V5] | on ours | Drawn from the turntable's own curve, named patterns too |
| Needle marker | shown: click full waveform [R p124] | not read [S4] | shown: playhead [V2] | on ours | Platter line and the strip of the whole song |
| Sticker drift | not shown [R] | not read [S4] | not shown [V1] | missing | Record against undisturbed song time |
| Zoomed waveform | shown [R p142] | shown [S1] | shown, zoom slider [V3] | on ours | Scratch close-up with the hand's place |
| Vertical scratch waveform | shown [R p172] | shown [S1] | shown [V4] | not useful for a written mix | Our own layout decides |
| Scratch bank / sampler | shown: sampler deck, sample scratch [R p139,206] | sampler shown [S1]; banks not read [S2] | shown [V6,V7] | on ours | One-shots are a text line only |
| Fader position | shown: mixer panel [R p141] | not read [S4] | shown [V8] | on ours | Our crossfader is derived from levels, and labelled so |
| Fader cuts | not shown [R] | not read [S4] | not shown [V8] | on ours | Drawn along the record's path |
| Slip | shown [R p125] | not read [S2] | shown [V5] | not useful for a written mix | The score states where the record goes |
| Cue points | shown [R p124,127] | not read [S2] | shown [V2] | on ours | |
| Beats to next cue / move | shown: beat count [R p142] | not read [S4] | not read [V3] | on ours | |
| Beat jump | shown [R p130] | not read [S2] | not read [V5] | not useful for a written mix | A jump could be one of the "next move" marks |
| Loops / roll / gate | loops shown [R p125,130] | not read [S2] | shown [V9] | on ours | Words on the deck; no marks on the waveform |
| Phase between decks | no phase meter [R] | not read [S4] | no phase meter; beat grids align [V3] | on ours | |
| Beat / phrase counter | phrase shown [R p124] | not read [S4] | shown: beat of 4 and of 16 [V3] | on ours (bar.beat) | bar.beat and bar N of M in the section |
| Key | shown [R p124] | shown [S2] | shown [V2] | on ours | Per deck, as it sounds after the written shift |
| Key offset from original | shown [R p124] | not read [S4] | shown: semitone menu [V2] | on ours | Written shift and the resulting key |
| BPM and tempo offset | shown [R p126] | not read [S4] | shown [V2,V5] | on ours | Per deck |
| Elapsed / remaining time | shown, both [R p124] | not read [S4] | shown, both [V2] | on ours | Per deck |
| Track title / artist | shown [R p124] | not read [S4] | shown [V2] | on ours | Title only, when the folder has one |
| Overview waveform | shown [R p124] | not read [S4] | shown [V2] | on ours | |
| Phrase / section marks | shown on overview [R p124] | not read [S4] | phrase indicator; overview marks not shown [V2] | on ours | |
| Lyrics | shown: lyric panel [R p172] | not read [S4] | shown over waveform [V3] | on ours | |
| Vocal position on waveform | not shown here; export mode only [R p68] | not read [S4] | not shown [V3] | on ours | Voice stem drawn in its own colour |
| Stems state | shown: STEMS [R p207] | not read [S1] | shown: pads, mixer [V10] | on ours | Per-part level bars |
| EQ / filter | EQ shown [R p141] | not read [S4] | EQ shown [V8] | on ours | |
| Effect in use | shown: effect panel [R p136] | not read [S1] | shown [V11] | on ours | Echo and reverb sends, part filters, colour effects as words |
| Channel meter | shown [R p141] | not read [S4] | shown [V8] | on ours | Estimated from peaks and levels, not measured |
| Master meter | shown [R p123] | not read [S4] | shown [V12] | on ours | Read from the finished mix |
| Track list columns | show/hide, BPM and key filters [R p79,143] | library shown, columns not read [S1] | Length, BPM, Key, Genre, more [V13] | on ours | Ours: BPM, key, length, level, confidence |
| Compatibility marks | shown: key "traffic light" [R p79] | not read [S4] | BPM/key difference, match tick [V13,V14] | on ours | |
| Related / suggested tracks | shown [R p79] | not read [S4] | not read [V13] | not useful for a written mix | The order is already written |
| Headphone cue, record, broadcast | shown [R p141-142] | not read [S4] | shown [V12] | not useful for a written mix | Nobody operates our screen |

## Still missing (scratching first)

1. Sticker drift: the offset between the record and where the song would be.
2. Loop, roll and gate drawn on the waveform (words only now).
3. Marks at chosen scratch sounds beyond the ones the score uses (waits for the sound list of the booth session).

## Sources

- [R] https://cdn.rekordbox.com/files/20251202174516/rekordbox7.2.8_manual_EN.pdf (page = printed page)
- [S1] https://serato.com/dj/pro
- [S2] https://serato.com/upgrade
- [S3] https://serato.com/dj/pro/downloads
- [S4] not read: https://support.serato.com/hc/en-us/sections/205182948-Main-Screen-Overview (403) and
  https://serato.com/downloads/files/148782/Serato+DJ+Pro+English+user+manual+v2.2.3.pdf (host blocked)
- VirtualDJ manual, V = https://virtualdj.com/manuals/virtualdj
  - [V1] V/interface/decks/deckbasics.html (platter), [V5] same page (controls)
  - [V2] V/interface/decks/trackinfo.html
  - [V3] V/interface/topsection/rhythmwave.html
  - [V4] V/interface/topsection/appcontrols/layout/waveform.html
  - [V6] V/editors/padseditor/scratchbankeditor.html
  - [V7] V/interface/browser/sideview/sampler.html
  - [V8] V/interface/mixer/audio.html
  - [V9] V/interface/decks/decksadvanced/loops.html
  - [V10] V/interface/stems2.html
  - [V11] V/interface/decks/decksadvanced/effects.html
  - [V12] V/interface/mixer/master.html
  - [V13] V/interface/browser/filelist.html
  - [V14] V/interface/browser/fileinfo.html
