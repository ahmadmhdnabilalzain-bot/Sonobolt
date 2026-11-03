# Reusable raw BSR → MDX inference (inactive research successor)

This module imports the exact published `2bf5b4010e0c9f86c16f8cc383f6167eb7170c80` cascade helpers and moves only model-execution/admission orchestration into a variable-frame callable. The existing 30-second trial and all canonical application/tests remain unchanged. No success, natural-song quality, installation or production activation is inherited.

## Interface

```python
admitted = load_admission(shared_asset_work_root)
result = run_inference(
    original,
    input_record=input_record,
    input_proof=input_proof,
    admitted=admitted,
    work_root=exclusive_case_work_root,
    started=original_monotonic_start,
)
```

Acquire both models first with the unchanged published cascade runner's `--mode assets`. `load_admission` binds the original `CASCADE-ASSET-ADMISSION.json` bytes to an owner proof and returns `{'record': record, 'proof': (Path, physical7_list, sha256)}`. Model files retain their original acquisition-owner stamps from that record; no fresh model ownership is substituted.

`original` is finite nonempty float32 `(frames,2)` canonical PCM. `input_record` requires `path`, `sha256`, `decoded_pcm_sha256`, `frames`, `channels=2`, `sample_rate_hz=44100`, with optional `physical` equal to the retained proof. `input_proof` is the original `(Path, physical7_list, sha256)` captured at that source writer/readback and retained by the caller. The helper re-proves owner/hash, reads the actual saved file, requires exact supplied-array equality and PCM hash, then uses a private copy. Swapping two same-geometry inputs or replacing an owner with identical bytes refuses. Encoded/native-source decoding and licenses remain the caller's responsibility; canonical frame0 is not an invented MP3 packet clock.

The helper accepts **no gold references, support intervals, transcript, calibration or caller-qualified flag**. The variety fixture constructor's original/input fields plug into this interface unchanged; its gold fields remain outside the function and are scored only by the caller.

## Return

- `broad`: raw float32 frames×2 `drums`, `bass`, `other`, `vocals` arrays.
- `kit`: unchanged adapter dictionary (`groups`, `drum_heads`, `residuals`, `metadata`).
- `provenance`: JSON-safe source/model/recipe/input/owned-drum-handoff/raw-output metadata with false quality acceptance; no gold scoring.
- `provenance_path`: exclusive `work_root/raw-inference/INFERENCE.json`.
- `output_records`: all raw broad/head/group/residual file records, decoded PCM hashes and original current physical stamps.
- `original_proofs`: retained tuples for input, admission, model assets, consumed helper code, output files and provenance. The caller retains and re-proves these original tuples at its own final publication, without capturing replacement owners.

## Execution and limits

Use ONE external `FULLCHAIN900` guard around each entire call (900 seconds,3072 MiB,CPU2,floor256,min-launch1536). The supplied monotonic start is never reset; all validation, BSR, release, MDX, saves and metadata consume that same elapsed budget. The same author model/demix, safe tensor-only loading, paired CPU-SDPA configuration and MDX batch1/overlap4 remain. Model/state/predictions are released before MDX construction. Raw BSR drums ownership and PCM are checked at the existing adapter handoff. No HDEMUCS, new model, filter, normalization, clipping, alignment, fitted gain or delay is added.

Frames come from the admitted input rather than teacher.FRAMES. Exclusive output creation avoids overwriting another case. Failure returns no successful provenance; any already owned raw diagnostic leaves remain available under a failed guard. The function does not delete caller inputs or relabel residuals as instruments. It performs no listening exports or engineering pass selection.

Five prospective software controls exercise two non-30-second lengths through the real handoff/save/closure code with explicit fake model-loader/source-discovery fixtures; cross-input and same-byte owner substitution; shared-deadline exhaustion after the first model; MDX failure close/release; and invalid input geometry/rate/data. They are implementation controls, not model/resource or musical-quality evidence. No target tests/DSP/models run locally. Actual runtime, unknown weight commercial terms, upstream nonfinite sanitization, natural-song transfer and professional listening remain separate.
