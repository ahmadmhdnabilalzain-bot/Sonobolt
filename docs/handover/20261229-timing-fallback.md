# Timing fallback, WIP, 29 December 2026 (stopped: weekly limit)

Asked for on a branch `claude/timing-fallback-20261229`; pushed to `claude/engine-proof-20261227` instead (the only branch
this session may push to). It contains `ad6d33d7`, so that branch can be cut from here. Songs by store number only.

## Done

- Step 2, in code, `6feb53f`: `sheet.bars_off_check` reads bars off on the finished file with the sheet's own `_bars`; the
  build puts it in `rep["checks"]`; `map_retry` faults on it. 119 tests pass (map retry, groove build, fallback, played cuts).
  **Not proven:** 81 (bars 62, 66) not built; 123 = `867a439f` and 69 = `3f30cf75` not re-gated with this commit. A retry can
  now start on a song that did not retry before, so the gate is needed.
- Step 1, module only: `lean/timing_fallback.py` with tests and `tools/grid/fallback_proof.py`. **Not wired** to the choice
  or the sheet.

## The proof did NOT pass (built songs, against the drum reading; drift limit 4.5 ms)

| Song | drums drift | claps: drift / worst gap to drums | notes | bass, voice |
|---|---|---|---|---|
| 123 | 2.2 | 9.1 / 5.2 | not known | not known |
| 97 | 1.7 | 2.3 / 1.2 | 1.6 / 0.9 (9 of 12) | not known |
| 111 | 2.3 | 3.3 / 2.4 | not known | not known |
| 69 | built (93 BPM, followed, 0 bars off); proof run not finished | | | |

- Claps would call approved song 123 drifting (9.1), so they cannot judge 4.5 ms. Notes follow the drums but were readable
  on one of three songs. Bass and voice never held one place. Chord changes cannot be timed to milliseconds and are not a source.
- Every readable source found the 5/10/15 ms shifts (within 0.3 ms). That test cannot fail for a relative reading, so it
  proves nothing alone.
- 57, 83, 100, 75, 120, 74 not reported. Step 3 not started.

## Next

`PYTHONPATH=src python tools/grid/fallback_proof.py WORK 69` (WORK/private/gm/69.npz; each build takes 4 to 5 GB of
memory, so no four at once). Then decide: claps only as an alarm above 4.5 + 5 ms and never as "clean", or a better onset
reading for claps and bass. Gate 123 and 69 on the head, then build 81.
