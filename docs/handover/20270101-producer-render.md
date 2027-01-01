# The producer's renderer (1 January 2027)

Branch `claude/producer-render-20270101`. State: **implemented and tested; measured on store song 9; nothing has been heard.**

## What it does
`render(score, material, bars=None) -> Rendered(rate, mix, tracks, at, report)` in `lean/producer/render.py`, with
`render_parts.py` (the score as frames), `render_track.py` (one track) and `render_mix.py` (the desk).

1. **A track on its own:** instrument or takes; its strip (`devices`: the usual chain of its role in the style, or the score's
   `strip`); its level measured; then filter moves and the booth's effects. A `silence` cuts the track there, so no tail of it
   comes back. A `choke` group shuts drums with a gate and remakes notes after every cut.
2. **The desk:** balance, fader and level moves, duck (`curve`, `below`), width, pan, room between the parts, sends, buses
   (the score's, else drums, music and voice; bass and effects go straight on), transitions (`risers`), master (`devices`).
3. **Kept and side by side:** a made track is kept in memory under a hash of all that went into it (not its level, pan, sends or
   duck), only its sounding stretches; new ones are made in up to 3 forked processes.

## What a caller gets
- `bars=(a, b)`: remix bars a up to b, **b not included**. The whole remix is mixed and cut, so the samples are the same.
- `tracks[name]`: the track after fader, duck and pan, before sends and buses; worked out when asked for.
- `at(bar)`: the frame of that remix bar in `mix` (negative before a partial render's first bar).
- `report`: per track `role`, `loudness` (LUFS while it plays), `peak_db`, `plays` (bar ranges), `balance_db`, `level_db`,
  `duck`, `room`, `masked_bars`; `fx`, `master`, `warnings`, `credits`, `made`, `kept`.
- What cannot be played raises `RenderError` with the track's or effect's name. A silent track, a duck with nothing to follow,
  an effect a silence swallows, a masked part and a hard-working limiter are warnings with bars.

## Choices made where the contract was silent
- A move point's shape says how the way **to** it goes (as `score.py` now says). The booth's effect moves say the opposite.
- The remix is exactly `bars` long, with 20 ms of fade at the end.
- **Balance:** integrated BS.1770 loudness of the part after its strip, over what it plays, brought to -16 LUFS plus the style's
  dB against the kick; `level` on top. Duck, moves and fader are not in that measure.
- `silence` silences effects too, not only tracks. With no `but` the mastered mix is zero there.
- A hit softer than velocity 0.4 ducks nothing.
- Every kick and bass hit is made with the same `Event.nth`, so they add the same way each time. A bass with no `duck` of its
  own gives up what lies under 110 Hz by 7 dB on every kick.
- A drum's own `tune` takes the score's `cents`. A chop does not (it already has the singer's tuning).
- `groove`: the median distance from the grid, per sixteenth, of the fastest level rises in the song's drum part
  (`render_parts.drummer`; 0 where fewer than 8 hits). A rough reading. `material.groove` is used instead if it ever exists.
- The style's `width` replaces the preset's; a sung take gets no second de-esser.

## Measured
Method: store song 9; the club example score moved to its key and tuning, its takes taken from this song's phrases, at 128 BPM;
17 tracks, 3:34. A stress copy has 25 differing tracks and 4:00. 4 cores. Memory is the summed PSS of the process tree, sampled
every 0.2 s. The audio stayed outside Git, was not shown to anybody (DJAI-693: the first remix waits for the owner's yes) and
is deleted.

| | 17 tracks, 3:34 | 25 tracks, 4:00 |
| --- | --- | --- |
| First render | 56 s | 90 s |
| Most memory, one render | 3.73 GB (with two earlier results held) | 3.75 GB |
| After a level change, all tracks kept | 30 s | 37 s |
| 8 bars against the same bars of the whole | largest difference 0.0 | 0.0 |

- Master: -9.9 LUFS where -8 was asked (the limiter is at its 8 dB cap), true peak -1.04 dBTP.
- Placement, cross-correlation with the instrument's own hit: a swung hat 0 samples off. A kick in the mastered mix matches best
  16 samples early: the phase of the channel EQ, which is causal; its onset is where the instrument's is.
- Duck of 10 dB on `bass.sub`: -10.0 dB on the beat, 0.0 dB at 0.8 of a beat.
- Under 100 Hz the side of the mix lies 51.5 dB under the middle.
- `checks.check` on the remix: 29 ok, 6 unsure, 2 fault (`energy_sections`, `gaps`: both the score's own writing), 1 not
  measured (`tune`: none was read for this song).
- Tests: `tests/test_lean_producer_render.py`, 20 tests, about 23 s, on stand-in instruments and a stand-in song.

These numbers say the renderer does what is written. They cannot say it sounds good.

## Limits and what is missing
- The cache is in memory: an agent run that is resumed makes its tracks again.
- A few bars cost a whole mix-down (30 s here), because the master's gain is the whole remix's.
- Kick hits are identical as the instrument makes them; after the club kick strip they differ by up to 6 % of peak, because the
  desk's detectors work on blocks of 32 frames and hits fall into them differently (`devices`).
- `masked_bars` is loudness by band, not a model of hearing.
- `value_moves` (an instrument's value moving over bars) is not wired in: its page holds the patch for the lead.
- A worker process is forked; where there is no `fork` (Windows) tracks are made one after another.
