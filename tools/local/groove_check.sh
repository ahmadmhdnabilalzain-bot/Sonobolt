#!/bin/bash
# Build the groove intro of the owner's test songs by number and check each finished file's grid (DJAI-523).
#   tools/local/groove_check.sh WORK_DIR NN [NN ...]
# Songs and stems come from the private draft releases through gh; all files stay in WORK_DIR (outside Git). Prints numbers
# only. Where the builder's beat_one is failed or not judged, a second opinion from the stems follows (bar_proof --beat).
# It never changes the file or its report. The listening model stays off: the owner hears new files first (DJAI-476). A song already built is not built again.
set -u
cd "$(dirname "$0")/../.."; W=$1; shift; PY=${PY:-/opt/djai/bin/python}; R=repos/ahmadmhdnabilalzain-bot/sonobolt
export PYTHONPATH=src HF_HUB_DISABLE_XET=1 DJAI_EAR_AUDIT=0 OMP_NUM_THREADS=${OMP_NUM_THREADS:-4}
command -v rubberband > /dev/null || { echo "rubberband-cli is missing: songs would lose their pitch"; exit 1; }
mkdir -p "$W/in" "$W/stems" "$W/intros"
assets() { local id; id=$(gh api "$R/releases?per_page=50" --jq ".[]|select(.tag_name==\"$1\")|.id"); gh api "$R/releases/$id/assets?per_page=100" --jq '.[]|[.id,.name]|@tsv'; }
fetch() { gh api -H 'Accept: application/octet-stream' "$R/releases/assets/$1" > "$2"; }
assets djai-private-intro-test-inputs > "$W/songs.tsv"; assets djai-private-stems-batch-cascade-20261204 > "$W/stems.tsv"
for n in "$@"; do
  if [ ! -s "$W/intros/$n/${n}_qa.json" ]; then
    [ -s "$W/in/$n.mp3" ] || fetch "$(grep -P "\t$n-" "$W/songs.tsv" | cut -f1)" "$W/in/$n.mp3"
    if [ ! -s "$W/stems/$n/vocals.flac" ]; then
      mkdir -p "$W/stems/$n"; fetch "$(grep "__$n-" "$W/stems.tsv" | cut -f1)" "$W/$n.zip" && unzip -qjo "$W/$n.zip" -d "$W/stems/$n"; rm -f "$W/$n.zip"
    fi
    $PY - "$W" "$n" > "$W/intros/$n.log" 2>&1 <<'P'
import sys
from djai.lean import groove_build as g
w, n = sys.argv[1:]
g.build_song(f"{w}/in/{n}.mp3", f"{w}/stems/{n}", f"{w}/intros/{n}", number=int(n), listen=False)
P
  fi
  if [ -s "$W/intros/$n/${n}_qa.json" ]; then OMP_NUM_THREADS=2 $PY tools/qa/grid_proof.py "$W/intros/$n" --originals "$W/in" 2>> "$W/intros/$n.log"
    if $PY -c 'import json,sys; sys.exit(not any(c["name"]=="beat_one" and not (c["passed"] and c.get("judged",True)) for c in json.load(open(sys.argv[1]))["checks"]))' "$W/intros/$n/${n}_qa.json"; then
      out=$(OMP_NUM_THREADS=2 $PY tools/qa/bar_proof.py "$W/intros/$n" --stems "$W/stems" --beat 2>> "$W/intros/$n.log")
      echo "   second opinion on beat_one: ${out%%$'\n'*}"
    fi
  else echo "$n NO RESULT: $(tail -1 "$W/intros/$n.log" | cut -c1-160)"; fi
  rm -rf "$W/intros/$n/${n}_work"
done
echo "done: $*"
