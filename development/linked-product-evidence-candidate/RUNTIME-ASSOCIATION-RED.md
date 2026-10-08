# Runtime association: supplemental RED packet

The released linked metadata helper compares the original artifact model with the referenced selection model, but does not relate their runtime objects. The genuine isolated publication contract requires both. A separately bound selection using the same model and a different runtime therefore reaches the current projection and verification routines without rejection.

This packet adds exactly three tests in test_runtime_association.py. Two tests submit a new, independently bound selection whose model is unchanged and whose one replacement runtime row matches its corresponding new physical selected leaf. They expect a runtime-association ValueError from project_source_view and verify_source_view. The third retains the matching original runtime and must succeed. The original artifact, source and selection bytes are never rewritten. A wrapper calls the genuine same-buffer JSON reader and records its returned references; negative tests require both original artifact and foreign selection to have passed those byte/hash/semantic/physical predicates before the expected rejection. Teardown independently rechecks retained original bytes and the new selection identity.

Static expectation: two missing-association failures and one unchanged control. This is not an observed test result. Only stdlib AST, compile-without-execution and exact file hashing ran locally. No target import, pytest, numerical model, environment, cloud or production work occurred.

The existing 23 tests, harness, helper, consumers and GREEN-FREEZE.json remain byte-identical. The supplemental JSON binds the current original epoch and all files needed by this narrow regression. Parent owns the combined 26-case actual RED and any later implementation authorization.

Command, under the existing 600-second / 3072-MiB sampled outer guard with the genuine metadata opt-in:

    DJAI_LINKED_GENUINE_METADATA=1 PYTHONPATH=src .venv/bin/python -B -m pytest --import-mode=importlib -q development/linked-product-evidence-candidate/test_graph_contract.py development/linked-product-evidence-candidate/test_connected_consumers.py development/linked-product-evidence-candidate/test_runtime_association.py --junitxml=.runtime/cloud-reports/linked-product-runtime-association-red.xml

This test does not establish authentic producer execution, installed-tree membership, model quality, audio-header correctness, whole-set timing or default product promotion.
