# Required vocal, lyric and instrument understanding

Status: planned requirements; not implemented in engine 0.1.0. This document details B04–B06 of revision 2 of PLAN.md (formerly M3A–M3C); harmony and roles continue in B07/B10. Music and lyrics may be in any language. Analysis remains local, with no required user annotation or listening review.

## 1. Detect what kind of passage is playing

Analyze independent evidence for human vocal activity and instrumental accompaniment, then produce intervals:

| Passage label | Intended meaning |
|---|---|
| `vocal_only` | Voice or voices without detected instrumental accompaniment; a cappella can include choirs, harmonies and non-word vocal sounds |
| `instrumental_only` | Instrumental sound with no accepted vocal evidence; not simply a failed transcript |
| `vocals_with_accompaniment` | Both accepted vocal and instrumental evidence |
| `silence` | No significant audible content under the documented threshold |
| `uncertain` | Evidence insufficient or conflicting |

Report passage boundaries and duration proportions. A mixed song may contain a vocal-only opening, accompanied chorus and instrumental break; do not flatten it into one misleading label. The whole-track result summarizes this distribution and reports uncertainty coverage. In particular, an instrumental intro does not make the entire recording instrumental.

Distinguish original recording analysis from derived vocal/instrumental stems. A stem containing residual drums is not a verified a cappella. Human beatboxing, breath, humming, scat, singing and speech need explicit labeling policy; unintelligible vocals remain vocals. Do not infer original source type from filenames or empty transcription output.

Acceptance: evaluate passage confusion, interval precision/recall and boundary error using annotated originals and controlled mixtures. Include faint/backing voices, processed vocals, crowd speech and voice-like synthesizers. Detection thresholds are selected on development/calibration material and then held fixed for a separate test.

## 2. Transcribe and align lyrics in any language

Required outputs:

- Vocal phrase/line text in its original language and script; retain punctuation/normalization provenance where applicable.
- Start/end times aligned to the original audio. Word timestamps only when supported and validated; segment timing is explicitly coarser.
- Language hypotheses per segment, including more than one language within a track or phrase. Avoid requiring one global language choice.
- Separate statuses for transcribed, unintelligible vocalization, non-lexical vocalization, unsupported language/alignment, and failed processing.
- Model/configuration identity, evidence type and uncertainty. Confidence-like values are not assumed calibrated.
- Optional translation in a separate field; never present translated English as the original lyric.

The pipeline must accept recordings regardless of language. Research should compare broad multilingual local candidates and preserve an adapter path for additional language support. There is no assumption that every language or dialect is already supported by one model, or that language recognition implies accurate sung transcription. Unknown language does not erase independently detected vocals/instruments.

Coverage includes Arabic dialects, multiple scripts and right-to-left display, mixed-language rap/singing, drawn-out syllables, repeated hooks, backing vocals and choirs. Exact-language/script and dialect coverage must be recorded rather than inherited from broad marketing claims. Reference text must match the actual recording/edit.

Acceptance: measure word/character error using documented language-appropriate normalization, omissions, line/word alignment error, language decisions, and false words on silence/instrumental/non-lexical examples. Record alignment support separately from transcription support. Measure resource use for the selected local model on the 16 GB machine. A dictionary or lyric-text lookup cannot replace verification against the recording.

## 3. Identify individual instruments and their activity

The output is multi-label: several instruments can play at once and enter/leave at different times. Keep instrument identity, broad family and acoustic/electronic ambiguity distinct from musical role. Evaluated role/arrangement understanding is now a required later capability in B10, rather than an optional extension to instrument naming.

Start with a documented hierarchy and expand it through evaluation. Candidate coverage includes drums/percussion components, bass instruments, guitars, keyboards, strings, brass, winds and synth sounds, as well as oud, qanun, ney, darbuka, riqq and related repertoire-specific instruments. The list expresses required research coverage; supported instrument labels will depend on measured model performance and reference availability.

Use a broader family when exact identity is uncertain, such as plucked strings or hand percussion. Report unknown/unsupported when needed. Do not infer a specific instrument solely from a genre label, and do not assert absence simply because the model lacks that class. Sampled/synthesized imitations and layered instruments are explicit ambiguity cases.

Detection and separation are separate outputs. Detecting piano does not prove that a clean isolated piano track can be produced. Four broad stems such as vocals/drums/bass/other do not fulfill individual-instrument recognition. Any later isolated instrument stem must record its own support, time alignment and quality limitations.

Acceptance: per-instrument and family-level precision/recall, activity intervals and boundary error, unknown-class behavior, solo versus mixture performance and language/repertoire strata. Training labels derived from MIDI or synthetic mixtures must be distinguished from annotations of real acoustic recordings.

## 4. Local architecture and data contract

Canonical local decode with source hash/time origin -> independent vocal and accompaniment activity -> passage classification. In parallel: instrument identity/activity and rhythm/structure. Lyrics branch uses vocal evidence and compares original versus optional separated vocals. The fusion layer retains each branch's status; one model failing cannot silently invalidate all others.

Future schema proposal (not emitted by v0.1.0):

- `analysis.vocals`: singing/speech/vocalization intervals and evidence.
- `analysis.content_type`: interval labels and whole-track proportions, with unknown coverage.
- `analysis.lyrics`: original text, timing granularity, per-segment language, transcript/alignment status and provenance.
- `analysis.instruments`: label hierarchy, simultaneous activity intervals, alternatives and supported vocabulary identifier.
- `analysis.sources`: optional derived stem inventory, source identity, time alignment and separation provenance.

Each adapter reports method/version/checkpoint, processing status, time resolution, and uncertainty semantics. Unsupported is different from absent; a successful empty instrumental transcript is different from transcription failure. Publish the actual schema version when implementation lands, with compatibility tests for older reports.

## 5. Promotion gates

1. Model/data candidate inventory with actual task/language/instrument support and local memory/runtime checks.
2. Reference-backed evaluation with split-by-recording-family isolation and model-training-overlap audit.
3. Integrated timeline: vocal/instrument tracks and original-script lyrics synchronized to playback.
4. Explicit handling of silence, unknown labels, alignment failure and mixed languages.
5. Published measured coverage and gaps. Neither all-language nor all-instrument accuracy is inferred from API success or file export.

No model has been selected or installed for these requirements by this document revision. Research and the evaluation manifest must be extended before implementation claims can change.
