# Producer: build-ups (1 January 2027, DJAI-683; board row 4)

**State: implemented and measured on one song. Nobody has heard any of it.**

## What there is

`src/djai/lean/producer/buildups.py`, and one tool for the agent, `build_up(from_bar, bars, style, key, kind, voice_bar,
tune, chords, not_like, seed)`. It returns the tracks, effects and chops of one build of 4, 8 or 16 bars. The two old
worked examples (`worked_buildup`) are gone: they stopped the beat and cut to silence.

- **Nine driving kinds:** `snare`, `hand_drums`, `toms`, `chord_pulse`, `swell`, `riff`, `loop`, `held_word`, `tease`.\n- **One quiet kind:** `widen_then_alone` (below).
- **In every driving one:** kick, clap and hat run on, quieter than in a drop; the kick's high-pass climbs 30, 60, 110,
  180, 300 Hz; the song's own "music" runs underneath (`music_bar`), compressed, high-passed with the kick and lower in the
  hole; the body stops at the hole (half a bar in a 4 bar build, else one bar).
- **Off the shelf, three or four a build:** noise riser, pitched riser, reverse hit, reversed voice, falling sweep, echo
  throw, growing room, climbing roll, sub drop, crash, impact.
- **Afro house and amapiano:** no snare roll and no impact unless asked; three effects.

The producer has to end his own kick, clap, hats and bass where a build begins.

**Only the song's own chords** (the lead's decision): `chords` are those the song has at those bars, moved to remix bars
(`chords_under`). Without them a build writes no chord and no bass, `chord_pulse` and `swell` are not to be had, and without
`music_bar` either there is no bed and no quiet kind. Where chords change often a build is more than the agent shows of one
tool, so `build_up` hands it over in pieces (`piece=2`), which lose nothing.

## For the checks builder

`buildups.builds_in(score)` reads a score's builds back from their `why` marks; `buildups.need_different(a, b)` gives None,
or the fault in words: the same kind twice, or more than half of the ingredients shared. Nothing calls them yet, so a score
with two equal builds is not refused yet.

## Measured

Each driving kind, 8 bars, swapped into a whole remix (`render_demo`) of store songs 99 and 100, so that it lands in a real
drop; master asked for -14 LUFS. `buildups_judge` does it. Figures over both songs:

| | released remixes (the lead's figures) | these builds |
|---|---|---|
| under 120 Hz against the whole, start to end, dB | -12 to -29 | -7 to -9 at the start, -23 to -30 at the end |
| the same in the drop | | -1.3 to -1.7 |
| 500 Hz to 2 kHz, rise, dB | 3 to 5 | 3.4 to 6.9 |
| tone centre, start to end, Hz | about 300 to 1600 | 400 to 570 at the start, 1000 to 3000 at the end |
| level, highest to lowest before the hole, dB | within 2 (the board asks 3) | 1.0 to 3.6 |
| the hole against the bar before it, dB | -5 to -7 | -4.2 to -6.8 |
| the drop against the build, dB | +3 to +7 | +5.8 to +6.4 |

Figures outside the ranges in `buildups_judge.RANGES`, both songs together (of 16 each): `chord_pulse` 1, `held_word` 1,
`toms` 2, `riff` 2, `swell` 3, `loop` 3, `tease` 3, `snare` 4, `hand_drums` 6. Mostly the tone centre (starts a little high,
`snare` ends bright, `swell` and `tease` end dark), and level swing of 3.3 to 3.6 dB in `hand_drums`, `loop`, `tease` on 99.

Tone centre is my spectral centroid (power-weighted).

## The quiet kind

`widen_then_alone`, after the owner's sixth example as the lead measured it: no beat; the chord opens wide under a soft rising
noise; in the last bar it narrows, loses its lows, and the sung line stands alone. It needs the sung line. Chosen for a second
build when `not_like` is a driving one. On songs 99 and 100: level holds within 1.2 dB, the drop is 8.0 to 8.1 dB louder; on
99, side against middle goes -11.8 to -7.6 dB then -17, lows thin 1 dB and then 8 more, the top rises 9 dB. **Far narrower
than the example** (-2 to +1 dB) and its top rises more than the example's 3 dB.

## The sung line

`loop`, `held_word` and `tease` take the line as `voice_line` [from, to] in song bars (the voice loops tool offers them) and
bring it back every 2 bars, then 1, a half, a quarter, opening and with more echo and room toward the hole.

## Turns

`turns.turns` (tool `section_turns`) gives every other border between sections one small mark: a fill, a falling sweep, a
reverse hit, an echo on the last word or one empty beat, never the same twice in a row and never over a sung word.
`turns.bare_borders(score)` names the borders with nothing; nothing calls it yet.

## The listening test: void, and the last of its kind

The lead asked an AI listener about ten kinds on song 66 beside three released passages and the build the owner refused
(last 4 bars of each build and first 4 of the drop; 92 answers). By rules fixed before, the set is **void**: the second clip
was chosen 73 of 92 times (79 %, limit 65) and no kind beat the refused build both ways round (7 needed). It is no evidence
for or against any kind. The listener also times out over about 40 s of sound. The listening path is out of `buildups_judge`;
do not spend on one again. What decides: the released ranges, then the owner's ear.

    python -m djai.lean.producer.buildups_judge SONG_FOLDER OUT [--kinds a,b]      # figures and one wav a kind

## Decided by the lead

The lead read all seven released remixes bar by bar (18 drops): **the bass is out before every one**, 2 to 30 bars (median
8), 7 to 33 dB under the drop; the whole build lies 3 to 9 dB under the drop; treble over 5 kHz rises in six of the 18 and
is level in the rest. So `build_up`'s `lows` is **`early`** (out for the whole build, the default), **`late`** (the last two
bars: a short or second build, and the quiet kind) or **`stays`** (only with a reason). A last-bar fall and true silence
(for a beat, at most a bar) are choices. The owner's rules: not under 8 bars without a reason, not dry, things that grow,
the first build unlike the second. Chords in a build are the song's own there.

`section_turns` also gives `bass_out`: one bar without bass every 32 bars of long singing, and at the 8th bar of a long
drop (the turn, where the voice builder's "turn" line goes), with the `bass_highpass` moves that do it.

`style_rules` still asks for an fx "silence" at a build's end and allows new chords only in drops, until its owner changes it.

## Where it misses

- Nobody has heard any of it.
- The balance was set on three kinds on song 99 and then measured on 99 and 100.
- The Afro house and amapiano versions were not measured after the last changes.

## Tests

All producer tests on the join of about 20:00 UTC, 1 January: 1,703 passed, 39 skipped, none failed.
