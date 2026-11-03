# Installed saved-stem drum refinement — opt-in source proposal

Parent: `0e00f66bbe4535a97b37802ef5295d48ffaf69f3`. This proposal connects an
already saved SW-six result to the public installed DJAI CLI. It does not run
SW/BSR/FT, replace `separate`, activate an intro consumer or establish clean
isolation. No local target imports, tests, audio/DSP, network or model execution
were used to author it. All checks described below are prospective until the
root's fresh cloud verification.

## Public commands

The administrator first installs OpenMIRLab `mdxnet-infer` at exact revision
`cb4779eedeca4f55ba498df8e234e2b5f4b90aaf`, with the reviewed CPU runtime. DJAI
does not clone, install, repair or download Python packages. Its installer and
loader compare the fourteen installed Python/TOML leaves with the fixed source
hashes; neither a checkout nor development helper is needed at runtime.

```text
djai install-drum-refinement-model --model-root /user/model-cache/drum-five
djai refine-stems /saved/input.wav --raw-seal /saved/SW-SIX-RAW-SEALED.json --raw-directory /saved/raw-six --model-root /user/model-cache/drum-five --output /new/output
```

`install-drum-refinement-model` is the only network path. It acquires exactly
the previously pinned jarredou five-head checkpoint and paired configuration,
checks exact lengths/SHA256, and records the runtime and installed code. It
requires Torch2.8 CPU, NumPy2.2.6 and PyYAML6.0.2. Default model storage is
`~/.cache/djai/models/drum-refinement-five-v1`; an explicit model root passes
unchanged into the worker. Inference never installs or repairs anything.

`drum_refinement.refine_stems(canonical_input, raw_seal, raw_directory,
output_root, *, model_root=None, timeout_seconds=600, memory_mib=3072)` calls
the real `jobs.run_worker` boundary. Timeout may be reduced to1–600 seconds and
memory to512–3072 MiB, never increased by this command. The original monotonic
start includes public preflight, worker setup, one forward, file saves and
publication. The existing observed PID/birth supervisor and cleanup remain;
there is no independent parent subprocess timeout or alternate launcher.

## Admitted inputs and clocks

Provide the **exact canonical FLOAT WAV file** originally consumed by the
supported SW result, its existing `SW-SIX-RAW-SEALED.json`, and a caller-owned
directory containing exactly the consumed role files `bass.wav`, `drums.wav`,
`other.wav`, `vocals.wav`, `guitar.wav`, `piano.wav`. Unrelated directory leaves
are not consumed. The seal must describe the fixed BS-Rofo-SW-Fixed checkpoint,
paired original/CPU recipe, safe six-head runtime and original source identity.
The packaged `djai/data/drum_refinement_sw_recipes.json` supplies that versioned
model-only contract through `importlib.resources`; a missing or changed resource
refuses. It contains no case, recording, reference, support, score or benchmark
artifact identity.

An old absolute provider path is checked only for its explicit role basename.
It is never opened or rewritten. Local paths are supplied by the caller and
verified by whole-file SHA, decoded native PCM SHA, rate, channels, full frame
count and fresh physical ownership. Original producer-machine tuples are
ignored. Symlinks, hard-linked aliases, swapped heads, truncated/converted WAVs,
changed seals and same-geometry different input recordings refuse. No reencode,
resampling, cropping, alignment fit, normalization or zero padding occurs.

The input must be finite 44100 Hz stereo FLOAT32 WAV/WAVEX. Frame count is
variable within the application's existing maximum recording duration. The
600-second/3072-MiB worker may refuse larger recordings: short-clip evidence is
not a full-song throughput guarantee. The output clock is explicitly the
**provided canonical WAV only**, frame zero to its complete end. No encoded
full-song offset or full-song coverage is inferred. A genuine region remains
a region unless a separate caller supplies/validates its original clock map.

The seal carries declared producer provenance, not an independent attestation
that a neural model ran. This installed stage verifies the given files against
that declaration and retains the exact seal; it does not grant their musical
quality or rights. The caller must have permission to process its own inputs.

