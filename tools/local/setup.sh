#!/usr/bin/env bash
# New-machine setup for the DJAI / Sonobolt engine: venv, pip install exactly as CI does, ffmpeg check, folders,
# and a list of what is still manual. Safe to run again: finished steps are skipped.
#
# usage: bash tools/local/setup.sh [LEAN_ROOT]
#   LEAN_ROOT  folder for .venv, work/, hf-cache/ and bin/ (default: $DJ if set, else $HOME/djai-lean).
# env:  PYTHON=/path/to/python3.11  to pick the interpreter;  SKIP_TORCH=1  to skip the ~200 MB CPU torch step.
# Run it from anywhere: the repo is found from this file's location. See docs/SETUP.md.
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
DJ="${1:-${DJ:-$HOME/djai-lean}}"
constraints="$repo/constraints-lean.txt"
[ -f "$constraints" ] || { echo "ERROR: $constraints not found; run this from a full clone of djai-engine" >&2; exit 1; }
say() { printf '\n== %s\n' "$*"; }

# --- 1. Python 3.11 (constraints-lean.txt and CI are 3.11; pyproject allows >=3.11,<3.13) -------------------------
is311() { "$@" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) else 1)' >/dev/null 2>&1; }
py=()
if [ -n "${PYTHON:-}" ]; then
  is311 "$PYTHON" && py=("$PYTHON")
else
  for cand in python3.11 python3 python; do
    if command -v "$cand" >/dev/null 2>&1 && is311 "$cand"; then py=("$cand"); break; fi
  done
  if [ ${#py[@]} -eq 0 ] && command -v py >/dev/null 2>&1 && is311 py -3.11; then py=(py -3.11); fi
fi
[ ${#py[@]} -gt 0 ] || { echo "ERROR: Python 3.11 not found. Install it (Windows: 'winget install Python.Python.3.11' or 'uv python install 3.11'; Linux: your package manager) or set PYTHON=/path/to/python3.11" >&2; exit 1; }
say "Python: $("${py[@]}" --version) (${py[*]})"

# --- 2. venv -------------------------------------------------------------------------------------------------------
mkdir -p "$DJ"
if [ -x "$DJ/.venv/Scripts/python.exe" ]; then venv_py="$DJ/.venv/Scripts/python.exe"; else venv_py="$DJ/.venv/bin/python"; fi
if [ ! -x "$venv_py" ]; then
  say "Creating venv in $DJ/.venv"
  "${py[@]}" -m venv "$DJ/.venv"
  if [ -x "$DJ/.venv/Scripts/python.exe" ]; then venv_py="$DJ/.venv/Scripts/python.exe"; else venv_py="$DJ/.venv/bin/python"; fi
else
  say "venv already exists: $DJ/.venv"
fi

# --- 3. pip install, same commands and the same constraints file as .github/workflows/lean-tests.yml ----------------
stamp="$DJ/.venv/.djai-setup-stamp"
want="$(cksum < "$constraints") torch=${SKIP_TORCH:-0} v1"
if [ -f "$stamp" ] && [ "$(cat "$stamp")" = "$want" ]; then
  say "Packages already installed for this constraints file (delete $stamp to force a reinstall)"
else
  say "Installing packages (constraints-lean.txt)"
  "$venv_py" -m pip install --upgrade pip
  "$venv_py" -m pip install -c "$constraints" numpy scipy librosa soundfile soxr pyloudnorm matplotlib pytest fastapi uvicorn python-multipart httpx ruff
  if [ "${SKIP_TORCH:-0}" != 1 ]; then
    say "Installing the stem model's code (CPU torch, no weights)"
    "$venv_py" -m pip install -c "$constraints" --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple torch einops rotary-embedding-torch pyyaml packaging
  fi
  printf '%s' "$want" > "$stamp"
fi

# --- 4. ffmpeg with the rubberband filter (the code calls plain "ffmpeg" from PATH) --------------------------------
say "ffmpeg"
export PATH="$DJ/bin:$PATH"
if command -v ffmpeg >/dev/null 2>&1; then
  echo "found: $(command -v ffmpeg)"
  if ffmpeg -hide_banner -filters 2>/dev/null | grep -q rubberband; then
    echo "rubberband filter: present"
  else
    echo "WARNING: this ffmpeg has no rubberband filter. Tempo changes and the chooser need it."
    echo "  Linux: sudo apt-get install -y ffmpeg (Debian/Ubuntu builds include librubberband)."
    echo "  Windows: a 'full' or 'essentials' build from gyan.dev has it; put ffmpeg.exe and ffprobe.exe in $DJ/bin."
  fi
else
  echo "MISSING: ffmpeg is not on PATH. Linux: sudo apt-get install -y ffmpeg. Windows: download an 'essentials' build"
  echo "  from https://www.gyan.dev/ffmpeg/builds/ and put ffmpeg.exe and ffprobe.exe in $DJ/bin, then run this again."
fi

# --- 5. folders and the local environment file ---------------------------------------------------------------------
say "Folders and environment"
mkdir -p "$DJ/work/inputs" "$DJ/work/tracks" "$DJ/work/mvsep" "$DJ/work/out" "$DJ/work/logs" "$DJ/work/sounds" "$DJ/hf-cache" "$DJ/bin"
# tools/local/env.sh reads this file; it points PYTHONPATH at this clone instead of the PC's "engine" worktree.
printf 'export PYTHONPATH="%s/src"\n' "$repo" > "$DJ/local.env"
echo "wrote $DJ/local.env (PYTHONPATH=$repo/src)"
echo "to use the environment in a shell:  export DJ=\"$DJ\"; . \"$repo/tools/local/env.sh\""

# --- 6. what is still manual ------------------------------------------------------------------------------------------
cat <<EOF

== Still manual (see docs/SETUP.md)
 1. Quick check:      cd "$repo" && PYTHONPATH=src "$venv_py" -m pytest -q tests/test_lean_grid.py tests/test_lean_fx.py
 2. Stem models:      PYTHONPATH=src "$venv_py" -m djai.lean.stems_local --fetch      (about 1.9 GB, SHA-256 checked)
 3. Test songs:       gh auth login, then gh release download from the private draft releases listed in docs/SETUP.md
 4. Sound library:    DJAI_SOUND_LIB=$DJ/work/sounds/lib (built by djai.lean.sounds, see docs/SOUND-LIBRARY.md)
 5. Fonts:            only the website build needs them (work/fonts on the owner's PC)
EOF
