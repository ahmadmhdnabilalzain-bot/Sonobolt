# tools/local: the owner's PC helper scripts

These eight files were kept only on the owner's Windows PC (Git Bash). They are copied here so they survive a lost disk and so another machine can adapt them. They are helpers, not product code, and CI does not run them. For a fresh machine start with `docs/SETUP.md` and `tools/local/setup.sh`.

Differences from the PC originals: the PC path became an overridable default (`DJ`, `PY` and the other variables in `env.sh`, plus three variables in `clean_sonobolt.py`), the shell scripts source `env.sh` from their own folder instead of an absolute path, and line endings are LF. Nothing else was changed. No credentials were found in any of the files.

## The "lean root" layout the scripts assume

`DJ` is a folder that is not the git checkout itself. On the PC it is `C:\Users\Opera\Projects\DJAI-lean` (`/c/Users/Opera/Projects/DJAI-lean` in Git Bash). It holds:

| Path under `$DJ` | What it is |
|---|---|
| `.venv/` | Python 3.11 virtual environment (`Scripts/python.exe` on Windows, `bin/python` on Linux) |
| `bin/` | `ffmpeg.exe` and `ffprobe.exe` (a build that includes the `rubberband` filter), put on `PATH` by `env.sh` |
| `work/` | `inputs/NN.mp3`, `tracks/NN/` (analysis), `mvsep/NN/` (stems), `out/` (rendered mixes), `logs/`, `sounds/lib`, `fonts` |
| `hf-cache/` | Hugging Face cache (`HF_HOME`) |
| `engine/`, `integ/`, other folders | git worktrees of the repo; `engine/src` is the default `PYTHONPATH` |
| `numba-cache/` | numba cache, one sub-folder per shell |
| `stemlab/weights/` | stem experiment weights (not needed to run the product) |

On another machine, set `DJ` to any folder you like and create `.venv`, `work/` and `bin/` (or skip `bin/` if `ffmpeg` is already on `PATH`). `tools/local/setup.sh` does this. If the code is a single clone rather than worktrees, set `PYTHONPATH=<clone>/src` before sourcing `env.sh`.

## Scripts

### `env.sh`
Source it (`. tools/local/env.sh`); the other shell scripts do. Exports `DJ`, `PATH` (adds `$DJ/bin`), `PYTHONUTF8=1`, `PYTHONPATH` (default `$DJ/engine/src`), `PY` (venv python), `HF_HOME`, `OMP_NUM_THREADS` and `MKL_NUM_THREADS` (8), `DJAI_WORK`, `DJAI_SOUND_LIB`, `NUMBA_CACHE_DIR`.
- PC-specific: the default `DJ`, the thread count 8 (the owner's CPU; lower it on a smaller machine), the `engine` worktree.
- Adapt: `export DJ=/your/folder` before sourcing; override `PY`, `PYTHONPATH`, `OMP_NUM_THREADS` the same way. On Linux the venv python is found at `$DJ/.venv/bin/python` automatically.

### `analyze_song.sh NN [mvsep-root]`
Analyses `work/inputs/NN.mp3` into `work/tracks/NN`: `djai.lean.cli analyze --v2`, then `djai.lean.upgrade --promote`, then `djai.lean.structure`, then prints the set-plan song profile. Writes `work/logs/NN.log` and appends a line to `work/logs/done.txt`. With a second argument that is a folder containing `NN/` it passes `--mvsep-root` so existing stems are imported instead of separated.
- Assumes: `$DJ/work/inputs/NN.mp3`, `$DJ/work/tracks`, `$DJ/work/logs`, the `engine` worktree on `PYTHONPATH`.
- Adapt: set `DJ`/`DJAI_WORK` and put your songs in `$DJ/work/inputs/`.

### `refresh_song.sh NN`
Re-runs analysis for one song using the `integ` worktree's code (`PYTHONPATH=$DJ/integ/src`), imports the section reference `work/structure_reference.json` and rebuilds the set-plan profile (`force=True`). Log: `work/logs/refresh_NN.log`.
- Assumes: an `integ` worktree under `$DJ`, `work/structure_reference.json`.
- Adapt: change the `PYTHONPATH` line to your code folder. `work/structure_reference.json` is generated data that exists only on the PC (see `docs/SETUP.md`).

### `render_set.sh OUTNAME SRC_WORKTREE MVSEP(0|1) ids...`
Renders a set from `work/inputs/<id>.mp3` with `djai.lean.cli set ... --shape build` into `work/out/OUTNAME`, using the code in `$DJ/SRC_WORKTREE/src`. `MVSEP=1` adds `--mvsep-root mvsep` (stems from `work/mvsep`). Prints the first lines of `critique.md`, or runs `djai.lean.ears` when the render has no fresh critique. Log: `work/logs/render_OUTNAME.log`.
- Assumes: a worktree folder under `$DJ` named by the second argument; `work/tracks` already analysed; `work/mvsep` when the third argument is 1.
- Adapt: pass any folder name that contains a `src/`.

### `yml_union.py`
Merge-conflict helper for `.github/workflows/lean-tests.yml`: for each conflict block it keeps the first side's `tests/...` list and appends the test files only the other side added. Run from the repo root; it rewrites the workflow file in place. Not PC-specific.

### `winfix.py FILE`
One-off patch: edits the given Python file so a memory-mapped array is released (`setattr(d, attr, None); gc.collect()`) before its `.npy` is deleted, because Windows cannot delete a mapped file. It asserts the old text is present and fails otherwise, so it is only useful on the version of the code it was written for. Kept as a record of the Windows fix.

### `fetch_cc.py WORKDIR MANIFEST.json`
Downloads songs from the Hugging Face dataset `jamendolyrics/jamendolyrics` named in a manifest (`{"NN": {"file": "name.mp3"}, ...}`) into `WORKDIR/newcorpus/hf` and copies each to `WORKDIR/inputs/NN.mp3`, with annotations. Used for the openly licensed test corpus. Needs `huggingface_hub` and network access. Not PC-specific; the manifest itself is not in the repo.

### `clean_sonobolt.py [--go]`
Disk clean-up of redundant generated files on the PC. Without `--go` it only prints what it would remove and how many GB. With `--go` it deletes: stale `.npy`/`.wav` scratch and `decks`/`deck_signals` folders older than 4 hours under `work/out` (except a keep-list of run names), listed generated folders (`stemlab/out`, `stemlab/scratch`, some `stemlab/weights/*`, `numba-cache`, and old items in the original checkout), finished code worktrees that are clean and already on `origin/main`, and four old desktop shortcuts. It never touches `work/tracks`, `work/inputs`, `work/mvsep`, MP3s or the newest mixes.
- PC-specific and destructive. The folder lists are the owner's own. Paths are overridable with `DJ`, `DJAI_MAIN_CHECKOUT` (the original checkout holding the shared `.git`) and `DJAI_DESKTOP`, but the `WORKTREES`, `FOLDERS`, `KEEP_OUT` and `SHORTCUTS` lists are hard-coded and must be reviewed before running anywhere else. Permanent deletion is the owner's to run, not an agent's (see `docs/OWNER-WORKING-RULES.md`).

## Notes

- `setup.sh` (new, not from the PC) builds the venv and installs packages as CI does; see `docs/SETUP.md`. It is `shellcheck`-clean. The eight copied files are as the owner wrote them: `shellcheck` reports unquoted-variable and `cd` style notes in the three song scripts, left alone on purpose so their behaviour does not change.
- `env.sh` also reads `$DJ/local.env` when it exists. `setup.sh` writes that file so `PYTHONPATH` points at the clone you ran it from; the owner's PC has no such file.
