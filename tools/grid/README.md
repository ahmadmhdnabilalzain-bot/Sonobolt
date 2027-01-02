# Grid session scripts (copied from the session's scratch space, 29 December 2026)

Private-data probes, by store number only. Replace `GRID_WORK` with a work folder that holds `private/NN/{song.mp3,new/*.flac}`,
`private/gm/` and `gm_out/`. Run with `PYTHONPATH=src HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1`; `fetch_*.py` run with `python3 -I`.
They are not tidied and not tested; `python3 -I fetch_rec.py GRID_WORK/private N` and `fetch2.py` fetch one song.

- `maps.py N`: every candidate map of the grid stage with each limit's value. `retry.py N`: the full build with the map retry.
- `full33.py N [old.npy]`: the full build with its grid checks. `phase.py N BAR`: build with `new_phase` (that argument now
  belongs to `new_phase.py` of the DJ-brain work; this script calls the older path and will not run on the head).
- `native.py`, `fit.py`: the untouched song against its own best straight line. `liwa_shift.py`, `half.py`: shift tests of the
  beat-one and half-beat readings.
- `scan_songs.py WORK 18,53-150`: one line of numbers per song without building it (count, map choice and the readings that
  need no render, on the joined tree 4c9aba62, two tempos off); two songs side by side, goes on where it was stopped.
