# Bounded immutable v3 verifier integration proposal

Status: **design only; no v3 source, tests, environment, seal or model run is
implemented by this packet.** Workspace: `C:\Users\Opera\Projects\DJAI`.
Original v2 and all existing candidate sources/tests remain unchanged.

The next useful implementation gate is connected RED for one explicit verifier
per original selection in each process. A mechanical replacement alone does not
justify another 600-second model run. The complete call map below makes its
remaining cost visible before cloning/sealing a new environment.

## 1. Evidence and exact scope

The earned verifier is `selection_verifier_candidate.py`, 8266 bytes, SHA-256
`964154a842eba4847bc0a08027fd8b0db89db839b9fde40b48d5b0083164eaff`.
Its unchanged 41 tests passed actual cloud GREEN in 3.000 seconds, guard
`2ad8fe179df448edb4ae8a8eae44c847`. These are behavioral tests, not inference.

The actual three-phase lifecycle measurement completed under guard
`2cd8af2407664ef8b46508eb561f6313`, exit zero, source unchanged, 156.095195 seconds,
145.09375 MiB peak. Retained report:
`.runtime/cloud-reports/spleeter-verifier-lifecycle-first-stdout.json`, SHA-256
`6b3a72624f3135ae1123b890be2817fd1fca480f225931f954960b9dd51aae8c`.

| Measured phase, under cProfile | Wall seconds | Original `_file` calls |
|---|---:|---:|
| Original `installed_selection` | 55.834870 | 41696 |
| Genuine candidate constructor baseline | 66.051238 | 41702 |
| One original-byte candidate repeat | 33.187346 | 20286 |

The same 8,358,375-byte original selection with 20,285 local-asset rows remained
unchanged: `c1b2043e9418daeb7d4cb71c2ec61a9a7eb1b7d248d4701fd49189b4475bbdd3`.
The repeat is about 40.6% faster than discovery in this measured lifecycle. The
constructor remains more expensive than discovery. Cumulative function times
overlap, cProfile adds overhead, and later reads benefit from caches. These are
neither unprofiled execution estimates nor proof that inference fits 600 seconds.
The last full asset proof in that measurement is at repeat completion; its
post-stdout checks have the explicitly smaller measurement-only scope.

The earlier authentic v2 PJS run hit the outer deadline at 600.139310 seconds.
It produced the canonical WAV near the deadline and no stems. Its selected code
reaches the model call only after many full audits. This is a concrete overhead
finding; it does not establish that model inference itself succeeds or is fast.

## 2. Successful direct PJS call map

This is static path analysis of the current released code, assuming successful
48-kHz PJS processing, uncached numerical imports within the newly created
backend, all four stem writes, and ordinary successful publication. It is not an
observed inference trace. No exception/retry path is included.

### Child: 33 original `assert_frozen` invocations

| Owner/symbol | Calls on that path | Reason |
|---|---:|---|
| `isolated_entry.run_bound_request` | 2 | Before worker and after final worker return |
| `isolated_worker.work` | 3 | Initial selection; after provider restoration; after saved JSON |
| `isolated_backend.load_backend` direct calls | 2 | Before and after version-reader preflight |
| Backend numerical imports | 3 | New NumPy, TensorFlow and SciPy module verification |
| End of `load_backend` | 1 | Backend verification after import loop |
| `configure_cpu` | 2 | Before/after CPU configuration |
| Installed-provider module import | 1 | Newly loaded publisher provider module |
| Worker's initial `handshake` | 1 | CPU/provider policy check |
| `resample_poly` | 2 | Before/after full-source resampling |
| Canonical `write_float` | 2 | Before/after owned FLOAT writer |
| `Separator` construction | 3 | Handshake; separator module import; post-constructor check |
| Wrapped `separate` | 2 | Before/after model handshake |
| Publisher `InstalledOnlyProvider.get` | 1 | Original checkpoint check at model lookup |
| Four stem `write_float` calls | 8 | Before/after each writer |
| **Total** | **33** | **20 precede `actual.separate`; lookup adds the 21st** |

Sources: `isolated_entry.py:42,86`, `isolated_worker.py:195,318,356`,
`isolated_backend.py:36-45,60-79,104-162,181-208`, and original
`runtime_candidate.py:271-275`.

### Parent: 11 assertions plus initial discovery

`jobs.run_isolated_worker` performs two original assertions (lines 488,498).
Its single existing `run_worker` invokes `verify_authorities` five times on the
successful path: prelaunch, after child exit, after cleanup/before decoration,
after decorated result write, and after final status/resource callbacks
(lines 309,333,398,406,412). `validate_publication` adds two assertions around its
audio observers (runtime lines 321,392). This makes **nine parent supervisor
assertions**. The direct `evaluate_pjs_v2` driver adds two after execution/summary
publication (lines 119,137) and one initial `installed_selection` (line 67).

