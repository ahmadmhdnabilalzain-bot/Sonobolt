# Free measurements on real booth mixes (written before any run)

The listener-only faults, measured on mixes the booth really renders, against the songs the booth holds. No model, no money.

## Set
- 13 free songs, prepared by `booth.deck`. Development: songs 1-6 (6 mixes, a ring). Held out: songs 7-13 (7 mixes).
  Thresholds are fixed on development only; the held-out mixes are measured once.
- A mix: 32 bars, two songs, a tempo ramp (half or double time where the tempos are far apart), a key move on the incoming song, a blend with a bass swap and a high-pass
  out, and meant tone moves outside the blend (a low-pass sweep, a +4 dB mid). Unit: 4 bars; for beat order, one bar.
- Faults are put into the finished mix: +6 dB in the muddy or harsh band (as in the listening set), the voice rebuilt
  with no pitch, every bar's beats played in the order 3-1-4-2.

## The measures
- **Tone share**: band against whole, mix against the same song bars at the same fader level. Over by more than 1.0 dB
  = flagged. Rule A judges every block; rule B does not judge a block in which the score moves low, mid, high, hp or lp.
- **Own voice**: the voice separated from the mix against the song's voice moved by the score's tempo and key (fine
  spectrum of each, frame by frame). Below threshold = flagged.
- **Beat order**: each beat of a bar against each beat the score says is there. Another order fits better than the
  written one by more than the threshold = flagged.
- Threshold rule (own voice, beat order): halfway between the facing edges: the 95th percentile of the lower group and the 5th
  percentile of the higher group, from the development clean and faulty units.
- The reference is made from the songs, not by rendering the score again: a second render equals the clean mix exactly
  and would prove nothing.

## A measure may be called a check only if, on the held-out mixes
| measure | finds | flags clean (meant moves included) | judges at least |
|---|---|---|---|
| tone share (rule B), each band | 90 % | 5 % | 50 % of blocks |
| own voice | 90 % | 5 % | 50 % of blocks with voice |
| beat order | 90 % | 2 % | 50 % of bars |

## Limits known before the run
- Rule B cannot see mud or harshness the DJ writes into the score (an EQ move, two loud layers): that is "meant" to it.
- Loops or bars whose four beats are alike cannot show their order; such bars are not judged (decided from the songs alone).
- One renderer, one separator, 13 free songs; none of this says how any of it sounds.

## Result, partial (28 December 2026): stopped on the owner's word after 4 of the 7 held-out mixes
Thresholds from the 6 development mixes: own voice 0.468, beat order 0.148, tone 1.0 dB.

| held out, 4 mixes | finds | flags clean | judged |
|---|---|---|---|
| muddy, rule B | 16/16 | 0/16 | 16 of 32 blocks |
| harsh, rule B | 16/16 | 0/16 | 16 of 32 blocks |
| own voice | 32/32 | 0/32 | 32 of 32 blocks |
| beat order | 128/128 | 0/128 | 128 of 128 bars |

Rule A (every block judged) finds all but flags clean blocks: muddy 4/32, harsh 1/32, all of them blocks where the
score moves the tone. Every mark is met on these 4 mixes; 3 mixes are unmeasured, so this is **not yet a verdict**. The
faults are the full-strength ones, put into the whole finished mix; weaker or shorter ones are not measured.
