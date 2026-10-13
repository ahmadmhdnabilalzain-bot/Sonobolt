# Intro knowledge and judgment audit

Inspected 13 October 2026. Scope: the source-derived intro workflow, its local
reference inventory and the specific production decisions needed to improve it.
This audit adds no model, API, recording upload or professional approval.

## Present conclusion

The engine contains useful executable construction rules and narrow analysis
evidence. It does not have a qualified professional music-production judge.
The current intro rules largely encode product requirements and engineering
choices. They are not equivalent to independently calibrated expert knowledge.
No operational book-retrieval or general production-knowledge corpus was found
in the narrowly inspected `src/djai` components. This is not an assertion about
every retained development file or the full internet.

## What is operational, and what remains an inventory

| Evidence | Current operational contribution | Limit |
|---|---|---|
| `intro_selection.py` | Uses an estimated beat/downbeat grid to propose a stable four-bar donor; ranks OTHER-stem RMS relative to rhythmic stems while requiring drum activity. | Meter and cue remain estimated. OTHER RMS is a melody proxy; it cannot establish neutral melodic identity, harmony or absence of vocal leakage. |
| `intro_audio.py` | Repeats the same supplied groove twice; preserves original drum offsets; restrains OTHER; keeps a source-derived fill in the final bar; maps pickup to the cue. | Fixed gains, fade and fill choices are engineering defaults, not professionally calibrated song-specific decisions. |
| `intro_preparation.py` / `intro_worker.py` | Bind source, stems and grid; prepare separate files; stream the original body; verify its FLOAT32 PCM identity. | Source identity and exact frame mapping do not establish correct musical bar one or smooth perception. |
| `loop_regions.py` | Measures waveform boundary changes, spectral relationship and available note/word crossings. | These are technical observations. This audit did not establish their activation as a donor rejection gate in the new intro selector. |
| `cue_observations.py` | Describes distance to independently supplied cue annotations, retaining disagreement. | It does not establish accuracy or rendered quality; unmatched positions stay unknown. |
| `music_reference.py` | Parses GuitarSet string-derived pitch, notes and metrical references for narrow evaluation. | This is a dataset parser, not a production knowledge engine. |
| Existing task pilots | Local directories and `DATA-PLAN.md` record pitch, vocals, instruments, structure and lyric experiments. | This audit did not revalidate every receipt. Their labels cannot substitute for DJ junction judgments. |
| M-DJCUE | `DJCUE-ANNOTATIONS.md` records 134 annotation files, 402 annotator sets and 1,849 cues; the local annotation directory exists. | Matching audio is unresolved; annotations are not transition-quality ratings. Counts are retained inventory claims, not freshly recomputed here. |
| Reviewer research and Gemini pilots | `AUDIO-REVIEWER-QUALIFICATION.md` explicitly keeps tested reviewers unqualified and separates technical from musical approval. | Bibliography and API access do not activate an expert judge. |

The mandatory eight-bar repetition, restrained melody, original kick sound and
pickup handling are user requirements. They should be preserved as requirements,
not relabeled as universal laws from a production textbook. Similarly, a fixed
final-bar fill is a disclosed arrangement choice; it is not proof of snare
identification or stylistic suitability.

## Intro-critical gaps and narrow next additions

These are proposed additions to the existing workflow, not activated features.

