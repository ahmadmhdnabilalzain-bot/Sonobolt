# Voice-score observations for a requested passage

## Purpose and status

A future planner needs to query a particular part of a track rather than use a whole-song maximum. The pure `voice_activity_query.py` helper is installed, with 15 focused tests passing in 0.39 seconds. It is not connected to transcription or transition planning. A saved-artifact integration replay queried the two existing English line intervals and the complete source without new model inference; see `benchmarks/voice-activity-queries/replay-e6cf53d275a9461d9dde649b1972fe37/results.json`. Its input is the separate complete `voice-activity.json` artifact.

The dedicated detector has produced false positives on guitar controls. This helper describes its scores faithfully; it does not solve classification accuracy or certify that a transition will avoid a vocal clash.

## Explicit time convention

For display and query aggregation, score k occupies the half-open interval `[k/70, min((k+1)/70, canonical_duration))`. Intersect that interval with the requested passage. This is a display convention, not an independently estimated vocal onset or offset.

A terminal center exactly at the canonical duration has no following positive-length bin. Its high score must not affect passage-bin maxima or thresholded durations. Count centers inside the requested half-open passage separately, since the count and the number of intersected bins need not match for partial-bin requests.

Restrict requests to the original probed source duration. If decoding produced a slightly shorter canonical timeline within the worker's 20 ms tolerance, the uncovered requested tail remains unknown. If the canonical is slightly longer, do not extend the request beyond the original source.

## Compact evidence

Return raw and author-smoothed maxima over intersected positive-length bins, counts and thresholded display-bin durations using strict >0.51. Name those durations explicitly; they are not actual voice duration. Keep source/model/consumed-artifact semantic identities and the query policy and bounds together. A semantic hash of consumed fields is distinct from the on-disk JSON file hash.

Reject mismatched source identity, incomplete arrays, wrong frame clock, invalid model/configuration, nonfinite or out-of-range scores, inconsistent logits/sigmoid values, altered smoothing and inconsistent declared summaries. Output should stay compact even for a 20-minute source.

## Integration boundary

This helper makes source-time observations available for subsequent comparison work. It does not convert Veracity scores into PANN vocal classes, skip a lyric decoder, classify an entire song as instrumental, or select a transition technique. Any future use in those decisions needs explicit policy and evaluation of missed vocals and false guitar detections.
