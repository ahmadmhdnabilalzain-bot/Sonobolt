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

## Song 100 from the tools only
`docs/proof/producer-house-s100/`: the same house form, one constant chosen by hand (a build's level), and the list of what
the tools cannot do. 73 % of the lines; gate 0 faults (loudest 8 bars -9.0 LUFS); 2 check faults (`energy_curve`,
`vocal_space`).

## Builds and width on song 99 (later)
Two different builds from the build tool (bass out for all of the first, kept to the last two bars in the second; 6 and 4
dB under their drops; 4.2 dB apart). Width held to the lead's mono rule (no third octave loses much over 1 dB; one build
loses 1.8 dB at 8 kHz): the sung chorus is 0.94 left-right. Shaker and hats are narrowed in the score; their samples are as
wide as they are loud at 12.8 kHz (`kit.house_shaker`, `kit.house_openhat`, `kit.house_hat`: for the hits builder).

## Sound names and rules
House names real sounds and carries the general `[rules]`; `tests/test_lean_producer_style_sounds.py` holds every style and
example to existing sounds and lists the bare family names afro house, amapiano and reggaeton still use.
