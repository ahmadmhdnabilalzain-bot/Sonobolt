# Human cue reference contract

## Meaning of a cue

An M-DJCUE IN annotation marks when the annotated incoming track becomes prevalent during a crossfade. An OUT annotation marks when the upcoming track becomes prevalent relative to the annotated outgoing track. An incoming deck can begin playing before it becomes prevalent. An outgoing deck can continue playing after its annotated cue. The published optional OUT duration describes a following fade-out region; it is not automatically the overlap used by DJAI. See [publisher readiness and source identity](DJ-REFERENCE-READINESS.md).

The current pulse candidate has `second_start` (incoming playback begins), `first_start + first_duration - overlap` (outgoing overlap begins), and `first_start + first_duration` (outgoing source ends). None is automatically the human prevalence cue. Comparing these fields directly to M-DJCUE and publishing precision/recall would conflate different events.

## Required adapter inputs

1. Exact annotation file identity, original recording duration and separate annotator identities. Preserve IN and OUT labels, comments, optional duration and empty annotation sets.
2. Exact evaluated recording hash and a verified recording-version relationship. Alternative mirrors use the publisher mapping `alternative_time = original_time * playbackSpeed - offset`; a URL or equal title does not establish exact recording identity.
3. Explicit proposed prevalence event, its source timeline and operational definition. Report playback entry, overlap start, bass-control midpoint and prevalence hypothesis as distinct events.
4. Original annotation coverage restrictions: IN annotations end at the first core section, and OUT excludes the intro. Core boundaries are unavailable unless independently supplied. Do not infer coverage from earliest/latest marked cues.

## Observations supported before a perceptual model exists

For a deliberately identified prevalence hypothesis, retain signed distance to each annotator's nearest same-label cue, annotation counts and any supplied OUT interval relation. A distance can be observed without calling an unmatched proposal a bad musical transition. Preserve per-annotator results; do not merge nearby cues and erase disagreement. Report the chosen comparison tolerance explicitly if displaying proximity; the publisher's 0.5-second agreement suggestion is an annotation-agreement convention, not a validated perceptual acceptance threshold for DJAI.

Sparse subjective cue annotations do not exhaust every musically valid point. Unmarked proposals stay unreferenced; absent or empty annotation data is distinct from an independently verified negative. Existing `evaluation.score_events` precision/recall and negative-case behavior therefore do not apply unchanged.

## Renderer control evidence

The current renderer uses a linear high-band fader and a smooth bass transfer over the central half of the overlap. Both control pairs cross at the overlap midpoint, but equal control values do not imply equal perceived prominence: source levels, spectra, vocal content and arrangement differ. The midpoint can serve as a named control event in a technical experiment. It cannot become a human prevalence estimate without independent validation.

## Next executable gate

Complete the annotation inventory first, then acquire a verifiably matching recording under usable terms. Freeze the recording mapping and cue-event adapter before observing prediction distances. Until those prerequisites exist, annotation ingestion can validate schema, timestamp bounds and provenance; it cannot measure the engine's cue accuracy or transition quality. No user annotation or listening is required by this workflow.
