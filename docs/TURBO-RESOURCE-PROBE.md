# Standalone Turbo lyric resource probe

## Purpose

[turbo_probe_worker.py](../src/djai/turbo_probe_worker.py) provides a bounded, standalone diagnostic for the installed Turbo lyric model. It deliberately sends a short source to the decoder without the production pipeline's outer vocal-evidence or silence gates. This permits resource measurement and inspection of decoder behavior even when a gate would have prevented transcription.

**Forced decoding is a diagnostic condition. It is not a new production policy, a default-model promotion, or evidence of better singing/language accuracy.** The upstream decoder's internal filtering remains unchanged, and the existing accepted-segment policy still determines which output is accepted as a candidate.

## Invocation and output contract

The worker exports `work(job)` and supports module execution through the existing bounded job runner:

```python
run_worker(
    source,
    output_root,
    module="djai.turbo_probe_worker",
    result_name="turbo-probe.json",
    parameters={},
    timeout_seconds=600,
    memory_mib=3072,
)
```

`job` requires `source`, `source_sha256` and `destination`, and permits only one optional key: `checkpoint_profile`. Omission selects `published-fp16`. To explicitly select the other checkpoint route, pass `parameters={"checkpoint_profile": "prequantized-int8"}` to the runner. Unknown profile values and all other job keys fail before audio preparation or model loading. The worker does not accept language, reference-text, prompt, runtime-compute or fallback overrides. Resource limits belong to `run_worker`; directly calling `work` is not a process memory/time sandbox. The parent controls when real inference may run.

| Checkpoint profile | Loader and post-execution verifier | Selection behavior |
|---|---|---|
| `published-fp16` | `turbo_lyric_model.load_turbo_model()` and `installed_turbo_model()` | Existing default; does not import the optional prequantized module |
| `prequantized-int8` | `turbo_int8_model.load_turbo_int8_model()` and `installed_turbo_int8_model()` | Explicit opt-in; imports this loader only on the selected route |

These profile names describe the stored checkpoint route. **Both loaders request CPU INT8 execution.** They are separate published artifacts with their own verified manifests; equivalence of their predictions or resource use is not assumed. There is no automatic retry with the other profile after an import, load, decode or verification failure.

The complete result contains:

- `source`, `source_sha256`, source-header duration and decoded `duration_seconds`.
- `canonical`: retained local WAV path/hash, 16 kHz mono dimensions and header-to-decoded duration difference.
- `model`: the verified installed manifest returned by the offline loader.
- `accepted_segments`: the existing lyric candidate shape, with original-script text, word timing and nullable detected language.
- `decoder_diagnostics`: bounded raw/rejected segment observations, rejection counts, truncation flags and `internal_skip_events`.
- `detected_language`, `language_hypotheses` and language-diagnostic coverage/validity fields.
- `transcription_status`, `configuration` including the selected checkpoint profile and fixed decoding parameters, stage `timing_seconds`, implementation fingerprint and limitations.

There is **no `windows` key** in this standalone result. Consumers should read the top-level accepted segments and decoder diagnostics. The job runner adds `result_path` and measured process resources.

An empty accepted result has `transcription_status: unintelligible_or_uncertain`. Outer `status: complete` means execution finished, not that correct lyrics were recovered.

## Fixed decoder conditions

The transcribe call matches the existing small-model policy diagnostic:

| Parameter | Value |
|---|---|
| Language | automatic (`None`) |
| Task | transcribe |
| Word timestamps | enabled |
| Temperature | 0 |
| Beam size | 3 |
| Condition on previous text | disabled |
| VAD filter | disabled |
| Reference text / initial prompt | none |

The selected loader returns `(model, manifest)` and requires installed verified assets, local files only, CPU INT8, two CPU threads and one worker. The probe never invokes an installer, downloads a checkpoint, changes dependencies, or selects a fallback model.

