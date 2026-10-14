# Aaliyah original and Intro Clean reference comparison

Measured 10 October 2026, after the user explicitly approved transferring the
two supplied recordings to the existing DJAI cloud development machine.
Recordings and decoded derivatives remain outside Git. This is a descriptive
comparison, not an engine-generated intro, listening judgment or acceptance
of the public mix workflow.

## Observations

| Measure | Original supplied by user | Intro Clean edit |
|---|---:|---:|
| Native decoded playback duration | 273.048979 seconds / 4:33.05 | 299.075918 seconds / 4:59.08 |
| Native decoded sample rate | 48,000 Hz | 44,100 Hz |
| Native channels | 2 | 2 |

The edit is 26.026939 seconds longer. Three separated 12-second excerpts from
the original strongly match the edit at these positions:

| Original excerpt begins | Edited match begins | Edited minus original | Feature similarity |
|---:|---:|---:|---:|
| 52.211 seconds | 67.098 seconds | 14.886 seconds | 0.9832 |
| 130.523 seconds | 145.360 seconds | 14.836 seconds | 0.9867 |
| 208.835 seconds | 223.632 seconds | 14.796 seconds | 0.9798 |

The median shared-content delay is 14.836281 seconds. The three estimates
span 0.089796 seconds, and each is more distinctive than its retained
alternative matches under the fixed predeclared correlation policy.
Similarity is an uncalibrated acoustic feature score, not a probability or
sample-identical proof.

This supports recognizable common song material occurring about 14.84 seconds
later in the edit. It does not establish the exact added-intro length or
splice: early aligned regions differ, and the total 26.03-second extension
exceeds the shared-content delay. The edit may also change other material;
this run did not recover a complete editing recipe.

The global pulse estimator returned 123.046875 and 61.5234375 BPM, exactly
double/half related. These are ambiguous pulse hypotheses, not established
song tempos or evidence of an actual doubling of playback speed. No meter,
downbeat or four-to-eight-bar boundary was verified.

Existing offline vocal analysis completed on both full recordings. Its saved
opening queries cover 0–60 seconds, including later song material. The scores
do not certify the initial opening as instrumental, establish the first vocal
entry, or prove absence of audible vocals. Source separation and simultaneous
vocal control were not performed in this comparison.

## Consequences for the engine

The reference makes the desired preparation concrete: supply a musically
related instrumental entry before the selected original body so another song
can blend over it. The implementation must choose complete supported bars,
retain rhythm, isolate vocals with measured quality, and enter the body on a
safe boundary. It cannot infer those properties from the filename, duration
difference, a single content offset or a low detector score.

The user's mixing window is 4–8 whole bars; the prepared generated intro remains
eight bars by default. Every input needs a prepared entry, with verified reuse
of a suitable existing intro. During a transition, only one track contributes
vocals, including audible effect returns. Bass exchange and outgoing full-deck
fade must operate within that window. See [INSTRUMENTAL-INTRO-POLICY.md](INSTRUMENTAL-INTRO-POLICY.md).

## Checks and limits

The original guard completed with exit 0 in 67.583004 seconds, with
684.09765625 MiB peak process-tree memory under the unchanged
600-second/3072-MiB/256-MiB-floor/1536-MiB-launch limits. Fresh source preflight
and postflight checked all 119 entries with zero mismatches; both original
recording hashes still matched after execution. No model or package download,
paid API request or recording publication occurred.

Independent qualification:
`.runtime/aaliyah-reference-actual/QUALIFIED.json`, 22,162 bytes,
SHA-256 `224d48791e3acdaf14ab942e1cdb620b9c77f4c5b550a01c795d279209e982bd`.
Original matching and completion reports remain separately retained. The
qualification reproduces saved voice-query arithmetic and digests using
metadata only; it adds no new acoustic inference or listening judgment.

Public intro preparation, automatic bar eligibility, residual-vocal quality,
4–8-bar execution and final mixed-output vocal exclusivity remain unfinished.
