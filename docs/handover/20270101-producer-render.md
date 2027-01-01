# The producer's renderer (1 January 2027)

Branch `claude/producer-render-20270101`. State: **implemented and tested; measured on store songs 66 and 9; nothing has been heard.**

## What it does
`render(score, material, bars=None) -> Rendered(rate, mix, tracks, at, report)` in `lean/producer/render.py`, with
`render_parts.py` (the score as frames), `render_track.py` (one track), `render_mix.py` (the desk), `render_cache.py` (made
tracks kept), `render_loud.py` (section levels and the master), `render_versions.py` (extended, radio, instrumental, a cappella)
and `render_demo.py` (a plain hand-written remix of any song folder, for measuring:
`python -m djai.lean.producer.render_demo SONG_FOLDER OUT_FOLDER`).

1. **A track on its own:** instrument or takes; its strip (`devices`: the usual chain of its role in the style, or the score's
   `strip`); its level measured; then filter moves and the booth's effects. A `silence` cuts the track there, so no tail of it
   comes back. A `choke` group shuts drums with a gate and remakes notes after every cut.
2. **The desk:** balance, fader and level moves, duck (`curve`, `below`), width, pan, room between the parts, sends, buses
   (the score's, else drums, music and voice; bass and effects go straight on), transitions (`risers`), master (`devices`).
3. **Kept and side by side:** a made track is kept under a hash of all that went into it (not its level, pan, sends or duck),
   only its sounding stretches; new ones are made in up to 3 forked processes. In memory, and on disk outside the checkout
   (`DJAI_PRODUCER_CACHE`, else `~/.cache/djai/producer_tracks`, `off` for none, at most 4 GB) when it can be told again:
   a song folder and this code's own instruments, with a fingerprint of every file that makes sound.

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
- A take's `gain`: the track's level is read before it, so it is heard as written even on the only take.
- A take that would need more than 24 dB of balance is next to silence: it is lifted 24 dB, no further, and a warning says so.
- Every stretch of a track is made with 0.3 s of room ahead of its first note, so that a recorded swell is not cut off.
- Swing, groove and `nudge_ms` make no slide that was not written: a note that was to end by the next one's start still does.
- `impact`, `crash` and `reverse` are 2 bars long.
- A drum's own `tune` takes the score's `cents`. A chop does not (it already has the singer's tuning).
- `groove`: the median distance from the grid, per sixteenth, of the fastest level rises in the song's drum part
  (`render_parts.drummer`; 0 where fewer than 8 hits). A rough reading. `material.groove` is used instead if it ever exists.
- The style's `width` replaces the preset's; a sung take gets no second de-esser.

## Loudness and section levels (the lead's decisions of 1 January): loudness gives way, not the hits
- `master.lufs` is the loudness of the **loudest 8 bars**, not of the whole file (`render_loud.measure(x, rate, bpm)[0]`).
- A section lies under it, before the master, by the `level` it names (new score key, -24 to 0), else by its kind: drop 0,
  chorus -2, pre, build and verse -2.5, bridge -3, intro, outro and break -4 dB. **This table is our judgement**, started from
  one human remix; `producer/standards.toml` (production builder) is to replace it. A track's `level` moves are heard as
  written on top of the table. A chorus named nearer than 1.5 dB needs `why`. Cut 9 dB or lifted 6 at most.
- **One owner of clip and limit depth: the devices' master** (their `12bde77a`). It lowers any gain that would take over 1 dB
  of the hits' attack or leave under 9 dB peak over average in the loudest stretches, and grants what clipping that allows.
  The renderer asks for a gain and reports what the master did. It keeps two limits of its own: the limiter takes 5 dB at
  most, and a verse, pre, bridge or break loses 1 dB of peak over average at most. Under the asked loudness, the report says
  by how much and why. Stems take the mix's gain with the hits rule off, so they match the mix.
- `report["master"]["attack"]`: what kick and snare lose from the tracks to the mix (`before_master_db`, `in_master_db`,
  `lost_db`, `over_limit`), measured as the master measures; `report["buses"]`: the same per bus. Over 1 dB is a warning
  that names the buses. `Rendered.into` carries the audio as it went into the master (for the production builder's desk).
- **The promise, changed on the lead's word (1 January):** the mix reaches the asked loudness within 1 dB, or the report
  names what held it back and by how much (`master.held_back = {"by", "db"}`), and kick and clap lose at most 1 dB. Why:
  loudness gives way, not the hits; the master holds sparse, peaky material under its style's figure.
- `master.attack_lost_db` is the **worse** of the master's reading (every drum-like onset) and the renderer's on kick, snare
  and clap (`attack_lost_all_hits_db` keeps the first). Hats can outvote the kick: the renderer warns over 1 dB but does not
  yet hold it. **Open with devices:** the master is to take the hit times and judge there, one function for both sides.
- The desk's own stages on drums in no bus of the score: `drums` (glue 2:1, saturation 2 dB half in) and `drums.parallel`
  (compression 8:1 mixed in at -10 dB). On the made beat they take no attack (+0.7 dB).
- `report["master"]`: `lufs`, `asked_lufs`, `whole_lufs`, `max_limiting_db`, `clip_db`, `rounds`, `sections` (`asked_db`,
  `written_db`, `lufs`, `level_db`, `peak_over_average_db` [before, after], drops also `attack_lost_db`).
- Changed tests of the hits builder's `test_lean_producer_promises.py`: the master one measures the loudest 8 bars (same
  tolerance); "sections make no sound" is now "sections of one kind make none; an intro is set under its drop".

## The singer's key, refused before rendering
`score.singer_key(score, song_key)` is the one reading for both `score.check` and the finished check's `singer_key` line
(checks builder's, which now calls it): a tune of the song on a new instrument must be in the key the takes are sung in,
and a take moved more than 2 semitones needs a `why`. `Material.facts()` now carries `key` (one line in the material
builder's file); without it `check` judges only what a take says by itself. `delivery.py` keeps its own copy of the
2-semitone rule (ears builder's).

## A device that listens to another track (devices' row 8)
A `strip` device may say `"key": "<track>"` (`dynamic_eq` making the music give way to the singer, a side-chain
compressor), on a track or a bus. A track that is listened to names no key itself, so tracks are made in two rounds. On a
track the key is the other one as made, under its level move, before fader and duck; on a bus, as it stands in the mix. The
keyed track's balance is read without the keyed device, or giving way would lift the whole track. Tested on stand-ins: a
1.76 kHz pad dips over 1.2 dB while the take sounds and under 0.1 dB otherwise. Not yet measured on a real song.

## Sends, ducks and stems
- A track with no `sends` key gets the style's `[sends]` of its role; `{}` is none; written ones replace them.
- A track with no `duck` key gets the style's `[duck]` of its role under the kick; `{}` is none. A bass the style says
  nothing of still gives up its lows on every kick.
- For the delivery (the ears builder): `render_versions.stem(score, material, "voice" | "instrumental", full=None)` gives a
  `Rendered` at the levels of the whole mix (same balance, ducks, section levels and gain; no glue or clipper of its own).
  `render_versions.extended(score)` and `radio(score)` are there to take or leave. The renderer writes no files itself.

## Measured on store song 66 under these rules (`render_demo`'s score, 227 s, asked -8.5 LUFS, devices' row 8 presets)
Clip and limit depth: **the devices' preset owns the clipper** (a style file or the score may name another); the renderer owns
the gain and the 5 dB cap and never changes the clipper. Drop figures are the two drops.

| Bus clips | Master clip | Loudest 8 bars | Limiter | Drop peak over average | Hits' attack lost |
| --- | --- | --- | --- | --- | --- |
| no | 0 | -10.8 LUFS | 4.2 dB | 11.2, 11.0 dB | 0.9, 1.0 dB |
| no | 1.5 | -10.2 | 0.7 | 10.8, 10.4 | 1.5, 1.6 |
| no | 3 (club preset) | -8.9 | 0.7 | 9.3, 9.0 | **2.9, 3.0** |
| yes | 0 | -9.0 | 5.0 | 9.3, 9.4 | none |
| yes | 1.5 | -8.6 | 0.2 | **8.6, 8.4** | 0.0, 0.1 |
| yes | 3 (club preset) | -8.6 | 0.0 | **7.4, 7.1** | 0.7, **1.5** |

Bold is past the rule (9 dB, 1 dB). The club preset's 3 dB is what passes it.

## Not done, on purpose
- The yardstick's `onset_ms` (start a slow-to-strike sound early) is not applied: a hit stays on its sample. `nudge_ms` does it
  by hand.
- Balance is per track, so two percussion tracks each stand at the percussion level.

## Measured on store song 66
`render_demo` (10 tracks, 227 s): the song read 27 s the first time; first render 47 s, 2.8 GB over the process tree; the same
again in a new process 27 s with all 10 tracks found on disk (0.61 GB). Warnings: the voice's remarks (takes that begin or end
inside a word) and the limiter's 8 dB. (Before the loudness change of 1 January; the table above is newer.)

## Measured on store song 9
(At `d96cd7ac`, before the repairs and the loudness change above.) Method: store song 9; the club example score moved to its key and tuning, its takes taken from this song's phrases, at 128 BPM;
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
- Tests: `tests/test_lean_producer_render.py`, 23 tests, about 25 s, on stand-in instruments and a stand-in song;
  `tests/test_lean_producer_promises.py` (the hits builder's) passes unchanged.

These numbers say the renderer does what is written. They cannot say it sounds good.

## Limits and what is missing
- The disk cache is not shared between machines, and any change to the producer's sound code makes every track anew.
- A few bars cost a whole mix-down (30 s here), because the master's gain is the whole remix's.
- Kick hits are identical as the instrument makes them; after the club kick strip they differ by up to 6 % of peak, because the
  desk's detectors work on blocks of 32 frames and hits fall into them differently (`devices`).
- `masked_bars` is loudness by band, not a model of hearing.
- `checks.loudness` still holds the integrated loudness of the whole against `master.lufs`, so it will now read low; it wants
  `render_loud.measure(mix, rate, bpm)[0]`. It is the checks builder's file.
- A worker process is forked; where there is no `fork` (Windows) tracks are made one after another.
