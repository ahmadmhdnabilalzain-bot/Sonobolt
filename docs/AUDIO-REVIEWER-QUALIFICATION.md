# Audio reviewer qualification contract

## Target and present decision

DJAI needs song-specific decisions about phrase/cue alignment, groove, kick/bass
identity and placement, melodic conflict, effect timing, junction continuity and
preservation of the song's character. Describing genre, mood or instruments is
insufficient. A useful reviewer must reliably identify a bad edit, justify its
location and reject a proposed correction that damages an otherwise valid song.

Current decision: **no tested reviewer is qualified**. No autonomous post-intro
body changes or professional acceptance may depend on the current Gemini pilot.
Technical signal checks can support evidence but cannot certify musical taste.

## Ordered admission gates

1. **Execution and provenance:** submit exact saved audio, retain hashes,
   prompts/model versions when supplied, raw predictions, usage and refusals.
   Verify input transformations and keep expected labels hidden from inference.
2. **Physical-event screen:** recognize separately frozen timing gaps and level
   changes, localize both boundaries within the predeclared tolerance and avoid
   a false defect on an unchanged negative control. Preserve all failures. The
   current one-song Gemini screens fail this gate; no further prompt replay of
   these examples is an admission route.
3. **Expert technical reference:** evaluate against independently expert-rated
   real audio fidelity examples, using recording-family-held-out samples and
   permitted rights. Compare model rankings with the original expert judgments.
4. **DJ and production judgment:** use independently rated natural intro/song
   junctions and overlapping transitions. Include good edits, intentionally
   sparse originals, misplaced kicks, duplicated attacks, bass/melody collisions,
   and corrections that damage identity. Technical benchmarks alone cannot
   close this gate.
5. **Correction verification:** compare the actual rendered correction against
   its untouched baseline blind. Require improved expert preference and no new
   critical defect; an attractive explanation does not establish improvement.
6. **Production integration:** supervise the opt-in reviewer through the existing
   worker boundary, bound failures/latency/cost, retain uncertainty and fallback,
   and pass exact-head CI plus required connected workflow verification before
   merge. Normal analysis remains free of uploads/API calls.

## Proposed first narrow qualification experiment

This is a proposed minimum for a limited intro reviewer, not an established
professional-equivalence standard. It must be frozen before predictions once
independent reference labels and rights are available:

- At least 12 unseen recording families, including at least four Arabic examples
  with differing arrangements; keep versions/stems from each family together.
- Three independent DJs/producers judge each natural junction. A two-of-three
  agreement defines the reference; disagreement stays unresolved, not forced.
- At least 80% agreement with resolved reference judgments, at least 90% A/B
  order consistency, and zero critical false approvals in the submitted set.
- Report each language/style stratum, unresolved cases, every failed/refused
  prediction, and uncertainty intervals. A small sample cannot establish safety
  across all music, all languages, or parity with the best DJs.
- Evaluate repair preference on unseen families only after initial admission;
  keep the original body unchanged while this gate remains open.

The customer is not required to listen to samples or coach the system. Independent
professional labels must come from reusable licensed evidence or an authorized
external evaluation. No expert has been recruited or contacted for this packet.

## Reference inventory and deployability

- [ODAQ](https://github.com/Fraunhofer-IIS/ODAQ) provides expert audio-quality
  judgments suitable for technical fidelity calibration. Its item-level rights
  must be checked before acquisition/use. It does not label DJ junction taste.
- [Mix Evaluation](https://dafx.de/paper-archive/details/UnYR1t0GX1zguWmAtrpMFg)
  concerns studio mix evaluation; accessibility and item permissions remain
  unverified for this project. It does not close the natural DJ transition gate.
- [SongEval](https://huggingface.co/datasets/ASLP-lab/SongEval) supplies song-quality
  judgments, but its noncommercial license and whole-song scope prevent treating
  it as product-ready DJ junction evidence. No dataset was acquired here.
- [Music Flamingo 2601](https://huggingface.co/nvidia/music-flamingo-2601-hf)
  is music-specific but its linked license defines noncommercial use as academic
  purposes only. It is excluded from this product candidate. Its model card lists
  8B parameters and NVIDIA GPU inference; no weights were installed or uploaded
  user recordings submitted to its public demo.
- [Hosted Qwen-Omni](https://www.alibabacloud.com/help/en/model-studio/qwen-omni)
  has an actual audio API, but needs another provider account/key and recording
  transfer authorization. Its [Model Studio terms, section 4.48.1 g(vi)](https://www.alibabacloud.com/help/en/legal/latest/alibaba-cloud-international-website-product-terms-of-service-v-3-8-0)
  state that outputs shall not form the basis of professional/business decisions.
  It is not cleared here as DJAI's professional approval authority. The older
  open Qwen3-Omni checkpoint's Apache license is separate from this hosted service.

## Current execution boundary

### Additional candidates supplied by the user

The user named Cyanite and Music.ai after the diagnostic audit. Their official
documentation supplies concrete complementary candidates:

- [Cyanite model outputs](https://docs.cyanite.ai/docs/guides/model-outputs/):
  key/BPM/instruments/moods/vocals and time-segmented features; SegmentationV1
  returns section boundaries, not documented verse/chorus labels. Useful for
  passage selection and compatibility; no documented professional edit verdict.
- [Music.ai drum stems](https://music.ai/modules/stem-separation/drum-stems/),
  [beats](https://music.ai/modules/transcription/beats/) and
  [sections](https://music.ai/modules/transcription/sections/): candidate source
  kick extraction, rhythm map and structural annotation. Separation quality,
  kick transient placement and chorus labels on this recording remain untested.
- [Music.ai RoEx mixer](https://music.ai/modules/mixing/automix/): mixes up to
  eight audio channels. This describes simultaneous multitrack production; it
  does not establish automatic sequential DJ song transitions.
- [RoEx Tonn mix analysis](https://tonn-portal.roexaudio.com/docs/tutorials/mix-analysis)
  and [comparison](https://tonn-portal.roexaudio.com/docs/tutorials/mix-comparison):
  concrete technical review of loudness, dynamics, tonal profile and stereo
  image. DJ phrase alignment, groove taste and song identity remain unqualified.

The bounded next candidate evaluation is Music.ai source separation/beat evidence
plus RoEx technical comparison of the unchanged original and retained v6. Keep
the original body unchanged. Evaluate separation leakage/artifacts and timing
against source PCM; verify returned technical measurements locally; compare
equivalent passages, not differently arranged whole-track averages. A tonal
balance score cannot approve the eight-bar junction or authorize body remakes.
Independent natural musical judgments are still required for that authority.

No account, API key, job or audio transfer for these new destinations was created.
Music.ai and direct Tonn require their own credentials; Music.ai's RoEx mixing
module does not demonstrate access to Tonn's separate analysis endpoint. New
provider transfer/spending authorization is needed before a live pilot.

The existing Gemini route is accessible but failed the minimal screens. A new
provider would require a specific audio-transfer authorization, credentials and
a confirmed spending boundary if billable. A commercial-usable specialist has
not yet been qualified. Independent expert judgments for the user's actual
target are missing. More unlabelled model opinions do not remove that dependency.

The full-engine test guard also refused launch below its 1536 MiB available-RAM
requirement. Scoped tests are reported separately; the resource guard must not
be reduced to manufacture a green result.
