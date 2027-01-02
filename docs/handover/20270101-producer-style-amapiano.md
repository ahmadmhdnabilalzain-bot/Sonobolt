# Producer part: the amapiano style (DJAI-685), 1 January 2027

Branch `claude/producer-style-amapiano-20270101`.

## What it is
- `src/djai/lean/producer/styles/amapiano.toml`: soulful, club (log-drum led) and pop-crossover kinds in one file; 30 drum
  patterns (25 and 5 fills), 12 log drum phrases, 5 chord rhythms, 4 arrangements, transitions, balance, master.
- `docs/research/STYLE-AMAPIANO.md`: sources, what is sourced and what is our judgement, limits.
- `tests/test_lean_producer_style_amapiano.py`: content and render checks. It skips until `styles.py` is beside it.

## State
Implemented and measured on six songs (last section). `tests/test_lean_producer_style_amapiano.py`: 37 pass (about 10 s).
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
Made by a script of my own, since retired: the draft does its work now (see "From the draft alone" below). 112 bars at
117 BPM: intro 8, verse 16, chorus 16, build 8, drop 16, verse 16, build 8, drop 16, outro 8; the singer in three 16-bar
stretches; log drum on the chords' roots E1 to Eb2, kick from `kick_choice`, builds from daw-survey's proposer
(`buildups_fit`). **Measured only; nobody has heard them.**

**The cure** is the style's `[drum_bus]` table (`amapiano.toml`): one soft clip 2 dB under the bus's own peaks, a 3:1 at
-16 dB with 7 dB of make-up (the strip takes 7.1), and percussion, clap and shaker attacks turned down 9 dB at their source.
No single drum makes the bus's 21 to 24 dB peak over average: it is sparse hits adding up (softening those three took it from
24.2 to 21.4 before buses). The first cures (a 10 dB clip; no make-up) were wrong and are replaced. The studio reads the
table now.

| song | gate lines not "pass", before the cure | faults after | finished LUFS / peak over average | builds: drop over the four bars before |
|---|---|---|---|---|
| 100 | running_bass, build, peaks, loudness | none | -10.2 / 11.4 | 3, 3 dB |
| 99 | build, loudness | none | -9.6 / 10.8 | 4, 3 dB |
| 66 | running_bass, build, peaks, loudness | none | -10.1 / 11.4 | 5, 3 dB |

Gate of the checks branch at db82c1ec: `build` and `builds_differ` are remarks now; `lead_share` is a remark too (the tune
0 to 1 dB over the drums). Builds are daw-survey's proposed pairs. The two hand-shaped 16-bar builds (`...-builds16.py`) read
1 and 3 dB under their drops. "lows gone" reaches back past an 8-bar build (up to 24 bars) and into the verse before it.

**Production's engineer** (`producer.engineer`) on the same three scores, then left as he made them:

| song | LUFS of the two drops, before -> after | peak over average | what he stopped on |
|---|---|---|---|
| 100 | -10.2, -10.3 -> -9.7, -9.6 | 11.4 -> 10.9 | both builds lose 2.4 dB at 10 to 13 kHz in mono (an effect or bus, not a track); drop 2 a little under -9 |
| 99 | -9.7, -9.8 -> -10.5, -10.4 | 10.7 -> 11.5 | builds lose 2.4 and 1.9 dB up there; drop 2 under -9 |
| 66 | -10.2, -10.1 -> -9.0, -8.9 | 11.4 -> 10.2 | builds lose 2.0 and 1.1 dB up there |

His finish line is met on all three. He lays a 2 dB clip of his own on the drum bus, a second one after the style's.

## From the draft alone (2 January 2027)
`draft`, then `engineer`, and no value of mine. What the script did by hand is a rule now:

| by hand before | the rule now | where |
|---|---|---|
| log-drum phrases from the style | a style whose bass is `bass.log*` gets one log-drum track: a phrase of each section's energy over the song's chords, none in a build, the bar before a drop empty; which phrase comes where is the song's number; the last drop takes "last drop" | `draft.py` |
| a verse phrase under the singer | a quiet break still takes a verse phrase (energy at least 0.4), never the one-note tease | `draft.py` |
| the log drum's level | set section by section from the low end between the kicks, as the studio's own bass is | `bass_line.levelled` |
| which form, which variant | the style tool picks both for the song | `draft.py`, `styles.py` (other builders) |
| the drum bus cure | `[drum_bus]` | `amapiano.toml` |
| the low end in a long intro | in a mix-in of 16 bars or more the log drum comes in at bar 9, thin and soft | `draft.py` |
| the kick's peaks | `devices_presets.SOFT_KICK_CLIP` on the kick track alone | `draft.py`, devices |
| the shaker's level | the level its sound asks for (`-9` for the kit shaker); `shaker.bright`, which asks for none, is written 3 dB lower | `draft.py` |
| a log phrase that ends up over the kick | "pop: chorus pocket" keeps out of the drops: it rests before two kicks of four, and the level finder filled that room by level | `amapiano.toml` |
| log drum against kick | in no drop may the log drum stand more than 3 dB over the kick at 40 to 63 Hz (our judgement: no released amapiano was read); a drop over it takes another phrase and is levelled again, twice at most, then is named | `draft.py` |

