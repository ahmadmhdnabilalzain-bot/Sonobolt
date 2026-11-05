#!/bin/bash
# usage: analyze_song.sh NN [mvsep-root]
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"; cd "$DJ/work"; n=$1; mk=""
[ -n "$2" ] && [ -d "$2/$n" ] && mk="--mvsep-root $2"
t=$(date +%s); mkdir -p logs
{ "$PY" -m djai.lean.cli analyze inputs/$n.mp3 --work tracks $mk --v2 \
  && "$PY" -m djai.lean.upgrade tracks/$n --promote \
  && "$PY" -m djai.lean.structure tracks/$n \
  && "$PY" -c "from djai.lean import setplan; print(setplan.song_profile('$n','.'))"; } > logs/$n.log 2>&1
echo "$n rc=$? $(( $(date +%s)-t ))s" | tee -a logs/done.txt
