# OpenMIC small instrument-pilot acquisition readiness

Checked 16 September 2026. This plan targets the existing PANN model, with no fitting or new encoder. No audio, archive or model was acquired.

## Publisher metadata acquired

The official repository at revision `e0c25c616558f6acc3938a383ffcdb047e9be2af` exposes a class map, example train/test key lists, an audio MD5 table, parser/split source, and the baseline notebook. These small files total **3,600,215 bytes**, below the 10 MB limit; each URL, byte size and local SHA-256 is retained in `benchmarks/openmic-pilot/metadata-inventory.json`. [Publisher repository](https://github.com/cosmir/openmic-2018/tree/e0c25c616558f6acc3938a383ffcdb047e9be2af).

The baseline documents separate `Y_true` and `Y_mask` matrices. Only observed cells enter evaluation, and its reference binarization is `Y_true >= 0.5`. That reference threshold is separate from the PANN prediction threshold. Missing annotations never become negatives. The acquired splits and checksums are useful, but the repository tree does not expose the complete aggregated labels, mask array or per-clip source-license metadata. [Publisher baseline notebook](https://github.com/cosmir/openmic-2018/blob/e0c25c616558f6acc3938a383ffcdb047e9be2af/examples/modeling-baseline.ipynb).

The sample-key prefix can provisionally identify a source track, but must be reconciled against archive metadata before claiming recording-group independence. Training overlap with AudioSet remains unknown. The publisher errata identifies ten corrupt source IDs and three corrected label rows; exclude affected sources or preserve documented corrections before freezing selection.

## Direct subset finding

One genuine publisher audio fixture exists: `tests/data/audio/000046_3840.ogg`, 136,617 bytes, with its publisher MD5 in the acquired table. It belongs to the example training partition. It has **not** been downloaded: corresponding independent labels and per-source license evidence were not found outside the archive, so it is not yet an eligible evaluation example. The other MP3 fixture is not evidence of an OpenMIC test subset. No complete small publisher-linked audio-plus-labels-plus-license route was established. [Publisher test directory](https://github.com/cosmir/openmic-2018/tree/e0c25c616558f6acc3938a383ffcdb047e9be2af/tests/data).

## Explicit full-archive fallback budget

The official archive is **2,623,376,754 bytes**, with MD5 `e4ccf187e2bb5ab2e115416e8aafe7f4`. Zenodo declares dataset CC BY 4.0, while the package includes individual recording license metadata that must also be checked. No mirror license is substituted. [Official record](https://zenodo.org/records/1432913).

The C: volume had approximately **198 GB free** during inspection; the exact later measurement is in `acquisition-plan.json`. Propose a **4 GiB total reservation** for one retained compressed archive, metadata and at most **512 MiB selectively extracted contents**, including margin. Full uncompressed size is unknown and unrestricted extraction is not proposed. Compressed tar is streamed sequentially; it is not treated like independent ZIP byte ranges. Verify archive MD5 and compute local SHA-256, inspect bounded member names/sizes, extract metadata first, then only frozen selected clips. Reject unsafe paths, oversized members and extraction-cap overruns. Avoid storing a second staging copy of the archive.

This is a planning budget, not an acquisition already performed or an assertion that complete extraction fits 4 GiB.

## Frozen pilot protocol

After retrieving metadata, reconcile source IDs, checksums, errata and per-recording licenses. Restrict selection to permitted test-partition recordings with known positive/negative annotations for explicitly mapped PANN categories. Select deterministically before predictions, record unsupported categories, and retain selected sample/group IDs and class support. Do not infer instrument absence for unannotated cells.

Freeze checkpoint, PANN-to-reference mapping, temporal aggregation and prediction threshold. Evaluate masked per-class AP and threshold precision/recall/F1, including undefined metrics and macro denominators. No threshold tuning on test clips; no inference of musical role, frame-level activity, Arabic vocabulary or fully independent encoder generalization follows. The new instrument evaluator supplies mechanics, not missing references.

Machine-readable acquisition decisions and budgets: `benchmarks/openmic-pilot/acquisition-plan.json`. The exact remaining dependencies are archive-contained annotations, recording-license metadata and confirmed source grouping; audio acquisition remains unperformed.


## Authorized acquisition and frozen pilot now complete

The later authorized full archive acquisition verified the publisher's exact 2,623,376,754-byte size and MD5, with local SHA-256 `cb6831f7fb2bfc6653f187a5dc9255f147eda6e48f570d6f43382587888a0cc6`. One socket timeout resumed through validated HTTP Content-Range. Initial metadata extraction used 37,443,323 bytes. Source metadata confirmed the repository fixture has CC BY-NC-ND terms, so it was excluded.

The aggregated CSV contains 244 duplicate sample/instrument pairs, some with different relevance values. Selection therefore uses canonical packaged `Y_true` and `Y_mask`, rather than inventing duplicate aggregation. The 208,848,562-byte NPZ was selectively extracted within the 512 MiB allowance. Numeric label arrays load with pickle disabled. Its object-encoded source-key array uses a restricted loader allowing only the required NumPy reconstruction classes and codec; all 20,000 keys are then shape/type/format/uniqueness validated. Prepared acoustic feature arrays were not loaded or used for PANN inference.

The exact CC BY 4.0, CC BY 3.0 International and CC0 1.0 license allowlist yielded **411 annotated test candidates** after corrupt-source exclusions. Explicit metadata track IDs agree with sample prefixes and are disjoint from publisher training groups. A seeded, artist-diverse proposal was frozen before extraction: **35 recordings** cover at least two known positives and one known negative for all 20 classes. Incidental additional annotations remain in the full reference matrices; they are not discarded to force exact support counts.

Selection uses seed `DJAI-OpenMIC-PANN-v1`, publisher class order, reuse of already selected label support, unique source tracks, preference for unseen artists, then SHA-256(seed + sample_key) order. It is intentionally enriched case-control diagnostics, not population prevalence or precision. The metadata freeze is retained separately as `selection-frozen-metadata.json`.

After the subsequent explicit authorization, only these selected OGG members were extracted. Every audio MD5 matched its publisher checksum; local SHA-256 and soundfile frame/rate/channel/duration probes are retained. Metadata plus selected audio occupies **250,902,014 bytes**, below the 512 MiB cap. Final `selection.json` supplies absolute audio paths, source hashes, original relevance, known masks, binary references, source groups and attribution. No inference, model fitting or new model installation was performed. The previous no-audio statements above describe the earlier planning stage.
