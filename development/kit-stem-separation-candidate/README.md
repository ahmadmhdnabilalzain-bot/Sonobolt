# Full-band kick and bass separation candidate

Source-only auxiliary candidate based on merged main
`e1f901a2a7f67c8b00ada674bb73faa6d46e9b0b`. Canonical application files are
unchanged. Tests and real inference have not run locally.

## Execution interface

1. The supervised cloud runner uses existing `djai.jobs` separation with
   `model='hdemucs'` (the `stems_worker` / `load_stem_model` path). Retain the
   original source, separation receipt, canonical WAV and four FLOAT WAVs.
   Read canonical and stems as `(frames, 2)` float32, all at 44100 Hz.
2. Admit the exact upstream source and the two model files below. Construct
   `mdxnet_infer.clean_api.MDXNetSession` with explicit admitted checkpoint and
   config paths, `model_name='drumsep-6stem'`, `device='cpu'`, `progress=False`;
   call `load()` inside the supervised process. Use the same CPU thread limit
   and original deadline/memory supervision. The adapter does not load models,
   download files, supervise processes or publish output.
3. Call `separate_drum_kit(canonical, broad_stems, session=session,
   sample_rate=44100)`. It invokes the session once with batch size 1 and
   overlap 4, exclusively on a copy of the full-band HDEMUCS drums. Close the
   session in the runner's `finally`, including inference failure paths.
4. The result contains `groups`, `drum_heads`, `residuals`, and JSON-compatible
   `metadata`. Do not pass the entire result to a JSON writer: the first three
   fields contain arrays. Save arrays as FLOAT WAVs at 44100 Hz stereo using
   exclusive output creation. Retain file hashes, physical ownership and
   freshly measured saved peaks/frame counts. Float64 additive groups and
   residuals are computed without normalization; FLOAT WAV writing rounds them
   to float32, which must be recorded and checked with a float32 error bound.
   Do not use upstream `separate_file`, which writes PCM16.

The five groups are `vocals`, `melodic` (HDEMUCS other), `bass`, `kick`, and
`nonkick_percussion`. The latter is the additive sum of snare, toms, hh, ride,
crash. Retain those six individual drum heads as well. There is no dedicated
clap head. Keep `drum_separation` and `broad_separation` residuals separate;
neither proves instrument identity. Group sum plus both residuals reconstructs
the canonical input by arithmetic, not by purity or model-quality evidence.

## Immutable upstream bindings

Code: [openmirlab/mdxnet-infer at cb4779](https://github.com/openmirlab/mdxnet-infer/tree/cb4779eedeca4f55ba498df8e234e2b5f4b90aaf).
Actual [in-memory inference](https://github.com/openmirlab/mdxnet-infer/blob/cb4779eedeca4f55ba498df8e234e2b5f4b90aaf/src/mdxnet_infer/inference.py)
supports CPU, preserves original output length by removing its padding and
does not normalize gain. It internally sanitizes NaN output; this adapter
rejects remaining nonfinite arrays but cannot detect prior sanitization.

The [pinned catalog](https://github.com/openmirlab/mdxnet-infer/blob/cb4779eedeca4f55ba498df8e234e2b5f4b90aaf/src/mdxnet_infer/config/checkpoints.toml)
declares the six heads and these assets:

| Asset | SHA256 |
| --- | --- |
| `aufr33-jarredou_DrumSep_model_mdx23c_ep_141_sdr_10.8059.ckpt` | `d2a4aa53eb584d21eead358a4e66d1882ad182911be018f052b5da73be9096d0` |
| `aufr33-jarredou_DrumSep_model_mdx23c_ep_141_sdr_10.8059.yaml` | `17d1649a227f841165bdb4c11a42082898192a1ea3ceab7e7e0b9293d6589dd6` |

Both release URLs use
`https://github.com/openmirlab/mdxnet-infer/releases/download/weights-drumsep-v1/`
followed by the exact filename above. Source code is MIT with KUIELab,
ZFTurbo and OpenMIRLab notices; checkpoint licensing is explicitly unknown.
Research evaluation does not establish commercial model rights.

## Prospective cloud checks and interpretation

`python -m pytest development/kit-stem-separation-candidate/test_adapter.py -q`

Twenty declared software cases use transparent controlled arrays/session,
not real isolation quality. They establish four broad stems cannot supply a
six-head kick result, complete additive grouping, both residuals, native frame
and channel identity, finite checks, unchanged individual gain (including
peaks above 1), one exact drum-input call, and no input/output alias mutation.
They must execute in the authorized cloud job; source parsing is not PASS.

The existing four-stem worker emits canonical origin zero, not an independently
verified encoded-file/native-packet origin. This adapter does not strengthen
that clock claim. CPU implementation exists upstream; measured CPU duration
and peak memory under the original guard remain pending. A real clip must
retain original, HDEMUCS drums/bass, six drum heads, all groups/residuals and
clock-bound samples for listening/attack/leakage comparison. A successful
software or reconstruction check does not certify clean kick, bass timbre,
groove, clap isolation or professional musical acceptance.
