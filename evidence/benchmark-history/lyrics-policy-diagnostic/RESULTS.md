# Frozen lyrics policy diagnostic result

All six negative-control workers completed; final input/code/model/output integrity verification passed. Results: `evaluation-a364491d5d124521b402161412cfd83d/results.json`. Worker total 93.706 seconds; maximum measured process-tree RSS 640.156 MiB. No production rule changed.

| Negative control | Current characters | Override characters | Upstream skip events |
|---|---:|---:|---:|
| Guitar00 solo | 0 | 822 | 1 |
| Guitar01 solo | 0 | 0 | 1 |
| Guitar00 comping | 0 | 161 | 0 |
| Guitar01 comping | 0 | 0 | 1 |
| Digital silence5s | 0 | 77 | 0 |
| Digital silence20s | 0 | 142 | 0 |

Current policy produced zero nonempty outputs in six controls; the upstream-confidence override produced four. Outer vocal and level gates were bypassed only in the diagnostic worker so decoding was attempted; these are not production false-positive rates. Guitar negatives rely on the dataset guitar-performance protocol, while digital silence has an exact constructed empty reference. The guitar excerpts share a lead sheet and related performers.

The false outputs contain repeated phrases/characters within segments. The frozen adjacent-identical-segment statistic is zero because each such output is one segment; this statistic cannot establish absence of repetition. No additional repetition rejection was tuned or introduced.

Saved six-song positive normalized CER under current policy was1.0 each. Override values in original pair order were pjs0850.358491, pjs0020.280000, pjs0170.225806, pjs0750.000000, pjs1000.400000 and pjs0305.076923. Five improve, but pjs030 suffers severe insertions/repetition. These previously inspected developmental cases are not held-out validation. Six saved speech accepted outputs are retained by both nested policies; discarded speech candidates were not available for a full comparison.

The relaxed rule is therefore not promoted. Better retention on some known singing positives does not compensate for unvalidated behavior, and even exact silence produces text under the diagnostic override. Full original-source sentence and recording-group limitations remain in the frozen protocol.
