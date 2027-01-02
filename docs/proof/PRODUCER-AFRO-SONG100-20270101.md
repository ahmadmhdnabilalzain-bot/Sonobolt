# Producer: store song 100 remixed in Afro house, by hand (1 January 2027, DJAI-685)

**Implemented and measured. Nobody has heard it.** No paid model and no listening model was used; a builder wrote the score as
the producer would. Numbers below are the studio's own checks on the finished audio; they say nothing about taste. Audio stays
on the build machine.

## Result
Score: `PRODUCER-AFRO-SONG100-20270101.score.json` (122 BPM, 136 bars, 268 s, 23 tracks). Of 36 checks on the newest joined tree: **32 ok, 0 fault,
3 unsure, 1 not measured** (round 6). Master -9.4 LUFS integrated (ffmpeg `ebur128` reads the same), loudness range 2.0 LU, true peak
-1.0 dBTP (ffmpeg -0.9), limiter at most 8 dB. The original song reads -9.9 LUFS.

The singer is whole and in the song's order at its own pitch: song bars 9-57 at remix bar 17, song bars 81-129 at bar 73, and
one line (song bars 46-49) once more in the break. Every instrument and drum is new. Low end +8.5 dB against the original;
voice within 4 ms of its place; new instruments 2 cents from the singer. A marimba plays the song's own hook (as the studio
read it) at bars 9-16, 65-68 and 121-128: 100 % of its notes keep the contour and 98 % start where they should.

| Bars | Section | Song bars |
|---|---|---|
| 1-16 | intro, drums; hook on marimba from bar 9 | |
| 17-40 | verse 1, verse 2 | 9-32 |
| 41-48 | build, kick out | 33-40 |
| 49-64 | drop 1 | 41-56 |
| 65-72 | break: hook on marimba, then the returning line | 46-49 |
| 73-96 | verse 3, verse 4 | 81-104 |
| 97-104 | build, kick out | 105-112 |
| 105-120 | drop 2 | 113-128 |
| 121-136 | outro: hook on marimba to bar 128, then drums | |

| Measured (final render) | Value |
|---|---|
| Onsets a second, remix / original | 7.5 / 5.8, 3.5 times the attack |
| Steadiness of the beat | 0.69 / 0.28 |
| Brightness above 4 kHz against the original | +0.9 dB |
| Singing heard | 100 bars, 74 % |
| Old drums found in the takes | 0 % |
| New instruments rubbing the voice's held notes | 16 % (over 25 % is looked at) |
| Bars where lead or chords cover the words | 0 of 100 |
| Second drop against first | differs by 7.9 dB |
| Render / checks, 4 cores, `OMP_NUM_THREADS=2`, 2 workers | 78 s / 98 s (round 5's tree: 173 s / 173 s) |

Unsure: `drop_strongest` (drop 1 is 0.1 under verse 4 in the check's strength figure, and 0.5 is not told apart);
`energy_curve` (80 % of section pairs in the written order, 85 wanted: a build without kick measures under the outro); `tone`
(the drops are narrower between 120 and 2000 Hz than four human remixes the check holds, and 4 dB thinner at 200 Hz). Not
measured: `voice_masked`, which crashes (below).

## Rounds
| Round | LUFS | Faults | Changed for the next |
|---|---|---|---|
| 1 | -10.3 | `drums_time` (kick +34, clap +29 ms), `clicks` (bar 26) | kick.house and clap.tight; clip and glue on a drum bus; shaker peaks clipped; leaner outro |
| 2 | -9.9 | `clicks` (bar 26, another spot) | 10 ms dip in the voice; kick clipped; more drive on the bus |
| 3 | -9.4 | none | shape of energy: hats in the drops, quieter verse 2 |
| 4 | -9.4 | none | lighter verse 4 and outro, pad and higher hook in drop 2 |
| 5 | -9.4 | none | newest joined tree, which reads tunes: the hook put on the marimba (its first hearing would have been at 102 s, past the check's 95) |
| 6 | -9.4 | none | |

## How it was made
- Tree, rounds 1-5: every `claude/producer-*-20270101` branch as pushed at about 17:25 UTC, merged locally over the lead's
  branch (no conflict); `python -m djai.lean.producer.packs fetch` (1,795 files). Its tune reader was still an empty stand-in.
- Tree, round 6: `claude/producer-join-20270101` at `25bc31e4` with this branch merged in; the song folder built again.
- Song folder: `final_run.Store().fetch` as `tools/ops/gate.py` does, then `booth.deck.make` with `HF_HUB_OFFLINE=1`: 118 BPM,
  133 bars, G minor, no words, so no sections. The newest reader finds a hook, a verse line and an instrument riff without words. The folder's grid says `confidence: low` (drums off it by up to
  32 ms in places); the voice is placed on that grid.
- Chords for the new parts: the material's reading, bar by bar, simplified to triads.
- The pushed score is the rendered one without its chord list (the renderer and checks do not read it). `key` stays because
  the riser is tuned by it.

## What was hard, wrong or missing
| # | What | Whose |
|---|---|---|
| 1 | No words (the lyric reader's module is absent here): `material` gives no sections | material |
| 2 | The handover page `20270101-producer-material.md` is in no branch | material |
| 3 | `booth.deck.make` tries to download a speech model and hung for 9 minutes on a host this machine refuses | booth / set-up |
| 4 | Through the usual kick chain `kick.afro` rises most steeply 34 ms after its start, `kick.punch` 42, `kick.tech` 31; `clap.afro`, `.club`, `.house` 27 to 31 ms; shakers 12 to 15 ms | drums |
| 5 | `shaker.*` and `snare.rim` call themselves `percussion`; the styles balance shakers as hats and rims as snare | drums |
| 6 | In rounds 1-5 `drums_time` took the steepest rise, so a soft attack read as late. The newer check compares with the instrument alone and reads ok (not retried with the slow-front sounds) | checks (done) |
| 7 | `clicks` flagged one loud sample of shaker noise (round 1), and a glitch that is in the separated voice itself (song bar 18.34); it does not say which | checks |
| 8 | Nothing repairs such a click in a take; a 10 ms level dip was written by hand | voice |
| 9 | A style's `[duck]` and `[sends]` and swing do nothing unless the score writes them | renderer |
| 10 | Balance is per track: six percussion tracks each stand at the percussion level and add up | renderer |
| 11 | -8.5 LUFS is out of reach with the usual chains: limiter at its 8 dB | renderer / styles |
| 12 | A score cannot move one track a few ms early (`groove` only follows the song's drummer) | score (lead) |
| 13 | `mallet.marimba` was registered twice and no sound loaded; fixed by the synth builder before this was finished | synth (done) |
| 14 | `voice_masked` crashes on the newest tree: `checks._give_way` calls `Room(voice, setting)`, but `render_mix.Room` takes `setting` only and gets the voice through `listen()` | checks |

Limits: one song, one score, one machine. The checks are heuristics with chosen thresholds, and their author says so. The
balance check reads tracks before buses and master. Whether the remix is good is not known.
