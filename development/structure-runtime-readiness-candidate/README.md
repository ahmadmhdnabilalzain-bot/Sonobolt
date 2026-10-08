# Fixed All-In-One runtime loading readiness probe

Status: **actual genuine CPU checkpoint loading verified; forward inference remains pending**.
The parent supplied the original installed closure: **9,522,407 bytes**, SHA
`6b5b4fd10a9990534f28def0a61d1928fa7acec8609719a843909a6b038209e1`,
covering **83 packages / 33,735 declared files**. Only `CLOSURE_PIN` changed in
the reviewed source; the prior report-reviewed draft is retained byte-exact as
`frozen-report-reviewed-startup_candidate.py`. All other executable AST is unchanged.
The parent ran the final source under the original serial resource guard.
No local package/model import or test ran. Actual cloud loading passed; no forward
inference ran. The final probe and both prior source snapshots remain unchanged.

## Exact called path

The probe genuinely imports the installed `allin1_infer` package root. It imports
`djai.structure_worker` and verifies its selected `load_structure_model` is the
same function from the pinned original `djai.structure_model` source. It then
calls `worker.load_structure_model(ensemble=False)`. The original implementation
requires the local fold manifest, calls torch.load with `map_location='cpu'` and
`weights_only=True`, constructs OmegaConf/AllInOne, strictly loads the state dict
and returns eval mode plus the original manifest. No replacement model/provider,
upstream analyze/load_pretrained, stem engine or download function is called.

The original fold checkpoint is 1,400,571 bytes, SHA
`0db596dfb0995f41d62f6267d76a9d54c046f1649bd35e1dbeca0c5f9a7b8acd`.
The original fold manifest is 553 bytes, SHA
`d6dbaea42eb0ffd209b541954fafa0ed00fc2cfb0a70591f40f2f12402b745a2`;
the parent confirmed its cloud bytes equal the original local bytes. All seven
published `third_party/allinone` notices are pinned separately, retaining the
original code MIT and independent weight-repository MIT metadata distinction.

## Original installed authority

The only installed-closure input is the fixed
`.runtime/structure-runtime-installed.json`, schema
`djai.structure-runtime-installed.v1`. It must carry:

- `packages`: exact distribution names/versions;
- `files`: canonical physical absolute paths under the original primary `.venv`,
  with original bytes/SHA and physical `[dev, ino, size, mtime_ns, ctime_ns]`;
- `interpreter`: original resolved interpreter path, bytes and SHA;
- the parent's original resolution, wheel/hash-lock and installation provenance.

The probe bounds its parse to the exact pinned size plus one byte, hashes the
same parse buffer and rechecks original identity. It validates genuine installed
versions, every declared dependency file and its original physical identity.
The six modern targets are all-in-one-infer3.1.0, Hydra1.3.2, OmegaConf2.3.0,
ANTLR4.9.3, Demucs-infer4.2.2 and madmom-infer0.2.0. Original variants remain
**Torch2.8.0+cpu, torchaudio2.8.0+cpu, NumPy2.2.6 and SciPy1.15.3**.
It records selected module file origins and requires those actual files in the
original installed closure. The declared distribution inventory is not an
exhaustive OS/loader/ABI graph or loaded-instruction attestation.

## Guard and output

The command has no path/model/package overrides:

```text
.venv/bin/python -B development/structure-runtime-readiness-candidate/startup_candidate.py --run
```

Launch only under the existing project guard with the original whole600-second
and3072-MiB process-tree limits. The probe authenticates project guard ancestry
and rechecks its PID/birth identity. The parent owns the effective outer limits.
Its timer includes authority discovery, imports, load and final byte audits.
Python bytecode writes are disabled, and HF offline/telemetry flags are set before
package imports. The script writes only its JSON report to guard-owned stdout;
normal library import cache behavior is not a guarantee of filesystem immutability
outside the checked source/model/dependency/notice authorities.

The original source, checkpoint, manifest, notices, dependency files, interpreter
and versions are checked before/after loading and through terminal publication.
The model must have the exact genuine AllInOne class, eval mode and CPU parameters
and buffers. Output records real tensor names/shapes/dtypes/counts and model config
geometry without tensor data. There is **no forward inference, waveform, stems,
functional labels, reference score, chorus role or occurrence inference**.

Accept a successful loading observation only after final audits/stdout flush and
successful enclosing guard exit. Exceptions or a failed outer guard invalidate
any earlier printed success. Loading does not prove musical accuracy, Arabic
coverage, transition planning, downstream stem compatibility or total ABI safety.
The parent's actual model execution and musical acceptance remain separate gates.

## Report-field source review

All seven report fields are declared in the exact all-in-one-infer 3.1.0 wheel:
Config has fps100, dim_input81, dim_embed24, depth11 and num_heads2;
DataConfig requires num_instruments/num_labels, with HarmonixConfig defaults4/10.
The original checkpoint's bounded data.pkl opcode metadata contains each field
name adjacent to matching integer tokens. No unpickling or model import occurred;
these static observations do not replace actual loaded configuration.
[REPORT-FIELDS-REVIEW.json](REPORT-FIELDS-REVIEW.json) binds the exact sources and
[frozen original draft](frozen-original-startup_candidate.py).

Optional reporting now uses OmegaConf.to_container with resolve=False and
throw_on_missing=False, then reports actual integer values or explicit unknown
for absent/missing/unresolved/noninteger fields. It supplies no invented defaults
and changes none of the required CPU/eval/strict tensor checks. The pinned
[OmegaConf2.3 source API](https://raw.githubusercontent.com/omry/omegaconf/v2.3.0/omegaconf/omegaconf.py)
supports this nonresolving primitive conversion. The actual loading observation follows.

## Actual loading result

Guard `4178ed2479b342f1a45e675ac1d48dc0` completed exit 0/source unchanged in
91.202211 seconds, peak 441.894531 MiB. Genuine AllInOne loaded on CPU in eval
mode with 300,631 parameter values and 491 named tensor records, all on CPU.
Import took 4.194598 seconds and loading 0.095073 seconds; remaining time includes
original authority audits. All seven nested config values were observed: fps 100,
input 81, embed 24, depth 11, heads 2, instruments 4 and labels 10. No forward inference,
audio, stems or sections were produced. This is loading-only readiness, not musical
accuracy, Arabic coverage or chorus acceptance. Exact [result](../../evidence/cloud/2026-10-07/postced/structure-cpu-startup-first-stdout.json)
and [guard](../../evidence/cloud/2026-10-07/postced/structure-cpu-startup-first-guard.json)
are preserved separately from earlier installer/failed gates.
