# Original manifest buffer bound regression

Independent review found an unbounded parsing read in the unexecuted v2 clone:
the original file is first hashed, then `Path.read_bytes()` reads it again. If
the physical file grows between those steps, length/SHA validation happens after
an unrestricted allocation. The surrounding process guard does not excuse that
avoidable source boundary defect.

The original clone source remains frozen at SHA
`b738f174b364f0c92ff467c892d8a51cfc682f9fbe05ebf8c4c577bd32d904e2`.
The new four-case packet invokes its real `main` and genuine initial identity
routine with a tiny actual physical manifest and explicit fixture paths. Only
after the genuine size/SHA check returns does a callback grow or change that
file. An observer records actual parsing/recheck stream read sizes. The file
grows by only 128 KiB; the test does not allocate huge buffers or copy a runtime.

Negative cases require late growth and same-size changes to remain rejected
without an unrestricted read. A reader may reject a changed stat/size before
reading; otherwise the first parsing buffer read must be bounded by the exact
original expected size plus one sentinel byte. The positive unchanged-buffer
control advances to the genuine next inventory-count gate, with no destination
creation. The wrong-initial-SHA control fails before parsing. Those controls
prove the harness reaches the intended real boundary; they do not claim a full
19,147-file clone has run.

## Observed RED and minimal repair

The actual guarded cloud run collected four cases: two failed and two passed,
with zero errors/skips in 0.073 seconds. Guard identity:
`eaf079d59e5a4f3d9dd62bed50f9bffc`. Both late-growth and same-size mutation
cases exposed the unbounded read; the positive and initial-invalid controls passed.

The authorized repair opens the original physical manifest and reads at most the
original expected byte count plus one sentinel byte. It validates length and
SHA-256 on that same buffer, rechecks the original file identity, and parses the
validated buffer. No separate unrestricted parse read or changed deadline exists.

The repaired clone is SHA-256
`54172eda5df6d0a9edeed662f60e14cb437145e407af853458eebeaca6db4160`.
The v2 setup source now pins that clone and is SHA-256
`27feda92c436b284933f7e90ab74328e2e0bb0563b1caf9e989b728fef61e7cd`.
The exact original clone remains in `frozen-original-clone_spleeter_runtime_v2.py`;
the exact previous setup (`359cc334...`) remains in
`frozen-before-clone-buffer-prepare_spleeter_runtime_inventory_v2.py`.
All four test bytes remain unchanged (`427fde439...`), as does the original v1 setup.

Local verification was AST/compile-only, exact-original SHA checks and a clean
scoped `git diff --check`. Independent review cleared the repair; the actual unchanged repeat passed all
four cases with zero failures/errors/skips in 0.048 seconds. Parent-reported guard
is `f6d6682f946e451abe8d180ece026ff3`; its exact guard JSON is pending retrieval. The parent has launched the actual bounded v2 clone; no completed runtime clone,
v2 seal or model inference is claimed. No agent-run copy,
installer, download or local test execution occurred.
