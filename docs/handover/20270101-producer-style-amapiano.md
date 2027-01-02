# Producer part: the amapiano style (DJAI-685), 1 January 2027

Branch `claude/producer-style-amapiano-20270101`.

## What it is
- `src/djai/lean/producer/styles/amapiano.toml`: soulful, club (log-drum led) and pop-crossover kinds in one file; 30 drum
  patterns (25 and 5 fills), 12 log drum phrases, 5 chord rhythms, 4 arrangements, transitions, balance, master.
- `docs/research/STYLE-AMAPIANO.md`: sources, what is sourced and what is our judgement, limits.
- `tests/test_lean_producer_style_amapiano.py`: content and render checks. It skips until `styles.py` is beside it.

## State
Implemented. The file passes `styles.problems` (format of commit 2ae8dc3 on the club-style branch), and with that branch laid
over this one both style test files pass. The club-style branch is merged in here; with the basses branch laid over it, 35
tests pass (about 7 s), without it one skips. Measured: where the patterns sound, and the phrases on `bass.log` (research page).
Not accepted by ear: nobody has heard anything.

## Choices taken
- Shakers sit under the `hats` role (no shaker role in the format).
- `bass.log` exists on the basses branch. The other families (`shaker`, `rim`, `perc`, `clap`, `kick`, `hat`, `hat.open`,
  `keys`) are to be matched to the sound modules when they exist.
- The variants are told apart in `words`, the pattern names and the arrangements; the format has one balance, swing and
  loudness per style, so the soulful and club offsets are written as advice on track levels.
- `most_stretch` 0.10.

## What is missing or wants the lead
- The renderer must swing note starts the way the file assumes (the second sixteenth of each pair late): notes that should not
  slide stop a quarter step short, which covers swing up to 0.2.
- `[duck]` only ducks under the kick. Here the chords should also give way to the log drum (a score can: `duck.by`).
- The score's `stretch` (0.5, 1, 2) leaves 66 to 98 and 131 to 195 BPM out of this style.
- Loudness on real records was not measured by us (preview services refused by the network); the file's -9.5 LUFS is a
  judgement.
- Maqam chord advice is untested on any song. No real song was rendered.

## Proof on a real song (store song 100, 1 January 2027)
The style's `fits` likes song 100 (117.98 BPM) best of 66, 99 and 100. A score was written by hand (no model), on the join
branch with this branch and the newer synth and ears commits: singer whole and in order at their own pitch in passages of
34, 30, 32 and 16 bars, one 4-bar line returning in the three drops, all drums, log drum, keys and pad new. 117 BPM (pop
variant), 180 bars, 6:09, master asked -9.0 LUFS (the original measures -9.5).
Files beside this page: `...-song100.score.json` (without key and chord names) and `...-song100.checks.json`.
**Measured:** 30 ok, 0 fault, 3 unsure (drop 2 only 0.2 over the last chorus; `shaker` and `clap` read 12 to 20 ms late;
keys rub 18 % of held notes, over 15 % is worth a look), 2 not measured (no tune was read). **Nobody has heard it.**

Rounds: 1 had no fault; 2 moved the returning line and brought old drums with it (flam, fault); 3 is the kept one.

Found on the way, for the builders:
- `sounds_synth` and `sounds_instruments` both register `mallet.marimba` and `mallet.kalimba`: no sound loads on the join.
  The trial renamed the synth two in a throwaway tree.
- `voice.take` without word timings: a cut inside a phrase silences up to 40 % of the whole phrase (song bars 18 to 20:
  -61 dB, sung). The desk then raised that near-silence by 38 dB and no check said so.
- `render` and the balance check load the style without the score's `variant`.
- No tune and no sections were read for this song (folder made with `--no-sections`, so nothing was looked up online).
- The material handover page with the fetch steps is on no branch. Used: `gate.inputs`, then `booth.deck` (about 9 minutes).
- One render with its checks takes about 7 to 8 minutes here (2 workers, `OMP_NUM_THREADS=2`).

## Whole amapiano remixes of songs 66, 99 and 100 (2 January 2027)
Written by rules, no model asked: `20270101-producer-style-amapiano-remix.py SONG_FOLDER OUT.json [--cure FILE]`, the drum cure
made by `20270101-producer-style-amapiano-cure.py SCORE.json CURE.json`. Audio and scores stay outside Git. 112 bars at 117 BPM:
intro 8, verse 16, chorus 16, build 8, drop 16, verse 16, build 8, drop 16, outro 8; the singer in three 16-bar stretches; log
drum on the chords' roots E1 to Eb2, kick from `kick_choice`, builds from daw-survey's proposer (`buildups_fit`). **Measured
only; nobody has heard them.**

**The cure** is now the style's `[drum_bus]` table (`amapiano.toml`): one soft clip 2 dB under the bus's own peaks, then a
3:1 at -16 dB. The first cure clipped 10 dB, over the rule of 2 dB a stage, and was replaced. The studio does not read the
table yet; `20270101-producer-style-amapiano-cure.py` puts it on the score, with the log drum up 4 dB.

| song | gate lines not "pass", before the cure | after (2 dB clip) | finished LUFS / peak over average | drop over build, LU (3 asked) |
|---|---|---|---|---|
| 100 | running_bass, build, peaks, loudness | build | -10.7 / 10.8 | 3.3, 2.6 |
| 99 | build, loudness | build, kick (body read at 52 Hz, off the key: the bus bends it) | -9.0 / 9.4 | 3.2, 2.4 |
| 66 | running_bass, build, peaks, loudness | build | -10.0 / 11.0 | 4.7, 2.7 |

Without the cure the finished files stood at -12.9 to -14.5 LUFS and 15 to 16 dB. At a threshold of -14 dB, 66 missed the
loudness line by 0.15 dB; at -18 the second drop of 100 left the third-octave range; -16 is what passes on all three.

**The two build rows.** `builds_differ` passes on all three. `build` fails on all three: the proposer's pairs (riff or chord
pulse, then the quiet kind) pass in its own sketch, but in the whole remix the gate reads no climb ("0 bars, lows at once,
no gap"), and the second drop stands under 3 LU over its build. Builds shaped by hand on 100 pass the gate and the desk at 16
bars each (`...-builds16.py`; 9 and 11 bars of climb, +11 and +13 dB, 4.6 and 6.2 LU under the drops), **but the checks'
`builds` line faults them** (the level falls 6.7 to 7.9 dB before the hole): the two judges disagree. The shapes went to the
build tool's owner.
