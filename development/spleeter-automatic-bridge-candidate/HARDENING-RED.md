# Separate closure hardening RED packet

Parent's actual first bridge GREEN: **22 passed, zero failures/errors/skips,
5.463 seconds**, guard `4eea6a27852e404eb4f035bfb6925215`.
This verifies the original connected synthetic scope, not actual inference.

Candidate source stays byte-identical at
`5200da366e91e8aad17498796df7807409e31a5ac1495eca28440f92e06603a0`.
Original22 tests stay byte-identical at
`a696f2758091e3343cf27d927437d546a481f16d1db0877324710d4856184d7a`.

New `test_bridge_closure_hardening.py`: **4 parametrized cases**, source SHA-256
`705c4ddad79b68d71a34fd53e81a45534fba988cb7b35e34c49361580782c2f8`.
Source syntax checked by AST only; no local import or pytest.

- Two cases remove/null the attached `analysis.sources` while leaving the actual
  completed stems/section receipts intact. They rebind saved map JSON, physical
  SHA and semantic SHA, then demonstrate the **genuine existing generic closure**
  still validates. The evaluation closure must reject the completed isolated
  branch's missing attached evidence. This isolates the early-return downgrade.
- Two cases append a physically valid but unselected extra dependency outside
  the owned job or inside it without any allowed original-source/model/output
  role. The explicit synthetic supervisor boundary publishes that exact result
  and updates its terminal result SHA. Source, selection, request and four stem
  references remain intact. The adapter must reject the path before fusion/map
  return; this isolates the current subset-only dependency allowlist.

Both test families first run a valid complete route and genuine closure control.
Fixtures reuse the unchanged original22 harness through an explicit path loader,
compatible with importlib pytest mode. No production/function monkeypatch beyond
the existing declared supervisor boundary is introduced.

Parent's serialized guarded remote command:

```text
python -m pytest -q --import-mode=importlib development/spleeter-automatic-bridge-candidate/test_bridge_closure_hardening.py --junitxml=.runtime/cloud-reports/spleeter-automatic-bridge-hardening-red.xml
```

Keep source unmodified until actual RED. After reproduction, the smallest proposed
repair is requiring the completed isolated row's exact attached object before
capture can return, and equality to the reviewed source/selected-asset/five-audio
dependency set rather than subset membership. Original request/status/code paths
remain separately validated and captured; do not silently drop extra paths.

## Actual RED and released repair

Parent inspected actual **4 failures, zero errors/skips, 3.025 seconds**, guard
`695a19362ffa4731b8e3e21b68cabf53`,
`.runtime/cloud-reports/spleeter-automatic-bridge-hardening-red.xml`.
Original GREEN source is now preserved byte-identically as
`frozen-green-bridge_candidate.py` at SHA `5200da366e91e8aad17498796df7807409e31a5ac1495eca28440f92e06603a0`.

The authorized repair only changes two decisions: a completed stems receipt
requires attached sources before closure can return, and isolated derivative
references must equal the exact original-source + selected-asset + canonical/
four-stem set. Request/status/implementation identities remain separately bound.
Extra paths are rejected, not omitted. Missing/deferred stems still return the
valid generic partial closure.

Repaired `bridge_candidate.py`: **15,501 bytes**, SHA-256
`9d1fcd48c9bb96067b8844b3e573a0270ced4995170467382fca6bf4321cd05a`.
Original22 and new4 test files remain byte-identical. AST/hash checks only;
combined26 actual GREEN remains pending. No production/default/model changes or
local/runtime/cloud launches were performed.
