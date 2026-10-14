# First audible voice without recognized lyrics

Policy: `source_svd_panns_diagnostic_only_v1`. This source-only evidence adapter
does not modify the existing canonical cue integration.

## Fixed criteria before the next blind benchmark

1. Use the earliest native-clock source-SVD interval. Require scan coverage from
   frame zero through that interval, sorted nonoverlapping intervals and unchanged
   original/canonical identities. Never skip an earlier interval because a later
   phrase transcribes more confidently.
2. Require same-frame PANNs original-source and separated-vocal views covering the
   proposed onset. Bind checkpoint, file/PCM hashes and supervised receipt
   identities. Existing supervised origin validators must run before any future
   integration. Declared hashes alone do not authenticate producer JSON.
3. Preserve Singing, Rapping, Humming, Choir and Speech scores separately alongside
   Music. Overlapping sigmoid scores must not become a fabricated voice probability.
4. Preserve raw and retained ASR words, caption exclusions, low-score first words
   and temporal disagreements. No recognized-lyrics prerequisite or word-score
   filter applies to this acoustic proposal.
5. Return `acoustic_candidate_unqualified`, or `unsupported` for invalid evidence.
   Always keep `cue_admissible=false`, release hold and no numeric class cutoff.

This exposes an earlier audible-voice proposal when transcription missed it. It
does not yet verify that event as the correct first vocal cue. Ten-second scores
cannot localize an onset; SVD may miss a pickup or produce false activity. The two
revealed examples cannot establish calibration, accuracy or generalization.

## Required independent qualification

Before remaining development or held-out recordings are scored, freeze source
and model revisions, preprocessing, windows, vocabulary, family split, annotation
definitions and evaluation procedure. Human annotations stay out of inference.
The designated unseen German case remains withheld.

Annotate first audible voice separately from first recognized lyric or lead verse.
Include spoken count-ins, adlibs and nonlexical sung/hummed pickups, recording
annotation uncertainty. Evaluate all detections and abstentions: onset errors in
native frames/seconds, missed earlier voice, false instrumental detections and
genre/language counts. Abstention is not a correct detection.

Any later per-class thresholds or fusion must be fitted on designated calibration
recordings, frozen as a successor policy, then tested on untouched recordings.
Explicit DJ timing tolerances and acceptable error rates remain required. No
threshold may relabel these two outcomes or guarantee universal success.

## Actual source checks

Fifteen cloud controls passed under unchanged supervisor guard
`254ca1a676a84e29a0dca19064b9e367`: exit 0, 0.809 seconds, 45.113 MiB peak RSS.
They exercise missing lyrics, zero-score abstention, skipped earlier activity,
low-score words and earlier-word contradictions, missing coverage, unsorted SVD,
wrong stem, clock/view mismatch, invalid scores and evidence non-aliasing.

No new audio inference, acquisition, installation, production edit, push or merge
was performed for this adapter. These data-preservation checks do not establish
native onset accuracy or professional musical approval.
