# First sustained phrase: explicit experimental arrangement policy

This source proposal is based directly on
`83b727598a8963592bc2c5cd41615cb103466047`. It does not change the defaults,
corroborated-word policy, acoustic v1, acoustic v2, worker model settings,
resource allowances or historical receipts. It has not been executed locally.

## Connected invocation

```text
python -m djai.cli prepare-intro ORIGINAL --cue-policy first_sustained_phrase --vocal-anchor-policy first_sustained_phrase_v1 --headroom-policy final_peak_minus3_v1 --output OUTPUT
```

Both explicit flags are required. Public preparation uses the existing original
voice detector plus genuine original-source ASR worker under the existing
complete-request allowance. No new model or stem-as-voice substitution occurs.
An existing vocal-evidence result can be reused only through the same supervised
request/result/status, report/model hashes, actual decode and source-clock checks.

## Frozen policy

- Replay **every** positive event from the unchanged author-smoothed report,
  strict score greater than `.51`, without the old150ms deletion.
- Consecutive events join only across rests of **at most1second**. A group
  qualifies only when it accumulates **at least3seconds of positive frames
  within its first8seconds**, excluding rests.
- Select the earliest qualifying group. Its **first event** is the acoustic
  onset hypothesis; the three-second crossing is subsequent context, not a
  delayed cue.
- Every preceding group must contain less than3seconds total positive voice.
  Omission is allowed only when the selected group's start is at least5seconds
  after the last preceding positive event. No progressively later retry is used.
- All earlier groups and original lexical rows remain in the result, labeled
  unknown voice, never conclusively effects/adlibs. A genuine short first lyric
  followed by a long rest can fit this rule: lead identity is not established.
- Raw source coverage must include all analyzed events and the qualifying
  context; a selected group ending at truncated opening coverage refuses.

The projection is opt-in. It rederives groups from the fully validated original
voice report and overwrites caller-supplied grouping. ASR is neither fabricated
nor erased. Original lexical rows must intersect a raw positive event; unmatched
rows anywhere in the evaluated opening refuse. Prefix-aligned words are audited
against the deliberately omitted groups. A selected word may begin before the
selected acoustic onset when their intervals overlap; its earlier native start
extends the protected span.

## Preservation and independent consumer

The selected full group and its overlapping original lexical spans feed the
existing observed bar/pickup calculations. No new musical grid or fitted timing
is produced. The whole protected pre-roll must fit beyond the unchanged pickup
head fade; otherwise preparation refuses. The source body, no-gap handoff,
protected tail, common nonboosting final gain and saved peak checks remain the
existing implementation.

New identifiers are `first-sustained-phrase-anchor-v1`,
`sustained-voice-grouping-v1`, and `sustained-phrase-span-preservation-v1`;
the final receipt is `sustained_phrase_preservation_v1`. Publication reopens the
bound raw voice and ASR reports, recomputes membership and lexical projection,
and verifies source/output frame mapping. The existing natural consumer gains
an independent new-schema mapping/replay branch; it never imports the selector.
Its historical natural-run `POLICY` and `CASES` remain unchanged. A separate
explicit known-English-case01 mechanism job is still required; the old German
case02 and French case05 are not that English recording.

## Prospective verification only

Run the new controls on Ubicloud with the proposed `src` ahead of installed code,
FFmpeg available, and the repository's normal test import configuration:

```text
python -m pytest -q --import-mode=importlib -o addopts='' development/first-sustained-phrase/test_first_sustained_phrase.py --junitxml=verification/first-sustained-phrase.xml
```

The controls use explicitly synthetic detector/model/supervisor boundaries but
real typed-report admission, selection, rendering, publication and independent
consumer code. They cover cumulative duration/rest/context/isolation boundaries,
an earlier genuine short lyric, lexical pickup, unmatched words, forged groups,
raw/report/text mutations, CLI defaults and old-policy behavior. They are not
model-accuracy or natural musical acceptance. No local target imports, tests,
audio processing or inference were performed. Focused software execution, fresh
source-epoch/CI qualification and a genuine current-source natural regression
remain pending. The policy never claims first phonation or verified lead vocals.
