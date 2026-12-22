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
   under the fullest 8 bars (median; 10 % are 2.9 and 3.9 dB under). So the intro must be at most 4 dB under the fullest
   8 bars of the first 40 after the entry, and between 3 dB under and 3 dB over the 8 bars after the entry. When a quiet
   entry makes both impossible, the fullest-part rule wins (the entry never moves away from the first sung phrase) and the
   report says so. Bass within 3 dB of the same reference; no bar of bars 1 to 6 more than 2 dB off.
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
Songs with no vocals keep their start, or their first full-groove phrase.
