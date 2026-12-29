#!/bin/bash
# round.sh [extra options] -- NN...: the DJ's round for each store number, 2 at once. Private logs; prints numbers and exit codes only.
S=$(dirname "$(readlink -f "$0")"); opts=(); while [ "$1" != "--" ]; do opts+=("$1"); shift; done; shift
export S OPTS="${opts[*]}"
one() {
  n=$1; t=$(date +%s)
  HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 DJAI_DJ_VIA=client DJAI_DJ_MODEL="${DJAI_DJ_MODEL:-none-yet}" PYTHONPATH=$S/wt25/src timeout 5400 \
    $S/../bvenv/bin/python -m djai.lean.song_check.round $S/IN/$n.mp3 --stems $S/STEMS/$n --out $S/ROUND25 --number $n $OPTS > $S/round25_$n.log 2>&1
  echo "$n exit $? seconds $(( $(date +%s) - t ))"
}
export -f one
printf '%s\n' "$@" | xargs -P 2 -I{} bash -c 'one {}'
