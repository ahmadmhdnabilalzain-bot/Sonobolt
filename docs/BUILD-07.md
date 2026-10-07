# Build 07 — overlapping notes and resilient report integration

Current engine release is 0.6.0; musical-map schema remains 0.2.0 with additive branches. This is ongoing development, not completion of the autonomous DJ goal.

## Optional overlapping-note branch

The pinned Spotify Basic Pitch ICASSP 2022 ONNX model is available locally through `Setup-Notes.ps1` or `install-basic-pitch`. The setup adds ONNX Runtime and soxr without requiring the full Basic Pitch/TensorFlow package. Clean installation has not yet been exercised. Model provenance includes the upstream commit, Apache-2.0 license and checkpoint SHA-256.

`polyphonic-notes` produces overlapping note and pitch-bend candidates. `analyze --notes` attaches them to a musical map; `--detailed-pitch` separately attaches pYIN. Basic Pitch is best suited to one instrument, does not assign instrument/string identity, and uses 88 note pitches (MIDI 21–108) plus contour bins at one-third semitone. Bend candidates and amplitudes are uncalibrated; they do not establish universal ornamentation or microtonal understanding.

The worker preserves bounded input windows, streaming mono resampling and upstream timing correction, with explicit activation timestamps. Total activation storage scales with duration. Work/event/bend budgets fail explicitly instead of silently truncating results. A 1,200-second worker smoke completed in **38.359 seconds**, using **912.48 MiB** peak RSS before the subsequent heap optimization: [result](../outputs/job-4729ef77d712491185d8a22c8e871d6b/polyphonic-notes.json). A separate 266-second case completed: [result](../outputs/job-46a942d5004543e3829873fcd59552a8/polyphonic-notes.json). These establish the exercised processing mechanics, not long-music accuracy.

An exact block-maxima heap reduced measured postprocessing from **6.296 to 0.829 seconds**, with **156 times fewer scans** and parity for **3,214 note events and their bends** on the comparison case. The speed measurement is local, not a general performance guarantee. Twenty-one focused Basic Pitch tests passed.

## GuitarSet note diagnostics

[All eight evaluations](../benchmarks/guitarset-pilot/notes-evaluation-fafd9dac28e14a9fadf87b5b53e96a5a/results.json) completed. Onset-plus-pitch F1 ranged from **0.6737 to 0.8866**; including offsets ranged from **0.4755 to 0.8154**. Matching uses mir_eval maximum bipartite matching with 50 ms onset tolerance, 50-cent pitch tolerance and offset tolerance of 20% of reference duration or 50 ms, whichever is larger.

**GuitarSet was used in Basic Pitch training.** These eight related performances are development/training-overlap diagnostics, not held-out generalization evidence. Note matching is instrument-agnostic and does not validate pitch-bend trajectories or individual-source recognition. These scores do not establish Arabic/world-instrument or dense full-song transcription quality.

## Six-branch integration and failure isolation

One 22-second GuitarSet input completed an integrated report in **56.9 seconds** with sound evidence, lyrics, stems, semantic sections, detailed pYIN and overlapping notes: [analysis](../outputs/20260916-012146-755324-2a6057d048-24b029ff957d/analysis.json). Lyrics reused the PANN sound-evidence result instead of repeating its worker. Successful job completion does not mean every branch returned accurate or nonempty musical content.

Optional workers now preserve the valid base report when another branch fails. The report records branch statuses/errors and becomes partial, with CLI exit code 2. Optional imports are inside the protected producer boundary. Source identities are checked before attachment. Final source verification also prevents playback of changed audio against old measurements: the base report is preserved, playback is omitted and the report is marked partial. Seven focused isolation/source-publication checks passed.

New report sections display note, pitch and relative timing evidence. Static JavaScript syntax checking passed; interactive browser verification remains unavailable under the existing browser-policy restriction and was not bypassed.

## Verification boundary

The preceding integrated suite passed 206 tests in 58.54 seconds before this branch. Fresh integrated verification now passed **240 tests in 47.96 seconds**, exit 0. Compileall and static report JavaScript checks passed; all **83 installed packages** were compatible. These checks do not validate the unexercised clean setup path or blocked browser interactions. Complete reliable music understanding, second-chorus handling, artistic transition assessment and autonomous set planning remain unfinished.

## GuitarSet timing development pilot

[Completed timing results](../benchmarks/guitarset-pilot/timing-evaluation-4ab6e3665d6a4c25b2852fe786da94f8/results.json) cover all eight recordings for each detector. Macro beat F1 was **0.3429 baseline / 0.6640 BeatThis**; BeatThis macro downbeat F1 was **0.5045**, while baseline downbeats remain unsupported. Tempo matched within the declared tolerance for **4/8 baseline / 5/8 BeatThis**; allowing half/double alternatives gave **4/8 / 7/8**.

The protocol uses 70 ms beat matching, first-position downbeat references, 50 ms acoustic-attack/note-onset matching and 4% relative tempo tolerance, without trimming initial beats. Matched timing errors exclude misses and must be read alongside F1. The metrical grid is a provided template, not independent human beat-feel annotation. Acoustic attacks versus string-derived note onsets are diagnostic comparisons, not groove accuracy.

**GuitarSet overlaps BeatThis small0 training**, and all eight recordings share one lead sheet. These results do not establish held-out improvement, genre/Arabic coverage or intended groove. The baseline default remains unchanged; no model promotion is made. Engine version remains 0.6.0 at this checkpoint.
