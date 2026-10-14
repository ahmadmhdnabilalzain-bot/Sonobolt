# Vocal cue recovery: scoped opening validation

## Implemented correction

The source-bound Tamil case `archive-uyirinvali` had a supported earliest three-word opening. Its original first word starts at 7.34 seconds, all three unchanged alignment scores exceed the existing 0.6 minimum, and the first word overlaps the sustained source voice interval starting at 7.942857 seconds. The onset difference is 0.602857 seconds, within the unchanged 0.75-second bound.

The refusal instead came from a later alignment overlap: word 50 starts at 55.36 seconds while word 49 ends at 55.38 seconds. At 44,100 Hz this is 882 frames. The old validator required every word span in the entire analysis to be disjoint and therefore invalidated an unrelated supported opening almost 48 seconds earlier.

The candidate changes only `_bound_vocal_phrase` in `intro_selection.py`. It retains and validates all original word rows, finite scores, positive contained spans, nonempty text, and chronological starts. The earliest three lexical anchors still require disjoint spans, unchanged score and timing limits, and the same sustained independent voice interval. Later overlaps are retained and reported by original word indices and frame count. No word is removed, shifted, reordered, rescored, or replaced by a later phrase.

The new policy supports an opening model estimate, not a lead-verse identity or professional musical acceptance. Fresh public preparation, donor selection, saved audio validation and independent review remain necessary.

## Evidence replay

The replay first admits each unchanged source, grid, separation, raw voice report, word report and primary supervision chain through the compatible frozen baseline validators. It then compares the original and candidate pure phrase policies. All five original primary artifacts were admitted; all raw words and source/report bytes were retained.

| Development case | Result after scoped correction | Remaining issue |
| --- | --- | --- |
| Tamil `archive-uyirinvali` | Supported opening estimate at 7.34 seconds | No fresh render yet; later arrangement and audio gates remain untested |
| Black `jamendo-264835-track-01` | Refused, unchanged | First word score 0.491; third word 0.056; earlier source voice events remain unexplained |
| Snova `jamendo-217762-track-01` | Refused, unchanged | Early English lexical hypothesis has no sustained source voice overlap; source detector first interval is around 60.34 seconds |
| Finn `jamendo-167867-track-02` | Refused, unchanged | Second word score 0.347; source onset disagreement also exceeds the existing bound |
| OnlyThisNight `jamendo-271537-track-01` | Refused, unchanged | Third word score 0.216 |

Replay is not new inference. It isolates the validation bug and demonstrates that the correction does not waive the other four refusals.

## Fixed secondary stem diagnostics

Three new diagnostic runs use the same installed Turbo INT8 decoder on source seconds 0–60 of the separated vocal stem. Settings remain fixed: two 30-second windows, native source-frame projection, language unspecified, temperature zero, beam size three, word timestamps, VAD off and previous-text context off. The helper validates source and stem identities and preserves the original source-view word and voice reports. A second view of the same decoder is not independent semantic corroboration.

| Case | Observation | Acceptance consequence |
| --- | --- | --- |
| Finn | First onset moves from 6.48 to 7.12 seconds, closer to source singing activity. The same second token falls from 0.347 to 0.201. Later long alignment is shortened. | Timing improves in one place, but required phrase confidence remains unsupported. |
| Black | Stem first word starts at 27.12 seconds, changes text and scores only 0.039. Earlier source detector events remain unmatched. | Conflicting earliest lexical hypotheses; no recovery. |
| Snova | Stem produces weak early English events at 7.16 and 30.00 seconds; no sustained source singing activity corroborates them. | Empty or conflicting stem predictions cannot establish source silence or justify deleting earlier words. |
| OnlyThisNight, existing diagnostic | Stem third word scores 0.662, but its normalized token differs from the original low-scoring third word. | A stronger conflicting token cannot replace original evidence as ground truth. |

All diagnostic processes completed successfully within the unchanged resource guard; none changes automatic cue acceptance. Raw transcripts and detailed personal recording evidence stay outside the publication allowlist.

## Verification and limitations

The corrected cloud scope fixture and the existing selector suite passed: 115 tests, zero errors, zero failures, zero skips. This comprises 16 new scope controls and 99 existing controls. The initial attempt failed 16 fixture controls before reaching phrase logic because the new fixture omitted the existing required `estimated` status; the initial failure and source bytes remain retained. Only that fixture was corrected.

The controls retain rejection of malformed later words, weak earliest words, early overlap, nonchronological starts, split voice intervals, unsupported first voice and excessive onset disagreement. They do not prove singing transcription accuracy or musical suitability.

Independent first-voice labels must have exact recording identity, native timeline, rights and training-contamination review before evaluation. Such labels must remain withheld from engine inference and cue selection. A first-voice label also does not by itself establish a lead-vocal phrase or musical downbeat.

No production files, live frozen corpus driver, model assets, original recordings, published accepted audio or main branch were changed by this task. The Tamil fresh-run command is described separately; parent orchestration owns its launch and candidate publication.
