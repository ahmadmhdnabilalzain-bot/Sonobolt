#!/bin/bash
# survey.sh NN...: fetch, build (all six parts, head 26378f78, intro-only sheet, builds kept), sheet, then delete this survey's own stems and audio. Prints numbers and check names only.
S=$(dirname "$(readlink -f "$0")"); export S
one() {
  n=$1; T=$S/SURVEY4; R=repos/ahmadmhdnabilalzain-bot/sonobolt/releases/assets; t=$(date +%s)
  [ $(df -BG --output=avail $T | tail -1 | tr -dc 0-9) -ge 6 ] || { echo "$n | NOT STARTED: under 6 GB free"; return; }
  mid=$(awk -F'\t' -v n="$n" '$2 ~ "^"n"-" {print $1}' $S/assets_468647562.tsv | head -1)
  zid=$(awk -F'\t' -v n="$n" '$2 ~ "^batch__"n"-.*zip$" {print $1}' $S/assets_parts_new.tsv | head -1)
  [ -n "$mid" ] && [ -n "$zid" ] || { echo "$n | no parts or recording in the release"; return; }
  mkdir -p $T/IN $T/STEMS/$n $T/dl $T/OUT/$n $T/sheets $T/logs
  gh api -H "Accept: application/octet-stream" $R/$mid > $T/IN/$n.mp3 && gh api -H "Accept: application/octet-stream" $R/$zid > $T/dl/$n.zip && python3 -I $S/unzip.py $T/dl/$n.zip $T/STEMS/$n || { echo "$n | fetch failed"; return; }
  rm -f $T/dl/$n.zip
  [ $(ls $T/STEMS/$n | wc -l) = 6 ] || { echo "$n | parts=$(ls $T/STEMS/$n | wc -l), not six"; return; }
  HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 PYTHONPATH=$S/wt28/src timeout 3600 $S/../bvenv/bin/python $S/withdeck.py intros build $T/IN/$n.mp3 --stems $T/STEMS --out $T/OUT/$n --engine groove > $T/logs/$n.build 2>&1
  b=$?
  if ls $T/OUT/$n/*_qa.json >/dev/null 2>&1; then
    HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 PYTHONPATH=$S/wt28/src timeout 1500 $S/../bvenv/bin/python -m djai.lean.song_check $T/OUT/$n --intro-only --out $T/sheet_tmp_$n > $T/logs/$n.sheet 2>&1
    c=$?
    cp $T/sheet_tmp_$n/song-01.txt $T/sheets/$n.txt 2>/dev/null
  else c=none; fi
  if [ -s $T/sheets/$n.txt ]; then
    f=$(sed -nE 's/^\s+\[fault\] ([a-z_0-9]+):.*/\1/p' $T/sheets/$n.txt | paste -sd, -); m=$(sed -nE 's/^\s+\[not measured\] ([a-z_0-9]+):.*/\1/p' $T/sheets/$n.txt | paste -sd, -)
    python3 -I -c "import json,glob; q=json.load(open(glob.glob('$T/OUT/$n/*_qa.json')[0])); print('$n maps_tried', json.dumps(q.get('maps_tried'), ensure_ascii=True))"
    echo "$n | $(head -1 $T/sheets/$n.txt | sed -E 's/^SONG [0-9]+, //') | fault: ${f:-none} | not judged: ${m:-none} | $(( $(date +%s) - t )) s"
  else
    echo "$n | NO SHEET (build exit $b, sheet exit $c) | $(grep -E '^[A-Za-z]*(Error|Exception)' $T/logs/$n.build | tail -1 | cut -d: -f1)"
  fi
  rm -rf $T/STEMS/$n $T/sheet_tmp_$n        # parts only: build and recording stay
}
export -f one
printf '%s\n' "$@" | xargs -P 1 -I{} bash -c 'one {}'
