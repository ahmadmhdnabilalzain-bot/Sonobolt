# DJAI — local music-understanding engine

## Repository and cloud development

This private repository preserves the production source, tests, development plan and unfinished stages from the original Windows workspace. [Cloud setup](docs/CLOUD-DEVELOPMENT.md) defines Linux/Windows source checks and a development container. Current cloud outcomes must be read from actual Actions runs; setup files alone do not establish successful execution.

Unfinished code is retained in `development/staged-*`, with original-path and SHA-256 provenance in [the transfer manifest](evidence/TRANSFER-MANIFEST.json). [Historical receipts](evidence/README.md) describe earlier checks. Required imported-source notices are retained in [third_party](third_party/README.md). Recordings, models, acquired datasets, installed environments and generated outputs remain outside Git.

[The transfer record and first cloud results](docs/REPOSITORY-TRANSFER.md) distinguish preservation checks and actual cloud outcomes. The development Codespace now runs remote commands under the account's existing zero-dollar paid-usage cap. [Cloud execution evidence](evidence/cloud/2026-10-07/README.md) records the completed synthetic 2-/3-/20-source generation experiment; the [active checkpoint](docs/ACTIVE-CHECKPOINT.md) records ongoing integration and remaining acceptance work.

## Current development — Build 16: automatic technical mix path

The public request now accepts local recordings and one total duration. It prepares source identities, runs baseline analysis, chooses a bounded regular-pulse schedule and renders overlapping decks with bass exchange through one global timeline. It saves request, maps, plan, status and output in a unique local job folder. No API key or audio upload is involved.

```powershell
.\.venv\Scripts\python.exe -m djai create-mix "C:\Music\first.wav" "C:\Music\second.wav" --duration 120
.\.venv\Scripts\python.exe -m djai create-mix "C:\Music\first.wav" "C:\Music\second.wav" --duration 120 --instructions "keep upload order"
```

This is an experimental technical path. It supports 2–20 sources, a requested output up to 1,200 seconds and regular estimated pulse grids that share a supported output tempo. General instructions and reliable chorus boundaries are unfinished; an unresolved mandatory instruction produces an explicit incomplete result. Exact duration, EQ execution and source integrity do not establish expert artistic quality. Read [the connected build and its limits](docs/AUTONOMOUS-MIX-BUILD.md), [the revised plan](PLAN.md) and [full product acceptance](docs/PRODUCT-ACCEPTANCE.md).

The earlier combined local checkpoint passed **1,062 tests in 213.38 seconds**, exit 0. Later true-peak publication passed 21 focused checks and one real intersample-overshoot scanner check. After moving verification to cloud compute, the connected production job completed **2-, 3- and 20-source synthetic cases** with exact requested frame counts, unchanged frozen inputs and measurable contribution from each source. The experiment took 56.47 seconds with 468.92 MiB peak process-tree RSS. This verifies technical execution on regular synthetic pulses; real-song coverage and artistic acceptance remain pending. Worker/job integrity repairs and cleanup-aware GUI code are installed, with fresh combined/native verification in progress. Installed runtime remains **0.9.0**, map schema **0.2.0**. The full B00–B16 / R0–R7 target is unfinished.

