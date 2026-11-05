#!/bin/bash
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"; n=$1; export PYTHONPATH="$DJ/integ/src" NUMBA_CACHE_DIR="$DJ/numba-cache/s$n"; cd "$DJ/work"
{ "$PY" -m djai.lean.cli analyze inputs/$n.mp3 --work tracks && "$PY" -m djai.lean.structure tracks/$n --import-sections structure_reference.json && "$PY" -c "from djai.lean import setplan; setplan.song_profile('$n','.',force=True)"; } > logs/refresh_$n.log 2>&1; echo "$n rc=$?"