Configuration retains `compute_type: int8` as the **requested** compute type. Separately, `runtime_reported_compute_type` records the bounded string exposed by `model.model.compute_type`, if available; for example, the runtime may report `int8_float32`. Missing or invalid metadata remains null with `runtime_compute_type_status: unavailable`. A reported string has status `reported`. The probe does not infer this value from the checkpoint name or the request. Both the selected profile and this reported metadata enter the implementation fingerprint through configuration.

`capture_internal_skips` remains active around both `transcribe` and lazy segment iteration. It captures the exact upstream no-speech skip message, with at most 128 retained events, a total count and truncation flag. It does not disable that upstream skip or treat zero captured messages as proof of intelligible vocals.

`inspect_decoded_segments` supplies the same segment acceptance thresholds and diagnostic handling as the existing lyric worker. Rejected/raw decoder text stays outside `accepted_segments`. No alternative confidence policy is applied.

## Bounds and identity checks

Both the source-header duration and canonical audio must be positive and at most **30 seconds**. Canonical audio must be **16 kHz mono**, at most 480,000 frames, finite and within the project's absolute-amplitude numeric limit of 1,000,000. A source-header/decoded-duration discrepancy larger than **20 ms** fails explicitly; this is a timeline guard, not an ASR accuracy threshold. The source is never silently truncated to fit this probe.

Source SHA256 is checked before decoding, after audio preparation and after decoder execution. Size/modification time are also checked. The retained canonical WAV is hashed before/after execution, and the selected profile's installed model is reverified afterward against a copied manifest snapshot. Changes prevent publication of a complete result.

Decoder collection projects only fields consumed by lyric acceptance, avoiding copies of unused token arrays. Hard limits are **1,024 segments**, **10,000 words**, **1,048,576 total segment/word text characters**, and **65,536 characters per segment**. Exceeding these limits fails the probe rather than silently truncating accepted text.

The shared diagnostics independently retain at most 128 segments and 8,192 characters per diagnostic segment, with explicit omitted/truncated counts. Accepted text within the hard collection bounds is unchanged by that diagnostic truncation.

Language hypotheses retain at most five rows in upstream order; they are not reordered or renormalized. Invalid codes/scores become null with explicit invalid fields. Malformed or nonfinite numeric metadata cannot be published as JSON NaN/Infinity. Word metadata that cannot satisfy the consumed numeric/text contract fails explicitly; finite/timing filtering otherwise stays with the shared word helper.

## Progress and failures

`worker-progress.json` records audio preparation, model loading, decoding, output validation and completion. Lazy decoder progress is updated every 16 observed segments. Stage timings separately record audio preparation, model loading and decoder iteration; complete worker runtime and sampled process memory come from the parent job runner.

Module execution writes `worker-error.json` on failure and retains job artifacts for inspection. It refuses to overwrite an existing complete probe result. A failed or interrupted worker must not be interpreted as an empty successful transcript.

The prior failed resource probe and its frozen source snapshots remain separate evidence. Runs using this expanded interface require a new protocol/code freeze and their own job directory; changing a checkpoint profile does not revise an earlier result or make a failed run successful.

## Verification and remaining measurement

[test_turbo_probe_worker.py](../tests/test_turbo_probe_worker.py) passed **44 tests in 1.49 seconds**, exit 0. Model loading, decoding and inference were mocked; no pretrained inference or downloads ran during these tests.

The tests verify fixed parameters, explicit decoding of a zero-sample control, accepted/rejected separation, diagnostic and collection bounds, lazy skip capture and logger cleanup, original-script UTF-8 output, nonfinite metadata sanitization, source/canonical/model changes, duration and audio guards, blocked prompt overrides and non-overwrite behavior. Additional tests cover omitted/explicit default selection without importing the optional loader, prequantized loader/verifier dispatch, distinct requested/reported compute types, unknown profiles, unexpected keys, an unavailable optional module, and failures at both model loading and lazy decoding without fallback for either profile.

These checks establish worker behavior, not model feasibility or lyric quality. Actual Turbo RAM/time and the behavior on independently labelled music must be reported by the separately coordinated resource/comparison run. Keep the existing production lyric backend and uncertainty policy unchanged until appropriate evidence supports a deliberate change.
