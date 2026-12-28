#!/bin/bash
# usage: render_set.sh OUTNAME SRC_WORKTREE ids...
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"; out=$1; src=$2; shift 2
export PYTHONPATH="$DJ/$src/src"; cd "$DJ/work"; mkdir -p out logs
songs=(); for n in "$@"; do songs+=("inputs/$n.mp3"); done
t=$(date +%s)
"$PY" -m djai.lean.cli set "${songs[@]}" --work tracks --out out/$out --shape build > logs/render_$out.log 2>&1; r=$?
echo "render $out rc=$r $(( $(date +%s)-t ))s"; tail -3 logs/render_$out.log | cut -c1-300
# the render judged itself before dropping its scratch (DJAI-157); a later ears run would hear less
if [ $r = 0 ] && [ out/$out/critique.json -nt out/$out/mix.mp3 ]; then head -14 out/$out/critique.md | cut -c1-170
elif [ $r = 0 ]; then "$PY" -m djai.lean.ears out/$out --work tracks 2>&1 | tail -14 | cut -c1-170; fi
