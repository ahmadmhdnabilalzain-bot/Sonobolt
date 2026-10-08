# Accepted timing outside declared coverage

This supplemental packet targets one concrete gap in the separately frozen
observed-word planner repair. It changes no implementation or original test.

The current report validator and accepted-word extractor validate segment and
word bounds independently. An accepted source-bound word at 16.9–17.1 seconds
can therefore coexist with declared segment coverage ending at 2 seconds. The
public cut observation at 17 seconds correctly remains `unknown` with count
`None`, while the retained accepted interval still positively crosses 17.
The current solver and terminal audit use only that public count and miss the
positive interval. This is not evidence that the unknown region is word-free.

## Three connected controls

1. The genuine source-bound planner must choose another original pulse when the
   original 17-second dry exit crosses the accepted interval outside coverage.
2. The actual customer library core receives a transparent terminal control
   from the genuine selector using the original production pulse planner's
   valid 17-second exit geometry. It must render, then reject that positive
   accepted crossing and retract the owned WAV and complete publication.
3. The same real core path with a word ending exactly at 17 seconds must complete.
   Its public observation remains unknown, and strict endpoint equality remains
   valid. This is a positive interval control, not an absence assertion.

The second and third cases preserve the candidate's actual proposal separately.
The original production planner and genuine selector construct the controlled
geometry before rendering. The observation record and full plan digest are
recomputed against the original request and full produced reports before the
actual renderer runs. This isolates terminal policy after a future solver fix;
it does not fabricate planner success or a renderer result.

## Reused authorities and explicit substitutions

The test imports the exact immutable `test_observed_word_planner.py` fixture and
its separately frozen 183 identities. It reuses genuine cloud-created 24-second
owned WAVs, real basic analysis, the original source epoch fixture, private
candidate modules, real selector, real renderer and performance verification.
The only new report substitution changes the first track's declared window and
segment coverage to 0–2 seconds, retaining the independently declared accepted
word interval. The existing fixture records full raw and semantic original
reports, changed leaf paths and controlled report hashes before persistence.
Current schema validation and accepted interval extraction must reach successfully.

The terminal cases require two real analyses, one selector, one actual render
and at least one original terminal audit before the expected outcome assertion.
They independently verify durable request/report/plan/result associations and
source bytes. The unsafe case requires failure at rendering, owned-output
removal and no complete notification; the unchanged endpoint control retains
the complete output and both terminal audits.

## Scope and evidence status

Static expectation: **two feature failures and one passing control** against
the frozen first repair. Root must run the causal RED and inspect actual failure
messages before authorizing any implementation change. No local target import,
pytest, audio creation/read or numerical execution has occurred.

There is no transcript, word alignment, lyric accuracy, voice, phrase, chorus,
artistic quality or production activation claim. Unknown coverage and public
cut counts remain unknown. A future repair should independently use positive
accepted interval intersections for protection while preserving these public
observation semantics; it must not turn `None` into a claim of zero events.
