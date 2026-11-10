#!/usr/bin/env bash
# Second judge-calibration grid (docs/stems/JUDGE-CALIBRATION.md, stage C), aimed at the drums false leak of stage B.
#
#   bash tools/qa/stembench/grid2.sh ROOT OUT_DIR
#
# ROOT: the licence-safe packs (licence_safe_fetch.py fetch) or their pre-cut windows (licence_safe_fetch.py clips).
# Runs the shift_max 300 points on the train tracks with the current judge (150 Hz reading), applies the amended rule,
# the bass-pair rule, then reads the test tracks once (counted: reads 1 and 2 were stages A and B, so this is read 3)
# and writes the calibration JSON into the checkout. It does not change stemcheck_full.CHANCE: if the pick differs,
# that is a reviewed commit. Cost: about a third of the full grid's 70 core-hours (estimate, not measured), so about
# 1.2 h on the owner's 20 cores, about 6 h on 4. Numbers only; no audio is written.
set -euo pipefail
ROOT=$1
OUT=$2
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
export PYTHONPATH="$repo/src${PYTHONPATH:+:$PYTHONPATH}"
mkdir -p "$OUT"
[ -f "$OUT/test_reads.txt" ] || echo 2 > "$OUT/test_reads.txt"
cp "$repo/src/djai/lean/ears/stemcheck_calibration.json" "$OUT/stemcheck_calibration.stage_b.json"
t0=$(date +%s)
[ -f "$OUT/train300.json" ] || python "$here/calibrate_judge.py" train300 "$ROOT" "$OUT"
echo "train300: $(( $(date +%s) - t0 )) s"
python "$here/calibrate_judge.py" select "$OUT"
python "$here/calibrate_judge.py" bass_rule "$OUT" > /dev/null
python "$here/calibrate_judge.py" test "$ROOT" "$OUT" > /dev/null
python "$here/calibrate_judge.py" finalize "$OUT" > /dev/null
cp "$repo/src/djai/lean/ears/stemcheck_calibration.json" "$OUT/stemcheck_calibration.json"
echo "done in $(( $(date +%s) - t0 )) s; test read $(cat "$OUT/test_reads.txt")"