**The kick clip, on song 99, same file without and with:** drop attack 8.37 -> 7.96 and 10.78 -> 10.24 dB, loudness
-12.36 -> -10.87 LUFS, limiter 4.16 -> 3.70 dB, room before the kick still passing, `kick_sound` the same line. The second
fall is 0.54 dB: 0.04 over the line set beforehand, kept by the lead because the attack is still 10.2 dB, twice the floor.


## Six songs by the draft alone, final reading (2 January 2027)
`draft`, `engineer`, `gate`, `checks`; no value of mine. Songs by store number. Each row is from the code named in it (the
newest run of that song); the later fixes reach only the songs run again. **Measured only; nobody has heard them.**

| song | code | draft, min | first drop | bars | singing kept | loudest 8 bars, LUFS | gate faults | check faults |
|---|---|---|---|---|---|---|---|---|
| 66 | 8c885a3e | 8 | 49.2 s | 156 | 74 % | -9.0 | 0 | tone (12.8 kHz), singer_clear, old_drums |
| 99 | 8c885a3e | 11 | 49.2 s | 160 | 70 % | -9.9 (-9.0 asked) | 0 | lead_share |
| 41 | d90f1dfa | 10 | 49.2 s | 136 | 88 % | -9.1 | 0 | limiter, singer_clear, old_drums |
| 95 | 7115bc6f | 6 | 91.8 s | 132 | 71 % | -9.5 | 0 | tone |
| 100 | 4c03fc25 | 4 | 91.8 s | 136 | 76 % | -9.4 | 0 | tone |
| 123 | d90f1dfa | 10 | 53.3 s | 136 | 85 % | -9.1 | 0 | tone |

No draft was reported over its 10 minutes (the wall time above includes loading).

| song | BPM | kind | drum set | form | leads the drops | log drum minus kick, 40 to 63 Hz, per drop, dB |
|---|---|---|---|---|---|---|
| 66 | 117 | club | snap | opens on the hook | the singer's hook | +0.2, +1.8, -1.9, -5.5 |
| 99 | 117 | club | rim | opens on the hook | the singer's hook | -2.8, -1.6, -2.3, -0.1 |
| 41 | 117 | club | piano | opens on the hook | the recorded hook; `keys.tine` in the sung drop | -6.8, -4.2, -0.9, -6.1 |
| 95 | 115 | pop | piano | sung drop, then played drop | the singer; the recorded hook | -3.3, -1.8 |
| 100 | 115 | pop | snap | sung drop, then played drop | the singer with `keys.tine`; the recorded hook | -3.1, -2.1 |
| 123 | 108 | club | piano | opens on the hook | the singer's hook; `keys.tine` in the last drop | -0.7, -1.9, -4.3, -3.3 |

Before the fixes the sung drops of 95 and 100 read +7.7 and +7.2 with no gate or check line saying so. In the first 120 ms
of a kick the kick leads in every drop of the six.

**Open**
- 66: the s sounds (voice chain; they stay without the shaker) and old drums in one take (the styles builder's rule). The
  12.8 kHz was the bright shaker: 3 dB lower passes on the same score (7b0f14d5; the song was not drafted again).
- 99: 0.9 dB under the asked loudness (a quiet section holds the master) and the singer 1.4 to 2.0 dB over the drums in two
  drops, 3 needed.
- 41: drum hits of the sung drop rise 4.8 dB (5 wanted), s sounds, old drums in one take.
- Tone, 95, 100 and 123: one drop each at the edge of the releases' range between 126 and 504 Hz.
- The engineer's and gate's low-end reading: one stray low hit of the old backing under a bare voice is taken for a kick
  and only 2 of 16 beats are read (seen on 95 before the fix; with the bass builder).
- Outside drops the pocket phrase can still be turned up strongly (100, the ride after verse 1: +7.9 dB); the kick check is
  for drops only.
- Sameness: four of six are the club kind with the same form, the two others pop with the other form; no song got the
  soulful kind. Log phrases, drum sets and chords differ; form and feel much less.
