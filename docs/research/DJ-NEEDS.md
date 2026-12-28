# What the DJ says he needs, does not want, and misses (DJAI-631, DJAI-632; 28 December 2026)

**How he was asked.** Two independent runs of the same Opus agent, each with only the knowledge pool, the booth manual, his three sets
and the whole function list in plain words: 201 functions the booth does, 47 it does partly or not, 12 outside the booth, without our
verdicts on use and without telling him what we would pick. No web. For every need he had to name a join of his own sets. The sound
library question came afterwards, open, without example kinds. We checked the bars and tempos he names against the scores: they hold.

**Limits.** Two runs of one model that read the same texts are not two DJs; agreement shows a stable answer, not a true one. The sets
are over made-up songs and were written with four parts. Nothing was rendered for this, and nobody has listened.

## 1. What both runs need, in his order

| # | Need | Case in his sets | What is there today |
|---|---|---|---|
| 1 | **How much voice and how much melody, inside one play**, made from the three files: beat and bass stay steady, no doubled sound, no level step, all together equal the full song. Also voice + beat and bass without melody | wedding `dabke3` 51-55, `dabke1` into `dabke2` 43-47; club `afro` into `piano` 17-21 (both melodies full for four bars); showcase `bed` 13-17 | the four part moves; new controls are being built |
| 2 | **Beat and bass keeps its pitch** when the tempo changes, and follows `key` | club `piano` 17-33: 104 to 122 BPM would lift the bass by 2.8 semitones against its own tune; wedding `dabke2` 43-55: 2.3 | drums move with the speed, bass does not; in one file they can only do the same |
| 3 | **Ask for a close look at a few bars**: where a sound starts in ms, its note, its length, whether it stands alone | showcase 13-16.5, a tune from one note whose pitch he does not know; showcase scratches at 5 and 6; wedding drone at 29, not known if in tune | `booth/zoom.py` shows loudness in sixteenths, no notes or starts, and the manual does not mention it |
| 4 | **A plain held tone**: note, length, soft start and end | wedding `drone` 29-35.5: a one-beat bass loop pulses under a free voice, and with the new files brings the kick | nothing |

**Where the runs differ**
- **A free voice longer than 16 beats, in the singer's own timing** (wedding mawwal at 29, written 15.8 beats long because of the limit):
  a need in run 1, between 3 and 4; nice to have in run 2, which would chain two shots in a breath. `booth/owntime.py` already keeps a
  singer's timing, but the manual does not tell him.
- **One clean melody note to play a tune from** (showcase 13-16.5): the last need in run 1, nice to have in run 2 (a sung note can stand in).

## 2. Nice to have, no case

- **Both runs:** type in a tempo (P5), set grid anchors by hand (P7), finer grid correction (P34), know how often the grid is right (P33),
  sections for songs without words (P32). Run 2 expects the grid group to matter first with real customer files.
- **One run only:** protect a corrected grid (P9), correct a key by hand (P35), someone or a listening model to hear a join (P24, P31,
  P41), all run 2; search a word across all songs (P46), run 1.
- **Songs in 3 or 9**: run 2 asks for them, run 1 asks how a 6/8 bar counts.

## 3. What both do not want (30 of the 47)

- **Does it another way already:** P1 wide tempo range, P4 hand nudge, P12 stored censor places, P17 build with a chosen drop, P18 fade and
  effect in one control, P19 named effect groups, P20 effect before or after the fader, P26 one fader for all shots
- **Finer than the music needs:** P10 half-open scratch fader, P11 longer scratch reach, P13 smaller loops, P14, P15
- **For hands, ears or a live stage:** P6, P21, P25, P28
- **His own job, or the customer has chosen:** P29, P37, P38, P39, P45
- **Office work:** P40, P42, P43, P44, P47. **No use he can name:** P16, P22, P30

## 4. Awkward or unclear in the manual

Named by both runs:
- **`effects`:** the kinds are not listed, and it is not said whether `at` is the start or the landing. In the code there are eight kinds;
  all land on `at` except `downlifter`, which starts there. He used "combo" twice without knowing what it is.
- **Echo at the end of a play:** does the tail ring on or stop? Four of his exits depend on it, and he asks for a worked echo-out.
- **The bank's sounds** (ahh, stab, horn, siren, noise) have no pitch and no length written.
- **A shot at "its own speed":** the singer's real timing, or the song made even?
- **Texts that speak of four parts** (`key`, `part`, `duck`, `colour`, `fx`) must be rewritten for three files.
- **"Closed (DJAI-521)":** does it bind the competition mix? In competition mode his instructions already say no; we asked him without
  that mode, so this is an effect of our test.

Named once: what `level` 0 is measured against; whether `trim_db` starts from the full song or from what is left playing; the limit of
`time: "mix"` on a shot; `cue_bar` beside `cue_s`; `loop` together with `roll`; one semitone (pool) against three (booth) for `key`; how far
the level must fall before `stops` has to be declared; how a 6/8 bar counts.

## 5. Ready sounds: "for some moments only"

Both runs want a small box, not a library. The songs come first.

| Kind | Run 1 | Run 2 | Case | Our reading |
|---|---|---|---|---|
| Held tone, steady, no pulse, any note | 3 (dark low, warm middle, breathy) | 2 (dark, a little warmer) | wedding 29-35.5 | the only real need; it can be made by the booth, no file needed |
| Impact, short tail, low part filtered | 3 (soft, medium, heavy) | 2 (small, big) | club 47, showcase 37 | first explain "combo" and `macro.merge`: both say that may already be enough |
| Soft, played drums as single hits: kick with a clear attack, brush or rim, shaker | 6 (2 of each) | 1 small set | none; the owner's rule asks for a beat under a ballad | worth finding |
| Hand drum single hits: low, high, slap, short roll | 8 (2 of each) | no: he cuts fills from the song | wedding 20-21 | run 1 only |
| One short pitched note, sharp start | no: the bank's stab, once its pitch is known | 2 (plucked, stab) | showcase 13-16.5 | run 2 only, second choice |

**Neither wants:** voices, "ahh", "yeah", shouts; stock scratch sounds; ready drum loops; more risers, sweeps or noise; more sirens or
horns. Run 1 also refuses melody loops, chords and basses; run 2 crowd noise and jingles. Run 2 would not use the bank's own "ahh" in a
customer's mix.

**What must stand beside each sound,** in the order both give: 1. what it is, in one plain sentence; 2. its note and cents, or "no pitch";
3. ms from the file's start to the attack and to the loudest point; 4. length of body and tail; 5. loudness, measured as for the songs;
6. where its weight lies (under 120 Hz, middle, top) and if a phone plays it; 7. whether it can be held without a bump; 8. dry or roomy,
clean or noisy; 9. whether anyone has listened, apart from the measurements. Source and licence are settled before it reaches his list.
Without a note he plays it over drums at most; without the attack, never on a beat 1.

**How he wants to call it:** as a shot, with a name in place of a song. `at` is where the hit is heard, `note` is the pitch he wants, and
`beats` may pass 16 for a held tone. An unknown name, or a `note` on a sound without pitch, is refused.

    {"sound": "tone_dark", "note": "D2", "cents": -30, "at": [29], "beats": 24, "fade_in_ms": 400, "fade_out_ms": 1500, "level": -8}
