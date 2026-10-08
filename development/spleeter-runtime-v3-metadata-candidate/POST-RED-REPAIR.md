# Earned metadata clone release repair

The parent ran the unchanged 35-case packet in the guarded cloud environment.
The original JUnit record reports **35 tests, five failures, 30 passes, zero
errors and zero skips, 3.039 seconds**. The five failures are precisely the three
new-pair clone/seal assertions and two post-receipt assertions requiring that
new pair. There were no fixture collection or setup errors.

Evidence:

- `.runtime/cloud-reports/spleeter-metadata-clone-red.xml`, SHA-256
  `15aab6f9d7f87f3c7d4c468245e447ec439787f247d958ac09a505cbc7876745`.
- `.runtime/cloud-reports/spleeter-metadata-clone-red-guard.json`, SHA-256
  `cd2827b3eba4a1e4b77086335b7d35c2ffb9926654e42ff1fbf00cbb1b9f42a5`.
- Guard `8aa9c3885ade4975b1791908ec03de5f`: failed with child return code 1;
  4.018061413 seconds, peak process tree 49.0859375 MiB. This was an intended
  test RED, not a model execution.

The helper owner's prior connected gate separately passed all 29 cases with
the explicit backend `754be056` and verifier `0b365a3e` pair. The new clone
coordinator now changes only three top-level assignments:

1. `HELPER_SOURCE` points to the earned optimized connected runtime directory.
2. The backend replacement row pins 17,246 bytes / SHA-256
   `754be056dc367ff52932d9382eabe5a7fba3b85c89647dee9fa983c988531d5d`.
3. The verifier addition row pins 15,507 bytes / SHA-256
   `0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3`.

`clone_candidate.py` is now **25,219 bytes**, SHA-256
`d1b8b4973d9200de8bcc0b8b3252318991a388bf0e0d81f3d503a3494a382317`.
AST comparison against the preserved 25,222-byte `62297479` original confirms
that every function and every other statement is unchanged. Raw replacements
retain the original line endings. All three test files remain byte-identical
to the RED freeze. No original v3 or v2 candidate was modified.

## Parent-controlled next operations

First repeat the unchanged 35 cases under the existing resource guard. After
that actual GREEN, the exact clone command from the Codespace project root is:

```text
.venv/bin/python -B scripts/run_guarded_check.py -- .venv/bin/python -B development/spleeter-runtime-v3-metadata-candidate/clone_candidate.py --run
```

This uses the existing 600-second / 3,072-MiB outer guard and the coordinator's
unchanged 480-second internal copy deadline. It exclusively creates
`.runtime/spleeter-runtime-v3` and `.runtime/spleeter-setup-v3`. Existing roots
cause failure; they are not adopted or deleted. The original v2 prefix,
manifest and explicit external assets remain original authorities.

The resulting complete clone receipt proves exact copied bytes and ownership
only. `validate_clone_for_seal()` can verify that receipt and derive the expected
new prefix map. It deliberately rejects an already-present runtime manifest.
No accepted v3 manifest hash exists yet.

An actual seal still needs a separately frozen v3 adaptation of the reviewed
v2 inventory entrypoint: v3 prefix/setup paths, this exact coordinator pin,
the original v2 manifest pin, and the exact three replacement plus one addition
release rows. Original wheel receipts, packages, configuration, external-file
roles, loader context and read-only native dependency checks must be retained.
The inventory entrypoint must run from its documented `.runtime` location
because its root calculation uses that layout. A runnable seal command cannot
be declared ready before that entrypoint is reviewed and frozen. Its eventual
shape is the existing guard invoking the staged v3 inventory script; this
packet does not implement or launch that inventory.

No actual clone, seal, interpreter execution or model inference has run from
this packet. The measured metadata audit speed does not establish that the
complete supervised PJS route fits its whole 600-second allowance.
