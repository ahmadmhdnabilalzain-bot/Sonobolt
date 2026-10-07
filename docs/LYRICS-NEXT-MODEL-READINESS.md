# Next local lyric-model readiness

Primary-source survey, 16 September 2026. Two credible candidates inspected; no checkpoint acquisition, installation or inference. Current base/small defaults and all diagnostic rejection rules remain unchanged.

## Decision

**Whisper large-v3-turbo through CTranslate2 INT8 is the most practical next bounded resource trial**, because it reuses the existing inference stack. It is not established to fit the 3 GiB ceiling, and no inspected result establishes an Arabic/Japanese singing improvement. Qwen3-ASR-0.6B explicitly addresses singing, but its published package conflicts with the current Transformers version and CPU memory feasibility is unresolved. Neither qualifies as a measured replacement today. No dedicated lyric-only multilingual checkpoint satisfying the same evidence/resource requirements was established in this bounded survey.

Existing PJS diagnostics show why model selection must include negatives: the simple high-confidence override recovered some rejected singing text but admitted false text on four of six diagnostic controls, including silence. Larger-model speech accuracy is not a solution to that failure by itself.

## Candidate 1: Whisper large-v3-turbo, CTranslate2 INT8

**Actual capability:** general multilingual ASR, not a dedicated lyric-transcription model. OpenAI describes turbo as a pruned/fine-tuned large-v3 with four decoder layers instead of 32; language vocabulary includes Arabic and Japanese. Its published card gives broad speech claims rather than independent Arabic/Japanese singing or nonvocal-hallucination measurements. Retain source-level training overlap as unknown. [OpenAI model card](https://huggingface.co/openai/whisper-large-v3-turbo).

**Pinned artifact:** converter publisher `dropbox-dash/faster-whisper-large-v3-turbo` (the earlier Mobius URL redirects there), revision `0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf`. `model.bin` is **1,617,884,929 bytes**, publisher LFS SHA-256 `e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da`. Additional listed runtime files: config 2,263 bytes, preprocessor 340 bytes, tokenizer 2,710,337 bytes, vocabulary 1,068,114bytes; total **1,621,665,983 bytes**. Code/checkpoint cards declare MIT. The conversion is publisher-distributed FP16, not a prequantized INT8 download. [Converter model card](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo), [publisher artifact metadata](https://huggingface.co/api/models/dropbox-dash/faster-whisper-large-v3-turbo?blobs=true).

**CPU route and budget:** explicitly request CPU INT8 in CTranslate2 with one worker, short inputs and the existing monitor. INT8 execution can reduce weight memory, but float weights on disk, loading conversion peaks, unquantized operations and decoder caches prevent equating a roughly 0.8 GB integer-weight estimate with RSS. A 3 GiB process limit is a plausible test boundary, not a promised fit. Download reservation should cover one 1.622 GB retained artifact set plus staging, e.g. 4 GiB, separately from runtime. [CTranslate2 quantization behavior](https://opennmt.net/CTranslate2/quantization.html).

Existing local versions are faster-whisper 1.2.1, CTranslate2 4.8.2, torch 2.8.0+cpu and NumPy 2.2.6. No new package appears necessary for the documented CT2 route, but exact loading/frontend compatibility remains to test. Turbo uses the large-v3 frontend; preserve its own preprocessor/tokenizer rather than reusing base/small assets. The converter card's fork reference is not permission to replace the current package automatically. [Faster-whisper implementation](https://github.com/SYSTRAN/faster-whisper).

**Evidence limits:** current local small-INT8 PJS max RSS 691.863MiB and base 1,230.547MiB concern different architectures, not turbo. No local turbo runtime/RSS exists. CPU benchmark results for small or GPU turbo speed do not establish this ceiling or singing quality.

## Candidate 2: Qwen3-ASR-0.6B

**Actual capability:** general ASR with explicit singing/song-with-background-music support, rather than a lyric-only model. Its authors list 30 languages, including Arabic and Japanese, plus 22 Chinese dialects. Language recognition and transcription are integrated. Timestamp support uses a separate forced-aligner model; that aligner's language list omits Arabic. Do not add it to this budget or assume ASR text supplies independently accurate word timing. [Official model card](https://huggingface.co/Qwen/Qwen3-ASR-0.6B).

**Pinned artifact:** revision `5eb144179a02acc5e5ba31e748d22b0cf3e303b0`, `model.safetensors` **1,876,091,704 bytes**, LFS SHA-256 `79d6cbd4c98c7bbffe9db2edac07f56cd6637d0d5944b27f6c2b8353840323ea`. Listed config/tokenizer support files total **4,468,999 bytes**; do not interpret the 0.6B name as the full disk footprint. Model card declares Apache 2.0; repository package metadata likewise Apache 2.0. No local hash/inference yet. [Official artifact metadata](https://huggingface.co/api/models/Qwen/Qwen3-ASR-0.6B?blobs=true).

Support files: chat_template 1,161bytes; config 6,193; generation_config 142; merges 1,671,853; preprocessor 330; tokenizer_config 12,487; vocab 2,776,833. These are metadata-listed sizes and should be pinned with local hashes on any later acquisition.

**Blocking dependency/resource gaps:** official qwen-asr 0.0.6 requires **Transformers 4.57.6**, while the project has **5.17.0** (tokenizers 0.23.2). It also pins nagisa 0.2.11, soynlp 0.0.493 and accelerate 1.12.0, and requests additional utilities/UI dependencies. Installing it directly would conflict with the current environment; use an isolated runtime if pursued, with its full storage/dependency budget. Do not use vLLM/FlashAttention GPU instructions as a CPU plan. [Official package requirements](https://raw.githubusercontent.com/QwenLM/Qwen3-ASR/main/pyproject.toml).

The approximately 1.88 GB checkpoint plus PyTorch/Transformers overhead already leaves a narrow 3 GiB margin. FP32 expansion could exceed the ceiling on weights alone if the stored tensors are predominantly 16-bit; this is a conditional storage calculation, not an inspected tensor-layout or RSS measurement. A CPU BF16/quantized backend would need explicit compatibility and memory validation. No verified official CPU-quantized checkpoint or measured sub3 GiB configuration was established here. Thus it is a promising singing-relevant research option, not the first feasible installation.

The technical report covers multilingual and singing/background-music evaluation, but no independently auditable result on our frozen Japanese singing or suitable Arabic singing references was identified. Published family/large-model results must not be attributed automatically to the 0.6B checkpoint. Source recording overlap remains unknown. [Author technical report](https://arxiv.org/html/2601.21337v1).

## Next concrete gate

If authorized separately, acquire only the pinned turbo CT2 files, verify publisher checkpoint digest and local hashes, then perform one bounded CPU INT8 loading/short-audio smoke at 3 GiB/600 seconds/256 MiB available-memory floor. Stop on resource failure without raising the ceiling or swapping packages. A successful smoke enables a separately frozen comparison on positive singing and actual decoded negative controls; it does not justify promotion.

Keep automatic language, no reference prompt, accepted versus rejected text, internal skip evidence and no-vocal false outputs visible. Use new licensed source-sentence groups where feasible for improvement claims; the existing PJS examples are now development cases. Arabic singing evaluation still depends on the unresolved reference readiness documented elsewhere. No model inspected here demonstrates universal music-language understanding.
