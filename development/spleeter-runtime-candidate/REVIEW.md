# Isolated Spleeter runtime boundary — implemented candidate after actual RED

Scope: new candidate files only. Nothing here installs a package/model, imports
TensorFlow/NumPy/Spleeter, constructs a graph, launches a process or changes the
production selection. Operational contract functions were implemented only after
the actual frozen RED gate. Tests use synthetic checkpoint/runtime/audio
boundary bytes; the retained publisher provenance is copied read-only from the
separate acquisition candidate. They do not prove authentic runtime execution.

## Existing implementation reused

- `src/djai/separation.py:9` accepts HDemucs/HTDemucs only. Add an explicit
  installed Spleeter option after its experiment closes; keep existing defaults.
- `src/djai/jobs.py:184` owns approved worker execution, typed fatal failures,
  frozen original source/code/request/result/status identities, sampled tree RSS,
  memory floor/deadline and bounded cleanup of remembered PID/birth identities.
  Add exactly one approved `djai.spleeter_worker` wrapper/result pair. Avoid a
  second supervisor. Its observed-tree contract excludes unobserved descendants;
  introducing an interpreter child does not establish Windows Job Object safety.
- The primary wrapper uses stdlib JSON plus the existing canonical decode/audio
  validation route. It invokes the frozen **absolute isolated interpreter and
  reviewed worker script** with argv, never shell text; decoder and interpreter
  descendants remain under the existing outer supervisor. No graph is passed
  through JSON. TensorFlow and NumPy<2 exist only in the isolated interpreter.
- `LocalAdapters.discover/_local_assets/_execute_worker` in
  `src/djai/automatic_analysis.py` currently fixes the stems registry to HDemucs.
  A later explicit selection supplies the exact manifest plus runtime assets;
  the installed-only option is not an automatic quality promotion or fallback
  download. One existing `SharedJobBudget` supplies the remaining allowance;
  respect remaining tracks and render reserve. Do not reset the 600s window.
- `source_activity.analyze_source_activity` already consumes four named aligned
  stems. Its required `model.sha256` can represent the verified official archive;
  individual checkpoint members and configuration retain separate identities.
  Result format remains compatible with the existing separation JSON.
- `capture_dependency_closure` currently binds original worker JSON/journal and
  selected model assets, but does **not** bind canonical/stem WAV bytes or a
  separate interpreter tree. Extend that existing closure with the validated
  canonical/stem files, external worker/configuration, interpreter, environment
  receipt and complete reviewed package/native-library inventory. Verify it at
  current core/parent final publication seams. Do not add a parallel cache.

## Proposed internal receipts

`install-manifest.json` is the other agent's acquisition receipt, retaining exact
official archive identity, flat checkpoint members (optional `model.meta` retained
as data), checkpoint pointer bound to `model`, and publisher notices. Missing
receipts mean unavailable; a receipt that exists with missing/corrupt assets fails
closed. Runtime discovery never calls the network or the publisher provider.

`runtime-manifest.json` is new, explicitly proposed, not an existing installed
environment: schema `spleeter-isolated-runtime-v1`; CPU, Python 3.11,
Spleeter2.4.2/TensorFlow2.12.1/compatible NumPy1.x and publisher-compatible package
closure; relative interpreter/worker/configuration paths; exact file-byte/SHA
inventory. An `inventory_complete` claim alone cannot demonstrate completeness:
the installer must enumerate the immutable prefix independently, record linked
base interpreter and executable/native dependencies outside it, compare loaded
runtime identity/version inventory during the real run and prohibit silent
inventory additions. Disable bytecode writes (`-B`, `PYTHONDONTWRITEBYTECODE`) and
keep model/runtime roots immutable. OS libraries remain explicitly scoped.

The selection's `local_assets` includes both receipt files and every checkpoint,
notice and runtime member. Paths must be absolute resolved regular files without
links/reparse aliases; inventory is exact and hashes are rechecked after model
restoration/audio observers. JSON is bounded at read time, not merely by stat.

`separate_installed` uses an injected existing supervisor only as a test seam.
Production must bind `jobs.run_worker` and the approved module before any model
launch. A caller-supplied function is not evidence of hard supervision.

## Publisher interface findings

