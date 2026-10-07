# Music-understanding research register

Reviewed: 15 September 2026. Scope: the local Windows music-analysis engine described in `PLAN.md`. This is an initial primary-source assessment, not an exhaustive literature review, a collection of DJ books, or an evaluation of model accuracy on this PC. No datasets or model weights were downloaded for this research.

Scope addendum: the user now explicitly requires multilingual timed lyrics (any-language target), vocal-only/instrumental/mixed passage recognition and individual-instrument activity. Those requirements are detailed in [VOCALS-LYRICS-INSTRUMENTS.md](VOCALS-LYRICS-INSTRUMENTS.md). The source register below has not yet evaluated a lyric-transcription/alignment stack, broad language coverage or individual-instrument model taxonomy; those remain research tasks rather than implied support from four-stem separation.

## Decision for the first build

Build a transparent signal-analysis baseline first, with explicit missing capabilities. Keep learned rhythm, structure, source separation and harmony behind replaceable adapters. Target the inspected 16 GB Windows computer with CPU processing; an advertised GPU benchmark is not a runtime promise for this machine.

The following eight source families were checked. Descriptions state what the upstream sources document; adoption recommendations are our engineering judgments.

## Reviewed components

### 1. librosa: reproducible numerical baseline

The documented beat tracker combines onset strength, tempo estimation and dynamic programming. Its default tempo estimate is global; the documentation separately demonstrates passing time-varying tempo estimates. It returns no beats when onset strength is absent. Chroma and spectral features provide useful measurements, not complete musical interpretations. [Beat tracker](https://librosa.org/doc/0.11.0/generated/librosa.beat.beat_track.html), [changing tempo](https://librosa.org/doc/0.11.0/auto_examples/plot_dynamic_beat.html), [feature reference](https://librosa.org/doc/0.11.0/feature.html).

**Decision:** use as B00's inspectable baseline (historically M1). Preserve half/double pulse ambiguity. Label spectral novelty as change candidates, not chorus detection. A chroma summary must not become an asserted major/minor key or maqam. Downbeats, meter, vocal activity and functional section labels remain unsupported until a suitable method is installed and evaluated.

### 2. Beat This!: next rhythm candidate

The official implementation of the ISMIR 2024 system exposes beat/downbeat inference through `File2Beats`, with CPU support and an option to omit DBN postprocessing. It lists approximately 8.1 MB small and 78 MB main checkpoints. Code and published weights are MIT licensed; the authors distinguish those terms from restrictions on training recordings. They explicitly warn about evaluating models on their training material. [Official implementation and paper reference](https://github.com/CPJKU/beat_this).

**Decision:** first B03 rhythm model candidate to benchmark after B01/B02. Try `File2Beats(checkpoint_path="small0", device="cpu", dbn=False)` in an isolated adapter. Checkpoint loading may download weights: installation must make that explicit and record the exact model/hash. Measure memory and runtime locally. Raw activations and agreement scores are not automatically calibrated correctness probabilities.

### 3. All-In-One: functional structure candidate

The authors' implementation predicts beats, downbeats, tempo, boundaries and functional labels; it exposes frame-level activations. Its models use the Harmonix dataset, with a default ensemble of eight folds. The Windows installation instructions require building NATTEN from source, and inference involves demixed audio. The repository lists an MIT license. [Official implementation](https://github.com/mir-aidj/all-in-one).

**Decision:** later B08 structure comparison; it is not a dependency of the existing B00 baseline. First resolve native Windows installation and bounded CPU memory. Keep boundary evidence separate from vocabulary-dependent labels. Do not infer Arabic or free-meter accuracy from Harmonix results. The ensemble must not be tested on its own training examples and presented as independent evidence.

### 4. Demucs: source-separation candidate

The original repository documents drums, bass, vocals and other outputs, CPU operation and Windows decoding through FFmpeg. It was archived in January 2025; its README points to the author's fork with limited maintenance. The project is MIT licensed. Some offered checkpoints used MUSDB test material, so model identity matters to evaluation. [Official repository](https://github.com/facebookresearch/demucs).

**Decision:** candidate B04 separation worker, one job at a time initially. The model choice is provisional; separation is distinct from B06 instrument identity. Benchmark short and full-length recordings before enabling batch separation. Separated vocals can contain leakage, and missing energy is not proof of vocal absence. Preserve source duration, sample alignment and stem gain information. Do not treat four broad stems as identification of every instrument.

### 5. mir_eval: common evaluation vocabulary

The toolkit supplies reference-versus-estimate evaluation functions for beats, tempo, segments, chords, melody, key and related tasks. Its API documents metric definitions and preprocessing. [Official documentation](https://mir-eval.readthedocs.io/latest/).

**Decision:** B01's evaluation framework and later steps should record the exact metric, parameters, time tolerance and treatment of silence/intro regions. Report onset timing errors separately from tempo-octave errors. A high average on one dataset does not establish coverage of all musical traditions. The baseline's synthetic checks serve a different purpose from corpus evaluation.

## Reviewed corpus sources

### 6. SALAMI

The official annotation repository offers hierarchical and functional structural annotations, with one or two annotators for most pieces. It dedicates its annotation data under CC0 and states that it cannot distribute the audio directly. [Official repository](https://github.com/DDMAL/salami-data-public).

**Use:** structural evaluation where matching recordings can be obtained under suitable terms. Preserve multiple annotations rather than declaring one infallible. Exact recording editions and timestamp alignment matter. Public annotations do not establish permission to acquire or redistribute the associated recording.

### 7. MUSDB18

The official dataset page lists 150 songs, approximately ten hours, four reference stems, and 100/50 train/test folders. It describes academic access restrictions and source-specific terms; the HQ archive is listed at 22.7 GB. [Official dataset page](https://sigsep.github.io/datasets/musdb.html).

**Use:** candidate source-separation benchmark, subject to actual use/access terms. Do not silently adopt it as commercial training data. Check checkpoint training overlap before using the test split. The page also lists annotation/stem defects to account for in evaluation.

### 8. CompMusic: culturally specific coverage

The project documents Arab-Andalusian, Turkish-makam, Hindustani, Carnatic and Jingju corpora. Its Arab-Andalusian description lists 338 recordings, 112 hours, and culturally specific metadata including nawba, tab', mizán and section times. [Official corpus inventory](https://compmusic.upf.edu/corpora).

**Use:** investigate selected recordings and annotations for traditional musical conditions, while checking recording-level terms and access. Arab-Andalusian material is not a substitute for contemporary Arabic pop, khaliji, dabke, mahraganat or tarab coverage. Arabic/world-music generalization remains unmeasured. A Western key estimate must not be relabeled as culturally specific tonal analysis.

## Proposed common adapter contract

Each future adapter should consume the same decoded audio identity and time origin, and return:

- Capability and method/version; checkpoint and configuration identifiers where applicable.
- Timestamped events or intervals with stated units and frame resolution.
- Status: measured, estimated, unavailable, failed or abstained.
- Uncertainty kind: uncalibrated heuristic, model activation, calibrated probability, or unavailable.
- Alternate hypotheses and limitations; no invented defaults such as C major or 120 BPM.
- Runtime, peak memory and provenance sufficient to reproduce the result.

Retain original audio. Derived mono/downsampled features must record their transformation. Future stems must stay aligned to the canonical decode; analysis timestamps should not depend on which compressed-audio decoder an adapter happens to use.

## Unresolved research work

No comprehensive chord/tonic/maqam model comparison, instrument taxonomy, singing-language evaluation or confidence-calibration study has been completed. No books have been scraped or incorporated. These are visible backlog items, not features implied by the word “understanding.” Component training needs should follow measured failures on suitable data, not an invented universal training-set size. Dataset selection and the initial resource allowance are in `DATA-PLAN.md`.

## Consolidated scope and remaining source work

Revision 2 of PLAN.md is the current B00–B16 roadmap; CAPABILITIES.md maps every agreed capability. Source study must now also cover groove, note transcription, expression, melodic development, roles, lyrical meaning, tradition-specific conventions, energy/expectation, production and edit events, passage compatibility, technique execution and candidate/set evaluation. These additions are specifications, not claims that all relevant books or papers have been reviewed.

Earlier conversation also examined the public Fundamentals of Music Processing notebooks, Essentia model catalogue, MaqamWorld overview and Mosaikbox research summary. They establish useful research directions; this document does not claim their methods have been adopted or benchmarked locally. Record exact task/model evidence during B01 and subsequent comparisons. Written rules inform techniques, while audio references establish recognition/execution performance.


## Build 06: reference notes and pitch sequence decoding

GuitarSet provides microphone and hexaphonic acoustic-guitar recordings with string-derived pitch/note annotations and metrical/chord metadata. The annotations are substantially automated using isolated string captures. Six players perform shared lead sheets, so performer-only separation is insufficient for future composition-independent evaluation. Published errata include timing and duplicate-note errors. Primary sources checked: https://guitarset.weebly.com/ and https://github.com/marl/GuitarSet . Dataset license and asset sizes are recorded in benchmarks/guitarset-pilot/manifest.json using the official Zenodo3371780 record.

Librosa0.11 documents pYIN as pitch-candidate probabilities followed by sequence decoding, with separate pitch, voicing flags and voicing probabilities. The local experiment uses these as periodic-pitch evidence, not human-vocal identity or calibrated musical accuracy. Centered frames keep timestamps on the original sample grid; bounded contextual chunks change sequence-decoding context. Reference: https://librosa.org/doc/0.11.0/generated/librosa.pyin.html . This implementation does not introduce a learned checkpoint or expand instrument/language coverage claims.

The eight-recording GuitarSet pilot was frozen by filenames before prediction. Its first-lexical policy selected the same Bossa Nova lead sheet for every performer; this deliberately remains a narrow development test. No Arabic-instrument audio with independently aligned note/pitch references and clearly verified open terms was established in this bounded source search.
