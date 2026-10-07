# PJS decoder rejection diagnostic â€” prepared, not run

The immutable v2 comparison completed all workers, but small INT8 accepted no text on six singing recordings despite Japanese language hypotheses and no low-vocal gate skips. That observation did not establish why decoding produced no accepted text: the previous worker discarded rejected decoder segments.

The worker now retains separate bounded decoder evidence per window: total decoder segment count, up to 128 segment observations, rejected subsets and reason counts, raw finite scores and candidate timing/text. Text is limited to 8,192 characters per diagnostic segment with explicit truncation flags and original lengths. Counts include omitted records. Nonfinite or malformed metadata is represented explicitly with null values and field names; invalid metadata cannot become JSON NaN or accepted output. Valid finite accepted text, time clipping, thresholds, model parameters, language detection and vocal gating retain their existing behavior. Diagnostic caps do not silently shorten accepted text.

Eleven focused tests passed in 0.22 seconds: exact threshold boundaries, simultaneous rejection reasons, malformed/nonfinite metadata, invalid timing, empty text, diagnostic limits and unchanged accepted text. The diagnostic is prepared; no new singing result is claimed.

`scripts/evaluate_pjs_rejections.py` and `benchmarks/pjs-pilot/rejection-protocol.json` freeze a separate six-song small-INT8 replay. It reuses SHA-bound original v2 vocal evidence, with no reference prompt or Japanese hint. Each serial transcription retains 3 GiB / 600-second limits and the existing 256 MiB available-memory floor. Code, installed model, environment, input and final output hashes are checked. The original v2 protocol/results are unchanged.

The new protocol records the current installed dependency versions and the integration-reported post-v2 addition of eight new packages total including Transformers 5.17. Whisper does not use Transformers in this branch; this note records environment change rather than attributing a cause. Existing package versions were unchanged according to the integration record.

Accepted-text CER and raw decoder-candidate CER are explicitly separate. Candidate metrics are omitted when evidence is truncated. Rejected candidates may be unreliable or hallucinated and are never promoted into accepted transcription. This replay diagnoses known cases, not independent accuracy, and uses source sentences rather than a human audit of every performed repetition/omission. It does not score word timing or promote model defaults.

Freeze preflight passed. Inference awaits the root's explicit heavy-slot release.


## Completed frozen replay

The superseding `rejection-protocol-v2.json` records exact upstream skip-event capture and the preprediction shared-file registration/sample-rate changes. Original protocols and completed v2 lyrics results remain unchanged. Thirteen focused tests passed in 0.27 seconds; logger cleanup includes generator failure. The six-song replay completed with exit 0 and final integrity verification in `benchmarks/pjs-pilot/rejection-evaluation-42626d1dacc749c88ed28c41e0a67519/results.json`.

All six workers succeeded, totaling **84.672 seconds**, with maximum measured RSS **706.527 MiB**. There were **11 returned decoder segments**, all rejected solely by DJAI's `no_speech_prob > 0.6` filter. There were **zero upstream internal no-speech skip events**. Every returned average log probability was at least −1; no-speech scores ranged from **0.625519 to 0.852329**. Diagnostic evidence was untruncated. Accepted-text CER remains 1.0 for every song.

| Sentence | Returned segments | Rejected-candidate normalized CER |
|---|---:|---:|
| pjs085 | 3 | 0.358491 |
| pjs002 | 1 | 0.280000 |
| pjs017 | 1 | 0.225806 |
| pjs075 | 2 | 0.000000 |
| pjs100 | 2 | 0.400000 |
| pjs030 | 2 | 5.076923 |

The local filter directly explains these empty accepted outputs. It does not follow that rejected text should be accepted: pjs030 has severe insertion/repetition error, and decoder confidence is not correctness probability. Raw candidates remain separate evidence; production policy is unchanged. A further frozen policy diagnostic needs actual negative controls and cannot derive safe thresholds from these six known-positive songs.
