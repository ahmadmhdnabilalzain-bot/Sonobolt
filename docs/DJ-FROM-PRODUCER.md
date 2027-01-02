# What the DJ takes over from the producer (DJAI-716, DJAI-698)

The owner, 1 January 2027: the DJ would benefit a lot from the upgrades that came with the producer. This is the list to
build from. **State: a plan. Nothing here is built into the DJ, and no gain is measured yet.**

| # | Producer's part | What the DJ has today | What it could change in a mix |
|---|---|---|---|
| 1 | Build-ups: several kinds, 4 to 16 bars (`buildups.py`, `risers.py`) | 40 made effects, an echo-out with a riser, the song's own roll (`fx.py`, `fills.py`) | changes that differ from one song to the next, and real builds into a drop |
| 2 | Singer: clean cuts at pauses, breaths, loops (`voice.py`) | cuts at words and phrases (`edge_words.py`, `phrases.py`) | cleaner voices over another beat, a sung loop that leads into the next song |
| 3 | Song reading: hook, emotional peak, dips | sections and an energy number (`sections.py`, `energy.py`) | better places to come in and to leave |
| 4 | Drum kits, groove maker, rhythms chosen for a song | drums of the songs themselves (`beat_layer.py`) | a bridge between two styles or two tempos |
| 5 | Kick and bass made to fit each other (`kick_choice`, low checks) | the bass swap between the two songs | no two basses or kicks fighting in an overlap |
| 6 | Mix and master: loudness by section, standards of many releases | limiter and even loudness (`mastering.py`, `levels.py`) | a mix that keeps its lifts |
| 7 | Versions: DJ, radio, instrumental, voice only (`render_versions.py`) | one intro edit a song | the DJ orders the version he needs from the producer |
| 8 | The listening model as a describer, not as a judge (it failed five tests as a judge on 1 January 2027, see HANDOVER) | the DJ hears each song he judges | he asks what is there, and uses an answer only when a measurement or a second passage agrees; he never picks one of two ways by it |

## Rules
- LIWA 1 comes first and does not change: its engine stays as it is until the 99 songs are delivered.
- Every tool comes in behind a switch that is off; with the switch off the two approved songs keep their bytes.
- A switch goes on for good only when the same mix with it beats the one without it, measured, and heard in both orders.
- The owner's rules for a mix stay: no shouts, nothing made by others' models, the ceiling of the Mix product.
- One code for both: the DJ calls the producer's module, no copy of it.