Thus this path reconstructs the original schema/selection **45 times**:
33 child assertions + 9 supervisor assertions + 2 driver assertions + discovery.
It additionally hashes the selected assets in dependency loops: original
`validate_publication:396`, supervisor `verify_authorities:286-287` once a
derivative closure is present, and driver `evaluate_pjs_v2:117-118,135-136`.
Those costs are separate from the counted `assert_frozen` invocations.

The connected automatic bridge has more independent work: discovery at
`bridge_candidate:170`, `_publication` assertions at 38/149 and several closure
loops, and repeated publication validation through `capture_evaluation_closure`.
The structure diagnostic adds preflight, final writer and post-stdout full
closure checks. Do not apply the direct-PJS count to that longer route.

## 3. Smallest explicit wiring

### Preserved originals

Keep `runtime_candidate.py` and `external_contract.py` byte-identical at their
existing relative names inside the new prefix. The earned verifier deliberately
pins both original files. It continues to use their genuine full schema and
selection reconstruction for its initial baseline.

Do not patch their globals, monkeypatch `assert_frozen`, add a module-global
selection cache, or serialize a claimed previously verified state. Do not make
JSON/request fields select an arbitrary validator callable.

### Child process

The fixed v3 entry constructs one `FrozenSelectionVerifier` against the genuine
original contract after retaining the original request and selection buffer.
It passes that same object out-of-band to the v3 copies of `work`,
`load_backend`, `_Backend` and the installed-only provider. Each existing full
selection check initially calls that object's `assert_frozen(selection)`.
No stage constructs another verifier. A different selection, roots, expected
JSON or helper identity fails; it never refreshes a baseline implicitly.

Proposed signature changes, not implemented code:

```text
v3 entry: verifier = FrozenSelectionVerifier(original_selection, contract=original)
v3 work(job, *, backend_loader, verifier)
v3 load_backend(selection, *, verifier, existing_test_boundaries...)
v3 _Backend(..., verifier)
v3 InstalledOnlyProvider(selection, *, verifier)
```

The provider can be a small subclass of the original provider: override only
`get` to retain the exact `4stems` name guard, call the shared verifier on its
independently copied original selection, and return the original model root.
Inherit the original unconditional `download` refusal. It still replaces the
publisher's same `ModelProvider.default` descriptor for both restore routes and
restores the original descriptor on success/failure. No publisher source changes.

Keep backend package/version/interpreter/prefix/CPU policy, module-file checks,
source geometry, fixed rational resampling, gain policy, readonly array copies,
four predictions, finite FLOAT writes, reconstruction semantics and owned
cleanup unchanged. Include the verifier and any new helper source identities in
the worker's fingerprint and the original sealed prefix inventory.

### Parent process and existing single supervisor

Create one parent verifier for the exact discovered v3 selection. Pass it
out-of-band through the explicit evaluation adapter and the existing supervisor;
the child must independently construct its own genuine baseline. A verifier is
never trusted across process boundaries or copied into a saved request.

The coordinator must retain the reviewed module instance/factory and exact
context object throughout its calls. A proposed private audit handoff must
reject an arbitrary supplied callable, a stale/foreign context and a context for
different canonical selection bytes. Do not infer authority from class-name
strings or a self-declared policy marker. Public/default context-free behavior
continues through the original contract.

For `src/djai/jobs.py`, the eventual minimal seam is its already private
`_isolated` state: retain the bound audit object alongside original selection
bytes and implementation hashes; use it in `verify_authorities` and the two
preflight checks. Keep exactly one existing `Popen`, original caller start time,
remaining allowance, observed PID/birth cleanup, raw-versus-decorated result
identities, resource sampling, final status writer and final pure deadline.
This packet does not modify production or authorize that patch before RED.

`runtime_candidate.validate_publication` calls its own original verifier and
cannot accept the context without editing the pinned original. A bounded new v3
execution helper should therefore adapt just that function with an explicit
verifier argument, retaining its geometry/source/scan/JSON/closure body and
callback ordering. An AST comparison must prove the allowed differences are its
signature, source-helper qualification and those two audit calls. Its full
original dependency loop initially remains. Do not duplicate `installed_selection`
or redesign the schema. `separate_installed` is not on the direct supervisor path;
leave it unchanged and do not enable a second forwarding launcher.

