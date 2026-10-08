# Actual historical second-chorus comparison

Four saved developmental predictions were scored through the actual installed evaluator. The cloud read exact metadata buffers; original media remained on the Windows host. Root completed preflight and postflight, rehashing 28 original authorities plus the diagnostic code. No new inference or current producer acceptance occurred.

## Per-annotator measurements

Errors compare the second **observed** prediction to the second observed reference. `wrong_occurrence` and `unmatched_prediction` are retained; their numerical errors are descriptive, not successful correspondence. `matched` means positive overlap only. No timing threshold or compliance verdict is introduced.

| Saved route | Labels | Annotator | Ref/pred chorus count | Second observed status | Start error (s) | End error (s) | Qualified ordinal | False chorus in known reference regions |
|---|---|---:|---:|---|---:|---:|---|---:|
| 1054 fold0/HDemucs | guarded | 1 | 3/1 | missing_prediction | — | — | no | 0 |
| 1054 fold0/HDemucs | guarded | 2 | 2/1 | missing_prediction | — | — | no | 0 |
| 1054 fold0/HDemucs | raw | 1 | 3/2 | wrong_occurrence | +38.758 | +57.644 | no | 0 |
| 1054 fold0/HDemucs | raw | 2 | 2/2 | unmatched_prediction | +38.768 | +47.870 | no | 1 |
| 1054 fold0/HTDemucs | guarded | 1 | 3/0 | missing_prediction | — | — | no | 0 |
| 1054 fold0/HTDemucs | guarded | 2 | 2/0 | missing_prediction | — | — | no | 0 |
| 1054 fold0/HTDemucs | raw | 1 | 3/2 | wrong_occurrence | +38.768 | +57.644 | yes | 0 |
| 1054 fold0/HTDemucs | raw | 2 | 2/2 | unmatched_prediction | +38.778 | +47.870 | no | 1 |
| 1054 eight-fold/HDemucs | guarded | 1 | 3/2 | wrong_occurrence | +38.758 | +57.634 | no | 0 |
| 1054 eight-fold/HDemucs | guarded | 2 | 2/2 | unmatched_prediction | +38.768 | +47.860 | no | 1 |
| 1054 eight-fold/HDemucs | raw | 1 | 3/3 | matched | -21.702 | +9.694 | yes | 0 |
| 1054 eight-fold/HDemucs | raw | 2 | 2/3 | matched | -21.692 | -0.080 | no | 1 |
| 1078 fold0/HDemucs (60s window) | guarded | 1 | 0/0 | reference_unknown | — | — | no | 0 |
| 1078 fold0/HDemucs (60s window) | guarded | 2 | 0/0 | reference_unknown | — | — | no | 0 |
| 1078 fold0/HDemucs (60s window) | raw | 1 | 0/0 | reference_unknown | — | — | no | 0 |
| 1078 fold0/HDemucs (60s window) | raw | 2 | 0/0 | reference_unknown | — | — | no | 0 |

## What this establishes

The guarded 1054 predictions do not provide the requested second chorus reliably. Two fold0 runs omit it; the ensemble selects a later interval or an unmatched interval. Raw ensemble labels overlap both annotators’ second intervals, but start about 21.7 seconds early. The near-zero end error for annotator2 does not establish a correct passage: annotator1 differs by +9.694 seconds, the start is wrong, and annotator2’s absolute ordinal remains unqualified.

1078 has no estimated chorus in known reference regions. Its unknown reference tail prevents a whole-song absence conclusion. Alternate annotators remain separate, including their disagreement on chorus/postchorus boundaries.

## Actual call and integrity scope

Guard `058754f98a9d413c8808b82b2688935e` completed with zero exit, unchanged primary source inventory, 0.808028562 seconds and 102.28125 MiB peak. Comparison SHA `4c1bc7d7fa32242fdd181d21580033cab166e7ac1eda1b629aa2bd5f3e01a33e` and guard SHA `22f91e4f4f1b1d84a9696ac76442142344d2355e0bceb588cac48a7586a4f32d` match the saved postflight. The original-host witness packet/receipt hashes and count also match.

This review independently compared the full saved command, all three exact packet/witness/output arguments, and both supplied input hashes to root’s expected actual call. That manual association matters: the frozen generic postflight helper currently checks only scorer-token/status/source pins, so an unrelated guard could otherwise be paired with a result. The code gap has a separate RED packet pending; no source was changed after preflight.

## Limits

These are historical development recordings, not unseen transfer. Audio edition alignment and training overlap remain unresolved. Old producers used roughly 1800-second grants and lack current cleanup/hash-chain receipts. No stems were newly reverified by this comparison. Original raw labels/metadata stay ignored; this tracked review contains only derived measurements and identities. No promotion, calibrated accuracy, Arabic capability or customer second-chorus acceptance is claimed.
