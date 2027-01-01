# Reggaeton on a real song: store song 44, by hand, no paid model (1 January 2027, DJAI-685)

The style file was used to write a whole score for one song of the library, played on the joined producer tree and corrected
until no check was a fault. **Nobody has heard it.** Checks are measurements and leads, not verdicts.

## The run

- Song 44: 96.0 BPM, 72 bars, its parts from the private release; song folder made by `booth.deck.make`; everything outside Git.
- Tree: `claude/producer-join-20270101` at `5ea111e6` and later, with this branch's style file. Made sounds only: the recorded packs
  were not fetched, so no recorded drum or instrument was tried.
- Score: [`reggaeton-proof/s44-score.json`](reggaeton-proof/s44-score.json): variant `pop`, 96 BPM (the song's own, so the singer
  is not stretched), 96 bars = 4:00, 23 tracks, drum and bass buses. Written by a throwaway script from the style's own patterns
  and clips; the hook is new, because no tune was read from the song.
- The singer: song bars 1 to 37 and 37 to 57.75 in order at their own pitch; one line (bars 49 to 53) returns once; the ad-libs
  of bars 65 to 73 follow. Not used: bars 57.75 to 65, where the voice part is silent up to 66.4 by the material's reading.

| Render | Faults | Unsure | OK | Loudness (asked -8.5) | Onsets a second (song 7.6) | What changed before it |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 7 | 2 | 23 | -10.3 | 5.1 | first score, 90 bars |
| 2 | 3 | 2 | 27 | -9.5 | 5.4 | 4-bar phrases, no singer in the outro, drum bus clip, low end out before the drop, drop layers |
| 3 | 2 | 3 | 27 | -9.5 | 5.4 | drop lifted by level moves, harder bus clip |
| 4 | 1 | 4 | 27 | -9.2 | 5.4 | kick and snare strips without added attack, each clipped |
| 5 | 1 | 3 | 28 | -8.8 | 5.7 | a quiet straight-sixteenth shaker in the full sections |
| 6 | 0 | 5 | 27 | -8.7 | 6.2 | that shaker in intro, builds and outro too |

Final, render 6 (`checks.check`): 0 faults, 27 ok, 5 unsure, 3 not measured.

- Unsure: `energy_loud` (-8.7 against the song's -8.6), `energy_hits` (6.2 onsets a second against 7.6, with 2.21 times the attack),
  `energy_sections` and `drop_strongest` (the drop is 0.3 under the strongest sung chorus on the checks' strength figure),
  `balance` (the added shaker sits 6 dB under what the style says for percussion, on purpose).
- Not measured: `hook` and `tune` (no tune read), `breaks_lower` (the score has no section of the kind `break`).
- Read as ok, among others: voice within 1 ms of its place; no old drums heard in the takes; drums within 12 ms of the grid;
  new instruments 4 cents from the singer; -1.1 dBTP; low end +2.5 dB over the song's at equal loudness.

Time on this machine (2 threads, one worker): about 200 s to render and 115 s to check one 4:00 score of 23 tracks.

## What the run changed in the style

- A percussion pattern of straight sixteenths (`shaker: straight sixteenths`): without one, a full reggaeton section counts far
  fewer onsets than a sung pop original.

## What was hard, wrong or missing, by builder

1. **Material and tunes**: `tunes.py` is still the stand-in, so a real song gives no tune and no voice range. The hook had to be
   invented, and `hook` and `tune` cannot be checked.
2. **Renderer and checks**: a score's `variant` is ignored: balance, width, loudness, channel chains and the `balance` check are read
   from the style's name alone.
3. **Renderer**: the style's `[duck]` and `[sends]` tables are not applied; the score has to write them. Say so in the manual, or
   apply them.
4. **Renderer and devices**: `master` in a score takes only `lufs`. With the reggaeton preset the first score reached -10.3 for
   -8.5 asked, limiter at its 8 dB; -8.7 needed clips written by hand on the drum bus, bass bus, kick, snare, clap and voice.
5. **Drums**: `clap.tight`, `clap.house` and `clap.club` are loudest 20 to 31 ms after their note (house and club also rise
   steepest 21 to 25 ms late); the check read `clap.tight` 15 ms behind the snare. `clap.snap` is on time.
6. **Checks**: `energy_hits` faults a sparse style whose attack is about twice the original's; at 96 BPM it was only escaped with a
   sixteenth shaker through nearly every bar, and `ok` (7.2 a second) is out of reach without thirty-seconds.
7. **Styles**: `fits` chooses the variant by tempo alone, so a pop song at 96 BPM is offered `classic` (usual 96) before `pop` (95).
8. **Devices** (already repaired upstream): `score.check` crashed on any `strip` or `buses` (`devices.problems` missing) at
   `5ea111e6`.
