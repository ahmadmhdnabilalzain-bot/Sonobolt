# Exact native-clock staging cleanup executor

This new packet targets only the **126 regular staging duplicates, 831,941 logical bytes**, declared by the immutable AUDIT.json and ALLOWLIST.json. The five permitted staging roots are fixed in both scripts. Each file is preserved identically in the working development archive, index and published commit `79a8b83dff5e92d6da90cec303467b92c8643bc4`. There are zero directory-removal targets. The previous preparation freeze and all original audit files remain unchanged.

## Parent execution

The parent reviews EXECUTION-FREEZE.json and the scripts before execution. Run from `C:\Users\Opera\Projects\DJAI` in native PowerShell:

```powershell
# Fresh full preflight only; no deletion.
& .\.runtime\cleanup-post79a8b83-preparation\execute_cleanup.ps1

# Parent-authorized actual execution performs its own NEW preflight first.
& .\.runtime\cleanup-post79a8b83-preparation\execute_cleanup.ps1 -Execute
```

Neither command has been run by the preparing agent. Each invocation creates a fresh GUID-named preflight/result; an execution also creates a fresh ledger. No old cleanup snapshot is accepted as the script's newly created execution authority.

## Checks and ordering

- Preflight pins the audit and allowlist, verifies the local HEAD, origin/main, exact origin URL, live `git ls-remote` and GitHub commit API against the fixed published commit. It checks every original full SHA/size/physical stamp, one-link regular-file status and nonlinked ancestors, exact five-folder file membership, archive bytes in the working tree/index/HEAD, and that originals are untracked. It repeats the active src/scripts/tests/current-pilot textual-reference scan.
- It binds original directory device/inode identities (directory modification times legitimately change during file removal), **43 current pilot/production authorities, eight older diagnostic/acquisition metadata authorities, and five retained archive notes**. These 56 retained file identities must still equal the original audit. Model, environment, audio and annotation files are not cleanup targets and are not freshly audited by this packet.
- Before each individual removal the executor checks native absolute-path confinement and reparse-free ancestry, freshly observes local CIM command lines for use of these staging roots, then runs `check-one`. That mode rechecks shrinking membership without allowing unexpected new files, original directory identities, local publication refs, the exact committed/index/working archive and full original hash/physical stamp. Its final original-byte proof follows its subprocess observations. The native confinement/regular-file checks immediately precede the sole `Remove-Item -LiteralPath` operation. Python never deletes files. No recursive/ directory removal, moving, `cmd` deletion, or cross-shell delete composition exists.
- The new JSONL ledger flushes a removal intent before each deletion and a removal result afterward. A partial failure retains the ledger, new preflight and partial result. If execution stops between intent and result, the parent must inspect actual leaf presence; the ledger does not pretend atomic filesystem transactions.
- Postflight requires all 126 originals absent via `lstat` (including detection of dangling links), no unexpected remaining staging files, retained original directory identities, all working/index/HEAD archive proofs, the 56 retained authorities, fresh active-reference scan and all four publication refs. Retained authorities are reread after final remote observations. An independent retained/archive check runs even after partial failure. Exclusive result files report partial failures and recorded removal counts.

## Limits

Local CIM observations exclude only this executor process and expose sanitized matching PID/name data on failure. Command-line matches do not establish exhaustive open-handle knowledge or remote process state. The parent separately confirmed the authentic e8ba guard terminal, no numerical job running and completed metadata copies before requesting these scripts. No scripts modify Git or activate an analysis/model. The cleanup result carries `acceptance_claim=false`; successful archive cleanup says nothing about musical quality or product completion.

Only Python compilation without execution and the PowerShell parser are preparation checks. Fresh operational preflight, removal and postflight belong to the parent. The two held portability fixture writes must remain held until the 43 retained physical/hash authorities have passed the completed cleanup postcheck.
