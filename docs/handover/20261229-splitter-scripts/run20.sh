#!/bin/bash
# run.sh NN...: the grid session's build command for each store number, at most 2 at once, private logs. Prints numbers only.
# The section step asks LRCLIB with title, artist and duration (DJAI-365).
S=$(dirname "$(readlink -f "$0")")
one() {
  n=$1; rm -rf $S/OUT20/$n; mkdir -p $S/OUT20/$n; t=$(date +%s)
  HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 PYTHONPATH=$S/wt20/src timeout 3600 $S/../bvenv/bin/python $S/withdeck.py intros build $S/IN/$n.mp3 --stems $S/STEMS --out $S/OUT20/$n --engine groove > $S/log20_$n.txt 2>&1
  echo "$n exit $? seconds $(( $(date +%s) - t ))"
}
export -f one; export S
printf '%s\n' "$@" | xargs -P 1 -I{} bash -c 'one {}'
OUTNAME=OUT20 python3 -E -s $S/line2.py "$@"
for n in "$@"; do
  rm -rf $S/sheets20_$n
  HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 PYTHONPATH=$S/wt20/src timeout 1500 $S/../bvenv/bin/python -m djai.lean.song_check $S/OUT20/$n --out $S/sheets20_$n > $S/log20_sheet$n.txt 2>&1; echo "sheet $n exit $?"
  head -1 $S/sheets20_$n/song-01.txt; grep -E '^\s+\[(fault|unsure)\]|one_tempo:|kicks:|mix_out:|grid_switch|switch_timing|switch_on_bar|beat_one' $S/sheets20_$n/song-01.txt | cut -c1-260
done
