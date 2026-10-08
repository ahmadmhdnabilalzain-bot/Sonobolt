# Third verified metadata-duplicate cleanup

The parent executed this cleanup after exact private GitHub publication
`a9e0acee9d25063980b5e9ba89d195d6e3c88641`. The original allowlist binds67
individual files to committed preserved cloud-evidence counterparts, with **zero
directory allowance** and23 separately retained original authorities.

Actual root-executed result: **complete_verified**, **67 files removed**,
**22,169,918 logical bytes**, **zero directories removed**, no reported error.
Preflight completed before deletion. Original postflight checked all67 removed
paths absent, preserved counterparts exact and all23 retained authorities
unchanged. This preservation pass independently checked the67 absences and exact
counterpart byte counts/SHA-256, plus original receipt/allowlist binding. It did
not replay the validator or removal script, launch cleanup, or independently
observe the historical process/open-handle state.

This follows a publication correction:27 already-preserved metadata files in the
416-record registry were globally ignored and omitted from d6. The parent
force-added only those exact metadata paths, verified all416 registry counterparts
in a9's index, and then executed the fixed cleanup. No removal of those27
occurred while the old publication lacked them.

The three parent-executed verified cleanups together removed **928 files /
201,283,722 logical bytes**, about192MiB. Physical disk-free change was not
measured. Unlisted models, input/benchmark audio, outputs, environments, source,
protected authorities and dirty work are outside the deletion scope.

## Exact retained evidence

[RECEIPTS.json](RECEIPTS.json) binds seven byte-exact originals:

- [Fixed allowlist](read-only-cleanup-a9e0ace.json).
- [23-authority snapshot](posta9-retained-snapshot.json).
- [Read-only validator](validate_posta9_cleanup.py).
- [Native PowerShell remover](remove_posta9_duplicates.ps1).
- [Original preflight](posta9-cleanup-preflight.json).
- [Actual deletion result](posta9-cleanup-result.json).
- [Original postflight](posta9-cleanup-postflight.json).

These scripts are historical evidence. Their target duplicates are now absent;
they are not current instructions to repeat the cleanup. Exact copies preserve
original UTF-8/BOM/newline bytes. The validator was parsed/compiled statically
only by the preservation agent; no runtime/import/deletion was performed.
