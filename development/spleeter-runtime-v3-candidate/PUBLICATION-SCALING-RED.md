# Separate causal RED: publication failure and authority parse count

Status: **repair frozen after actual3RED; combined26GREEN pending**. Actual
receipt shows3 failures, zero errors/skips,0.866 seconds. Guard
`03b6c665f5ab45bfb2cead81faa9360f` failed exit1, elapsed1.808978 seconds,
peak47.83594 MiB. Both failed writers left complete receipts; the scale case
observed87 full-authority parses. Released0c30c012 source is preserved exactly
as `frozen-before-publication-scaling-clone_candidate.py`. Original23 and new3
test bytes remain unchanged.

`test_publication_and_parse_scaling.py`4351 bytes,
SHA `e6b3c282c03d152dfaf21795c795698b354a77b1f407df614ceec089abbd3100`.
It loads the original fixture explicitly by file path, so importlib-mode pytest
does not rely on a bare helper import. All copy/hash/tree/publication operations
remain genuine stdlib behavior; no runtime/model import or process is launched.

Two cases call original `save_new`, prove the complete JSON was physically
created, then raise before its owner tuple returns to the clone coordinator.
They require the original exception, no advertised complete receipt and
unchanged original v2. One also makes failure-journal writing raise, proving
cleanup must be independent of journaling. The partial owned v3 tree is retained.

The scale case adds64 tiny real files to the explicit fixture prefix and updates
its bounded fixture manifest/count. It first requires a correct complete clone,
exact expected file map, final copied content and unchanged original. A JSON
observer then requires at most12 full-authority parses in the route, independent
of the number of copied files. The observer does not parse an additional buffer
or alter returned objects. Per-file independent small expected dictionaries are
compatible with this bound; repeatedly parsing the full original/expected/tree
authority in a file-count-sized loop is not. The test does not claim a measured
480s clone fit or weaken any full-byte checkpoint.

Parent command under the existing fixed resource guard:

```text
.venv/bin/python -B -m pytest -q --import-mode=importlib development/spleeter-runtime-v3-candidate/test_publication_and_parse_scaling.py --junitxml=.runtime/cloud-reports/spleeter-v3-publication-scaling-red.xml
```

The earned repair records a receipt's original inode immediately after
exclusive creation, before write/flush/hash callbacks can fail. Failure cleanup
checks only that created inode and its original owned ancestors; it does not
adopt a returned filename, read incomplete content, depend on journal success
or create a new work allowance. A replaced file is refused. The short cleanup
remains available after the normal copy deadline; filesystem cleanup failures
remain secondary notes and never mask the primary error.

The copy loop parses its private authority once and passes a new small row
dictionary to each observer. Full-buffer parsing remains only at a finite
number of original/final audit boundaries. Full byte/tree proof is unchanged.
The sole changed original primitive is `save_new`, whose creation tracking is
earned by this RED; the other11 original primitive bodies remain identical.
No480s authentic clone-fit claim follows from tiny tests.

The separate upcoming
descriptor-reader verifier optimization changes another release source and
will require its own declared pin tests; current964154 remains this packet's
earned baseline, not a claim about a future optimized v3 runtime.