The evaluation bridge uses the same parent verifier in discovery/publication and
closure capture. Its discovery returns an independent copy of the retained
original selection after verification; it does not rebuild and rebase new
expected hashes. The new structure driver is separately owned under
`development/spleeter-structure-v3-wiring-candidate`. Its final callback/stdout
closure still verifies complete original selected bytes and tree membership.

## 4. Count reduction is a separate, constrained test requirement

With no additional coalescing, the direct path becomes one original discovery,
one genuine parent constructor baseline, one genuine child constructor baseline
and **42 full-byte repeats**. Reconstructing a verifier at every backend stage
would make it worse. Merely multiplying the measured phase costs gives roughly
1582 profiled seconds before the extra dependency loops or model work. This is
an illustration of the count problem, not an unprofiled prediction.

The first connected RED must expose both repeated constructor creation and
remaining duplicate calls. Do not represent the mechanical wiring as sufficient
for 600 seconds. Coalescing is allowed only within a proven callback-free phase,
using one final original-byte pass for that phase. Keep distinct full passes
across model/import/version readers, resampling, provider lookup/restoration,
writers, audio scanners, resource callbacks and terminal publication boundaries.
An unchanged timestamp is never byte proof.

In particular, backend `_verify` performs implementation/module `_file` reads
**after** its full audit. Therefore the next audit is not automatically redundant:
a read observer could mutate an earlier selected asset. Any proposed adjacent
audit merge must move all those observers before the phase's final full pass,
then have no arbitrary callback afterward. Give that change its own mutation RED.
Do not merge across imports or claim concurrent filesystem writes cannot occur.

Likewise, the generic dependency loops cannot simply discard selected rows.
An earned future union pass may hash every distinct original selected/dependent
path once, rejecting conflicting identities, while keeping original full tree
and physical before/after checks. That is a new API/semantic gate, not a silent
optimization in this wiring. This design does not implement it.

If the measured remaining call count still consumes the budget, stop short of
another model run and take the smallest separate byte-reader RED. The current
repeat spends 24.33 cumulative seconds in `_file`, 16.40 in `_path`, with roughly
721038 `stat` and 506456 `lstat` calls. A separately earned reader could remove
redundant ancestor work while retaining full file bytes, per-open `fstat`,
before/after physical identities and transient alias rejection. Nothing in this
proposal replaces hashes with metadata or caches file contents.

## 5. Distinct v3 copy, inventory and notices

Use new `.runtime/spleeter-runtime-v3` and `.runtime/spleeter-setup-v3`; refuse
pre-existing destinations, including dangling aliases. The original v2 manifest
is exactly 3,626,548 bytes/SHA
`daebf3f9cfc8579ceeba38e01994f38bc38a6165f022e8a2e5786fd600e8a975`.
It covers 19,147 prefix files and 63 installed package versions. Preserve its
exact buffer in the new setup provenance before replacing any owned clone member.

Adapt the already reviewed v2 clone/inventory flow in new files only. Physically
copy the complete v2 prefix with exclusive writes and source/destination identity
checks; no hardlinks, symlinks, package installs or wheel/model downloads. Replace
only the reviewed v3 worker/backend/entry files and any dispatcher whose bytes
actually change. Add the exact verifier and bounded execution-helper files.
Retain original d50/edbe, all package files, Python executable and publisher
configuration. Keep the old copied manifest solely as an exact provenance file
outside the new prefix; produce a fresh v3 seal after the new file set is final.

The clone receipt needs separate explicit original/replacement/addition maps:
added files have no invented original identity. Exact new inventory count is
19147 plus the actual declared additions; a source file replacement does not
increase it. Do not reuse v2's complete-tree hash or rewrite its receipt.

The inventory producer must derive prefix-specific sysconfig paths from the
original sealed v2 context and verify actual copied Python with `-I -B`.
External base-interpreter/stdlib/native assets are reverified under the existing
declared scope. Original wheel receipts, vendored metadata and loader contexts
remain original authorities; paths inside a context moving from v2 to v3 need
an explicit derived observation, not editing the old expectation. The existing
runtime schema stays `spleeter-isolated-runtime-v1`; runtime_instance and new
manifest/clone/source identities distinguish v3. No format, policy or limit bump.

Model root stays `.runtime/spleeter-4stems-verified`. Keep its exact acquisition
manifest, checkpoint and retained publisher notices unchanged. Preserve all
original package licenses/notices. The fixed publisher `4stems.json` remains
800 bytes/SHA `4d8d79ae8eb14524c4b05b348ce07971149286d702c00a83257ed40cfd55a663`.
No new music, weight or code license is inferred from the integration. Full PJS
source/attribution stays unchanged; expected canonical frames remain 488493.

