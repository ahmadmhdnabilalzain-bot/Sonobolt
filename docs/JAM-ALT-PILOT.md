# Four-language Jam-ALT source pilot

## Current state

Four selected original mixed-song MP3s are acquired and match their pinned publisher byte sizes and LFS SHA256 values. **Four canonical sources and eight exact line-excerpt WAVs are now decoded and verified; no package installation or model inference ran.** The next stage can use [prepared.json](../benchmarks/jam-alt-pilot/prepared.json), which keeps full-song source identities separate from eight source-bound line-excerpt identities, their absolute paths, hashes and exact frame ranges. The earlier [readiness.json](../benchmarks/jam-alt-pilot/readiness.json) remains unchanged as the pre-decode artifact bound to the excerpt protocol.

The source is the original `jamendolyrics/jam-alt` dataset at revision `28302224954ef050fe752d1628dd9bac4fc8c02b`. The [publisher README](https://huggingface.co/datasets/jamendolyrics/jam-alt/blob/main/README.md) describes 79 recordings across English, French, German and Spanish. Its revised text follows spelling/formatting conventions; line timings were transferred from JamendoLyrics and manually corrected for the revised transcripts. These are **line references, not word-timing ground truth**. The source audio is identified by the publisher as unchanged from JamendoLyrics.

## Metadata and alignment audit

Retained primary metadata in `benchmarks/jam-alt-pilot/metadata/` includes:

- `metadata.csv`: 12,835 bytes; song page URL, MP3 basename, artist, title, genre, license family, language and descriptive flags.
- `metadata.jsonl`: 418,726 bytes; `name`, full `text`, `lines`, `language`, `artist`, `title`, `genre`, `license_type` and actual source `file_name`.
- Four language-specific audio-tree responses containing the real `subsets/{language}/audio/*.mp3` LFS sizes and hashes. The root `audio/` symlink placeholders were not downloaded.
- Original JamendoLyrics song-data LICENSE and retrieval records with source URLs, response revision, headers, byte sizes and local hashes.

The acquisition script validates all 79 records: unique names, CSV/JSONL attribution and license agreement, matching language/source paths, finite ordered line starts, positive line durations and real LFS identities. Each line has exactly `start`, `end` and `text`. Concatenated line text reconstructs the full transcript except its final newline. Overlapping lines are permitted in the dataset, but individual pilot excerpts must not intersect another annotated line. No word interval field exists in this schema. Description flags are publisher metadata, not independently verified acoustic labels.

Both pinned CSV/JSONL response revisions match the requested commit. Their Git-blob SHA1 values were checked against HTTP ETags, and retained files also have local SHA256. All audio hashes are publisher LFS SHA256 values verified over the downloaded original bytes. MP3 ID3 headers were inspected before decoding; the separate preparation below then checked actual full-source decoding, duration and exact excerpt frames.

## Frozen selection and replacement

Among the **13** rows labelled exactly `CC BY` or `CC BY-SA`, songs are ranked within language by `SHA256("DJAI-JAM-ALT-PILOT-V1" + NUL + CSV Filepath)`. Select the first song per language, then its first up to two nonempty complete annotated lines, each no longer than 30 seconds and intersecting no other line. There is no text-content filter, repetition removal, listening or model-score access. Planned PCM uses original-source times, start-inclusive/end-exclusive 16 kHz sample frames, with start floor/end ceil if needed; these eight boundaries land exactly on that grid. No padding or fades are planned.

The first French candidate, FLO's *l'abandon*, had a real license conflict: CSV/JSONL `CC BY` versus embedded `sampling+/1.0` copyright links. Its acquisition, original selection and exact acquisition-code snapshot are preserved. A **separate replacement selection was frozen before downloading the next-ranked French candidate**. The reason is conflicting license evidence, not predicted quality.

| Language | Selected source / genre | Planned source line intervals (seconds) | Original bytes | Corroborated song license |
|---|---|---|---:|---|
| English | Rxbyn — Bad Side / RNB | 8.76–10.27; 10.27–14.08 | 5,672,448 | CC BY 3.0 |
| French | I'M FRESH! YOU'RE PRETTY! — CHRISTMAS AVEC TOI / Pop | 7.16–10.08; 10.50–13.40 | 6,289,920 | CC BY 3.0 |
| German | Jonny M — Keine Lust / Reggae | 9.01–14.74; 16.64–18.42 | 5,662,720 | CC BY-SA 3.0 |
| Spanish | NANDOMALO — Esencia / Folk | 19.47–23.94; 24.29–28.72 | 6,230,528 | CC BY-SA 3.0 |

The French pair and first German line are reference vocables; the Spanish pair repeats its lyric text. The audit records this without altering the frozen references or selection. **Vocable clips are excluded from language-identification accuracy denominators.** Their enclosing song language does not establish a uniquely identifiable language in that isolated sound. Other excerpts retain only a song-level language label, with no independently annotated clip-language claim. Transcription/repetition can be assessed with the stated spelling limits, but the French pair does not yet test French lexical transcription.

## Terms, budget and reproducibility

CSV/JSONL supplies license families without versions. After acquisition, both embedded `WCOP` and `TCOP` agree with each retained song's family and identify version 3.0. [Attribution and license evidence](../benchmarks/jam-alt-pilot/ATTRIBUTION.md) includes artist/title/source links, dataset credits and derivative conditions. The original repository's MIT code license does not supersede song-data terms. The excluded French recording is not eligible for this pilot while its conflict remains unresolved.

Cumulative original audio is **28,677,189 bytes**, including the excluded 4,821,573-byte French original. With the 472,059-byte retained primary metadata inventory, the conservative total is **29,149,248 bytes**, below the 40,000,000-byte download cap. Eight planned FLOAT32 mono WAV excerpts total **27.55 seconds**, with a conservative 1,795,968-byte file budget including headers, below the 128,000,000-byte eventual clip cap. There was no archive download, upload or broad dataset acquisition.

Key immutable records:

- Original selection: `selection-frozen.json`, SHA256 `2535bb282d7d8d7bddba1816a6b40627c65d2330c55bef8a86a62d3f156dd440`.
- Replacement selection: `replacement-selection-frozen.json`, SHA256 `c039f2320ce415d5084500ce149d4fcfd8eb8fac30e03857f69b13069d2bf1cc`.
- Original acquisition: `acquisition-f9f64a356f8a48f6b714425b8dfa10d7/results.json`.
- Replacement acquisition: `acquisition-d21a85600d6748f0975660bf6cd4707c/results.json`.
- Separate original/replacement ID3 observations; original acquisition-code snapshot under `frozen-code/`.

`scripts/fetch_jam_alt_pilot.py --check` verifies the original freeze against its archived code identity and current primary data. `--check-replacement` additionally binds the license-exclusion evidence and current script identity. Acquisition uses exclusive files, expected byte limits, publisher hashes, a 600-second deadline and explicit failure/not-attempted rows. It never decodes audio. Frozen selection is not overwritten after learning license versions.

The pinned raw README/root-tree and four original Jamendo track pages returned non-retryable web errors and were not retried through another tool. The original dataset's normal README webpage and independent CSV/JSONL/language-tree resources were available. The blocked separate `jam-alt-lines` resource was not accessed.

## Verified audio preparation

`benchmarks/jam-alt-pilot/prepare_excerpts.py` is separately frozen by `excerpt-protocol.json` before PCM work. The protocol binds readiness, selection, license audit, preparation/helper code, NumPy/SoundFile versions, original hashes, and both FFmpeg/ffprobe executable hashes. It reserves full canonical files plus excerpts within the 128 MB derived budget.

Four originals were decoded serially from their beginning to mono 16 kHz FLOAT, using the existing FFmpeg decoder without compressed-input seeking. Every canonical sample was checked finite and within the project's numeric amplitude bound. Source files were checked before/after, including content hash, size and modification time. Each excerpt is an exact start-inclusive/end-exclusive canonical frame slice, written as FLOAT WAV and read back for exact sample equality, format and frame count. Canonical and clip hashes were checked again before publication. Codec encoder-delay handling follows FFmpeg's audible decoded source timeline; this does not improve the published line-boundary annotation accuracy.

| Language | Full canonical frames | Actual decoded duration | Decoded minus container duration |
|---|---:|---:|---:|
| English | 3,464,884 | 216.55525 s | +0.000012 s |
| French | 3,738,132 | 233.63325 s | +0.000030 s |
| German | 3,656,818 | 228.551125 s | +0.000037 s |
| Spanish | 4,185,600 | 261.600000 s | 0 s |

All selected line bounds fit the actual decoded sources; all eight clip frame counts and exact sample copies passed. Full canonicals plus excerpt WAVs occupy **61,946,920 bytes**, below 128 MB. Measured preparation time was **6.86 seconds** after its initial freeze checks. The explicit 100 ms container-versus-decoder discrepancy guard was satisfied without shifting or clamping annotations. The complete preparation results are in `excerpts-155b07f3779f43b88a548e2df4acfc79/results.json`; protocol SHA256 is `a0a5dc99cc230316d7ff2675d64cb5ecf0b51462c874fee68ea90c49e5888216`. The compute slot was released immediately after verification, before the parent test/inference work resumed.

## Remaining scope

A future inference protocol must be frozen separately, identify checkpoint and decoding policy, distinguish vocables and lexical text, and specify negative controls and failed/truncated coverage. This four-recording development pilot has unknown model-training overlap and dependent excerpts. It does not establish universal multilingual transcription, mixed-language handling, automatic line discovery, word alignment or full-song performance. Reference-assisted crops test a narrower task than finding and transcribing vocals autonomously.
