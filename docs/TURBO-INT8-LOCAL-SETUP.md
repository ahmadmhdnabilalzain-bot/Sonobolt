# Prequantized turbo local setup

The distinct publisher INT8 artifact is installed at `models/whisper-large-v3-turbo-int8/`. The FP16 directory, manifest, and loader remain untouched. No inference or package changes were performed during setup.

## Verified acquisition

Source: [Kernicterus/whisper-large-v3-turbo-ct2-int8](https://huggingface.co/Kernicterus/whisper-large-v3-turbo-ct2-int8/tree/13adbbd86e0ad62c910282db9cfbc49c1378239d).

Revision: `13adbbd86e0ad62c910282db9cfbc49c1378239d`.

The six acquired files are `README.md`, `config.json`, `preprocessor_config.json`, `tokenizer.json`, `vocabulary.json`, and `model.bin`. Their combined size is **817,839,047 bytes**. The checkpoint is **814,054,531 bytes**, with verified publisher LFS SHA-256 `7482f978f9493b93b3d0bf68a148a1a62ca02547e8ee981358ff8ef2de8a9418`. Every small asset matched its pinned publisher Git blob identity. The installed immutable manifest records these identities, individual local SHA-256 hashes, exact sizes, and source URLs.

The pinned card declares MIT and describes conversion with `--quantization int8`. This is publisher conversion evidence; no binary model loading or independent tensor inspection occurred during acquisition. The own-asset semantic audit verifies 16 kHz, 128 mel features, 160-sample hop, 400-sample FFT and 100 language tokens including Arabic and Japanese, cross-checked against config, tokenizer and vocabulary. Token availability is not accuracy evidence.

## Interfaces

The self-contained `src/djai/turbo_int8_model.py` preserves the existing FP16 module and avoids mutable global pin swapping.

- `installed_turbo_int8_model()` verifies offline and returns the manifest or `None` when absent. It never downloads or repairs. Changed assets and unexpected files are rejected.
- `install_turbo_int8_model()` explicitly acquires assets after checking 4 GiB free disk. It uses a 1,800-second total deadline, at most 30-second socket timeout, 1 MiB read blocks, exact response lengths, publisher digests, separate staging, exclusive file publication and exclusive manifest creation. Good existing assets are preserved; a changed installation is refused.
- `load_turbo_int8_model()` returns `(model, manifest)` using CPU INT8, two threads, one worker and `local_files_only=True`. The caller must provide a bounded worker; the loader itself does not enforce process resource limits.

## Verification and limits

Acquisition exited successfully with all identities and semantics verified. The combined focused suites for the preserved FP16 installer and the new INT8 installer passed **21 tests in 0.30 seconds**, including the new artifact's distinct directory, exact pin, six-file inventory, and total-size assertions. No actual model was loaded by these tests.

The previous FP16 probe failed at the available-system-memory floor during loading, with 1,624.09 MiB peak RSS and 7.562 seconds elapsed. This new stored-weight representation is a separate resource hypothesis. It may reduce conversion allocations but does not guarantee a lower peak or successful inference. Keep the 3 GiB RSS ceiling, system available-memory floor, timeout and other probe guards unchanged. A separately frozen probe is required before any accuracy evaluation or promotion. See `docs/TURBO-INT8-READINESS.md` for the evidence and remaining uncertainty.