No actual v3 source/seal hash exists yet. Test fixture hashes and genuine later
cloud identities must remain explicitly different; never fill a future pin with
the v2 value or bless arbitrary current files as the expected new release.

## 6. Required connected RED packet before implementation

Use tiny genuine original runtime/model fixtures and the real entry/worker/
backend/supervisor code in a private candidate copy. Replace only numerical and
process execution boundaries. Preserve all original tests unchanged; copied
compatibility tests retain function/assertion/decorator AST except loader paths.
Count real original `installed_selection` calls and original `_file` reads;
patching the audit itself into a no-op cannot establish performance or safety.

| Group | Independent observable requirement |
|---|---|
| Exact selection lifecycle | One parent context and one independent child context; all child backend/provider paths receive the same child object; equivalent JSON copies work; different selection/root requires rejection, no implicit new baseline |
| Genuine baseline | Forged initial schema/helper/source expectation rejected by original contract; constructor baseline observer mutation fails; callback cannot refresh selection expectations |
| Connected callback corruption | Original runtime/model/external/verifier/worker bytes changed during importer, version reader, CPU callback, resampler, provider get/restore, model or writer cause failure with owned cleanup |
| Boundaries retained | Record expected full-check events across each independent callback phase; demonstrate no stage constructs a second baseline; later separately prove any claimed callback-free coalescing with mutation observers |
| Physical/tree authority | Same-byte inode replacement, linked ancestor, added/missing runtime/model member, stale receipt and changed original selection buffer fail through real route |
| Parent publication | Audio-scanner, cleanup/resource observer, result writer, status writer and final stdout mutations cannot leave accepted complete publication; full selected tree/bytes checked after terminal callbacks |
| Supervisor compatibility | Default v2 route remains genuine; one selected interpreter `Popen`; original timeout includes preflight; cleanup preserves primary error and original/unrelated files |
| Model/DSP contract | Full native frames and exact canonical ceil frames, CPU2, no network/fallback, no independent gain, four finite FLOAT stems, no full-band/quality claim |
| New immutable clone/seal | Unknown addition/replacement or conflicting expected identity fails; original v2 manifest remains byte-identical; copied Python/sysconfig context and new complete file set match; original wheel/notice scope survives |

Test count should follow actual independent cases, not a target number. Run the
new frozen tests against a connected unfixed candidate first and inspect actual
RED, preserving setup failures separately. Only then implement and run unchanged
GREEN. None of those future tests or source patches are created by this design.

After connected GREEN, separately reviewed clone/seal and verified authentic
manifest/pins, the parent may run one fixed full PJS experiment under the same
whole 600 seconds/3072 MiB/256 MiB floor. Include all preflight and final hashes,
no clips/retries/budget resets. Complete technical execution requires verified
cleanup, finite exact-frame artifacts, matching raw/saved authorities and outer
guard success. No acceptance of separation, section labels, Arabic, artistic DJ
quality or second-chorus instructions follows from that experiment alone.

## 7. Inspected source identities

The source inspection performed for this design read files and small hashes;
it did not import them, run tests, clone an environment or invoke numerical code.

| Source | SHA-256 |
|---|---|
| Original runtime contract | `d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef` |
| Original external contract | `edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2` |
| Original isolated worker | `a4fedccc3814cd4cd70c823c22a5135daae95383c8b46a1a3eaed524da403596` |
| Original isolated backend | `43b7ab1a989bd076b27df6187f47182bd6de4a43263ee932946f15c859ab08fd` |
| Original isolated entry | `aad8284b7bbfe1722f8f9ee54e6773c72122034da0138d96d35b00edee02536c` |
| Original isolated main | `5829559f455854d6e3686e7a4707979090afee907d957ac4853dc3548443b660` |
| Production jobs | `039c471d56682e2c0ca1f728546c5ae6582e9b10d792706565669a16e611d2fc` |
| Evaluation bridge | `9d1fcd48c9bb96067b8844b3e573a0270ced4995170467382fca6bf4321cd05a` |
| v2 clone source | `54172eda5df6d0a9edeed662f60e14cb437145e407af853458eebeaca6db4160` |
| v2 inventory producer | `27feda92c436b284933f7e90ab74328e2e0bb0563b1caf9e989b728fef61e7cd` |

File identities establish inspected/on-disk source, not immutable loaded Python
instructions. The actual outer launch must bind the new development packet
before execution. The declared external inventory is not exhaustive OS/loader
closure. Those limitations do not justify dropping the retained file proofs.
