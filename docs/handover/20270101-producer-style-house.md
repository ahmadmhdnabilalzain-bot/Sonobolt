# Producer: the house style (builder `style-house`, 1 January 2027)

**Files:** `src/djai/lean/producer/styles/house.toml`, `docs/research/STYLE-HOUSE.md`,
`tests/test_lean_producer_style_house.py`. Branch `claude/producer-style-house-20270101`.
**State:** implemented; drum timing measured; nobody has heard anything.

## What it is
One style file with four variants (`variant` = `piano`, `tech`, `slap`, `deep`, also in the names): 33 drum patterns with fills,
11 bass rhythms, 6 chord rhythms, four arrangements (one a variant), transitions, balance, ducking, sends, width, loudness.

## How it was checked
- The loader's own checks (`styles.problems("house")`, and the club builder's tests) against their branch at `c47f8d6`.
- Every drum pattern rendered with `booth/drummachine` (211 hits, worst 0.8 ms off) and `generative/compose` (165 hits,
  worst 3.3 ms; 46 ghost hits not measurable there). Table in the research page. The test repeats the first for all patterns and
  the second for ten.
- The club branch (`519f885`) is merged into this one, at the lead's word the first time, so its checks and ours run here.

## Limits
- The research is search-result summaries: the article pages are blocked by this environment's network settings. Every
  pattern and most numbers are our judgement, marked as such.
- Loudness targets are quoted figures of uncertain sampling; none for slap house. No record was measured.
- Sound names are families (`kick`, `hat.open`, `bass`, `keys`, `pluck`, `lead`); what each should sound like is in `want`
  and `words`. Which real sounds answer to them depends on the sound builders.

## What the shared format lacks (`styles.py` was not changed)
Variants now have their own patterns, arrangements and `[variants.<name>]` tables (tempo, swing, balance, duck, master, bass
sound); the tables were added after the promises builder showed that the words alone gave all four 124 BPM and -9 LUFS.
Left: a variant cannot change which roles play, so "slap leaves the chords out of its drops" stays words and arrangements.

## Tried on a real song
`docs/proof/producer-house-s99/`: a hand-written score for store song 99, drop on the song's recorded hook: 44 checks ok,
10 unsure, 1 fault (the motif check does not see a recorded lead), 75 % of the distinct lines by `voice_plan.share` (an
earlier count of mine, "all 11 lines", was wrong: that version kept 60 %). Width and 2-8 kHz are given before and after
beside 243 releases there. A hit still loses 4.7 dB of attack in the master. No person has heard it.

The style file took from it: the drop's tune is the song's recording, the song's own instruments stay under the singer, the
bass runs through, and the arrangement `piano: the song's hook is the drop`.

## Later the same day
- From one house remix of a sung disco song (read by the lead from its split parts; an example, not a standard): three drum
  and bass or chord patterns, and the arrangement `piano: beat first, the hook cut over chords`. Not tried in a render.
- Balance: hats, percussion, bass, chords and lead as the production builder measured them against four remixes' drops
  (on another song and pattern set than mine); `song` -10, so the song's instruments lie 9 dB under the voice.
- The club builder's general rules: house takes `drop_lead`, `layer_under_db`, `light`, `under_singer_db`, `bass_with_beat`
  and `lines_kept`; it refuses `new_chords` (house plays chords and pads under the singer), `bass_line_match` (house basses
  are their own figures on the chord roots) and `build_bars` (`deep: voice first` has no build on purpose). The `[rules]`
  block is **not yet in `house.toml`**: four tests of the club builder take house to have no rules and have to change with it.

## Song 100 from the draft tool
`docs/proof/producer-house-s100/`: the draft tool and the mix engineer; one hand step (the build proposer's song bar). Gate 1
fault, 5 check faults, each named with its owner there; 60 % of the lines.

## Builds and width on song 99 (later)
Two different builds from the build tool (bass out for all of the first, kept to the last two bars in the second; 6 and 4
dB under their drops; 4.2 dB apart). Width held to the lead's mono rule (no third octave loses much over 1 dB; one build
loses 1.8 dB at 8 kHz): the sung chorus is 0.94 left-right. Shaker and hats are narrowed in the score; their samples are as
wide as they are loud at 12.8 kHz (`kit.house_shaker`, `kit.house_openhat`, `kit.house_hat`: for the hits builder).

## Sound names and rules
House names real sounds and carries the general `[rules]`; `tests/test_lean_producer_style_sounds.py` holds every style and
example to existing sounds and lists the bare family names afro house, amapiano and reggaeton still use.

## Train 6 on songs 41 and 100 (2 January 2027)
Four commands per song, no hand step between them (booth folders built earlier), train 6 at `8c885a3e`; 9 of 40 sound packs on
the machine. Measured; nobody has heard any of it. Gate and checks are that tree's; "newer" is `d90f1dfa`'s tone and score-only
checks read on the same mixes, nothing rendered.

| | 41 piano | 100 deep | 100 piano (forced) |
|---|---|---|---|
| gate faults | 0 | 0 | 1: `running_bass` (bars 9-16, 41-48, 97-104, 121-128) |
| check faults | `tone`, `lead_share` | `tone` | `tone` |
| newer checks | `lead_share`, `notes_in_key` (bars 66, 68, 70) | `tone` (4032, 5080 Hz), `notes_in_key` (bars 12, 16) | `tone` (400, 5080 Hz) |
| distinct lines kept | 88.5 % | 73.6 % | 71.5 % |
| first drop, bar | 25 | 25 | 49 |
| loudest 8 bars, LUFS (asked) | -10.7 (-9) | -10.2 (-10) | -9.8 (-9) |
| beat steadiness | 0.77 | 0.81 | 0.79 |

- 41, third hook drop: the singer stands 2.7 dB over the drums (3 needed; 4.3 under in an older score). His clarity per line
  reads 0.63 (median, bars 113-121; the same lines in the song 0.70-0.71; 0.27 in the older score).
- 63 Hz in 41's drops is the kick (86 %; bass line 14 %).
- Seconds and GB (draft, engineer, play, gate): 41 516/3.9, 1187/6.0, 480/7.6, 11/1.2; 100 deep 581/4.1, 1174/6.0, 443/8.4,
  12/1.3; 100 piano 342/3.8, 813/4.7, 370/6.8, 10/1.2.
- Not solved by the style file: a clap or a piano doubling cannot fill 41's thin third octave at 3200 Hz without costing the
  singer or the lead (tried on the older score, so neither is in `house.toml`).