The [publisher separator](https://github.com/deezer/spleeter/blob/master/spleeter/separator.py)
uses `ModelProvider.default()` in both estimator construction and direct session
restoration. It can create a multiprocessing export pool. The reviewed worker
must install an offline provider for both restore paths, choose
`multiprocess=False`, CPU/two threads and `MWF=False`, and build the graph from
reviewed installed code. Never execute/import the checkpoint's `model.meta`.

The [publisher provider](https://github.com/deezer/spleeter/blob/master/spleeter/model/provider/__init__.py)
can download missing models. Merely setting `MODEL_PATH` or network-related
environment variables does not prove offline behavior. Candidate provider `get`
checks the exact frozen directory; `download` always rejects. These primary
master source observations must be reconciled against the exact installed2.4.2
package before the first real execution; attempted v2.4.2 tag URLs returned404,
so no pinned-tag source identity is claimed.

The [publisher four-stem configuration](https://github.com/deezer/spleeter/blob/master/spleeter/resources/4stems.json)
specifies stereo44100Hz, frame4096, hop1024, F1024 and zero mask extension.
The chosen finite band reaches approximately11025Hz. Output geometry is full
44100Hz; that does not mean full-band content has been reconstructed. The upper
band remains unknown. No residual is silently assigned to a named instrument.

## RED scope and real acceptance

The new test file specifies **39 cases**: installed-only availability/import
boundary; exact checkpoint/notice/runtime inventory; corruption/missing files,
pointer escape and JSON cap; provider no transport; existing supervisor called
once with remaining allowance and typed failure unchanged; four named aligned
finite FLOAT output geometry; model-band uncertainty; runtime/source/output/JSON
changes inside the audio observer rejected after observation. Mock scans are
explicit; these checks do not establish audible separation quality.

First real technical acceptance is the existing unchanged licensed PJS100 full
recording SHA `55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa`,
1599172B/531692native48kHz mono PCM24 frames. Preserve the original rights and
reference provenance in `../optional-adapter-evaluation/REAL-LYRIC-REFERENCE.md`.
Capture the actual decoded canonical frame count rather than assuming a rounded
duration. Under one <=600s, <=3072MiB allowance, the existing floor/launch guard
and isolated CPU runtime, independently stream-scan all four outputs, exact
frames, finite stereo, hashes/peaks and audio-sum relative RMS. Record the
nonzero residual including model-band loss without an after-the-fact tolerance.
The original has no reference stems: technical completion is not source
accuracy, perfect instrument identity or professional mix acceptance. Automatic
registry/plan selection stays unchanged until this separate receipt is reviewed.

## Actual RED and repair release

Parent receipt `.runtime/cloud-reports/spleeter-review-and-runtime-red.xml`,
guard`1e359c1ef5dd4686ba16420ecd199c5c`, confirms **all39 runtime cases failed**
against the six explicit stubs. Combined acquisition/runtime gate:97cases,
48failures/49passes/zero errors or skips/.856s. Runtime test source remains
SHA`5d471296a5e952cf8ab91ccc20cfbe65d76664e6d8f11af470bf9e0941327fbd`.

Authorized candidate-only repair supplies standard-library installed-selection,
physical inventory/hash checks, exact local provider without transport,
one existing-supervisor call preserving caller resource allowance and fatal
class identity, and output geometry/observer/final-authority closure validation.
Receipt JSON uses bounded actual reads and finite serialization; paths reject
links/reparse aliases; inventory rejects extra members. The runtime policy admits
NumPy1.22.0 through1.24.3 for the proposed TensorFlow2.12.1 closure.

This implements **contracts**, not TensorFlow inference, an isolated worker,
environment creation, package resolution or production worker approval. The
injected scanner is not an independent real-audio acceptance receipt; no quality
metric is fabricated or inferred from metadata. Reconstruction residual remains
the worker diagnostic and must be independently recomputed in the real protocol.
`inventory_complete` remains a runtime-installer claim until independent physical
package/base-interpreter inventory and actual runtime handshake are supplied.

Actual repaired combined gate: **97cases/97pass/zero fail/error/skip,1.510s**,
guard`88e860ca6baf4ef48d88d3cc9d1c0029`, independently parsed local receipt
`.runtime/cloud-reports/spleeter-acquisition-runtime-green.xml`. Existing39runtime
test source is unchanged. This closes the mocked candidate contracts only;
production remains unintegrated and actual inference/resource/audio-sum gates
remain open. See `ISOLATED-WORKER-DESIGN.md` for new26case source-complete worker
RED and pinned2.4.2 wheel source inspection. No local runtime has been launched.
