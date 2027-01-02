# The producer's renderer (1 January 2027)

Branch `claude/producer-render-20270101`. State: **implemented and tested; measured on full-length scores of store songs 66 and 99; nothing has been heard.**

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
   only its sounding stretches; new ones are made in up to 3 forked processes, as many as fit in memory (`render._side`:
   fewer only past some six minutes). In memory, and on disk outside the checkout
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
- **One owner of clip and limit depth: the devices' master.** The renderer asks for a gain and reports what the master did.
- **Two floors hold loudness, both on the finished drop** (the lead, 1 January, devices' `31013ddb`): 9 dB peak over average
  and 5 dB of attack as the gate reads it. The "1 dB of attack lost" rule is **withdrawn**. `render_loud.py` there is the
  devices builder's change of mine; it also keeps the limiter's 5 dB and a quiet section's 1 dB.
- `report["master"]["attack"]` and `report["buses"]` are report lines only: kick, snare and clap at the score's own times on
  the gate's reading (`devices_master.attack_db`), from the tracks to the mix, before the master and in it; each bus's peak
  over average. Over 3 dB lost is a warning; under -11 LUFS (short of the ask) the warning names the peakiest bus.
- `Rendered.into` carries the audio as it went into the master.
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
1.76 kHz pad dips over 1.2 dB while the take sounds and under 0.1 dB otherwise. Measured on real songs below.

## Sends, ducks and stems
- A track with no `sends` key gets the style's `[sends]` of its role; `{}` is none; written ones replace them.
- A track with no `duck` key gets the style's `[duck]` of its role under the kick; `{}` is none. A bass the style says
  nothing of still gives up its lows on every kick.
- The singer's sends go through returns of his own: the reverb goes down 6 dB while he sings (the echo did so already), and
  every `silence` cuts them, also one that leaves the singer himself sounding, so the hole before a drop holds no tail of his.
  A send written as the style's own is the same bytes as the style's default.
- A track's `send_width` ({"room"|"hall"|"echo": 0 to 1.5}) sets the side against the middle of what its send brings back;
  1 or left out is as the device makes it. `render(..., parts=True)` also gives `Rendered.returns` and `Rendered.buses`, as
  they go into the mix before section levels and master; together they are `Rendered.into`. Without it both are None.
- `render(..., tracks_only=True)`: `.tracks`, `.at` and what the desk set for each track, with no bus, return or master run
  (an audition on song 99: 0.5 s instead of 81 to 89 s, the track the same bytes). `render(..., finished=(mix, report))`:
  the same for a caller that has the whole remix's file and report, which come back with the tracks.
- The kept tracks are named by every file that can make sound; the checks, the gate, `voice_out`, `agent` and `__main__`
  are left out, so editing them keeps the cache. `voice.take` keeps the takes it has made with the song.
- For the delivery (the ears builder): `render_versions.stem(score, material, "voice" | "instrumental", full=None)` gives a
  `Rendered` at the levels of the whole mix (same balance, ducks, section levels and gain; no glue or clipper of its own).
  `render_versions.extended(score)` and `radio(score)` are there to take or leave. The renderer writes no files itself.

## Measured on full-length scores (1 and 2 January)
Method: the club score of the craft builder on store song 66 (128 BPM, 128 bars, 18 tracks, asked -9.5) and the house score of
the style builder on store song 99 (125 BPM, 176 bars, 16 tracks, asked -9.8), whole renders on 4 cores, 15 GB. Audio stayed
outside Git, was shown to nobody and is deleted. One reading each.

**Memory** (whole process tree, summed PSS, sampled every 0.1 s). The bound is 5 GB.

| | Song 99 (5:38) | Song 66 (4:00) |
| --- | --- | --- |
| No track cache | 4.48 GB, 691 s | 3.30 GB, 255 s |
| Disk cache empty | 4.61 GB, 734 s | 2.90 GB, 189 s |
| All tracks kept | 3.92 GB, 178 s | 2.87 GB, 79 s |

- The three places that hold most: (1) making one track, about 2.8 GB above what the process holds, in the devices' filter
  moves (`devices_moves.swept`) and reverb; (2) the desk's reverb and echo returns (`devices_space.Reverb.apply`, several
  float64 copies of a whole send); (3) the master (`devices_master`: true peak, bins, limiter), about 3.6 GB in all.
