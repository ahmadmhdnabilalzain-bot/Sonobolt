#!/bin/bash
# usage: render_test.sh NAME MV_ROOT   Scratch work copy; song 19 re-analysed from MV_ROOT/19; song 06 stays on its MVSEP stems. Same flow for baseline and candidate.
. /c/Users/Opera/Projects/DJAI-lean/env.sh; export OMP_NUM_THREADS=${T:-6} MKL_NUM_THREADS=${T:-6} NUMBA_CACHE_DIR="$DJ/numba-cache/stemlab_$1"
name=$1; root=$2; S="$DJ/stemlab/scratch/$name"; rm -rf "$S"; mkdir -p "$S/tracks" "$S/inputs" "$S/out"; cd "$S"
cp -r "$DJ/work/tracks/19" "$DJ/work/tracks/06" tracks/; cp "$DJ/work/inputs/19.mp3" "$DJ/work/inputs/06.mp3" inputs/; cp "$DJ/work/structure_reference.json" "$DJ/work/energy_reference.json" . 2>/dev/null
rm -rf tracks/19/stems tracks/19/analysis*.json tracks/19/profile.json tracks/19/structure*.json tracks/19/waveform_v2.json tracks/19/energy.json
t=$(date +%s)
"$PY" -m djai.lean.cli analyze inputs/19.mp3 --work tracks --mvsep-root "$root" --v2 > a.log 2>&1 && "$PY" -m djai.lean.upgrade tracks/19 --promote >> a.log 2>&1 && "$PY" -m djai.lean.structure tracks/19 --import-sections structure_reference.json >> a.log 2>&1 && "$PY" -c "from djai.lean import setplan; setplan.song_profile('19','.',force=True)" >> a.log 2>&1
echo "analysis rc=$? $(( $(date +%s)-t ))s"; cat tracks/19/stems/mvsep/import.json; echo
"$PY" -m djai.lean.cli mix inputs/19.mp3 inputs/06.mp3 --work tracks --mvsep-root "$root" --out out/m > m.log 2>&1; r=$?
echo "render rc=$r $(( $(date +%s)-t ))s"; tail -2 m.log | cut -c1-200
[ $r = 0 ] && "$PY" -m djai.lean.ears out/m --work tracks 2>&1 | tail -14 | cut -c1-170
echo DONE_RENDER_$name
