# Fixed recorded-source stem diagnostic

This source-only candidate supplies eight new fixture recipes and keeps the existing four-source teacher as separate V00. It performs no separation. The root-owned Ubicloud runner will bind published source, run the controls, acquire sources, construct reference fixtures, and integrate the existing model interface.

## Finite inputs

SOURCES.json freezes V00–V08 before measurement. V01 isolates an additional acoustic bass drum; V02 isolates a direct-recorded Jazz bass; V03 combines them with a second snare; V04 uses a muted legacy bass drum and a different direct-recorded bass. V05 contains open/closed hats and clap; V06 adds a fuller kit and bass. V07 has solo singing plus Kawai piano; V08 adds kit and bass to a different solo singing excerpt. V04/V08 are reserved recipes, not proven model-unseen or artist-disjoint data. Clap has no dedicated current model head and is evaluated as broad drums.

VCSL and Karoryfer recordings are CC0. The original-author Vocadito archive is CC-BY-4.0: Rachel M. Bittner, Katherine Pasalo, Juan José Bosch, Gabriel Meseguer Brocal and David Rubinstein (2021), [vocadito](https://zenodo.org/records/5578807), doi:10.5281/zenodo.5578807. The archive contains genuine solo monophonic singing recorded on different devices; its exact recording, including room/device noise, is the vocal reference. It is not claimed studio-clean. The [official mirdata index](https://zenodo.org/records/14024397/files/vocadito_index_1.0.json?download=1) binds the two fixed audio paths and MD5s. Annotation and lyric files are not read or fed to any model. MUSDB remains excluded because its published academic/restricted/NC rights do not establish permission for this project’s evaluation.

## Execution boundary

Run only on Ubicloud, inside the original supervisor. Acquisition makes one HTTPS request per pinned source/witness, no retries. Archive size is 58,492,257 bytes and exact publisher MD5 is required. Every ZIP header is bounded and checked for traversal, symlinks, encryption, duplicate names, expanded bytes and compression ratio; only two unique fixed audio members are read, never extractall. The full native bytes, raw SHA256, publisher/Git identities, headers and literal license witnesses are frozen in ACQUISITION.json before derivatives or model loading. If HTTP or identity admission fails, preserve the output folder and failure; do not replace a case.

Example commands, after root publication and authorization:

```text
python fixture.py acquire --output NEW_ACQUISITION_DIRECTORY
python fixture.py build --acquisition NEW_ACQUISITION_DIRECTORY/ACQUISITION.json --case V01 --output NEW_CASE_DIRECTORY
```

Each new case is exactly 30 seconds at 44.1 kHz stereo. Original channels are preserved; mono is explicitly duplicated. Different native rates use scipy.signal.resample_poly with the recorded rational ratio, Kaiser5 window and constant boundary padding; there is no stretching, fitted alignment, onset trimming or pitch change. Every source begins at native frame zero and retains its entire resampled tail. If a scheduled complete source does not fit, that case refuses, with no cropping/substitution. No source normalization or post-fit rescale: all declared event gains are 0.125. A fixed mixture reaching magnitude1 refuses.

Per-source event accumulation uses float64 then one float32 rounding; broad targets sum the saved per-source float32 arrays in float64 then round to float32. The actual mixture is a float64 sum of saved broad float32 targets then rounds to float32. Saved files are reread and every sample must match. The reference freeze records raw before/after inventories, file and decoded PCM hashes, support frame intervals, explicit resampling, and actual saved mixture energy including cross terms. FLOAT WAV file SHA can vary with container timestamps; comparisons use newly frozen current files and decoded PCM, never infer historical WAV/PCM equality.

Five requested target groups are also frozen before model execution: vocals, melodic, bass, kick, and nonkick_percussion. The first three reuse the saved broad vocal/other/bass references exactly. Kick is the sum of saved source lanes explicitly labeled instrument=kick; all other recorded drum constituents, including hats and clap, form nonkick_percussion. Both new sums round once to FLOAT32. They are independent source truth, never a model estimate or broad-output residual. Separate group-rounding can differ from the unchanged broad drums reference, especially near cancellation; the freeze records the actual discrepancy and per-sample triangle-inequality rounding bound rather than promising a false relative one-ULP identity near zero. Every group has membership/support, current file owner, file/PCM hashes, energy and zero-denominator status. build_fixture returns group_references/group_support alongside the unchanged original/broad interface.

## Interpretation

Positive drums/bass/voice/other are measured against their actual recorded reference waveforms with unchanged model measurement rules. An exact-zero target has no SNR denominator: report empty-target allocation energy against actual mixture energy, not infinite SNR or a positive capability claim. Source-event placement is known; actual singing phonation and word starts are not inferred. The nine fixtures are a diagnostic of source separation and attack/bleed, not genre qualification, a full-song natural arrangement, or professional purity. The candidate remains unexecuted until fresh Ubicloud receipts exist.
