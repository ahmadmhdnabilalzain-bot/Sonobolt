#!/usr/bin/env bash
# Run any engine command inside the project's own venv, and rebuild that venv if it is missing or incomplete.
#
#   bash tools/local/run.sh -m djai.lean.cli intros SONGS... --work W --out O     # a python invocation
#   bash tools/local/run.sh -m pytest -q tests/test_lean_intros.py
#
# Why: the system python (/usr/local, /usr) is not kept between cloud-session restarts; $DJ/.venv and $DJ/hf-cache are.
# Running the bare `python3` therefore works until a restart and then fails with "No module named torch / demucs /
# beat_this" (seen 2 Dec 2026). This wrapper always uses $DJ/.venv and sets the engine's environment (docs/SETUP.md).
# env: DJ lean root (default $HOME/djai-lean); DJAI_STEMS_BACKEND (default htdemucs: CPU-friendly); PYTHON for setup.sh.
set -euo pipefail
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
export DJ="${DJ:-$HOME/djai-lean}"
venv_py="$DJ/.venv/bin/python"
# every module the engine imports at run time, beyond what setup.sh's two CI pip commands install
need='import torch, torchaudio, einops, beat_this, faster_whisper, demucs, librosa, soundfile, soxr, scipy, pyloudnorm, requests'

if [ ! -x "$venv_py" ] || ! "$venv_py" -c "$need" >/dev/null 2>&1; then
  echo "run.sh: venv missing or incomplete, building it (about 5 minutes) ..." >&2
  bash "$repo/tools/local/setup.sh" "$DJ" >&2
  "$venv_py" -m pip install -q -c "$repo/constraints-lean.txt" beat-this faster-whisper demucs requests >&2
  # demucs pulls a CUDA torchaudio that cannot load against the CPU torch: put the pinned CPU build back (docs/SETUP.md)
  ta=$(grep -i '^torchaudio==' "$repo/constraints-lean.txt" | head -1 | cut -d= -f3 || true)
  [ -n "$ta" ] && "$venv_py" -m pip install -q "torchaudio==$ta" --index-url https://download.pytorch.org/whl/cpu \
    --no-deps --force-reinstall >&2
  "$venv_py" -c "$need" || { echo "run.sh: the venv is still incomplete; see docs/SETUP.md" >&2; exit 1; }
fi

export PATH="$DJ/bin:$PATH" PYTHONUTF8=1 PYTHONPATH="$repo/src" HF_HOME="${HF_HOME:-$DJ/hf-cache}"
export DJAI_STEMS_BACKEND="${DJAI_STEMS_BACKEND:-htdemucs}"
exec "$venv_py" "$@"
