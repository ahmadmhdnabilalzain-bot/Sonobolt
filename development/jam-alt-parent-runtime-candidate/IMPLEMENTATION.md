# Parent interpreter alias repair

Actual cloud RED `dfcbb108f49f4b8190cb5e4860ffb5f9`: seven cases, four intended failures and three controls, zero errors/skips; JUnit 0.356 s. Outer guard failed with exit 1 in 1.406560199 s, peak 59.4921875 MiB. The real stdlib prefix probe observed the physical base interpreter instead of the existing primary venv. Three changes to the original toy alias after capture were admitted before Popen.

## Minimal new-candidate delta

The original 14,313-byte supervisor remains byte-identical in `frozen-original-supervisor_candidate.py`. All seven test bodies and their source are unchanged. Existing source archives, four physical runtime identities, one Popen, sampled process supervision, original start plus 600-second deadline, 3072 MiB limit, 256 MiB floor and 2 MiB native grant budget remain.

`_interpreter_launch` captures the process-observed absolute executable spelling separately from its resolved physical target. It binds the alias lstat including inode/mode/link count/timestamps, literal symbolic-link payload, physical target bytes/full SHA and physical ancestor identities. It rejects reparse points, nonregular targets, linked parents and changed observations. Windows pythonw-to-python selection happens on the original spelling before resolution, as in the public controller.

`implementation.python_path` and its hash still identify the physical target. The supplementary `jam_supervisor.interpreter_launch` record retains `path`, `resolved_path`, `sha256`, `size`, `physical`, `link_target`, `target_physical` and `ancestors`. The launch command uses `interpreter_launch.path`. The same original binding is checked during preparation, immediately before the single Popen, and after return. A missing or replaced original alias fails before launch; a changed physical target remains subject to the existing whole-byte authority checks.

The RUNTIME_PATHS fixture seam continues to use its explicitly selected python path; authentic None uses the observed current primary interpreter plus the original public ffmpeg/ffprobe locator. No caller-serialized runtime choice or new environment is introduced.

## Child coordination and scope

The separate child-default owner must earn matching admission: command spelling equals `interpreter_launch.path`, and alias/link/ancestor/target identities match the original record and native `implementation.python_path`/SHA. The old grant folder and its child remain frozen. This parent-only packet does not activate that child or claim full diagnostic execution, dependency ABI, model quality, cold fit, or kernel process containment. The bounded real process in one test imports only stdlib sys/json to observe the selected primary interpreter's existing prefix; other process/runtime boundaries are explicit toy fixtures.

Only source AST parsing and file/receipt hashing ran locally. Actual unchanged-seven GREEN is pending parent execution. Command: `PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/jam-alt-parent-runtime-candidate/test_parent_runtime.py`.
