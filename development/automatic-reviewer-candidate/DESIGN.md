# Source-bound automatic saved-audio reviewer candidate

## Evidence and reuse

The original `development/intro-independent-review-20261013/audit.py` is a saved
PCM/geometry audit, not a music critic. The exact `independent_audit.py` in the
published `25895a79fe0328fe981e8564ac95d897c324376d` tree extends it with independent
constant-gain body equivalence. This candidate copies those bytes unchanged:
SHA-256 `686be7ddfc570891d42346e8282e93fc62ff8eada0c6e4b592d18bd8c63fde69`.

`review_saved_audio.py` calls that auditor on actual saved WAVs, requires expected
file identities, and reuses the existing complete-source `quality.loudness` and
saved-audio `intro_preparation.audit_intro_handoff`. The latter is a shared
measurement/policy helper; this candidate does not claim a second independent
algorithm for that same loudness-step policy. No production planner/assembler
decisions, model installation, cloud job or API upload occur here.

Existing strict Audiobox pilot receipts were inspected. Clean PQ was 8.0403115;
hard clipping 7.1457069, 2kHz lowpass 7.6388630, added noise 7.3735182 and 32kbps
MP3 7.5358349. The +12dB gain step scored **higher**, 8.0764772; a one-second gap
scored 7.9929006. These are one-recording diagnostic observations, not calibrated
thresholds or expert-level acceptance. A high PQ must never waive PCM, timing,
levels, vocal/cue or groove checks. The earlier Gemini physical screens failed;
this candidate makes no Gemini call and does not replay their prompts.

## Entry point and decisions

`review_saved_intro(full, intro, canonical, expected_file_sha256=..., ...)`
reviews actual files with cue/phrase/final-bar frames and a declared body gain.
An optional encoded file receives fresh decoded loudness/true-peak measurement.
The original -1.15dBTP render ceiling stays frozen. An explicitly supplied -3dBTP
master ceiling requires the fresh rounded meter to be at most -3.1dBTP. This is
a review only; use the separately staged peak-copy utility to change delivery
gain. The reviewer never edits audio.

- **hard_fail:** proven source/PCM/frame/phrase/repeat disagreement, saved level
  violation, invalid/mismatched evidence or changed file. Release remains held.
- **uncertain:** missing supported measurements or unqualified musical evidence.
  Release remains held. Missing analysis is not a false defect diagnosis.
- **technical_pass:** the `technical_classification` field records complete
  physical audit, full WAV and encoded peak checks and the existing handoff
  level policy passing. Overall `status` still stays uncertain until musical
  judgment has independently admitted evidence. Technical success cannot be
  promoted to an autonomous professional approval.

The current unqualified dimensions are first-vocal cue semantics, source drum
identity/timing, voice leakage, melody abruptness, codec fidelity and musical
smoothness. An input can have a self-consistent but wrong musical cue; the PCM
audit alone cannot know the first sung lyric. An intentionally sparse original
must not receive added drums because a generic metric prefers louder material.

Optional Audiobox observations must be bound to the same saved full-file hash,
the pinned model hash and exact native PCM segment hashes. They remain raw
diagnostics with `decision_authority: false`; scores never change release or
technical verdicts. The candidate does not install/run that model. Missing
Audiobox does not masquerade as a failed sound-quality test.

## Controls and calibration separation

The test file creates synthetic source/reference/intro/full PCM itself, outside
the production assembler. It tests actual inserted gaps, gain jumps and shifted
body samples against source preservation; early/late cue declarations; changed
repeat phrases; real handoff gain discontinuity; exact common attenuation;
wrong source hashes; raw high-PQ non-authority; other-audio score rejection;
encoded delivery metering; and an otherwise coherent but semantically wrong
cue staying uncertain. Missing voice/drum/melody/codec qualification cannot be
silently cleared. These prove physical/control handling, not musical taste.

The previously accepted Aaliyah, Mamma Mia and El Haraka versions are specific
regression references. There is no `human_accepted_reference` override, and
tests ensure one is refused. Do not calibrate thresholds on those examples and
then report the same examples as unseen transfer evidence.

Root can run the frozen controls on a fresh scratch clone of the published
source with the existing environment, using the existing supervised test guard:

```text
python -m pytest /tmp/automatic-reviewer-candidate/tests/test_saved_reviewer.py -q
```

Keep the unchanged auditor adjacent to `review_saved_audio.py`. The CLI accepts
a bounded JSON request (2MiB, no duplicate/nonfinite values) and exclusively
creates a review receipt. Example request fields are the function's argument
names; expected hashes must come from the runner's admitted source/output
manifest, never from another song's report. Root can attach each review as a
post-render/post-export receipt without mutating the frozen cohort, producer
source or source-admission gates. A failed/uncertain review must not unlock a
merge or regenerate hidden case labels. Any future repair is proposed privately,
then rendered and reviewed again with a bounded attempt count.

## Remaining work and qualification

No local audio, model execution, cloud tests, production edits or API uploads
were performed by this agent. AST/identity/whitespace checks alone do not prove
these tests pass; root must run the exact staged controls and connected natural
audio review on cloud before integration.

This stage improves autonomous technical rejection and truthful uncertainty; it
does **not** meet the request for an expert musical ear. That requires the
existing `docs/AUDIO-REVIEWER-QUALIFICATION.md` gates: recording-family-held-out
natural edits with independent permitted professional references, calibrated
cue/groove/voice/melody/codec decisions, zero critical false approvals, and actual
correction preference on unseen families. Neither a library of books nor raw
model scores can substitute for that verification. The current candidate must
hold musical release instead of approving confidently when those references or
admitted judgment models are missing.