## One model and explicit output semantics

One exact CPU FP32 MDX session receives a private copy of saved SW drums at
44100 Hz, batch1, overlap4. This resource choice is explicit; the paired config
declares batch2. The architecture, five-head order and all other paired geometry
are unchanged. Checkpoint loading uses `weights_only=True,mmap=True`, a
tensor-only predicate and strict state loading. There is no unsafe fallback or
model registry acquisition. The session closes on success or error.

The worker saves thirteen raw FLOAT WAVs in its owned job directory:

| Files | Definition |
|---|---|
| `group-vocals.wav`, `group-bass.wav` | Bit-identical saved SW vocals and bass |
| `group-melodic.wav` | SW other+guitar+piano, float64 sum then one float32 round |
| `group-kick.wav` | Unmodified new-five kick |
| `group-nonkick_percussion.wav` | New-five snare+toms+hh+cymbals, float64 sum then float32 |
| `head-{kick,snare,toms,hh,cymbals}.wav` | All five unmodified component predictions |
| `compatibility-drums.wav` | Unmodified SW broad drums, **not** kick+nonkick |
| `residual-drum.wav`, `residual-broad.wav` | Explicit unallocated diagnostic errors; never added to a named group |

`drum-refinement.json`, schema `saved-sw-six-five-group-refinement-v1`, is the
separate versioned manifest. Its four-row compatibility view points to raw SW
drums, unchanged bass/vocals and the declared melodic sum. It is not silently
substituted for the existing `separation.json` contract. The five-group and
component views remain distinct. Independent FLOAT32 saves cause roundoff;
actual reconstruction error is reported without a fitted correction, near-zero
ULP assertion or isolation claim. Peaks may exceed full scale. There is no EQ,
limiter, per-stem gain, sample shift, adaptive head/provider selection or master.

Every input/seal/resource/code/model/output dependency retains fresh ownership
through worker publication. The jobs supervisor independently replays those
bindings after worker exit, cleanup, result augmentation and final status
publication. An invalid result is retracted; input files, raw output evidence
and logs are retained. The jobs implementation inventory now uses its actual
imported package directory, preserving the checkout inventory while also
freezing all installed-wheel modules.

## Focused and installed-wheel verification

```text
python -m pytest -q tests/test_drum_refinement.py
```

There are26 prospective plain controls. They cover public/default routing,
offline missing models, installed code integrity, safe loading and lifecycle,
raw producer recipe/source association, complete variable native frames,
foreign/swapped/changed files, local ownership, exact one-forward mapping,
unchanged bass/vocals, separate residuals, parent replay and terminal revocation.
One control launches a real supervised child that refuses a missing model;
other model operations use explicitly synthetic model/load seams. These tests
do not measure learned audio quality.

`development/installed-drum-refinement/test_installed_wheel.py` has three
separate cloud integration controls. Install a wheel non-editably into a fresh
environment, clear `PYTHONPATH`, change outside the source checkout, and invoke
this file under the original supervisor. They inspect actual installed imports,
package-local source inventory and the packaged recipe resource; copied
missing/tampered resources refuse. The actual installed CLI must refuse a
missing offline model without creating a job. A source/editable run refuses
the installed-location test and must not be reported as a wheel pass.

A later root-owned cloud run may install only the existing two MDX assets and
refine the already-retained ORION SW heads, then compare the installed output
PCM to the frozen downstream output. It needs no broad-model forward and no
references in the installed request. That future check is not performed here.
WEB's known bass/melodic/nonkick failures and all prior variety/component
failures remain. No clean-stage, professional, universal or default-activation
acceptance follows from software, wheel, equality or reconstruction checks.

Three new canonical modules make121→124 Python source files. One new canonical
test module makes134→135 test files, plus the separately selected wheel test.
All source/epoch/guard metadata and fresh integrated CI must acknowledge the
new membership; the parent's707 closure is historical, not current authority
for this proposal. Root owns that integration, publication, actual tests and
merge decision.
