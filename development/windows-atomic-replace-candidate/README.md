# Windows atomic JSON replacement candidate

This candidate addresses the actual b996 Windows native recovery failure: `PermissionError: [WinError 5]` while atomically replacing the core worker `result.json`. It preserves the existing flushed temporary-file publication contract.

On Windows only, `PermissionError` with `winerror` 5, 32 or 33 receives at most four attempts using the same temporary file. Added sleep totals at most 70 milliseconds. Persistent denial and other filesystem errors propagate. The destination is never unlinked or rewritten in place. The existing JSON validation, Unicode output and temporary-file cleanup remain in place.

## Actual checks and limits

The frozen nine-case [test file](test_windows_atomic_replace.py) first produced **four failures/five control passes in 0.202 seconds** against [the original cache source](frozen-original-cache.py), then **nine passes in 0.130 seconds** after repair. Cases cover transient 5/32/33 contention, persistent denial, excluded permission errors, non-permission failures, Unicode output and invalid numeric payloads. They inject errors on a Linux Codespace and do not simulate the Windows kernel itself.

The broader Linux core gate collected **1,540: 1,536 passed, four skipped, zero failures/errors, in 169.978 seconds**. The later expanded candidate gate passed **718 with zero failures/errors/skips in 105.851 seconds**. [Original receipts](../../evidence/cloud/2026-10-07/README.md#post-b996-repairs-distinct-failures-passes-and-arabic-read-speech-diagnostic) retain failures and later passes separately.

At this checkpoint, production `src/djai/cache.py` and [candidate cache.py](cache.py) are byte-equal, SHA-256 `40d47a4eb40c1b676800858afbbe3e3af52fc2ad6b22c42851244657b0eb5a07`. Frozen original SHA is `ce3933d0cc35f56e42ab8bf4e68576b0978c79f48adef306713f5f5d502d1502`; frozen test SHA is `b3140d4b6f77ec0c579ab82e00a0a7cfb02b94915937f798adad6972af2e05cf`.

**Fresh actual Windows native recovery remains pending.** Linux suite passes and injected-error tests do not close the original Windows failure. This repair establishes no additional musical or model accuracy.
