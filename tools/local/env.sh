# shellcheck shell=bash
# Source this file: `. tools/local/env.sh`. Every value can be overridden before sourcing.
# DJ is the "lean root": the folder that holds .venv, work/, hf-cache/, bin/ and the code worktrees.
export DJ="${DJ:-/c/Users/Opera/Projects/DJAI-lean}"
# setup.sh writes $DJ/local.env (PYTHONPATH of this clone); the owner's PC has none and falls back to $DJ/engine/src.
# shellcheck disable=SC1091
[ -f "$DJ/local.env" ] && . "$DJ/local.env"
export PATH="$DJ/bin:$PATH" PYTHONUTF8=1 PYTHONPATH="${PYTHONPATH:-$DJ/engine/src}"
if [ -z "${PY:-}" ]; then
  if [ -x "$DJ/.venv/Scripts/python.exe" ]; then PY="$DJ/.venv/Scripts/python.exe"; else PY="$DJ/.venv/bin/python"; fi
fi
export PY
export HF_HOME="${HF_HOME:-$DJ/hf-cache}" OMP_NUM_THREADS="${OMP_NUM_THREADS:-8}" MKL_NUM_THREADS="${MKL_NUM_THREADS:-8}"
export DJAI_WORK="${DJAI_WORK:-$DJ/work}"
export DJAI_SOUND_LIB="${DJAI_SOUND_LIB:-$DJ/work/sounds/lib}"
export NUMBA_CACHE_DIR="${NUMBA_CACHE_DIR:-$DJ/numba-cache/$$}"