1. **First counted downbeat and pickup:** retain the earliest stable grid proposal
   as one hypothesis, rather than certified musical bar one. Compare it with
   source transient and phrase evidence; retain alternate supported cue positions
   and ambiguity. Ableton documents that automatic tempo may be correct while
   the downbeat is wrong, and treats first-downbeat placement separately from
   tempo estimation. This supports separate cue verification, not an automatic
   certification rule. [Ableton timing and warping manual](https://www.ableton.com/en/live-manual/12/audio-clips-tempo-and-warping/).
2. **Loop seam and source groove:** connect existing boundary measurements to the
   selected donor and the actually repeated prefix. Test deliberately shifted
   endpoints and retain original attack positions. A beat anchor is not a kick
   pattern. If later tempo mapping is introduced, preserve one shared source
   clock across stems and test transient damage rather than independently snapping
   each component. Ableton distinguishes transient-based timing, groove changes
   and audio-dependent stretching modes. [Ableton timing and warping manual](https://www.ableton.com/en/live-manual/12/audio-clips-tempo-and-warping/).
3. **Melody, bass and vocal overlap:** add passage-level observations for the actual
   audible donor and pickup, including residual voice and pitched material.
   Low OTHER RMS or a related whole-song key cannot establish compatibility.
   Mixed In Key describes Camelot choices as starting points and explicitly
   retains phrasing, groove, vocals and basslines as overlap considerations.
   [Publisher Camelot guide](https://mixedinkey.com/camelot-wheel/).
4. **Balance and impact:** measure the rendered junction in short windows, retaining
   loudness, peak/true-peak, low-band activity and transient observations as
   separate evidence. Compare versions at controlled playback levels; do not
   equate greater amplitude with a better arrangement. EBU R 128 distinguishes
   loudness, loudness range and true peak. Its broadcast programme target is not
   adopted here as a DJ loudness requirement. [EBU R 128](https://tech.ebu.ch/publications/r128).
5. **Fill and handoff choices:** compare the unchanged repeated base, the current
   source-derived drum texture and any future alternative on the same bounded
   junction. Check timing, duplicated attacks, tails and introduced defects.
   Keep a construction success separate from preference. No genre-specific
   expert fill judgment is activated by the present template.
6. **Independent judgment:** qualify technical-fidelity assessment first, then
   natural musical junction preference and harmful-repair rejection. ODAQ
   provides 240 processed examples rated by 26 screened expert listeners, focused
   on coding/separation degradations; it is a candidate for technical fidelity,
   not a DJ-taste dataset. Its item terms and immutable files must be verified
   before acquisition. [ODAQ publisher](https://github.com/Fraunhofer-IIS/ODAQ).
   ITU-R BS.1534 supplies a subjective audio-system assessment method, not an
   automatic judge or artistic-equivalence guarantee. [ITU-R BS.1534](https://www.itu.int/rec/R-REC-BS.1534/en).

## Four checks before describing an intro as verified

These checks should be reported independently; no single score can replace them.

| Check | Concrete evidence in the existing workflow | Remaining judgment |
|---|---|---|
| Rendered repeat seam | Inspect saved PCM at the four-bar wrap and cue, including adjacent samples, derivatives and channel-wise boundary energy. Use shifted-endpoint controls to prove the check detects a bad seam. | A numerically small seam does not establish suitable phrasing. |
| Original drum attack offsets | Compare retained source drum attack locations against their mapped positions in both repeated halves; identify fill-only additions separately. | Preserved drum PCM does not prove the chosen donor suits the intended entry. |
| Local frequency and level context | Keep short-window bass/mid/high activity, loudness, transient and peak observations around the wrap, final bar and first original phrase; identify doubled or weakened attacks. | A threshold needs independent calibration; louder is not automatically better. |
| Pickup voice ownership | Measure the actual saved pickup overlap and accompaniment for residual lead/backing/sample voices, retaining unknown coverage. Do not infer absence from excluding a nominal vocal stem. | A future two-track blend needs both decks and effect tails evaluated together; one-song intro checks cannot certify that blend. |

## Evidence needed before professional approval

Use the existing [reviewer qualification contract](AUDIO-REVIEWER-QUALIFICATION.md).
The missing decisive evidence is recording-matched, independently judged natural
intro/song junctions with licensed stimuli, retained rater disagreement and
unseen recording families. Include correct sparse originals, bad cue placement,
damaged groove, voice leakage, weak or duplicated attacks and plausible repairs
that damage identity. The customer is not required to supply listening labels.

Reference-backed rules should record their source, operation-specific conditions,
observable evidence, uncertainty and the code that consumes them. Merely adding
more bibliography or more role prompts does not demonstrate an activated rule.

## Audit boundaries

Source inspection and primary documentation review only. Local pilot counts and
past results are taken from the named inventory documents unless stated otherwise.
No corpus completeness, task accuracy, professional parity, live provider quality,
new model licensing admission or audio acceptance is established. Source files
were being developed concurrently; implementation status describes the inspected
snapshot and needs fresh integrated verification before release.