- What the bound cost: song 99 is made by one forked process, one track at a time; with three it took 403 s and held 5.2 GB.
  The returns run one at a time. The output is the same bytes (hashes compared, on the songs and on a made 20-track score).
- What would give the time back, all in the devices builder's files: filter moves and reverb that free or reuse their
  working copies. The renderer can then raise `render.WORKER_FRAMES`.
- A made 20-track score, all tracks playing throughout with all three sends, is held to 750 bytes of memory a frame by a
  test (measured 580).

**Master**: bus clips of 0 to 3 dB added to every bus of the score (`clip`, relative). "Attack lost" is the gate's reading of
kick, snare and clap at the score's times, before the master and in it. Drops: the gate's attack (floor 5 dB) and peak over
average (floor 9 dB).

| Song, bus clip | Loudest 8 bars | Held by | Lost before / in master | Drops' attack | Drops' peak/average | Limiter |
| --- | --- | --- | --- | --- | --- | --- |
| 66, 0 | -9.52 LUFS | | 0.49 / 3.40 dB | 15.3, 11.4, 13.0 | 9.5, 10.0, 10.0 | 4.3 dB |
| 66, 1 | -9.50 | | 0.64 / 2.84 | 15.5, 12.0, 13.3 | 9.5, 10.0, 10.0 | 3.8 |
| 66, 1.5 | -9.49 | | 0.78 / 2.41 | 15.8, 12.3, 13.5 | 9.5, 10.0, 10.0 | 3.4 |
| 66, 2 | -9.57 | | 0.95 / 1.74 | 16.4, 12.8, 14.0 | 9.5, 10.0, 10.1 | 2.7 |
| 66, 3 | -9.67 | | 1.25 / 0.65 | 17.4, 13.8, 14.6 | 9.5, 9.9, 10.1 | 1.4 |
| 99, 0 | -11.38 | a quiet section | 2.01 / 0.99 | 8.6, 8.7 | 12.5, 12.6 | 2.0 |
| 99, 1 | -11.21 | a quiet section | 2.13 / 0.70 | 8.8, 8.8 | 12.4, 12.5 | 1.7 |
| 99, 1.5 | -11.10 | a quiet section | 2.28 / 0.59 | 8.7, 8.7 | 12.3, 12.4 | 1.8 |
| 99, 2 | -10.03 | | 2.39 / 1.42 | 7.5, 7.5 | 11.3, 11.3 | 3.6 |
| 99, 3 | -9.86 | | 2.65 / 0.80 | 8.1, 8.2 | 11.1, 11.1 | 1.7 |

**The music giving way to the singer** (`devices.clear("voice_over_music")` on a bus of the music tracks, keyed by the voice):

| | Song 66 | Song 99 |
| --- | --- | --- |
| Music at 1-4 kHz while sung, median change | -1.96 dB (123 s) | -2.03 dB (161 s) |
| While nobody sings | 0.00 dB | 0.00 dB |
| Back within 0.5 dB after a phrase, median / 90 % | 160 / 248 ms (7 ends) | 0 / 14 ms (14 ends) |
| Singer over that music, per sung bar | 18.4 to 20.4 dB (81 bars) | 17.0 to 18.8 dB (104 bars) |
| Instrumental's level in bars where nobody sings | +0.000 dB | +0.000 dB |

On song 66 the return is over the 150 ms asked; the device's release (200 ms, the devices builder's preset) sets it.

