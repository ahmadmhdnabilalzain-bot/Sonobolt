# Existing contextual cue route on the selected installed line

This source-only forward is based on exact selected parent
`5edda3ee3be500c25f90038ef6a70705eedabeff`. It reuses the existing explicit
PR45 context route from `219660b587de13bdf0df62d01ff81e5c8790ee2f` and its
independent original-report replay. PR46 `77bd613b9756c6b96689d5f3c4fa7bb56ba47b07`
has the same canonical cue bodies as PR45; its natural outcomes remain historical.

## Scope and request

Four canonical cue bodies change: CLI, selector, preparation, and worker. The
independent consumer gains the same PR45 context replay. The original context
test file is reused byte-for-byte at this auxiliary path. No canonical test,
model, source catalogue, admission metadata, resource allowance, refinement
implementation, threshold or grouping algorithm changes.

The intended explicit request is:

```text
prepare-intro SOURCE --cue-policy first_sustained_phrase --vocal-anchor-policy first_sustained_context_v1 --vocal-pickup-policy containing_bar ...
```

The default remains `first_vocal` / `corroborated_word_timestamp`, and the default
pickup remains `preserve_bounded_pickup`. Existing opening, v1, v2, sustained,
`install-drum-refinement-model`, and `refine-stems` commands remain. Only the
two existing CLI choice/help strings are edited; reversing them reproduces
the entire selected CLI byte buffer, including installed-refinement routing.
The selected jobs.py and all installed refinement bodies remain untouched.

## Existing evidence rules

The producer uses the original-source singing detector and original-source ASR,
not energy on an extracted stem as voice truth. The same strict .51 author-
smoothed scores and all short positive events survive. Groups use the existing
one-second maximum rest and three voiced seconds within the first eight;
omitted earlier short groups need the existing five-second isolation and remain
unknown. These are explicit arrangement estimates, not verse/lead/effect labels.
The group anchor is its start, never the later qualification instant.

One additional original-source 30-second ASR window begins at the selected
group minus five seconds, clipped to the source. It uses the same loaded Turbo
model/settings. All original global raw and accepted ASR remains. Context/raw
decoder/source/model/offset association is replayed; empty or left-truncated
context and unmatched lexical evidence at the active cut still refuse.

Containing-bar mode selects the complete observed bar containing that group.
Other explicit pickup policies may choose the following bar only under their
unchanged 70ms or half-local-beat rule and observed support. Complete supported
word spans remain protected; an early word is not trimmed or shifted onto the
downbeat. The existing eight-bar donor construction maps source frame v to
`intro_frames + v - cue_source_frame`. It does not add another donor length.
Pickup can lie under the final intro bar, so eight counted bars are not proof
of eight vocal-free bars. Body PCM or its declared common-gain equivalent and
the existing final peak checks remain required.

## Verification boundaries

The reused context file has 28 prospective expanded controls. The selected
permanent `tests/test_drum_refinement.py` has 26 prospective controls including
real CLI install/refine forwarding, old separate defaults, resource checks and
supervised failure cleanup; it is unchanged. The minimum focused combination
therefore has 54 prospective cases. Existing default/v1/v2/sustained intro suites
must also run on the new source epoch. Prior PR45 focused/natural receipts do
not qualify this combined line; no fresh tests or musical execution occurred
during source preparation.

Current Base/discovery/pYIN source-admission metadata is left intact for its
separate authorized adaptation. Historical workflows that assert another
source epoch must not be dispatched against this proposal. No prior receipt
is rewritten as if it had executed this head. The selected source has 124
canonical Python files and 135 permanent test files; this proposal adds only
an auxiliary development test and preserves their memberships.

This does not make the saved SW six-head/raw8 schema a `prepare-intro`
separation manifest. The existing production route still requires four broad
stems, bound original canonical/source, actual rhythm/grid, voice and word
evidence. It does not add a new RMS cue detector, acquire note annotations,
rerun separation, choose a new model, or establish first phonation, clean
isolation, universal cue accuracy, commercial rights or merge clearance.
