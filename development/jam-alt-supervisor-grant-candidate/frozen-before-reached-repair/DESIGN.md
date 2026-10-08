# Original supervisor start authority: connected RED design

## Minimum route

The production guarded-check main currently captures `started = time.monotonic()` immediately before Popen and enforces its original 600-second process deadline. It does not export that original start to the child. A fresh child-owned 600-second context would reset allowance after process creation/imports. This candidate preserves the production script byte-for-byte in original-run_guarded_check.py and adds one fixed candidate-only launcher mode to a copy of its real main. Generic commands retain the original main body.

In fixed mode the parent captures its existing start at the same location, before one Popen, and publishes a bounded original private launch envelope in its exclusively created guarded folder. It then launches only the original selected interpreter plus the physical child entry with `--grant PATH --sha256 SHA`. The child must use **genuine ExecutionContext.from_launch**, preserving launch_schema_version1.0, policy supervised-automatic-mix-v1, all original source/runtime/archive predicates, live parent PID/birth, remembered descendant resource guard and absolute deadline. No secondary Popen, context type, memory policy or new 600 seconds is introduced.

The existing launch shape fits the fixed pair: `paths` contains exactly the two source originals; duration_seconds60; instructionsNone; output_root is the grant parent's fresh worker directory. Execution retains started_monotonic, deadline_monotonic=start+600, memory_mib3072, available_floor_mib256, worker_root, supervisor PID/birth, source_identities and original implementation inventory/archives/runtime identities exactly as the current public private-worker contract. Parent must freeze those authorities before grant/publication/child callbacks, not bless changed bytes afterward.

An extra `jam_supervisor` section binds policy_version jam-alt-original-supervisor-grant-v1, physical project root, original primary source_hashes and the **base** fixed command `[interpreter, child_entry]`. The full actual argv adds grant path and digest; the base avoids a self-referential JSON digest. The section is a supplemental fixed-route predicate, not a replacement for native ExecutionContext validation. The parent retains original grant reference through return and terminal publication. Child metadata references/parent journal cannot be reissued by a caller to change its original source/command/deadline epoch.

## Before implementation

prepare_launch_grant, consume_grant and run_child are intentionally unimplemented. The copied main reaches its new stub before its one Popen. This is an initial RED packet; missing-stub failures are not proof of correct negative guards. No local target import or test occurred.

The child adapter's default operation must lazy-load only the independently earned source-pinned authentic launcher after typed grant/physical/code admission. Launcher --run currently remains an owner-controlled stub and deferred publisher/terminal gates remain separate. This packet does not activate them or claim an authentic model run. The optional operation parameter is an explicit internal test boundary, never serialized user code or a public plugin certificate.

## Fourteen causal cases

Tests invoke the real copied supervisor **main** and original filesystem journal/source hashing, then an explicit fake Popen that calls the real child adapter boundary. They do not merely call JSON helpers. Its operation checks a genuine ExecutionContext and original deadline, then the genuine context guard. To exercise time already consumed while staying in the correct monotonic domain, the parent clock facade presents a start sixty seconds earlier than the actual child clock; remaining allowance must be at most540 seconds, with no reset. PID/process observations, runtime executable identities and expensive launcher execution are explicit tiny boundaries.

- Original generic command and mutually exclusive fixed-mode command rejection are two preservation controls.
- Same original start/deadline, one launch, consumed allowance and original source hash correspondence are connected positive requirements.
- Coherently reissued deadline/future start/resource/issuer mutations must fail in child admission before the operation.
- Original source bytes, grant hardlink alias, foreign base command and output escape must fail before delegation.

The fixture creates actual physical opaque source/runtime files and source archives. It temporarily points genuine audio.ROOT metadata to its tiny source inventory; genuine from_launch/verify_dependencies functions and byte checks remain unchanged. It creates no actual subprocess, decoder or model. Kernel containment, executable ABI, authentic source timing/rights, cold fit and music quality remain unqualified. Existing sampled PID ownership limitations of the outer script are retained, not claimed fixed.

## Gate

Predicted static count14: twelve missing-feature failures and two controls. Only parent actual RED may authorize implementation. Proposed command:

```sh
PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/jam-alt-supervisor-grant-candidate/test_supervisor_child_grant.py
```

No production, other-owner launcher/publisher sources, resource caps, models, media, Git or cloud execution were modified. Original files are copied data; local verification is standard-library AST/hash only.
