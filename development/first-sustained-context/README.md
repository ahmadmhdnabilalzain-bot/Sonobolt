# Source-derived phrase context proposal

Status: isolated source proposal on `44701d3ee28d7b18ce6ae3e69645066dd246b76f`.
No target imports, functional tests, audio processing or learned inference have
run locally. The 28 new cases are prospective. Software and natural execution
remain pending. This is an explicit arrangement hypothesis, not a lead-vocal,
first-phonation, eight-vocal-free-bars or professional-quality certificate.

## Explicit request and connected behavior

Use the new opt-in anchor with the existing cue policy:

```text
djai prepare-intro INPUT --cue-policy first_sustained_phrase --vocal-anchor-policy first_sustained_context_v1
```

The normal public request, supervised evidence worker, selection, source pickup,
rendering and publication route remains connected. The old default and all
existing policies, including `first_sustained_phrase_v1`, remain available with
their existing semantics. No old report, historical runner policy or case list
is relabeled. The existing independent natural consumer adds a new mapping
function; its historical executable remains configured as before.

The validated complete singing-activity timeline retains every positive event,
including events shorter than 150 ms. The grouping rule is unchanged: the first
group with at least three seconds of cumulative positive voice inside its first
eight seconds, joining rests of at most one second. Any omitted prior short
group requires at least five seconds of isolation before the selected group.
All earlier events remain unknown voice, with original lexical associations.
They are never declared effects or erased.

The worker retains the complete original opening ASR (up to 120 seconds) and
both actual mono canonical files. With the same already-loaded Turbo INT8 model
and decoder settings, it makes exactly one additional original-source ASR call:
a 30-second window starting five seconds before the selected raw group, clipped
to the recording. Its position takes no ASR text, confidence, reference timing,
language hint or ground truth. Unsupported grouping records a typed refusal and
makes zero additional calls. No separate context worker, retry, new model or
provider is introduced.

`phrase-context-word-timing-v1` records raw decoder rows, accepted rows, exact
16 kHz start/end samples, source clock, the canonical file/hash, model, decoder
settings and original observed-grid path/hash. `validated-phrase-context-v1`
is always recomputed from those raw rows. Admission binds the explicit original
supervised request; this version refuses transported/rebound context evidence.
The existing canonical render clock and native source timeline are both kept;
their duration agreement does not independently calibrate encoded-player delay.

## Active cut and preservation

The active lexical-conflict region is the observed preceding source bar through
the later of the selected source bar and acoustic group start. It is determined
from the raw voice grouping and observed grid before looking at words. A real
preceding bar is required. A lexical word overlapping that region without any
raw voice-event overlap refuses, irrespective of its confidence score.

The context report must contain an accepted lexical word overlapping the selected
group's first eight seconds. Empty or left-truncated context lexical evidence
refuses. Words crossing into the selected group protect their complete original
span, including a lexical start before the acoustic onset. Global words outside
the cut remain fully retained diagnostics; later discordance does not veto an
entry when the later body is preserved exactly up to the existing one constant
nonboosting output gain. No global words are replaced with an empty transcript.

The new activity is `first-sustained-context-anchor-v1`; its separate receipt is
`sustained-context-span-preservation-v1` under
`sustained_context_preservation_v1`. Production publication and the independent
`context_phrase_mapping` replay raw voice scores, grouping, original global raw
ASR, context raw ASR, offsets, source/model/grid association and native/output
span mapping. The independent consumer imports the shared raw decoder parser,
not the selector or producer grouping/selection implementation. Original pickup
head/tail and body-gain checks remain. Preserved pickup may contain voice before
bar nine and therefore cannot establish eight vocal-free bars.

## Bounds and prospective verification

Original supervised limits remain: evidence at most 900 seconds, preparation at
most 600 seconds and one complete request at most 1800 seconds, with existing
memory budgets. The additional ASR call spends the existing evidence budget;
there is no reset or extension. Raw evidence remains available on refusals.
The existing final peak policy, source body identity and saved WAV/MP3 validation
are unchanged.

Run only on the authorized cloud test environment, using the reviewed packet's
source manifest and original guard. New controls:

```text
python -m pytest -q development/first-sustained-context/test_first_sustained_context.py --junitxml=first-sustained-context.xml
```

Expected new count: 28, zero skips/errors. Preserve the prior sustained 28,
acoustic-v2 16 and legacy 339 focused cases separately. The connected controls
use real admission/render/PCM checks with explicitly synthetic model and
supervisor fixtures; they do not prove natural timing or model accuracy. A fresh
natural CLI run must retain raw reports on refusal and cannot inherit old cue
acceptance. No manual timing becomes a worker input.

This feature does not activate the experimental five-head stem provider in
canonical `prepare-intro`. That remains separate work requiring supervised
region association and actual rendering after quality evidence. Full-song CPU
throughput within a 900-second profile is not established here.