**Timing** (`delivery.beat_offsets`, kicks): the record's kicks against the new grid lie -0.8 ms (66) and +0.2 ms (99), ours
-1.0 to -2.9 ms. The delivery's 5 ms rule passes with no special case.

## Every stage of a whole run (2 January)
Method: store song 99, a house piano draft ("built drops", 125 BPM): 99 tracks, 164 bars; train 4 as merged at `780e3a4e`;
each stage in a process of its own, summed PSS of its tree sampled, 4 cores, 15 GB. One run each; audio outside Git.

| Stage | Peak | Minutes | |
| --- | --- | --- | --- |
| folder (`deck.make` and the first reading) | 6.3 GB | 15.5 | over 6 |
| draft | 3.8 GB | 38.4 | the slowest |
| render | 5.1 GB | 11.5 | |
| engineer | 6.6 GB | 12.2 | then crashes in `lead_level.band_double`; its CLI also refuses a draft's score as written |
| `checks.check` | over 10 GB, 9+ with tracks summed one at a time | | the checks builder's; 8.4 GB, 11 min, with no dry copies kept |
| gate | 1.9 GB | 0.4 | |
| delivery | 4.8 GB | 5.1 | stopped at its own rule: Surge XT is not on this machine |

## After that table (2 January)
- **folder**: 5.63 GB, the same files byte for byte (`one_tempo.polish`, `hit_damage`, `one_tempo._rises`,
  `bar_mend` letting lost maps go). These are the DJ's deck builder's files.
- **draft**: 416 s (from 38 min), with auditions heard tracks-only (craft's `06fefa6d`); the same score on two runs.
- **render**: 521 s at 4.18 GB with three track builders, on the same 99-track score, cold.
- `checks.check`, engineer, delivery: their owners' work; not measured again here.

## Cold render, master and the chain after a draft (2 January)
Same method (one run each, 4 cores); songs 66 and 99.
- **cold render**: song 66 200 to 145 s (about 3.5 GB), song 99 416 to 312 s (4.8 GB): longest builds first (takes, then the
  kit's long-tailed parts), kit hits computed side by side, one BLAS thread in each builder. Mix and every track bit for bit.
- **master**: song 66 26.5 to 22.2 s, song 99 55.5 to 49.5 s; output bit for bit (`tests/test_lean_master_same.py`).
- **warm render**, song 66: 45 s.
- **draft's last act, tried and taken out** (lead's decision): a draft that built its final score's tracks ahead only moved
  about 120 s from the engineer's first render into the draft command (song 66), nothing saved in sum.
- **cache key**: what the studio writes into a song's folder during a run (`producer.json`, `takes.json`) is not part of the
  song's identity; `takes.json` had made every kept track miss.
- **attack floor** (lead's decision): the master keeps at least 5 dB of a hit's attack, or all that went in when less came in.
- **quiet sections** (lead's decision): one may lose more than 1 dB of peak over average to the master while it keeps 11 dB
  (`QUIET_LEAST_DB`, on this module's scale: largest sample over mean power). The lead's 11 was set from releases read as peak
  less loudness, which is not the same number: on noise the two differ by -2.9 dB (bass-heavy) to +6.1 dB (white). To be
  settled by reading those releases on this module's scale. Not measured on a song.

## Not done, on purpose
- The yardstick's `onset_ms` (start a slow-to-strike sound early) is not applied: a hit stays on its sample. `nudge_ms` does it
  by hand.
- Balance is per track, so two percussion tracks each stand at the percussion level.

## Limits and what is missing
- The disk cache is not shared between machines, and any change to the producer's sound code makes every track anew.
- A few bars cost a whole mix-down (30 s here), because the master's gain is the whole remix's.
- Kick hits are identical as the instrument makes them; after the club kick strip they differ by up to 6 % of peak, because the
  desk's detectors work on blocks of 32 frames and hits fall into them differently (`devices`).
- `masked_bars` is loudness by band, not a model of hearing.
- A worker process is forked; where there is no `fork` (Windows) tracks are made one after another.
