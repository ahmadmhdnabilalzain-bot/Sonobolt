# Original Spleeter v2 audit-cost probe

Status: source-only measurement candidate, awaiting independent review and the
parent's actual guarded run. This does not change the sealed runtime, source
recording, model, policy, supervisor, resource limits or verification gates.

## Concrete evidence and remaining uncertainty

The full PJS v2 evaluation hit the original outer 600-second cap. Retained guard
`ad5f2503c24e4e8d85981df09d0e8109` reports 600.139310192 seconds and
1045.9921875 MiB peak process-tree RSS. The incomplete summary/job journal cannot
establish inner cleanup. The parent separately reported no matching remaining
owned process in a later snapshot; that is not terminal cleanup authority.

The parent retained these job-file observations:

| File | Bytes | UTC last write |
|---|---:|---|
| `job.json` | 10157832 | 22:03:46.749 |
| `job-status.json` | 15716 | 22:03:47.035 |
| `worker.log` | 708 | 22:06:36.976 |
| `canonical.wav` | 3907988 | 22:11:25.442 |

No stems were present. The canonical length is exactly `44 + 488493 * 8`, the
expected full stereo FLOAT RIFF size. It was written 288.466 seconds after the
last TensorFlow import message. This rules out a permanent initial-import stall;
it does not prove estimator construction, checkpoint restoration or prediction
was reached. More full audits occur between canonical output and prediction.

The concrete cost path is:

- `isolated_backend._verify()` calls `runtime_candidate.assert_frozen()`.
- `assert_frozen()` rebuilds the entire `installed_selection()`.
- `installed_selection()` calls `_inventory()` to hash prefix/model files,
  validates physical trees and external assets, then hashes every retained
  local asset again. The external verifier itself also hashes its rows twice.
- `load_backend`, lazy `_module`, CPU configuration, provider handshake,
  resampling, each FLOAT write and separator construction call `_verify()`.
- Four original selection passes occur in the parent before launch. On the
  successful 48 kHz PJS child path, twenty more full passes occur before the
  call to the publisher's `actual.separate`; its installed-only provider adds
  another full pass before `estimator.predict`.

The exact v2 clone receipt lists 19,147 prefix files totaling 2,256,223,976 bytes.
Its external inventory has 1,126 files; the retained original external manifest
totals 82,357,632 bytes. Twenty-five full selections therefore imply at least
112,811,198,800 logical prefix-byte reads before estimator prediction on that
successful route, plus model/manifest/external reads and physical path checks.
This is a static count, **not measured physical I/O or a measured attribution of
the timeout**. The expensive repeated audit path is a causal hypothesis that
the probe below tests without starting a model.

The reviewed publisher 2.4.2 source creates its estimator lazily during
`Separator.separate`. Both restore routes obtain the patched
`ModelProvider.default()`, and our `InstalledOnlyProvider.get()` only returns
the verified local directory. Its `download()` raises. No checkpoint-network
fallback was found in this selected path. A complete network trace was not
captured, so this is a source-path conclusion rather than a network observation.

## Fixed two-pass measurement

`measure_audits.py` has no configurable roots, versions or limits. It requires
Linux, `-B`, explicit `--run`, and the actual project resource-guard ancestor.
It pins original v2 runtime/model/setup receipts and the unchanged runtime and
external verifier source bytes before loading them. It loads only those two
standard-library helper modules. No NumPy, SciPy, TensorFlow, Spleeter, Torch or
JAX import is permitted; imported module roots are checked throughout.

The two measured calls are exactly:

1. `installed_selection(original_model_root, original_v2_runtime_root)`.
2. `assert_frozen(the_original_returned_selection)`.

Both use the unchanged implementation and full file/hash/tree validation.
`cProfile` records function call counts and self/cumulative times; it does not
replace a verifier, wrap an asset reader or introduce caching. The second call
must reproduce the original selection, and its canonical buffer must remain
unchanged. Small source and receipt identities are checked again afterward.
The probe emits one finite JSON object to the guard-owned stdout; it creates no
files and changes no environment. Exit/outer-guard failure invalidates output.

The fixed command, run by the parent inside the existing serialized
600-second / 3072 MiB guard, is:

```text
.venv/bin/python -B development/spleeter-performance-candidate/measure_audits.py --run
```

Expected evidence is **measured profiled audit cost**, the original selection
digest, exact asset counts, `_file`/`_path`/`_tree`/`installed_selection` call
counts, and time spent in hashing versus filesystem/path work. Profiling adds
overhead. Warm filesystem caches can change the second pass. Cumulative times
overlap and must not be added. Neither the sum nor extrapolation to all call
sites establishes model inference time or proves that the full workflow fits.

## Conditional repair plan and required RED

No performance repair is implemented here. First use the probe to determine
whether full-byte reads, repeated per-file ancestor/path checks, enumeration or
another operation dominates. Keep model inference timing a separate quantity.

A safe candidate can coalesce repeated full audits **within a callback-free
phase** while retaining immutable original expected hashes and path membership.
For example, structural receipt/tree/pointer checks can precede one final
byte-attestation pass, instead of hashing the same prefix twice in that same
call. The original expectation must never be refreshed from current files.

A larger session design may retain one initial full-byte attestation, perform
repeated physical identity checks, and perform a terminal full-byte attestation
after all callbacks. However, physical identity checks are early-change alarms,
**not byte-integrity proof**. That simple design alone cannot replace mandatory
byte checks around arbitrary import/provider/model/writer/resource callbacks:
modified writable code could be consumed before a late terminal check. Preserve
full-byte fences where a callback could alter code/model bytes before their
next use, or establish a separately tested immutable execution snapshot first.
Do not silently treat unchanged size/mtime/inode as unchanged content.

Before implementing any candidate optimization, prepare genuine RED cases for:

- Repeated unchanged verifier calls doing redundant reads inside one phase,
  measured with a counting file boundary and original semantic verification.
- Same-length content changes with restored mtime, inode/path replacement,
  directory/member additions/removals and ancestor redirection.
- Mutations by import/provider/model/writer/resource callbacks, including
  earlier dependency changes before a later dependency is used.
- A callback trying to replace the original selection/hash expectations.
- Terminal writer/observer mutation after earlier checks and original deadline
  expiry during final proof.
- Complete full-source geometry, fixed CPU/pins/band/gain policy and retained
  failed publication; no successful output after any integrity failure.

Use a new reviewed candidate and preserve sealed v2. Actual RED must precede
implementation; unchanged assertions, independent source review and actual
GREEN must precede a single further full-source run. If proof-preserving changes
still cannot fit the existing cap, report that measured constraint rather than
cutting the recording, weakening gates or enlarging the budget.
