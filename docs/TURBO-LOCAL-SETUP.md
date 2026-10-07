# Turbo local setup and acquisition evidence

The optional pinned CTranslate2 conversion of Whisper large-v3-turbo is installed locally. This establishes asset integrity and an offline loader; CPU memory, runtime, and singing accuracy have not been measured. Existing lyric backends and production gates remain unchanged.

## Interfaces and ownership

`src/djai/turbo_lyric_model.py` provides:

- `install_turbo_model()`: explicit network installation with a 4 GiB initial free-disk reservation, a 1,800-second overall deadline, bounded 1 MiB streaming, socket timeout of at most 30 seconds, exact lengths, and publisher digest verification.
- `installed_turbo_model()`: offline verifier returning the manifest or `None` when absent. Changed partial assets, unexpected files, invalid manifests, and digest mismatches raise errors. It never downloads or repairs.
- `load_turbo_model()`: offline-only loader returning `(model, manifest)` using CPU INT8, two CPU threads, one worker, and `local_files_only=True`. Call only inside a separately bounded worker; this loader does not itself enforce an RSS limit.

Staging is separate from the model directory. Existing valid files are retained, changed files are refused, file publication uses exclusive hard links, and the manifest is created exclusively rather than overwritten. Retrying a completed installation verifies and returns the existing manifest. A failed or externally altered manifest is not silently repaired.

## Installed identity

Publisher conversion repository: [dropbox-dash/faster-whisper-large-v3-turbo](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf).

Pinned revision: `0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf`.

Checkpoint: `model.bin`, **1,617,884,929 bytes**, publisher LFS SHA-256 `e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da`.

Local directory: `models/whisper-large-v3-turbo/`. Its inventory is `README.md`, `config.json`, `preprocessor_config.json`, `tokenizer.json`, `vocabulary.json`, `model.bin`, and `manifest.json`. The five runtime assets total **1,621,665,983 bytes**; the pinned README adds 1,445 bytes. The manifest records exact file lengths, publisher identities, local SHA-256 hashes, source URLs, frontend configuration, and language-token audit.

Small assets use the publisher Git blob SHA-1 identity, including the Git object header, rather than an ordinary file SHA-1. The [publisher metadata API](https://huggingface.co/api/models/dropbox-dash/faster-whisper-large-v3-turbo/revision/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf?blobs=true) supplies these identities. The pinned model card declares MIT; this does not license arbitrary training audio or establish test-set independence.

## Frontend and language audit

The installed model has its own verified frontend: **16,000 Hz**, **128 mel features**, **160-sample hop**, **400-sample FFT**, and 30-second chunks. Its config language IDs are cross-checked against both its tokenizer and conversion vocabulary. This yields **100 language tokens**, including Arabic `ar`, Japanese `ja`, and Cantonese `yue`. Token availability is not a claim of accurate transcription in every language or of singing accuracy.

## Verification and remaining experiment

Authorized acquisition completed with exit code 0 and all pinned asset checks passing. The focused installer/loader suite passed **10 tests in 0.25 seconds**, covering offline absence, refusal of changed/unexpected assets, both digest types, insufficient disk, deadline, oversized streams, vocabulary mismatch, CPU/local-only loader arguments, and preservation of known-good assets and existing manifests.

No package changes occurred. The subsequent frozen resource probe stopped during model loading at the **256 MiB available-system-memory floor**, after 7.562 seconds with sampled process-tree RSS **1624.09 MiB**. It did not hit the 3 GiB worker ceiling or produce transcription. This establishes a resource failure under that machine state, not the model's complete peak requirement or a general impossibility of CPU execution.

Results: `benchmarks/turbo-resource-probe/evaluation-3a739fe748fd427baad24d4596a67f08/results.json`, with final frozen identities verified. The guards were not relaxed. A prequantized checkpoint is being investigated as a separate loading-memory hypothesis. The six newly selected song/speech pairs and comparison driver remain prepared but unrun. The earlier PJS cases remain developmental evidence; larger general ASR models do not automatically solve singing transcription.
