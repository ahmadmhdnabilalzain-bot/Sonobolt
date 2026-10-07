# Genuine script main RED

The backend/entry26 actual GREEN was inspected by the parent:26pass, zero
fail/error/skip,2.164s, guard8d90f540fbc3464cacc2db58bcf54375. Receipt:
.runtime/cloud-reports/spleeter-backend-entry-green-first.xml.
That gate exercises backend and bound-entry functions. It does not execute the
worker script's __main__ route, so it cannot justify activating that route alone.

New isolated_main.py remains an explicit main() stub and new test_isolated_main
has12 cases: explicit/default argv,9 invalid/duplicate/control variants, and
actual worker script __main__ via runpy. The last case copies the real frozen
worker/runtime/external source bytes to a private test directory and substitutes
only the dispatcher with an explicit argv recorder. It executes no subprocess,
numerical model or bound-entry inference, but fails if the genuine worker script
never delegates. The real dispatcher tests preserve the bound-entry default
function route and exact original SHA/path arguments independently.

Worker53d6d213 remains unchanged until the parent observes actual RED. Backend
and entry sources remain43b7ab1a/aad8284b; their26 test bodies remain unchanged.
After RED, reviewed activation should load the sibling dispatcher by fixed
file path and call main only when __name__ == '__main__'. Library import stays
inactive. All main/entry/backend/worker/runtime/external helpers must be frozen
in the selected prefix manifest. The existing supervisor command supplies -I
and -B, original request SHA, and exactly the approved script path.

Actual combined35-case gate had23direct-supervisor passes and12 intended main
failures, zero errors/skips,4.061s; guard4b25dd00ac0248f1aeabf4cf11860596.
The11 dispatcher cases raised NotImplementedError, and the genuine worker main
case proved the old script never delegated. Receipt:
.runtime/cloud-reports/direct-supervisor-green-main-red.xml.

After that RED, main validates exactly three strings in the approved order,
requires a lowercase64-character SHA, and calls the bound entry once. Worker
only adds an __name__ == '__main__' sibling dispatcher load/call. Its original
entire source is retained at frozen-original-isolated_worker.py with SHA
53d6d213adc371d3d5a663be3b3660864c3678719a0571101ffd5eee59af80c0.
All worker function bodies remain unchanged; library import stays inactive.
The12 test file remains44a1e6c7465751f18c8ebe89c7557d7e8c1efcbd17d6bd15edbdd70cebb37e87.
No local tests, script invocation, model imports or environment changes ran.
Static AST parsing/preservation comparison is the sole executable check here.
