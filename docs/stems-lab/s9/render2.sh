#!/bin/bash
# usage: render2.sh NAME ROOT  Scratch work copy; 19 and 06 re-analysed from ROOT/NN with this branch's engine, same flow for each stem set.
. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=7 MKL_NUM_THREADS=7 PYTHONPATH="$DJ/stemsl/src" NUMBA_CACHE_DIR="$DJ/numba-cache/s9_$1"
name=$1; root=$2; S="$DJ/stemlab/s9/render/$name"; mkdir -p "$S/tracks" "$S/inputs" "$S/out"; cd "$S" || exit 1
cp -r "$DJ/work/tracks/19" "$DJ/work/tracks/06" tracks/; cp "$DJ/work/inputs/19.mp3" "$DJ/work/inputs/06.mp3" inputs/; cp "$DJ/work/structure_reference.json" "$DJ/work/energy_reference.json" . 2>/dev/null
for n in 19 06; do
 rm -rf tracks/$n/stems tracks/$n/analysis*.json tracks/$n/profile.json tracks/$n/structure*.json tracks/$n/waveform_v2.json tracks/$n/energy.json
 "$PY" -m djai.lean.cli analyze inputs/$n.mp3 --work tracks --mvsep-root "$root" --v2 >> a.log 2>&1 && "$PY" -m djai.lean.upgrade tracks/$n --promote >> a.log 2>&1 && "$PY" -m djai.lean.structure tracks/$n --import-sections structure_reference.json >> a.log 2>&1 && "$PY" -c "from djai.lean import setplan; setplan.song_profile('$n','.',force=True)" >> a.log 2>&1; echo "analysis $n rc=$?"
done
"$PY" -m djai.lean.cli mix inputs/19.mp3 inputs/06.mp3 --work tracks --mvsep-root "$root" --out out/m > m.log 2>&1; r=$?; echo "render rc=$r"; tail -2 m.log | cut -c1-200
[ $r = 0 ] && "$PY" -m djai.lean.ears out/m --work tracks 2>&1 | tail -16 | cut -c1-170
echo DONE_RENDER_$name
