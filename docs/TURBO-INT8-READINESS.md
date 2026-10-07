# Prequantized turbo: resource readiness

## Decision

A distinct resource hypothesis is available: use the publisher's already INT8-converted checkpoint from **Kernicterus/whisper-large-v3-turbo-ct2-int8**, preserving the earlier artifact and using the same resource guards. Its model file is 814,054,531 bytes, compared with the installed FP16 conversion's 1,617,884,929 bytes. This is a proposed change in stored weights, not a retry of the unchanged failed load and not a promised memory or accuracy fix.

The earlier resource probe stopped during loading at the **system available-memory floor**, with peak RSS **1,624.09 MiB** and elapsed **7.562 seconds**; it did not hit the 3 GiB RSS ceiling. Final freeze verification passed. Evidence: `benchmarks/turbo-resource-probe/evaluation-3a739fe748fd427baad24d4596a67f08/results.json`.

## Three publisher repositories inspected

All three publish exactly the same model.bin length and LFS SHA-256: **814,054,531 bytes**, `7482f978f9493b93b3d0bf68a148a1a62ca02547e8ee981358ff8ef2de8a9418`. These are three packaging sources for one checkpoint identity, not three independent model candidates. Binary tensor types have not been independently inspected because no checkpoint acquisition was performed in this survey.

| Publisher repository | Pinned revision | Evidence and packaging assessment |
|---|---|---|
| Kernicterus/whisper-large-v3-turbo-ct2-int8 | `13adbbd86e0ad62c910282db9cfbc49c1378239d` | Preferred packaging. Publisher gives a conversion command naming `openai/whisper-large-v3-turbo`, `--quantization int8`, and copied tokenizer/preprocessor. MIT metadata. Its config, frontend, tokenizer, and vocabulary Git identities equal those already audited locally. |
| mijuanlo/whisper-large-v3-turbo-ct2-int8 | `f789704f7868e20e35449b56fce182856db5ca62` | Explicit INT8 conversion command and MIT conversion declaration. Same model digest. Extra copied Transformers metadata is merged into config; `torch_dtype: float16` describes that metadata and is not proof of stored CT2 tensor types. Avoid unnecessary mixed packaging. |
| Zoont/faster-whisper-large-v3-turbo-int8-ct2 | `846f74797293e5f605d509a6ab5395a1f2f2874e` | Explicit INT8 conversion command and MIT metadata. Same model digest; different config/vocabulary serialization identities require separate verification. No advantage over the preferred package established. |

Primary publisher cards: [Kernicterus](https://huggingface.co/Kernicterus/whisper-large-v3-turbo-ct2-int8), [mijuanlo](https://huggingface.co/mijuanlo/whisper-large-v3-turbo-ct2-int8), [Zoont](https://huggingface.co/Zoont/faster-whisper-large-v3-turbo-int8-ct2).

Exact revisions, lengths, and identities were read from publisher APIs: [Kernicterus metadata](https://huggingface.co/api/models/Kernicterus/whisper-large-v3-turbo-ct2-int8?blobs=true), [mijuanlo metadata](https://huggingface.co/api/models/mijuanlo/whisper-large-v3-turbo-ct2-int8?blobs=true), [Zoont metadata](https://huggingface.co/api/models/Zoont/faster-whisper-large-v3-turbo-int8-ct2?blobs=true). Pin the revisions above when acquiring; mutable main metadata is not an acquisition pin.

## Preferred exact file inventory

| File | Bytes | Publisher identity |
|---|---:|---|
| README.md | 3,462 | Git blob SHA-1 `0d84947aa7907ab26f963135da0cd739d1ca8cf8` |
| config.json | 2,263 | Git blob SHA-1 `0351d1d6870005e865747b781b5d7c23ea0459cd` |
| preprocessor_config.json | 340 | Git blob SHA-1 `931c77a740890c46365c7ae0c9d350ba3cca908f` |
| tokenizer.json | 2,710,337 | Git blob SHA-1 `17456db595adc78a973f97d69d8cb50bc87c0b1c` |
| vocabulary.json | 1,068,114 | Git blob SHA-1 `0adcd01e7c237205d593b707e66dd5d7bc785d2d` |
| model.bin | 814,054,531 | LFS SHA-256 given above |

Total including card: **817,839,047 bytes**. Each frontend/tokenizer asset belongs in the new installation's verified inventory even if an exact verified local copy can avoid redundant transfer. Matching hashes connect these assets to the local audit of 16 kHz, 128 mel features, 160-sample hop, 400-sample FFT, and 100 language tokens including Arabic/Japanese/Cantonese. Recheck these semantics at installation rather than relying on language lists in cards.

## Quantization evidence and limits

The evidence goes beyond repository titles: publisher conversion commands explicitly select INT8; publisher model lengths are approximately half the earlier FP16 artifact; three repositories agree on one checkpoint digest. These support a prequantized-weight hypothesis but do not substitute for future hash verification and controlled loading. No publisher conversion log or pinned upstream source revision was established, so exact conversion reproducibility is incomplete.

CTranslate2 distinguishes quantization during conversion from quantization during loading. Conversion quantization reduces stored weights; runtime may still convert types for its backend, and some layers remain floating point. Therefore INT8 storage does not eliminate all buffers or guarantee a lower observed peak on this PC. The available-memory floor also depends on other system processes. Keep both existing limits unchanged. [CTranslate2 quantization documentation](https://opennmt.net/CTranslate2/quantization.html)

## Bounded next experiment

If acquired under the existing bounded installer pattern, retain a separate directory and immutable manifest, verify all publisher identities and frontend/token consistency, and run one freshly frozen resource probe with the same 3 GiB ceiling, available-memory floor, timeout, source audio, and decoder parameters. Preserve failure evidence and do not repeatedly retry an unchanged failure. Existing CTranslate2/faster-whisper can be used; no dependency change is proposed. Successful loading would establish resource feasibility only. Singing accuracy and false lyric output need a separate independent protocol; this checkpoint remains general ASR.

No checkpoint downloads, inference, package changes, or original-asset changes were performed for this readiness survey.
