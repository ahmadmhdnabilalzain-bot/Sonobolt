# Intros V3: the groove intro

21 December 2026. Replaces the V2 drum-loop intro as the target (DJAI-464 to DJAI-471). The owner supplied 40 finished DJ
edits as the definition of a good intro and reported that V2 files drifted off the beat, changed BPM through the song and had
intros quieter than the song. No V2 file was usable at his event.

## What the 40 reference edits measure

Method: comb-filter tempo over the whole file, windowed beat phase, RMS per bar, and one listening model per file.
The listening model's bar times were often off by up to 10 %; every number below comes from code, not from the model.

| Property | Reference value |
|---|---|
| Tempo | whole-number BPM in 38 of 40; one tempo from first to last beat (phase spread median 29 ms, inside the method's noise). Originals that were not whole were moved, up or down, by up to about 4 % |
| Intro length | 8 bars in most; a few of 4, 12 or 16 |
| Content | the song's own instrumental groove in 29 of 40 by ear: drums, bass and usually melody from bar 1. A few are drums or claps only |
| Shape | a 4-bar phrase played twice; level spread inside bars 1 to 7 under 1.5 dB in most |
| Level | intro 2.1 dB under the following song (10th to 90th percentile: 3.8 to 0.6 under); its bass 0.6 dB under |
| Last bar | bass still playing in most; beat never stops in about half. A riser in about a third, within the last 1 to 2 bars |
| Switch | the verse vocal or hook starts on beat 1 over the same beat, or the intro drops cleanly into a thin first bar |

## Pipeline

`one_tempo.remake` -> `groove_loop.build` (+ `beat_layer` when the song has no usable groove) -> `groove_finish.finish` ->
`file_check.check` -> MP3 -> `file_check.check` again on the decoded MP3. `ear_audit` listens in development.
Data shapes: `groove_types.py`. Every stage returns a JSON-able `report`; every failure names a reason (DJAI-437).
Every song gets a file (DJAI-406/413).

## Acceptance

1. One exact tempo: independent re-measurement of the finished file; beat phase within 15 ms of a straight line at every
   16-bar window that has drums, whole-number BPM.
2. Intro level, measured on the references over their first 40 bars: 0.6 dB under the 8 bars after the entry and 2.2 dB
   under the fullest 8 bars (median; 10 % are 2.9 and 3.9 dB under). The intro must be between 3 dB under
   and 3 dB over the 8 bars after the entry. It may then be up to 8 dB under the fullest 8 bars of the first 40: a soft
   verse before a loud chorus (changed 22 Dec 2026 from 4 dB; intros 5.9 and 6.2 dB under it, level with their verse, were
   approved by ear). An intro that cannot match a very quiet entry must be at most 4 dB under the fullest part, and the
   report says so. No intro ends more than 1 dB over the first full bars of the song unless the song does. Bass within 3 dB of the same reference; no bar of bars 1 to 6 more than 2 dB off.
3. True peak at or under -1 dBTP; the finished file is not limited by more than 3 dB anywhere because of the intro.
4. Beat 1 of the file 10 ms after the start; the switch lands on a bar line within 5 ms.
5. No vocal residue louder than 20 dB under the groove, except a chosen teaser.
6. No click, gap or dropped beat.

Implemented, measured and listening-accepted stay separate claims. Nothing here is listening-accepted yet.

## Entry (DJAI-478)

Our 8 bars replace the song's own instrumental opening. A song with vocals enters at the bar line of its first sustained
sung phrase, at most 1 bar earlier for a pickup, however long or full its opening is. From the file's start to the first
sung phrase there are at most 9 bars. `file_check` cannot see this, so `groove_build` checks it from the vocal stem and
reports it as `instrumental_start`. The opening is allowed, and often best, as the source of our intro's loop.
The first sung phrase is the first real line of the matched lyrics, or the voice stem's own reading when that line
starts late: verse 1's voice is heard at the entry bar (a pickup before it at most) and goes on to the line. Lyrics often
miss an "oh" or a repeated call, and a line can be written to start a bar in. Not after a scene (DJAI-487).

Songs with no vocals keep their start, or their first full-groove phrase.

## Phrase (DJAI-479)

What the references do: the intro is one 4-bar phrase played twice or one 8-bar phrase, and bar 1 of the intro sits at
the same place in the chord cycle as the bar where the song enters (12 of 14 measured; ours before this rule: about 18 of
52, near chance).

1. The loop starts on a phrase line and is 4 or 8 bars long, never 2. Its chords, bar by bar, fit the song's bars after
   the entry better at shift 0 than at shifts of 1, 2 or 3 bars, or no worse when the song has one chord.
2. Order of choice: a) the song's own 8 bars that lead straight into the entry, when they carry the groove: no loop and
   no cut at the switch; b) the song's own 4 bars that lead into the entry, played after the same phrase from elsewhere
   or after themselves; c) the 4 or 8 bars that lead into a later verse or chorus with the same chords; d) any other
   phrase that passes rule 1.
   The loop stage and the finished file measure chords differently. Where the file fails for it, another loop that
   passes the file's own chord and beat-1 checks is taken only if it is at least as good on every other count (voice
   taken out, cropped melody, level, groove, cost).
3. No melody is cropped: no lead note, sung or played, is held across the loop's start, its repeat or the switch unless
   the song itself continues that way. If only cropped melodies exist, the melody is left out: drums and bass carry the
   intro.
4. The voice does not come from nowhere: a pickup before the bar line is heard with the song's own music under it, and
   the last bar leads into it (the song's own lead-in, else a fill or riser). Bars 1 to 7 have no voice.

## Opening and verse 1 (DJAI-481, DJAI-483)

These rules come before "Phrase" where they differ.

1. Verse 1 is never cut, moved or skipped. The section map (lyrics matched to the file) says where it starts; the first
   sustained sung phrase is the fallback, and the report says which one was used.
2. The song's own opening is the first choice of material for our 8 bars. Exactly 8 bars: played as it is. Shorter: the
   opening is extended to 8 with its own phrase. Longer: the last 8 bars, running into verse 1 without a cut
   (DJAI-484).
3. Where the opening has no full beat, a beat is added under it: the song's own drum bars first, a made beat only when the
   song has no drums. Its melody is not replaced by a loop from later in the song.
4. A verse 1 without drums gets the same beat under it, from its first bar until the song's own drums enter, so the beat
   does not stop when the voice starts. A short break (up to 2 bars) that the song itself has is left alone.
5. A song that starts with the voice has no opening: our 8 bars are built by the "Phrase" rules.
6. A nearly silent opening (more than half of its bars over 12 dB under the fullest part's music, measured without the
   added beat) gets music as well as a beat: first its own music raised by at most 6 dB, then the song's own bass and
   music from the first full phrase with matching chords, 8 to 12 dB under the fullest part's music (DJAI-486).
7. A voice before verse 1 that is not in the matched lyrics (film scene, talk) is no opening: the entry is verse 1 and our
   8 bars come from the song by the "Phrase" rules (DJAI-487). Without matched lyrics nothing voiced is cut.
8. A voice in the song's own opening that is not verse 1 (called-out words, "oh/ah") is removed from our 8 bars. No matched
   lyric line may be sung before the entry or lose its voice: such a file fails (DJAI-489).
   A faint voice the loop stage read as an instrument, and the finished file's vocal check still finds, is taken out of
   those bars too.
