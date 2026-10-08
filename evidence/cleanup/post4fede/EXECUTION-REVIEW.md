# Fixed post-4fede metadata cleanup packet

Prepared for parent review and execution. Preparation performed no deletion,
Git operation, validator invocation or process observation. Python AST parsing
and native PowerShell parser checks passed; execution behavior is unverified.

Only `read-only-allowlist.json` (66,114 bytes, SHA-256
`c430c539a8d7c7da443966ccfaa86a31523a0e5d5386b5588fc131218283840f`)
is accepted. It binds publication `4fede71aaa46b19e81be8336c9481a3c019e14a4`,
54 exact metadata files, 6,991,596 logical bytes, 27 protected retained files
and zero directories. No old allowlist or generic directory cleanup route exists.

## Read-only modes

`validate_cleanup.py preflight` checks the complete packet, all original physical
stamps/full hashes, all preserved worktree files, their exact committed blobs and
index entries, original untracked status, the fixed HEAD/origin/origin-main and
actual remote main. It returns fresh JSON records.

`check-one --path <absolute candidate>` repeats the fixed packet/publication,
27 protected retained originals, untracked status and counterpart/blob/index
proof for the one exact candidate before rechecking its physical stamp/full hash.
Paths normalize repeated Windows separators lexically; all files and ancestors
must remain physical, with no reparse/symlink traversal and file link count one.

`postflight` requires all 54 originals absent, preserved counterparts still valid,
all 27 retained originals unchanged and the same publication/remote. An absent
path uses lstat semantics, so a dangling link is not mistaken for absence.

## Native executor

`execute_cleanup.ps1` without `-Execute` only preflights and saves a fresh exclusive
receipt outside the candidate set. Parent may invoke `-Execute` after review.
It verifies the pinned validator and same-buffer bounded plan SHA before parsing.
Global and per-file CIM observations store only matched candidate, PID, parent PID
and process name, excluding the executor's own PID. Full command lines are not
saved. Each native removal follows a fresh check-one plus canonical confinement,
physical ancestry, size and SHA checks. Removal uses only
`Remove-Item -LiteralPath <one file> -Force`. No recursive removal, directory
removal, shell handoff, moving, process killing or runtime/model mutation exists.

Any refusal stops further cleanup and preserves a failed/partial receipt. The
exact removal sum and global postflight are required for completion. Primary
errors remain recorded if result persistence also fails.

## Limits

Sampled command-path matching cannot establish absence of every CWD/open-handle
user. Consecutive per-file checks do not provide filesystem transaction isolation.
No sources, models, environments, archives or unlisted metadata are candidates.
The four current authentic v3 seal authorities are outside the deletion list.

Parent review must precede execution. Suggested read-only command:

```powershell
& 'C:\jcad-ci\toolcache\Python\3.11.9\x64\python.exe' -B 'C:\Users\Opera\Projects\DJAI\.runtime\cleanup-post4fede\validate_cleanup.py' preflight
```

Native executor, default no deletion:

```powershell
& 'C:\Users\Opera\Projects\DJAI\.runtime\cleanup-post4fede\execute_cleanup.ps1'
```