### Local interface

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-DJAI-Mix.ps1
```

The native interface accepts songs, total seconds and optional instructions, then supervises Generate, progress, cancellation and verified local export. It runs locally with no API key. The latest candidate passed 72 headless regression cases before integration; fresh combined production and actual native widget/job execution remain in progress. Visible layout and OS dialog/player interaction remain unverified. Read [the user guide](docs/GUI-USER-GUIDE.md) and [the full-target gap audit](docs/FINAL-TARGET-GAP-AUDIT.md) for current limits and remaining acceptance.

## Build 15: multilingual transcription and dedicated voice evidence

The local analyzer now has an explicit `turbo-int8` transcription option. In a fixed six-song Japanese development comparison, it reduced normalized character errors from 157/187 to 33/187 compared with small INT8. Forced decoding also produced text on four instrumental guitar controls, so the original production gates and default `base` model remain unchanged. A subsequent production-path replay retained all six song outputs and blocked text on all six controls. This is a narrow development result, not general singing or Arabic accuracy. See [Build 15 evidence](docs/BUILD-15.md) and the [matched comparison](benchmarks/pjs-turbo-comparison/RESULTS.md).

A separate eight-clip accompanied-song comparison exposed a larger limitation: the existing vocal gate blocked six known sung clips before either transcription model ran. Overall normalized errors were 166/199 for base and 154/199 for turbo. These are short line excerpts from four songs, including three vocable references; French lexical accuracy is not covered. See [accompanied-song results](docs/JAM-ALT-PRODUCTION-COMPARISON.md).

The dedicated Veracity detector subsequently passed 6/8 accompanied clips, 6/6 solo singers and 2/2 Arabic speech clips, but falsely passed 2/4 guitar controls. Neither silence control passed. These separate development groups show a detection tradeoff, not universal voice or Arabic singing coverage. The default lyric gate remains unchanged. See [the fixed 22-source diagnostic](docs/VERACITY-VOCAL-COMPARISON.md).

```powershell
.\.venv\Scripts\python.exe -m djai transcribe "C:\Music\track.wav" --lyric-model turbo-int8
.\.venv\Scripts\python.exe -m djai analyze "C:\Music\track.wav" --lyrics --lyric-model turbo-int8
```

These commands use the already installed local prequantized checkpoint. They do not download missing models automatically. `install-turbo-int8-model` is the explicit acquisition command. Transcription retains source hashes, bounded workers, original-script candidates, and unknown low-vocal regions.

The recorded streaming checkpoint passed **901 tests in 111.20 seconds**, exit 0, before the current Build 16 integration listed above. Candidate search now maps reported word activity through the exact planned overlap and tempo change, retaining unknown coverage. All 135 plans in a stored real-search replay were preserved. See [word-overlap observations](docs/WORD-OVERLAP.md). The pure [human-cue proximity helper](docs/CUE-OBSERVATIONS.md) preserves separate annotators, source identity and unknown unmarked positions; matching audio and perceived-quality evaluation remain unavailable.

Earlier builds provide experimental instrument-profile decisions, local audio–text comparisons, source-cut observations, multiple pulse alternatives, bounded time-stretch recovery and rendered-WAV technical audits. The three real transition alternatives passed those technical checks; artistic selection remains unvalidated. See [Build 13](docs/BUILD-13.md) and [Build 14](docs/BUILD-14.md).

## Build 11 — loop observations and filter execution

Current installed version is **0.9.0**. The music map now includes optional pulse-bounded loop observations with exact sample cuts and explicit unknown word/note coverage. Explicit transitions can apply an outgoing filter sweep alongside the two-deck bass exchange. Automatic musical technique selection remains unfinished.

Fresh integrated verification passed **411 tests in 68.84 seconds**, exit 0, before the metadata-only 0.9.0 update. A reviewed real loop replay retained 64 of 146 eligible proposals and correctly left word coverage unknown. A real explicit filter transition preserved exactly 20 seconds. These are technical checks, not broad musical-quality evidence. See [Build 11 methods and limitations](docs/BUILD-11.md). Earlier vocal/modulation limitations remain in [Build 10](docs/BUILD-10.md).

## Build 09 — optional low-bass pitch

```powershell
.\.venv\Scripts\python.exe -m djai bass-pitch "C:\Reports\job\separation.json"
.\.venv\Scripts\python.exe -m djai analyze "C:\Music\track.wav" --bass-pitch
```

The separate low-bass pYIN profile searches 30–600 Hz on an aligned estimated bass stem; general pitch tracking is unchanged. Source/derived identities and original-time bounds are preserved. These are periodic-pitch candidates, not verified bass instruments or musical roles. See [build 09 measurements and verification limits](docs/BUILD-09.md). Installed version remains 0.7.0 while fresh integrated verification is pending. The six-clip VocalSet positive pilot completed but recognized none at the existing 0.5 vocal threshold. A corrected disjoint voice/instrument taxonomy did not change that result; uncertain output must not be read as instrumental. A context-length experiment remains in progress.

## Build 08 — measured separated-source activity

The installed release is **0.7.0**. Measure an existing separation or include the branch during analysis:

```powershell
.\.venv\Scripts\python.exe -m djai source-activity "C:\Reports\job\separation.json"
.\.venv\Scripts\python.exe -m djai analyze "C:\Music\track.wav" --source-activity
```

This reports quarter-second stereo levels and fractions of summed stem energies. It does not identify musical roles, original-mixture contributions or tension. A separate ten-item GTZAN feature pilot measured BeatThis beat/downbeat F1 of 0.900019/0.724620; original-audio processing was not tested and song-level training overlap remains unverified. No default promotion follows. Current integrated verification passed **261 tests in 41.76 seconds**, exit 0. See [build 08 scope and evidence](docs/BUILD-08.md). The note setup's existing-runtime path passed; clean installation and interactive browser verification remain unverified.

## Build 07 — note candidates and resilient integration

Build 07 introduced the following branches (the current release is listed above). Optional overlapping-note analysis and detailed pitch can now join the same report:

```powershell
.\Setup-Notes.ps1
.\.venv\Scripts\python.exe -m djai polyphonic-notes "C:\Music\track.wav"
.\.venv\Scripts\python.exe -m djai analyze "C:\Music\track.wav" --sound-tags --lyrics --stems --semantic-structure --detailed-pitch --notes
```

Install the relevant optional branches before the combined command. Note setup uses the small pinned ONNX model; its clean-install path remains untested. Notes and bends are candidates without instrument identity. GuitarSet note results overlap model training and do not establish unseen-music accuracy. Optional failures now retain valid analysis in a partial report (exit code 2); changed source audio is excluded from playback. Fresh verification passed 240 tests in 47.96 seconds, with compileall, static JavaScript and 83-package compatibility checks passing. The GuitarSet timing pilot improved template-grid beat F1 with BeatThis, but known training overlap and one shared lead sheet prevent a held-out improvement claim; the default remains unchanged. See [build 07 evidence and limits](docs/BUILD-07.md).

## Build 06 — pitch comparison in development

A separate local pitch experiment now supports YIN and pYIN:

```powershell
.\.venv\Scripts\python.exe -m djai pitch-track "C:\Music\track.wav" --method pyin
```

This command estimates a single pitched source and records explicit unpitched candidates; it does not identify melody roles or transcribe every note in mixtures. The existing analyzer pitch option is unchanged. Eight related GuitarSet recordings completed a development comparison: mean monophonic 50-cent accuracy was 0.70864 for YIN and 0.75233 for pYIN, with six improvements and two regressions. pYIN took substantially longer; the analyzer default is unchanged. Relative acoustic attack timing is now integrated and uses the selected estimated beat sequence, without claiming intended groove. See [build 06 scope, acquisition integrity and metrics](docs/BUILD-06.md).

## Build 05 — semantic structure in development

An optional local model now estimates functional section labels and occurrence numbers. These are provisional candidates; they do not yet make “switch after the second chorus” reliable. The current branch supports recordings of **2–1200 seconds**, subject to worker memory/time limits. Longer inputs use overlapping model windows; this changes musical context and predictions.

```powershell
.\Setup-Structure.ps1
.\.venv\Scripts\python.exe -m djai structure "C:\Music\track.wav"
.\.venv\Scripts\python.exe -m djai analyze "C:\Music\track.wav" --semantic-structure
```

Setup explicitly installs the single-fold All-In-One branch and verified checkpoint. Processing uses local broad stems and model inference. To reuse existing matching stems, use `structure ... --separation "C:\Reports\job\separation.json"`. The worker records candidate labels, uncertain regions, alternatives, occurrence candidates and raw activations; it rejects mismatched-source stems. Trained labels and raw softmax scores have not been validated across Arabic or every musical style. For an explicit memory/context experiment, `structure ... --window-seconds 90` uses a smaller context; predictions can change. The optional eight-fold ensemble is available while fold 0 remains the default. A SALAMI 1078 follow-up completed with `--window-seconds 60`, but its low functional accuracy shows that successful execution does not imply correct labels. Independent SALAMI 1054 reference comparisons produced poor/mixed chorus results, so neither model supports reliable second-chorus instructions yet. See [build 05 implementation and measured limits](docs/BUILD-05.md). Build 05 integrated verification passed 177 tests in 48.00 seconds, with 83 compatible installed packages and compileall passing. Version-only metadata changes afterward produced the installed 0.5.0 release. Build 06 subsequently passed 206 tests in 58.54 seconds before the next Basic Pitch adapter work; that new adapter is not yet validated.

## Build 04 — version 0.4.0, in development

The analyzer now includes restricted major/minor harmonic candidates and region-specific passage comparison. A separate experimental renderer overlaps two supplied passages with a bass exchange and optional constant tempo adjustment. A pulse-based command searches a bounded set of overlap anchors when its timing guards pass. An explicit set manifest can render supplied passages to an exact duration. **The complete autonomous DJ engine is unfinished:** there is no reliable second-chorus instruction handling, autonomous musical set planner or validated artistic-quality judge.

Run from `C:\Users\Opera\Projects\DJAI`:

```powershell
.\.venv\Scripts\python.exe -m djai transition "C:\Music\first.wav" "C:\Music\second.wav" --first-start 10 --second-start 5 --first-duration 30 --second-duration 30 --overlap 8 --second-tempo 1.02
.\.venv\Scripts\python.exe -m djai pulse-transition "C:\Music\first.wav" "C:\Music\second.wav" --pulses 16
.\.venv\Scripts\python.exe -m djai compare-passages "C:\Reports\first\analysis.json" "C:\Reports\second\analysis.json" --first-start 10 --first-end 20 --second-start 5 --second-end 15
```

The explicit command uses source-time cues and durations; `--second-tempo` is a speed multiplier, with pitch held constant. Both passages must exist in their sources. Tempo is restricted to 0.8–1.25. Output is a new folder containing stereo float WAV decks, `transition.wav` and `performance.json`. The overlap is simultaneous playback with different low/high-band envelopes. This low-level command requires supplied alignment; it does not find musical cues.

`pulse-transition` searches up to 12 anchors per track (144 combinations) using detected pulses, without assuming bars or phrase boundaries. It chooses the smallest detected-pulse timing residual, then the smallest absolute logarithmic tempo change; it renders one candidate and records up to three alternatives. It rejects insufficient evidence, excessive tempo change or a constant-tempo timing residual above 80 ms. That guard is an engineering limit, not a validated perceptual threshold. A rendered candidate does not establish musical suitability. Echo and cue-trajectory primitives exist as Python functions but are not selected by these commands.

### Render a supplied set plan

```powershell
.\.venv\Scripts\python.exe -m djai render-set-plan benchmarks\librosa-examples\explicit-set-plan.json
```

The included [45-second example](benchmarks/librosa-examples/explicit-set-plan.json) uses the two attributed local development recordings. A manifest supplies `duration_seconds`, `overlap_seconds`, and an ordered `tracks` list; each track has `path`, `start_seconds`, `available_seconds` and `minimum_seconds`. Use absolute local paths. The renderer retains all supplied tracks, allocates contiguous passage lengths within the supplied bounds, and exports stereo 44.1 kHz float `mix.wav` plus `status.json` in a new folder. It supports 2–20 tracks and targets up to 20 minutes. Infeasible duration/overlap bounds fail explicitly.

This command preserves supplied minimum lengths; it does not discover or protect chorus/phrase boundaries by itself. It does not beatmatch or select effects. Repeated pairwise peak attenuation can lower the existing mix again as tracks are added. The 45-second example has been rendered to exactly 1,984,500 frames; this verifies duration accounting on that example, not musical quality.

Fresh integrated verification passed **118 tests in 35.43 seconds**, exit 0. The subsequent changes only updated version/package metadata to 0.4.0. See [build 04 status, sources and verification](docs/BUILD-04.md); prior evidence remains in [build 03](docs/BUILD-03.md).

## Build 03 — earlier analysis additions

Version 0.3.0 adds optional local sound candidates, four broad source stems, multilingual transcription, monophonic pitch candidates and acoustic repetition evidence. See [current progress](docs/PROGRESS.md) and [model/evaluation record](docs/BUILD-03.md). These remain provisional analysis branches; build 04 adds the separate rendering prototype described above.

```powershell
.\Setup-Understanding.ps1
.\.venv\Scripts\python.exe -m djai analyze "C:\Music\track.wav" --sound-tags --lyrics --stems --pitch
```

Setup explicitly downloads model assets. Subsequent analysis runs locally. The existing desktop launcher runs the basic analysis; use these flags for the additional branches. Optional `--lyric-model small-int8` requires `install-small-lyric-model` first. Optional HTDemucs separation is available through `install-htdemucs` then `separate "C:\Music\track.wav" --model htdemucs`. Its synthetic smoke preserves four aligned stems and SALAMI 1054 real-file separation completed, but the subsequent structural-label comparison demonstrated no upgrade; HDemucs remains the default. Neither speech benchmark results nor broad instrument labels establish reliable singing transcription or recognition of every instrument.

## Build 02

Version 0.2.0 adds validated cached analysis, folder processing, reference evaluation and an optional local CPU beat/downbeat model. See [verification and limits](docs/BUILD-02.md). The default detector remains the baseline pending real-music evaluation.

Run these from this project folder:

```powershell
.\.venv\Scripts\python.exe -m djai analyze "C:\Music\track.wav" --rhythm-method beat-this --open
.\.venv\Scripts\python.exe -m djai batch "C:\Music" --output outputs\my-batch
.\.venv\Scripts\python.exe -m djai evaluate benchmarks\synthetic-v1\manifest.json --output outputs\new-evaluation.json
```

Rerunning batch processing reuses validated cache entries and writes new reports. Setup.ps1 installs the base runtime; Setup-Rhythm.ps1 explicitly installs CPU inference dependencies and downloads the model. Analysis needs no API key or network connection.

The implementation plan is in [PLAN.md](PLAN.md). The analyzer creates a local musical timeline and JSON; transition commands create separate performance artifacts.

## Start on this PC

Double-click **DJAI Music Analyzer** on the desktop, select a recording, and wait for its report to open in your default browser. Analysis happens locally, without API keys or audio uploads. The first analysis may take longer while numerical functions initialize.

Use **DJAI Analysis Demo** on the desktop to try the included synthetic 120 BPM example. It contains a known pitch/level change and silence; it is a functional demonstration, not a real-music benchmark.

Or from PowerShell in `C:\Users\Opera\Projects\DJAI`:

```powershell
.\.venv\Scripts\python.exe -m djai analyze "C:\Music\song.mp3" --open
.\.venv\Scripts\python.exe -m djai demo --open
.\.venv\Scripts\python.exe -m djai doctor
```

Every run writes a new folder under `outputs` containing `analysis.json` and `report.html`. Original recordings are unchanged. Reports can refer to the original file for playback; moving that file breaks playback but not the stored analysis. Reports contain local paths and are intended for local use. Browser audio-format support varies; analysis can still succeed when the browser cannot play the original format.

## What works now

- WAV, MP3, FLAC, OGG, M4A, AAC, AIFF, OPUS and WMA through local FFmpeg.
- Source identity (SHA-256), duration, channels and sample rate.
- Native-rate decoded sample peak, RMS, near-full-scale fraction, approximate silence and stereo correlation.
- Waveform plus short-window energy, spectral brightness, low-frequency share and onset activity.
- Tentative global BPM and beat positions, with half/double alternatives and an explicitly uncalibrated periodicity score.
- Acoustic change candidates and a 12-bin chroma summary.
- Interactive timeline with audio playback, seeking and marker toggles; self-contained HTML, no server or remote assets.

## What the measurements do not mean

Acoustic changes and repetitions are not verified verses or choruses. Chroma and restricted major/minor templates do not establish key, tuning or maqam. The baseline pulse tracker does not infer downbeats, meter or local tempo changes; optional BeatThis provides downbeat/local-tempo candidates, without validated meter/groove recognition. Vocal/instrument evidence and broad stems are available when selected, with explicit limitations. A near-full-scale sample count is not proof of clipping; sample peak is distinct from the separately measured oversampled true peak, and RMS is distinct from LUFS.

Silence is below -60 dBFS in 100 ms windows for at least approximately half a second. Rhythm can abstain when evidence is weak. Heuristic thresholds are implementation choices awaiting corpus calibration, not universal musical rules.

Synthetic behavior checks and two Arabic speech reference examples exist. Two complete real recordings have also been analyzed as technical smoke inputs without ground-truth musical annotations; broad Arabic singing and real-music accuracy remain unverified. See [research](docs/RESEARCH.md), [data plan](docs/DATA-PLAN.md), and [verification record](docs/PROGRESS.md).

## Consolidated roadmap for review

Revision 3 of [PLAN.md](PLAN.md) retains the full B00–B16 scope and the R0–R7 release sequence. B00 is implemented; all B01–B16 gates remain partial. B16 connects files and total duration to baseline analysis and a bounded automatic regular-pulse schedule. Reliable chorus instructions, comprehensive music understanding, autonomous technique selection and artistic acceptance remain unfinished. The [capability matrix](docs/CAPABILITIES.md) maps 25 capabilities to outputs, build steps and independent evidence. The earlier build sections above record historical checks and their limits.

The scope includes multilingual timed lyrics, a cappella/instrumental/mixed passages, individual instruments, groove, melody/bass/harmony, phrases and chorus occurrences, detailed notes and expression, musical roles and development, lyrical meaning and style, energy/expectation, production properties and precise events. Later steps add passage compatibility, overlapping-deck rendering, candidate assessment/revision and complete-set duration/instruction handling. Only the explicitly documented subset is implemented; displayed candidates are not evidence that the full roadmap is complete.

Mixed languages, dialects, original scripts and uncertain cases remain explicit. Instrument recognition and isolated extraction are separate capabilities. Detailed B04–B06 requirements are in [VOCALS-LYRICS-INSTRUMENTS.md](docs/VOCALS-LYRICS-INSTRUMENTS.md). The build records distinguish implemented code from remaining research requirements.

## Baseline limits

Individual recordings: up to 20 minutes, 2 GB, 8–192 kHz and 1–8 channels. Musical features use a 22.05 kHz mono analysis copy. Source measurements retain the native sample rate and all channels. Strong stereo cancellation triggers a warning. Unrealistic absolute sample magnitudes above 1,000,000 are rejected to avoid numeric overflow. Long mixes and larger batch jobs are later work; input is never silently truncated.

## Environment and maintenance

Python 3.11 is isolated in `.venv`; local FFmpeg is in `.runtime/ffmpeg`. The private GitHub remote is [djai-engine](https://github.com/ahmadmhdnabilalzain-bot/djai-engine). Optional model assets and small traceable development audio sets are installed locally; manifests record their provenance. They are excluded from Git, so cloud source transfer does not transfer those assets. Large-scale music evaluation remains pending. `Setup.ps1` can recreate the Python dependencies using `requirements-windows.lock.txt` and prepare FFmpeg if missing. Initial setup requires internet; normal analysis does not.

Run checks with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Test-DJAI.ps1`. Test temporary files stay under `.runtime/temp`. Dependencies and FFmpeg provenance are recorded in [DEPENDENCIES.md](docs/DEPENDENCIES.md).

## Loop measurements and optional filter sweeps

```powershell
.venv\Scripts\python.exe -m djai analyze 'C:\Music\track.wav' --loop-regions --notes --lyrics
.venv\Scripts\python.exe -m djai loop-regions 'C:\Music\track.wav' 'C:\path\to\analysis.json'
.venv\Scripts\python.exe -m djai transition 'C:\Music\first.wav' 'C:\Music\second.wav' --first-duration 30 --second-duration 30 --overlap 8 --outgoing-filter highpass --filter-start-hz 80 --filter-end-hz 4000
```

Loop measurements use estimated pulses and preserve unknown note/word coverage; they do not certify a musically safe loop. Omit optional `--notes --lyrics` when those branches are not wanted; absent crossings remain unknown. The filter command applies explicit controls during the outgoing overlap alongside the bass exchange. It does not select or beatmatch cues automatically. See [Build11 evidence](docs/BUILD-11.md).
